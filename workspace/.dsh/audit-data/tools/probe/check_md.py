#!/usr/bin/env python3
"""Check whether markdown headings survived HTML->markdown conversion."""
import re
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1
         else "_raw/c4/2024-12-benddao-invitational/report-site.md")
t = p.read_text(encoding="utf-8", errors="replace")
lines = t.splitlines()

headings = [(i, l) for i, l in enumerate(lines) if re.match(r"^#{1,6}\s", l)]
print(f"file {p.name}  len={len(t):,}  baris={len(lines):,}")
print(f"heading markdown: {len(headings)}")
for i, l in headings[:25]:
    print(f"  {i:5d}| {l[:118]}")

for tok in ("H-01", "M-01", "L-01", "Risk Findings", "Proof of Concept", "Recommended"):
    print(f"  {tok:16s} {t.count(tok):>5}")
