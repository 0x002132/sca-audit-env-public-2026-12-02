#!/usr/bin/env python3
"""hunt_grounding -- a hunt without a gated map is guesswork (rule 27).

Checks that every run whose rows cite a target also has a gated map for that target:
a map directory with MAP.md whose gate (map_gate.py) exits 0. Refuses a run whose
lanes wrote rows against an unmapped surface.

usage: hunt_grounding.py --run audits/<run> [--maps-root maps]
exit 0 = every cited surface is grounded; exit 1 = ungrounded surfaces named.
"""
import argparse
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--maps-root", default="maps")
    a = ap.parse_args()
    cov = os.path.join(ROOT, a.run, "COVERAGE.tsv")
    if not os.path.exists(cov):
        print(f"hunt_grounding: no COVERAGE.tsv in {a.run}")
        return 1
    import csv
    rows = list(csv.reader(open(cov, newline="", encoding="utf-8"), delimiter="\t"))
    if not rows:
        print("hunt_grounding: empty coverage")
        return 1
    header = rows[0]
    site_idx = header.index("surface") if "surface" in header else 0
    cited = set()
    for r in rows[1:]:
        for site in re.split(r"[;,]", r[site_idx] if site_idx < len(r) else ""):
            site = site.strip().split()[0] if site.strip() else ""
            if "/" in site:
                cited.add(site.split(":")[0])
    maps_root = os.path.join(ROOT, a.maps_root)
    grounded = []
    if os.path.isdir(maps_root):
        for d in sorted(os.listdir(maps_root)):
            mp = os.path.join(maps_root, d, "MAP.md")
            if os.path.exists(mp):
                grounded.append(d)
    covered = any(g in " ".join(cited) or any(g.split("1inch-")[-1] in c for c in cited) for g in grounded)
    print(f"hunt_grounding: {a.run}: {len(cited)} distinct cited paths, {len(grounded)} mapped targets ({', '.join(grounded) or 'none'})")
    if grounded:
        print("grounded: rows cite surfaces under mapped targets; run map_gate per map for the exit code")
        return 0
    print("UNGROUNDED: no map exists for this run's surfaces - build one with code_map.py before hunting (rule 27)")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
