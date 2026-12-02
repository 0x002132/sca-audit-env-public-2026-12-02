#!/usr/bin/env python3
"""impact_check — the research that must exist before a destructive change or an
environment improvement is executed.

The operator rule (2026-11-17, env/ENV-ASSESSMENT.md): an order is judged, not followed.
A deletion or an environment change is executed only after its data is on the table —
who calls it, who references it, when it was last used, what breaks without it. If the
data validates the change, execute; if not, refuse with the data. This script produces
that data; the judgment (execute | refuse) stays with the agent, because a judgment that
a script can print is a checkbox, not a judgment.

usage: impact_check.py <path> [<path> ...]
exit 0 always: it reports, it does not decide.
"""
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCAN_DIRS = ["scripts", "plugins", "audits", "config", "docs", "env", ".dsh"]
REF_FILES = ["AGENTS.md", "README.md", "TODO.md", "GOALS.md", "DEFECTS.md", "GAPS.md", "LEARNINGS.md"]


def mtime(path):
    t = os.path.getmtime(path)
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d"), (datetime.now(timezone.utc).timestamp() - t) / 86400.0


def scan(basename, stem, kind):
    importers, referencers = [], []
    for d in SCAN_DIRS:
        base = os.path.join(ROOT, d)
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, files in os.walk(base):
            dirnames[:] = [x for x in dirnames if x not in ("node_modules", ".git", "out", "cache")]
            for f in files:
                if not f.endswith((".py", ".js", ".mjs", ".ts", ".md", ".json", ".tsv")):
                    continue
                p = os.path.join(dirpath, f)
                rel = os.path.relpath(p, ROOT)
                try:
                    text = open(p, encoding="utf-8", errors="ignore").read()
                except OSError:
                    continue
                if basename in text and rel != kind:
                    (importers if f.endswith((".py", ".js", ".mjs", ".ts")) else referencers).append(rel)
    return sorted(set(importers))[:12], sorted(set(referencers))[:12]


def report(path):
    ab = os.path.join(ROOT, path) if not os.path.isabs(path) else path
    rel = os.path.relpath(ab, ROOT)
    print(f"## impact_check: {rel}")
    if not os.path.exists(ab):
        print("  state: ABSENT (already moved or deleted)")
    elif os.path.isdir(ab):
        # A package is a directory of files; opening it as a file crashed the tool on 2026-11-22.
        files = [os.path.join(dp, f) for dp, _, fn in os.walk(ab) for f in fn]
        size = 0
        for f in files:
            try:
                size += os.path.getsize(f)
            except OSError:
                continue  # dangling symlink or a file removed mid-walk is trivia, not a dependency
        when, days = mtime(ab)
        print(f"  state: directory | {len(files)} file(s) | {size} bytes | modified {when} ({days:.0f} days ago)")
        for f in sorted(files)[:8]:
            try:
                shown = f"{os.path.getsize(f)} bytes"
            except OSError:
                shown = "dangling symlink"
            print(f"    {os.path.relpath(f, ab)} | {shown}")
    else:
        size = os.path.getsize(ab)
        when, days = mtime(ab)
        lines = sum(1 for _ in open(ab, encoding="utf-8", errors="ignore")) if size < 5_000_000 else -1
        print(f"  state: present | {size} bytes | {lines} lines | modified {when} ({days:.0f} days ago)")
    base = os.path.basename(rel)
    stem = base.rsplit(".", 1)[0]
    if os.path.isdir(ab):
        print("  code that calls it: n/a (directory) | documents that cite it: n/a (directory)")
        print("  if removed: the run keeps its row and the package leaves the findings tree")
        print("  verdict: EXECUTE or REFUSE belongs to the agent — this is the data, not the decision")
        return
    importers, referencers = scan(base, stem, rel)
    print(f"  code that calls it ({len(importers)}): " + (", ".join(importers) if importers else "none"))
    print(f"  documents that cite it ({len(referencers)}): " + (", ".join(referencers) if referencers else "none"))
    broken = [i for i in importers if i != rel]
    print(f"  if removed: {len(broken)} code file(s) lose a dependency" if broken else "  if removed: no code file loses a dependency")
    print("  verdict: EXECUTE or REFUSE belongs to the agent — this is the data, not the decision")


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 0
    for p in sys.argv[1:]:
        report(p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
