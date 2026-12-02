#!/usr/bin/env python3
"""line_attention — the two ways a line is looked at and not thought about.

The complaint this file answers: an area or a mechanism is glanced at, given one sentence, and
never turned into a scenario or a test direction; other lines are never looked at at all. A
coverage ratio cannot see either. This script sees both, from the run's own artifacts:

  1. **Mechanism drift**: `config/defi-mechanisms.tsv` names 27 mechanisms the workspace audits
     against. A row that names none was reasoned site-by-site. The script lists every mechanism
     with zero rows, with the invariant it must keep and the grep seed that finds its sites.
  2. **Glanced rows**: a `converted`/`analysed`/`refuted` row whose text carries no scenario, no
     test and no explicit `unknown:`. The guard is cited; the thinking is absent.
  3. **Untouched functions**: functions present in a generated map that no row names.

usage: line_attention.py --run audits/<run> [--maps maps/<run>] [--limit 15] [--json]
exit 1 when a mechanism has zero rows or a row carries no scenario.
"""
import argparse
import csv
import glob
import json
import os
import re
import sys

ROOT = os.environ.get("DSH_AUDIT_ROOT", "/root/SMART_CONTRACT_AUDIT")
SCENARIO = re.compile(r"\b(test|scenario|unknown:|settling|step\s|timeline|assert|control|executed|measured|checked)\b", re.I)
EXECUTED = re.compile(r"evidence=|trace-|forge test|sui move test|move test|hardhat test|cargo test|jest|vitest|pytest", re.I)
MECH_IN_ROW = re.compile(r"mechanism\s*=\s*(M\d+)", re.I)


