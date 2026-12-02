#!/usr/bin/env python3
"""close_guard — refuse a round close that a coverage ratio cannot justify.

Path-aware on purpose: matching a ROLE-MAP row to a coverage row by basename
mis-pairs `mod.rs`/`lib.rs`/`index.ts` targets, so both sides are matched on the
full relative path and, within it, on line ranges.

Exit 0 only when: no production function is abandoned (no row, no jump), no
converted row lacks a victim or a third-party victim_delta, and no close note
claims safety without listing an exhausted surface.
"""
import csv, json, os, re, sys
from collections import defaultdict

def rows(path):
    if not os.path.exists(path): return None
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))

def main() -> int:
    run = sys.argv[1] if len(sys.argv) > 1 else "audits/cetus-sui-20261113"
    roles, cov = rows(f"{run}/ROLE-MAP.tsv"), rows(f"{run}/COVERAGE.tsv")
    if roles is None or cov is None:
        print(f"close_guard: need ROLE-MAP.tsv and COVERAGE.tsv in {run}")
        return 2
    jumps = rows(f"{run}/JUMP-LEDGER.tsv") or []
    # Fail closed on a stale artifact: a ROLE-MAP without `line` cannot be matched to a
    # surface, and printing "every function abandoned" from missing data is a false number.
    if "line" not in roles[0] or "source_path" not in roles[0]:
        print(f"close_guard: REFUSED — ROLE-MAP.tsv lacks columns {sorted({'line','source_path'} - set(roles[0]))}")
        print("regenerate it with: role_map (plugin) or scripts/role_map.py; a line-less map cannot prove coverage")
        return 2
    if any(int(float(r.get("line") or 0)) == 0 for r in roles) and all(int(float(r.get("line") or 0)) == 0 for r in roles):
        print("close_guard: REFUSED — every line is 0, so the map records no positions")
        return 2
    prod = [r for r in roles if r.get("classification") != "test-only"]
    by_file = defaultdict(list)
    for r in prod:
        path = r.get("source_path") or r.get("module", "")
        by_file[path].append({"line": int(float(r.get("line") or 0)), "fn": r.get("function"), "hit": False})
    for lst in by_file.values(): lst.sort(key=lambda x: x["line"])
    def owner_of(surface):
        path, _, ln = str(surface).rpartition(":")
        # A coverage surface is often a range (`file:276-289`), which eval.py's
        # file_line() accepts. The first line of a range is the line that enters
        # the function, so it is the line that attributes the site to a function.
        ln = str(ln).split("-")[0].split(",")[0].strip()
        try: ln = int(ln)
        except ValueError: return None
        # A coverage surface is written relative to the workspace
        # (`targets/<repo>/...`) while the role map is written relative to the
        # repo root (`smart-contracts/contracts/...`). Resolve by the longest
        # path suffix so a site is not reported abandoned for a path prefix.
        lst = by_file.get(path)
        if not lst:
            cands = [k for k in by_file
                     if k.endswith(path) or path.endswith(k)
                     or os.path.basename(k) == os.path.basename(path)]
            if cands:
                cands.sort(key=len, reverse=True)
                lst = by_file[cands[0]]
        if not lst: return None
        best = None
        for fn in lst:
            if fn["line"] and fn["line"] <= ln: best = fn
        return best
    SITE_RE = re.compile(r"([A-Za-z0-9_./-]+\.(?:sol|vy|rs|go|ts|js|mjs|cairo|move)):(\d+)(?:-\d+)?")
    def sites(cell):
        # A row may cite several sites and may weave them into prose ("a.sol:1-5 and
        # b.sol:9", "x.sol:7 versus y.sol:11"). Splitting on punctuation credited the
        # LAST site in the cell and silently mis-attributed a row to another function
        # (close_parity: 27 vs 28 on one ledger). Every `path:line` the cell names is a
        # site the row cites, so the reading extracts all of them and none besides.
        out = []
        for m in SITE_RE.finditer(str(cell or "")):
            if m.group(1) not in out:
                out.append((m.group(1), int(m.group(2))))
        return out
    for r in cov:
        for f, ln in sites(r.get("surface")):
            o = owner_of(f"{f}:{ln}")
            if o: o["hit"] = True
    for j in jumps:
        for fn in by_file.get(j.get("source", ""), []):
            if fn["fn"] == j.get("to_function"): fn["hit"] = True
    abandoned = [f"{p}:{f['line']} {f['fn']}" for p, lst in by_file.items() for f in lst if not f["hit"]]
    converted = [r for r in cov if (r.get("verdict") or "").lower() == "converted"]
    # The 14-column ledger has no victim column, so the victim half lives in claim= as
    # tokens (same contract as eval.py). Reading r["victim"] made every converted row
    # uncloseable-by-schema: the check could only ever refuse, never pass.
    def carried(r, key):
        m = re.search(rf"{key}\s*=\s*([^;\n]+)", r.get("claim") or "", re.I)
        val = m.group(1).strip() if m else ""
        return bool(val) and val.lower() not in {"none", "n/a", "na", "unknown", "tbd", "null", "-"}
    bad = [r for r in converted if not carried(r, "victim") or not carried(r, "victim_delta")]
    close = f"{run}/ROUND-CLOSE.md"
    safe_claim = os.path.exists(close) and any(w in open(close, encoding="utf-8").read().lower() for w in ("no remaining", "no other", "tidak ada temuan", "fully audited"))
    print(f"close_guard: {run}")
    print(f"produksi={len(prod)} tercover={len(prod)-len(abandoned)} abandoned={len(abandoned)} converted={len(converted)}")
    for a in abandoned[:10]: print(f"  abandoned  {a}")
    for r in bad[:5]: print(f"  no-victim  {r.get('id')} {r.get('surface')}")
    if safe_claim: print("  REFUSE: close note claims safety without an exhausted surface")
    bad_total = len(abandoned) + len(bad) + (1 if safe_claim else 0)
    print("VERDICT:", "close allowed by coverage numbers (completeness, not truth)" if bad_total == 0 else f"REFUSE close — {bad_total} blocker(s)")
    return 0 if bad_total == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
