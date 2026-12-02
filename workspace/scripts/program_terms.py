#!/usr/bin/env python3
"""program_terms — the venue's payout framework as data, so a new target does not start from opinion.

A program's terms live in `config/program-terms/<program>.json` (matrix, modifiers, refusal grounds,
PoC rule, rounding, out-of-scope components). This tool validates them, scaffolds a new program,
and computes a band for a triage row using that program's own numbers.

Why it exists: the framework was first recorded as prose inside one run, which is not reusable by
the next target. The band arithmetic belongs to the venue, not to the auditor's memory.

usage:
  program_terms.py list
  program_terms.py show --program relay
  program_terms.py check --program relay            # exit 1 on an incomplete or inconsistent file
  program_terms.py new --program <slug> --from relay --out config/program-terms
  program_terms.py band --program relay --rows audits/<run>/TRIAGE.tsv [--json]

band reads a TRIAGE.tsv whose columns are the ones this tool writes in `header`: the severity and
likelihood tier, a freeze flag, one flag per modifier key, the refusal flags, a poc flag, and a
decision (report|park|park-no-poc|refuted).
"""
import argparse
import csv
import json
import math
import os
import sys

ROOT = os.environ.get("DSH_AUDIT_ROOT", "/root/SMART_CONTRACT_AUDIT")
TERMS_DIR = os.path.join(ROOT, "config/program-terms")

HEADER = ["id", "title", "severity", "likelihood", "freeze", "poc", "decision",
          "privileged_only", "external_path_to_role", "fires_in_normal_operation",
          "third_party_root", "relay_vaults_component", "dos_no_fund_loss", "theoretical",
          "phishing_or_key", "already_exploited", "note"]


def load(program: str) -> dict:
    path = os.path.join(TERMS_DIR, f"{program}.json")
    if not os.path.exists(path):
        raise SystemExit(f"program_terms: no terms file {path}; run `program_terms.py new --program {program}`")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def modifier_keys(t: dict) -> list[str]:
    return [m["key"] for m in t.get("modifiers", [])]


def validate(t: dict) -> list[str]:
    problems = []
    for k in ("program", "source", "severity", "likelihood", "matrix", "modifiers",
              "classification_rules", "not_eligible", "poc_required", "rounding"):
        if not t.get(k):
            problems.append(f"missing {k}")
    round_ = t.get("rounding", {})
    for k in ("nearest", "floor", "cap"):
        if not isinstance(round_.get(k), (int, float)):
            problems.append(f"rounding.{k} is not a number")
    sev, lik, mat = t.get("severity", {}), t.get("likelihood", {}), t.get("matrix", {})
    for s in sev:
        if s not in mat:
            problems.append(f"matrix has no row for {s}")
            continue
        for l in lik:
            if not isinstance(mat[s].get(l), (int, float)):
                problems.append(f"matrix[{s}][{l}] is not a number")
        for extra in set(mat[s]) - set(lik):
            problems.append(f"matrix[{s}] has unknown likelihood column {extra}")
    for s in set(mat) - set(sev):
        problems.append(f"matrix has row {s} with no severity definition")
    for m in t.get("modifiers", []):
        if not isinstance(m.get("factor"), (int, float)):
            problems.append(f"modifier {m.get('key')} has no numeric factor")
    for s in sev:
        if s not in t.get("poc_required", {}):
            problems.append(f"poc_required has no entry for {s}")
    return problems


def band(t: dict, row: dict) -> tuple[dict | None, list[str]]:
    flag = lambda k: str(row.get(k, "")).strip().lower() in ("1", "true", "yes", "y")
    decision = str(row.get("decision", "")).strip().lower()
    refuted, no_poc = decision == "refuted", decision == "park-no-poc"
    sev_map = {k.casefold(): k for k in t["severity"]}
    lik_map = {k.casefold(): k for k in t["likelihood"]}
    raw_sev = str(row.get("severity", "")).strip()
    raw_lik = str(row.get("likelihood", "")).strip()
    sev = sev_map.get(raw_sev.casefold())
    lik = lik_map.get(raw_lik.casefold())
    problems = []
    if sev is None:
        problems.append(f"unknown severity {raw_sev!r}; this venue's tiers are {list(t['severity'])}")
    if lik is None:
        problems.append(f"unknown likelihood {raw_lik!r}; this venue's tiers are {list(t['likelihood'])}")
    if problems:
        return None, problems
    drop = int(t.get("freeze_likelihood_drop", 0))
    if flag("freeze") and drop:
        order = list(t["likelihood"])          # the venue's own ladder order, as written in the file
        idx = max(0, order.index(lik) - drop)
        lik = order[idx]
    base = t["matrix"][sev][lik]
    mult, applied = 1.0, []
    for m in t["modifiers"]:
        if flag(m["key"]):
            mult *= m["factor"]
            applied.append(f"{m['label']} x{m['factor']}")
    r = t["rounding"]
    step = r.get("nearest", 500)
    raw = base * mult
    final = int(math.floor(raw / step + 0.5)) * step
    final = max(int(r.get("floor", 500)), min(int(r.get("cap", 100000)), final))
    refused = []
    if not refuted:
        for ground in t["not_eligible"]:
            key = ground["key"]
            hit = {
                "privileged_only": flag("privileged_only") and not flag("external_path_to_role"),
                "not_normal_operation": not flag("fires_in_normal_operation"),
                "third_party_root": flag("third_party_root"),
                "dos_no_fund_loss": flag("dos_no_fund_loss"),
                "theoretical": flag("theoretical"),
                "phishing_or_key": flag("phishing_or_key"),
                "already_exploited": flag("already_exploited"),
                "relay_vaults_component": flag("relay_vaults_component"),
            }.get(key, False)
            if hit:
                refused.append(ground["rule"])
    if refuted:
        refused = ["refuted: no claim to band"]
    if no_poc:
        refused.append("no runnable PoC, so a tier that requires one is not claimable")
    if not refuted and not no_poc and t["poc_required"].get(sev) and not flag("poc"):
        problems.append(f"{sev} requires a runnable PoC and the row has none")
    return {"severity": sev, "likelihood": lik, "base": base, "modifiers": applied,
            "multiplier": round(mult, 4), "raw": round(raw, 2), "final": final,
            "eligible": not refused, "refused": refused}, problems


