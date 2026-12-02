#!/usr/bin/env python3
"""Refuse a dropped candidate that cites a documented/accepted risk without testing its premise.

Measured reason (2026-11-21, v4lend blind run): three arms recovered 0 of 15 confirmed findings and
every one closed its nearest miss with the program's own accepted-risk wording ("documented",
"AUDIT-ACCEPTED-...", "by design", "intended", "tag at :NN") instead of testing whether the documented
premise holds at the moment of the attack. The tag is a design statement, not evidence about a
mid-transaction state.

Contract: inside any section whose heading marks dropped / refuted / parked / not-reportable material,
a row or bullet that cites a tag or a documented intent must carry, within three lines,
`premise=<text>` plus `fails` or `holds` plus a `file:line`. Otherwise the drop is untested and refused.

Two contradiction rules added after the pass-2 measurement (2026-11-21): the vault lane refuted the
no-caller-check callback row while the row's own premise said `fails`, and a `holds` verdict was
supported by an accepted-risk tag rather than by an executed state. A drop whose premise the row says
FAILS is a contradiction (the candidate stands), and a `holds` verdict needs executed evidence
(`executed=`/`trace=`/`forge test`/`test/poc/`) or a `defeat=` line, never a tag alone.

Usage:  python3 scripts/by_design_check.py <file-or-dir> [--json]
Exit:   0 every documented drop carries a premise test
        1 at least one documented drop does not
        3 bad path
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TAG = re.compile(r"AUDIT-ACCEPTED|accepted[- ]risk|documented|by design|intended|out[- ]of[- ]scope|\bOOS\b|tag at|tagged", re.I)
DROP_HEAD = re.compile(r"drop|refut|parked|not reportable|discard|dismiss|closed", re.I)
BODY = re.compile(r"^\s*(?:\||[-*]\s|\d+\.\s)")
PREMISE = re.compile(r"premise\s*[:=]", re.I)
VERDICT = re.compile(r"\b(fails|holds)\b", re.I)
SITE = re.compile(r"[\w./-]+\.(?:sol|rs|move|vy|ts|js|py):\d+")
EXECUTED = re.compile(r"executed\s*[:=]|trace\s*[:=]|forge test|test/poc/|Suite result", re.I)
DEFEAT = re.compile(r"defeat\s*[:=]", re.I)
REFUTED_ROW = re.compile(r"refut|dropped|parked|dismiss|discard", re.I)


def scan(path: Path) -> dict:
    lines = path.read_text(errors="ignore").splitlines()
    heading = ""
    rows = []
    for i, line in enumerate(lines):
        if line.lstrip().startswith("#"):
            heading = line
            continue
        drop_section = bool(heading and DROP_HEAD.search(heading))
        drop_row = bool(REFUTED_ROW.search(line))
        if not (BODY.match(line) and TAG.search(line) and (drop_section or drop_row)):
            continue
        window = "\n".join(lines[max(0, i - 3) : i + 4])
        tested = bool(PREMISE.search(window) and VERDICT.search(window) and SITE.search(window))
        problems = []
        if not tested:
            problems.append("untested drop")
        if tested:
            premise_txt = window[PREMISE.search(window).start():][:400]
            verdict_holds = bool(re.search(r"\bholds\b", premise_txt, re.I))
            verdict_fails = bool(re.search(r"\bfails\b", premise_txt, re.I))
            if REFUTED_ROW.search(line) and verdict_fails:
                problems.append("contradiction: drop says the premise FAILS (candidate stands)")
            if verdict_holds and not EXECUTED.search(window) and not DEFEAT.search(window):
                problems.append("premise holds without executed evidence")
        rows.append({"line": i + 1, "tested": tested and not problems, "problems": problems, "text": line.strip()[:200]})
    return {"file": str(path), "documented_drops": len(rows), "untested": [r for r in rows if not r["tested"]]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    root = Path(a.path)
    if not root.exists():
        print(f"refused: {root} does not exist", file=sys.stderr)
        return 3
    files = [root] if root.is_file() else sorted(root.rglob("*.md"))
    reports = [r for r in (scan(f) for f in files) if r["documented_drops"]]
    documented = sum(r["documented_drops"] for r in reports)
    untested = [r for r in reports if r["untested"]]
    out = {"files_scanned": len(files), "files_with_tagged_drops": len(reports),
           "documented_drops": documented, "files_with_untested_drop": len(untested), "detail": untested}
    if a.json:
        print(json.dumps(out, indent=2))
    else:
        for r in untested:
            for row in r["untested"]:
                print(f"UNTESTED {r['file']}:{row['line']}  {row['text']}")
        print(f"tagged drops: {documented} in {len(reports)} file(s); untested: {len(untested)} file(s)")
    return 1 if untested else 0


if __name__ == "__main__":
    sys.exit(main())
