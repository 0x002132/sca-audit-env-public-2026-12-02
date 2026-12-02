#!/usr/bin/env python3
"""move_checks.py - deterministic Move triage pass over a repo_scan artifact.

Turns the Move semantic map (modules, entry/public functions, capability
parameters, guards, state writes, oracle/math call sites) into a bounded,
ranked candidate queue for human/agent review. Each row is a *candidate*, not a
finding: only target source reading plus a runnable `sui move test` can confirm
a defect.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter

GUARD_HINTS = {
    "auth": r"(sender|owner|admin|authority|witness|cap\.|_cap\b|uid_to_address|ctx\.sender)",
    "freshness": r"(stale|timestamp|last_update|age|confidence|deviation|tolerance|heartbeat|price_valid)",
    "bounds": r"(<=|>=|<|>)",
}
RULE_META = {
    "MOVE-AC-01": ("HIGH", "public/entry state mutation without capability parameter"),
    "MOVE-AC-02": ("MEDIUM", "public/entry state mutation without any guard"),
    "MOVE-ORACLE-01": ("HIGH", "price read without freshness/confidence validation"),
    "MOVE-MATH-01": ("MEDIUM", "accounting math site requiring rounding review"),
    "MOVE-FLOW-01": ("LOW", "public function reachable without entry wrapper (composability surface)"),
}


def ref(file, line):
    return f"{file}:{line}"


def module_functions(scan):
    for name, rec in (scan.get("contracts") or {}).items():
        if rec.get("kind") != "module":
            continue
        yield rec


def guard_kinds(guards):
    joined = " ".join(guards or [])
    return {kind for kind, pattern in GUARD_HINTS.items() if re.search(pattern, joined, re.I)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", required=True)
    ap.add_argument("--in-scope", nargs="*", default=["lending_core", "oracle"])
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    scan = json.load(open(args.scan, encoding="utf-8"))
    scope = tuple(args.in_scope)
    candidates = []

    def add(rule, rec, fn, evidence, extra=None):
        sev, label = RULE_META[rule]
        candidates.append({
            "id": f"{rule}-{rec['module']}-{fn['name']}-{len(candidates)}",
            "rule": rule, "rule_label": label, "severity_hint": sev,
            "module": rec["name"], "function": fn["name"],
            "ref": ref(rec["file"], fn["line"]),
            "visibility": fn["visibility"], "entry": fn["entry"],
            "capabilities": fn.get("capabilities", []),
            "guards": (fn.get("guards") or [])[:4],
            "writes": [f"{w['name']}.{w['field']}" for w in (fn.get("writes") or [])][:6],
            "evidence": evidence, "extra": extra or {},
        })

    oracle_modules = {r["name"] for r in module_functions(scan) if r["package_dir"] == "oracle"}
    for rec in module_functions(scan):
        if not rec["file"].startswith(scope):
            continue
        for fn in rec["functions"]:
            writes = fn.get("writes") or []
            caps = fn.get("capabilities") or []
            guards = fn.get("guards") or []
            kinds = guard_kinds(guards)
            reachable = fn["entry"] or fn["visibility"] in {"public", "public(friend)"}
            if not reachable:
                continue
            if writes and not caps:
                add("MOVE-AC-01", rec, fn,
                    f"{len(writes)} state write(s) with no Cap parameter; guards={guards[:2]}",
                    {"guard_kinds": sorted(kinds)})
            if writes and not guards:
                add("MOVE-AC-02", rec, fn, "state write(s) with zero assert! guard in the function body")
            oracle_calls = [f"{c['receiver']}::{c['method']}" for c in fn.get("calls", [])
                            if c["receiver"] in oracle_modules or c["receiver"] in {"oracle", "oracle_pro", "oracle_dynamic_getter", "oracle_utils"}]
            if oracle_calls and "freshness" not in kinds:
                add("MOVE-ORACLE-01", rec, fn,
                    f"reads {sorted(set(oracle_calls))} without freshness/confidence guard",
                    {"oracle_calls": sorted(set(oracle_calls))})
            math_calls = [f"{c['receiver']}::{c['method']}" for c in fn.get("calls", [])
                          if c["receiver"] in {"math", "ray_math", "dynamic_calculator", "calculator"}
                          and re.search(r"(mul_div|div|scale|ray|ratio|index|rate)", c["method"])]
            if math_calls and writes:
                add("MOVE-MATH-01", rec, fn,
                    f"accounting write after {sorted(set(math_calls))}",
                    {"math_calls": sorted(set(math_calls))})
            if fn["visibility"] == "public(friend)" and not fn["entry"] and writes:
                add("MOVE-FLOW-01", rec, fn, "package-visible mutation reachable from any friend module")

    order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    candidates.sort(key=lambda c: (order.get(c["severity_hint"], 9), c["rule"], c["module"], c["function"]))
    payload = {
        "schema": "move-checks/1",
        "scan_sha256": scan.get("sha256"),
        "in_scope_prefixes": list(scope),
        "rules": {k: {"severity_hint": v[0], "label": v[1]} for k, v in RULE_META.items()},
        "counts_by_rule": dict(Counter(c["rule"] for c in candidates)),
        "candidate_count": len(candidates),
        "candidates": candidates,
        "limitations": [
            "Heuristic triage over the deterministic Move scan; absence of a row is not evidence of safety.",
            "Guard text matching is lexical: validation performed in a callee is not inlined.",
            "Every candidate still needs a source-grounded causal path and a runnable test before it can be a finding.",
        ],
    }
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1)
    print(json.dumps({"candidates": len(candidates), "by_rule": payload["counts_by_rule"]}, indent=1))


if __name__ == "__main__":
    main()