def program_of_run(run: str) -> str:
    path = os.path.join(ROOT, run, "PROGRAM.txt") if not os.path.isabs(run) else os.path.join(run, "PROGRAM.txt")
    if not os.path.exists(path):
        return ""
    lines = [l.strip() for l in open(path, encoding="utf-8", errors="ignore") if l.strip()]
    return lines[0] if lines else ""


def cmd_list() -> int:
    if not os.path.isdir(TERMS_DIR):
        print(f"program_terms: no {TERMS_DIR}")
        return 1
    names = sorted(f[:-5] for f in os.listdir(TERMS_DIR) if f.endswith(".json"))
    print(f"program_terms: {len(names)} program(s)")
    for n in names:
        t = load(n)
        print(f"  {n:16} {t.get('display_name', '')}  severities={len(t.get('severity', {}))} "
              f"modifiers={len(t.get('modifiers', []))} refusal_grounds={len(t.get('not_eligible', []))}")
    return 0


def cmd_show(program: str) -> int:
    print(json.dumps(load(program), indent=2))
    return 0


def cmd_check(program: str) -> int:
    t = load(program)
    problems = validate(t)
    print(f"program_terms: {program} programs=1 problems={len(problems)}")
    for p in problems:
        print(f"  FAIL {p}")
    return 0 if not problems else 1


def cmd_new(program: str, source: str, out: str) -> int:
    t = json.loads(json.dumps(load(source)))  # deep copy
    t["program"] = program
    t["display_name"] = program
    t["source"] = f"scaffolded from {source}; fill every number from the venue's own page and cite it"
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, f"{program}.json")
    if os.path.exists(path):
        raise SystemExit(f"program_terms: {path} exists; edit it instead of scaffolding over it")
    with open(path, "w") as fh:
        json.dump(t, fh, indent=2)
    print(f"wrote {path} — every tier, factor and refusal ground must be checked against the venue's page before the first band")
    return 0


def cmd_band(program: str, rows_path: str, as_json: bool) -> int:
    t = load(program)
    problems = validate(t)
    if problems:
        for p in problems:
            print(f"  FAIL {p}")
        return 1
    with open(rows_path, newline="", encoding="utf-8", errors="ignore") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    out, bad = [], []
    for r in rows:
        res, probs = band(t, r)
        if probs:
            bad.append((r.get("id"), probs))
        if res:
            out.append({"id": r.get("id"), "title": r.get("title"), **res, "note": r.get("note", "")})
    if as_json:
        print(json.dumps({"program": program, "rows": out, "inconsistent": bad}, indent=2))
    else:
        print(f"program_terms band: program={program} rows={len(rows)} computed={len(out)} inconsistent={len(bad)}")
        print(f"{'id':10} {'sev':3} {'lik':3} {'base':>7} {'x':>7} {'final':>7} eligible  title")
        for o in out:
            print(f"{o['id']:10} {o['severity']:3} {o['likelihood']:3} {o['base']:7d} {o['multiplier']:7.3f} "
                  f"{o['final']:7d} {'yes' if o['eligible'] else 'NO ':8} {str(o['title'])[:44]}")
            for r in o["refused"]:
                print(f"{'':10} refused: {r}")
        for rid, probs in bad:
            for p in probs:
                print(f"  INCONSISTENT {rid}: {p}")
    return 0 if not bad else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    p = sub.add_parser("show"); p.add_argument("--program", required=True)
    p = sub.add_parser("check"); p.add_argument("--program", required=True)
    p = sub.add_parser("new"); p.add_argument("--program", required=True)
    p.add_argument("--from", dest="source", default="relay")
    p.add_argument("--out", default=TERMS_DIR)
    p = sub.add_parser("band"); p.add_argument("--program")
    p.add_argument("--run", help="read the program from <run>/PROGRAM.txt and refuse a mismatch")
    p.add_argument("--rows"); p.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.cmd == "list":
        return cmd_list()
    if a.cmd == "show":
        return cmd_show(a.program)
    if a.cmd == "check":
        return cmd_check(a.program)
    if a.cmd == "new":
        return cmd_new(a.program, a.source, a.out)
    program, rows = a.program, a.rows
    if a.run:
        run_program = program_of_run(a.run)
        if not run_program:
            print(f"program_terms: {a.run}/PROGRAM.txt is missing or empty; record the program before banding")
            return 2
        if program and program != run_program:
            print(f"program_terms: REFUSED: this run is scored under '{run_program}', not '{program}'. "
                  f"Using another venue's matrix would band a finding under terms that do not apply.")
            return 2
        program = run_program
        rows = rows or os.path.join(a.run, "TRIAGE.tsv")
    if not program or not rows:
        print("program_terms: band needs --program and --rows, or --run")
        return 2
    return cmd_band(program, rows, a.json)


if __name__ == "__main__":
    raise SystemExit(main())
