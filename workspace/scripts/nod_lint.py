#!/usr/bin/env python3
"""nod_lint — agreement must be earned by a check.

  nod_lint.py <path...> [--json]

Flags agreement phrases before any evidence: "you're right", "your'e right",
"great catch", "good point", "exactly", "agreed", "as you said", "that's true",
"well spotted", "nice find", "i agree".

A flagged phrase passes only when a line starting with `check:` or `result:`
appears within the next three lines, or the same line carries `file:line`,
`exit=`, `HTTP `, or a `result:` token.

Exit 1 while an unearned agreement survives.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

NOD = re.compile(
    r"(you'?re right|you are right|great catch|good catch|good point|well spotted|"
    r"nice find|that'?s true|exactly|agreed|i agree|as you said|as you mentioned)", re.I)
EVID = re.compile(r"(check:|result:|\b\w+\.sol:\d+|exit=\d|HTTP \d{3}|sha256|CVE-\d{4}-\d+)")
SKIP = {".git", "node_modules", "out", "cache", "lib"}
EXTS = {".md", ".tsv", ".txt"}


def files(paths: list[str]) -> list[Path]:
    out = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            out.extend(q for q in p.rglob("*")
                       if q.suffix in EXTS and not any(s in SKIP for s in q.parts))
        elif p.is_file():
            out.append(p)
    return sorted(set(out))


def scan(text: str) -> list[tuple[int, str]]:
    lines = text.splitlines()
    hits = []
    fenced = False
    for i, line in enumerate(lines):
        if line.strip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        clean = re.sub(r"`[^`]*`", " ", line)
        clean = re.sub(r'"[^"]{0,200}"', " ", clean)
        m = NOD.search(clean)
        if not m:
            continue
        if EVID.search(clean):
            continue
        window = "\n".join(lines[i + 1:i + 4])
        if re.search(r"(?m)^\s*(check|result):", window):
            continue
        hits.append((i + 1, m.group(0)))
    return hits


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    total, report = 0, {}
    for f in files(a.paths):
        hits = scan(f.read_text(errors="replace"))
        if hits:
            report[str(f)] = hits
            total += len(hits)
    if a.json:
        print(json.dumps({"files": len(report), "hits": total, "report": report}, indent=2))
    else:
        print(f"files={len(files(a.paths))} unearned_agreements={total}")
        for f, hits in list(report.items())[:10]:
            for line, phrase in hits[:6]:
                print(f"  NOD {f}:{line} {phrase!r} — follow with `check:`/`result:` or delete it")
    return 0 if total == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
