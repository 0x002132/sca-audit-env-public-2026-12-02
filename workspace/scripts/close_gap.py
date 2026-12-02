#!/usr/bin/env python3
"""The same measurement close_guard makes, with the matching it documents:
a coverage surface is `path:line` and the owner is the last ROLE-MAP function in that
source_path whose line is <= the surface line. close_guard's shipped build keys on
`module` (an area, not a path) and drops line ranges, so it reports 0 covered on every
run; this script is the corrected reading used until the plugin is reloaded."""
import argparse, csv, os, re

def lead(v):
    m = re.search(r"\d+", str(v or ""))
    return int(m.group(0)) if m else 0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--limit", type=int, default=12)
    a = ap.parse_args()
    d = a.run
    roles = list(csv.DictReader(open(os.path.join(d, "ROLE-MAP.tsv"), newline="", encoding="utf-8", errors="ignore"), delimiter="\t"))
    cov = list(csv.DictReader(open(os.path.join(d, "COVERAGE.tsv"), newline="", encoding="utf-8", errors="ignore"), delimiter="\t"))
    jp = os.path.join(d, "JUMP-LEDGER.tsv")
    jumps = list(csv.DictReader(open(jp, newline="", encoding="utf-8", errors="ignore"), delimiter="\t")) if os.path.exists(jp) else []
    prod = [r for r in roles if (r.get("classification") or "") != "test-only"]
    by = {}
    for r in prod:
        key = r.get("source_path") or r.get("module") or ""
        by.setdefault(key, []).append({"line": lead(r.get("line")), "fn": r.get("function"), "cls": r.get("classification"), "hit": False})
    for lst in by.values():
        lst.sort(key=lambda f: f["line"])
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
    for row in cov:
        for f, ln in sites(row.get("surface")):
            lst = by.get(f)
            if not lst:
                cands = [k for k in by if k.endswith(f) or f.endswith(k) or os.path.basename(k) == os.path.basename(f)]
                if cands:
                    cands.sort(key=len, reverse=True)
                    lst = by[cands[0]]
            if not lst or not ln:
                continue
            owner = None
            for fn in lst:
                if fn["line"] and fn["line"] <= ln:
                    owner = fn
            if owner:
                owner["hit"] = True
    for j in jumps:
        # JUMP-LEDGER columns are `source to_function area reason row owner`; reading
        # `module` matched nothing, so no jump ever covered a function and this script
        # reported ~95 more abandoned functions than close_guard on the same ledger.
        jm = str(j.get("source") or j.get("module") or "")
        lst = by.get(jm)
        if not lst:
            cands = [k for k in by if k.endswith(jm) or jm.endswith(k)]
            if cands:
                cands.sort(key=len, reverse=True)
                lst = by[cands[0]]
        for fn in lst or []:
            if fn["fn"] == j.get("to_function"):
                fn["hit"] = True
    abandoned = [(k, f) for k, lst in by.items() for f in lst if not f["hit"]]
    print(f"close_gap: {d} produksi={len(prod)} tercover={len(prod)-len(abandoned)} abandoned={len(abandoned)} jumps={len(jumps)}")
    for k, f in abandoned[: a.limit]:
        print(f"  {k}:{f['line']} {f['fn']} ({f['cls']})")
    if abandoned:
        mods = {}
        for k, f in abandoned:
            mods[k] = mods.get(k, 0) + 1
        print("  by file:")
        for k, v in sorted(mods.items(), key=lambda x: -x[1])[:10]:
            print(f"    {v:4d} {k}")
    return 1 if abandoned else 0

if __name__ == "__main__":
    raise SystemExit(main())
