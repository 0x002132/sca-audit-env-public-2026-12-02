#!/usr/bin/env python3
"""rule_coverage — a gate script that no rule names is a gate nobody runs.

`agents_audit.py` checks one direction: every file AGENTS.md names exists. It never asked the
reverse question, so 92 of 122 scripts are unnamed by any rule and nobody noticed. This script
asks only the part that matters for enforcement: every script that takes `--check` (a gate, not
a report) must be named in AGENTS.md or in docs/. A report script is not required to be named.

usage: rule_coverage.py [--root .] [--json]
exit 0 when every gate is named, 1 when a gate is orphaned.
"""
import argparse
import json
import os
import re
import sys

DOCS = ("AGENTS.md", "docs/audit-loop-v3.md", "docs/gates-are-filters.md",
        "docs/critical-to-skills.md", "docs/target-type-and-maps.md", "prompts/ROUND-CLOSE.md")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    root = a.root
    text = []
    # A gate is named by the rule set, and the rule set is AGENTS.md PLUS every document it points
    # at: the instruction file hit its size cap, so its command table and tool table live in
    # docs/COMMAND-INDEX.md and docs/TOOL-WIRING.md (measured 2026-11-23: 14 gates read as orphans
    # only because this script looked at a fixed six-file list).
    ag = os.path.join(root, "AGENTS.md")
    linked = []
    if os.path.exists(ag):
        body = open(ag, encoding="utf-8", errors="ignore").read()
        linked = sorted(set(re.findall(r"\b(?:docs|prompts|env)/[A-Za-z0-9._/-]+\.md\b", body)))
    for d in list(DOCS) + linked:
        p = os.path.join(root, d)
        if os.path.exists(p):
            text.append(open(p, encoding="utf-8", errors="ignore").read())
    doc_text = "\n".join(text)
    scripts_dir = os.path.join(root, "scripts")
    gates, orphan = [], []
    for name in sorted(os.listdir(scripts_dir)):
        if not name.endswith(".py"):
            continue
        body = open(os.path.join(scripts_dir, name), encoding="utf-8", errors="ignore").read()
        if "--check" not in body or "add_argument(\"--check\"" not in body.replace("'", '"'):
            continue
        gates.append(name)
        if name not in doc_text:
            orphan.append(name)
    out = {"scripts_dir": scripts_dir, "gates": len(gates), "named": len(gates) - len(orphan),
           "orphan": orphan}
    if a.json:
        print(json.dumps(out, indent=2))
    else:
        print(f"rule_coverage: gates={len(gates)} named={out['named']} orphan={len(orphan)}")
        for o in orphan:
            print(f"  ORPHAN {o} (takes --check, no rule names it)")
    return 0 if not orphan else 1


if __name__ == "__main__":
    raise SystemExit(main())