def rows(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8", errors="ignore") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--maps", default=None)
    ap.add_argument("--limit", type=int, default=15)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    # A map is evidence about THIS run. Resolve it from the run, never from another run's directory:
    # a fixed default attributed relay functions to a cetus ledger and printed phantom gaps.
    if a.maps is None:
        slug = os.path.basename(os.path.normpath(a.run))
        for cand in (os.path.join(a.run, "map"), os.path.join(ROOT, "maps", slug)):
            if os.path.isdir(cand):
                a.maps = cand
                break
        else:
            a.maps = ""
    cov = rows(os.path.join(a.run, "COVERAGE.tsv"))
    blob = lambda r: " ".join(str(v) for v in r.values())
    named = set()
    for r in cov:
        named.update(m.upper() for m in MECH_IN_ROW.findall(blob(r)))
    reg = []
    reg_path = os.path.join(ROOT, "config/defi-mechanisms.tsv")
    if os.path.exists(reg_path):
        with open(reg_path, newline="") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                reg.append(row)
    # a mechanism is attended when a row names it, or when MECHANISMS.tsv dispositions it
    mech_file = os.path.join(a.run, "MECHANISMS.tsv")
    disposed = {}
    if os.path.exists(mech_file):
        with open(mech_file, newline="", encoding="utf-8", errors="ignore") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                disposed[(row.get("id") or "").upper()] = row.get("status", "")
    unattended = []
    for m in reg:
        mid = (m.get("id") or "").upper()
        if mid and mid not in named and disposed.get(mid, "") not in ("attended", "not-applicable"):
            unattended.append({"id": mid, "name": m.get("mechanism", ""),
                               "invariant": m.get("invariant", ""),
                               "test": m.get("test", ""), "seed": m.get("corpus_term", "")})
    glanced = [{"id": r.get("id"), "surface": r.get("surface"), "verdict": r.get("verdict")}
               for r in cov
               if (r.get("verdict") or "") in ("converted", "analysed", "refuted")
               and "structural=1" not in blob(r)
               and not SCENARIO.search(blob(r))]
    mapped, rowed = set(), set()
    if a.maps and os.path.isdir(a.maps):
        for repo in os.listdir(a.maps):
            p = os.path.join(a.maps, repo, "PATHS.tsv")
            for r in rows(p):
                if r.get("file") and r.get("function"):
                    mapped.add((repo, r["file"], r["function"]))
    surfaces = " ".join(str(r.get("surface", "")) for r in cov)
    # attribution evidence beyond row surfaces: the jump ledger (per-function) and members= side files
    named_fns = set()
    jump = os.path.join(a.run, "JUMP-LEDGER.tsv")
    if os.path.exists(jump):
        for r in rows(jump):
            fn = (r.get("to_function") or r.get("function") or "").strip()
            if fn:
                named_fns.add(fn)
    for mf in glob.glob(os.path.join(a.run, "members-*.tsv")):
        with open(mf, encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                for tok in re.split(r"[\t,; ]+", line.strip()):
                    tok = tok.split(".")[-1].split(":")[-1].split("(")[0].strip()
                    if tok and re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", tok):
                        named_fns.add(tok)
    touched_files = set()
    if os.path.exists(jump):
        for r in rows(jump):
            mod = (r.get("module") or "").strip()
            if mod:
                touched_files.add(mod.split("/")[-1])
    # A row names a function when its surface (a path:line or path:line-line) resolves to the
    # same file in either path form and its line range overlaps the function body. Comparing the
    # raw PATHS.tsv path against the surface text missed every row whose surface is repo-relative
    # while PATHS.tsv carries the targets/ prefix, which reported rowed functions as untouched.
    def _norm(pth: str) -> str:
        parts = [x for x in (pth or "").replace("\\", "/").split("/") if x and x != "."]
        for i, part in enumerate(parts):
            if part == "targets" and i + 1 < len(parts):
                return "/".join(parts[i + 1:])
        return "/".join(parts)

    covered = {}
    for r in cov:
        sfc = str(r.get("surface", "")).strip()
        if not sfc or ":" not in sfc:
            continue
        fpart, _, lpart = sfc.partition(":")
        try:
            lo = int(re.split(r"[-,]", lpart.strip().split(" ")[0] or 0)[0])
        except ValueError:
            continue
        hi = lo
        m = re.match(r"^(-?\d+)\s*[-~]\s*(\d+)$", lpart.strip())
        if m:
            lo, hi = int(m.group(1)), int(m.group(2))
        covered.setdefault(_norm(fpart), []).append((lo, hi))

    def _lined(row_of_map: dict) -> int:
        try:
            return int(row_of_map.get("line") or 0)
        except ValueError:
            return 0

    def _len(row_of_map: dict) -> int:
        try:
            return max(1, int(row_of_map.get("body_lines") or 1))
        except ValueError:
            return 1

    line_of = {}
    if a.maps and os.path.isdir(a.maps):
        for repo in os.listdir(a.maps):
            for r in rows(os.path.join(a.maps, repo, "PATHS.tsv")):
                if r.get("file") and r.get("function"):
                    line_of[(repo, r["file"], r["function"])] = r

    def _rowed(rp: str, f: str, fn: str) -> bool:
        spans = covered.get(_norm(f), [])
        if not spans:
            return False
        meta = line_of.get((rp, f, fn)) or {}
        start, span = _lined(meta), _len(meta)
        end = start + span
        return any(lo <= end and hi >= start for lo, hi in spans)

    untouched = [{"repo": rp, "file": f, "function": fn} for (rp, f, fn) in sorted(mapped)
                 if not _rowed(rp, f, fn)
                 and fn not in named_fns and f.split("/")[-1] not in touched_files]
    def _executed(r) -> bool:
        if "structural=1" in blob(r):
            return False
        try:
            if int(str(r.get("evidence") or 0)) >= 3:
                return True
        except ValueError:
            pass
        return bool(EXECUTED.search(blob(r)))

    executed = sum(1 for r in cov if _executed(r))
    tagged = sum(1 for r in cov if "scenario=" in blob(r))
    out = {"run": a.run, "maps": a.maps or "none", "rows": len(cov), "scenarios_tagged": tagged, "rows_with_executed_evidence": executed, "mechanisms": len(reg), "mechanisms_named": len(named),
           "mechanisms_disposed": len(disposed),
           "mechanisms_unattended": unattended, "glanced_rows": glanced,
           "mapped_functions": len(mapped), "untouched_functions": len(untouched),
           "untouched_sample": untouched[:a.limit]}
    if a.json:
        print(json.dumps(out, indent=2))
    else:
        _tagged = sum(1 for r in cov if "scenario=" in blob(r))
        _exec = sum(1 for r in cov if _executed(r))
        print(f"line_attention: {a.run} rows={len(cov)} scenarios_tagged={_tagged} rows_with_executed_evidence={_exec} mechanisms={len(reg)} named={len(named)} "
              f"maps={a.maps or 'none'} "
              f"glanced={len(glanced)} untouched_functions={len(untouched)}/{len(mapped)}")
        if unattended:
            print(f"\n## mechanisms with zero rows ({len(unattended)})")
            for m in unattended[:a.limit]:
                print(f"  {m['id']:4} {m['name'][:34]:34} invariant: {m['invariant'][:52]}")
                print(f"       scenario the registry already names: {m['test'][:88]}")
                print(f"       seed: {m['seed'][:88]}")
        if glanced:
            print(f"\n## rows with no scenario, test or unknown ({len(glanced)})")
            for g in glanced[:a.limit]:
                print(f"  {g['id']:10} {g['verdict']:9} {str(g['surface'])[:64]}")
        if untouched:
            print(f"\n## mapped functions no row names (sample {min(len(untouched), a.limit)})")
            for u in untouched[:a.limit]:
                print(f"  {u['repo']}/{u['file']}:{u['function']}")
    return 1 if (unattended or glanced) else 0


if __name__ == "__main__":
    raise SystemExit(main())
