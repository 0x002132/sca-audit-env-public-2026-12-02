#!/usr/bin/env python3
"""Inspect the RSC flight payload of a site-only Code4rena contest.

The /audits/<slug> page carries a large flight payload but no "severity" key,
so the finding schema has to be discovered before anything is downloaded.
This dumps the JSON key census and the surrounding text of the first finding.
"""
import collections
import json
import re
import sys
from pathlib import Path

P = Path(sys.argv[1] if len(sys.argv) > 1 else "_raw/probe/c4_site_2026-04-k2_root.txt")
t = P.read_text(encoding="utf-8", errors="replace")
print(f"file {P.name}  len={len(t):,}")

keys = collections.Counter(re.findall(r'"([A-Za-z_][A-Za-z0-9_]{2,28})"\s*:', t))
print("\n=== kunci JSON paling sering ===")
for k, v in keys.most_common(35):
    print(f"  {v:>6,}  {k}")

print("\n=== kemunculan kata ===")
for w in ["Critical", "High", "Medium", "Low", "QA", "Gas", "Impact",
          "Weakness", "severity", "finding", "H[0-9]", "M[0-9]", "L[0-9]"]:
    pat = w if w.startswith(("H[", "M[", "L[")) else re.escape(w)
    print(f"  {w:10s} {len(re.findall(pat, t)):>6,}")

for probe in ["GHN", "H-01", "M-01", "L-01", "QA-01", "severity", "weakness"]:
    i = t.find(probe)
    if i >= 0:
        print(f"\n=== konteks pertama '{probe}' ===")
        print(repr(t[max(0, i - 260):i + 320]))
        break
