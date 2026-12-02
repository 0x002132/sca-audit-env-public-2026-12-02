#!/usr/bin/env python3
"""output_verbatim_check - the Output block must quote the trace, never reconstruct it.

Operator 2026-11-18, rule 27: four packages shipped fabricated Output blocks (phantom test
names, wrong gas numbers, renamed contracts). This gate extracts every gas number and test name
from a report's Output block and requires each to appear in the trace file. Exit 1 on phantoms.

usage: output_verbatim_check.py --report <report.md> --trace <output.txt>
"""
import argparse
import re
import sys


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", required=True)
    ap.add_argument("--trace", required=True)
    a = ap.parse_args()
    rep = open(a.report, encoding="utf-8", errors="ignore").read()
    trc = open(a.trace, encoding="utf-8", errors="ignore").read()
    m = re.search(r"## Output\s*\n(.*?)(\n## |\Z)", rep, re.S)
    if not m:
        print("no Output block found")
        return 0
    block = m.group(1)
    phantoms = []
    for gas in set(re.findall(r"\[(\d{4,})\]", block)):
        if gas not in trc:
            phantoms.append(f"gas [{gas}] not in trace")
    for name in set(re.findall(r"\b(test[A-Za-z0-9_]+)\b", block)):
        if name not in trc:
            phantoms.append(f"test name {name} not in trace")
    for name in set(re.findall(r"\b([A-Z][A-Za-z0-9_]{3,})::", block)):
        if name not in trc and name not in ("Test",):
            phantoms.append(f"contract {name}:: not in trace")
    for line in set(re.findall(r"^\s{2,}([a-z][a-z0-9_ ]{6,}):", block, re.M)):
        key = line.strip()
        if key not in trc:
            phantoms.append(f"log key '{key}' not in trace")
    if phantoms:
        print(f"OUTPUT-BLOCK FABRICATION: {len(phantoms)} phantom element(s):")
        for p in phantoms[:12]:
            print("  -", p)
        return 1
    print("Output block is verbatim-sourced: every gas, test name, contract and log key found in the trace")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
