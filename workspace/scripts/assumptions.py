#!/usr/bin/env python3
"""Check that assumptions are about this target, not about the world.

An assumption earns its place only if a reader can falsify it against the code:
a file:line inside the target, an actor who could break it, and the observation
that would prove it wrong. A sentence that survives swapping the protocol name
is a belief, and beliefs do not enter a run.

Usage:
  python scripts/assumptions.py check <file.md> [--root targets] [--json]
Exit 0 when every line passes, 1 when any line is refused, 2 on usage error.

A line is checked when it is non-empty and does not start with #, |, ```, ----
Format expected per line (any order, one line per assumption):
  <claim> (path/file.sol:LINE) actor=<actor> breaks-if=<observation>
"""
import argparse
import json
import os
import re
import sys

ACTOR_RE = re.compile(r"\b(actor|maker|taker|app|router|owner|attacker|user|hook|vault|oracle|pool|admin|operator|keeper|governance|anyone|caller)\b", re.I)
FALSIFIER_RE = re.compile(r"(breaks[- ]if|would be false if|refuted if|false when|unless|fails when|observable|falsifier)\s*[:=]", re.I)
REF_RE = re.compile(r"([A-Za-z0-9_./-]+\.(?:sol|vy|rs|go|ts|js|move|cairo)):(\d+)")

GENERIC = [
    "external calls can re-enter",
    "always check the return value",
    "use safeerc20",
    "follow the checks-effects-interactions",
    "centralization risk",
    "the protocol should be audited",
    "math can overflow",
]


def refs_in(line):
    return REF_RE.findall(line)


def resolve(root, path, line_no):
    candidate = path if os.path.isabs(path) else os.path.join(root, path)
    if not os.path.isfile(candidate):
        return "file-missing"
    try:
        with open(candidate, "r", encoding="utf-8", errors="replace") as fh:
            total = sum(1 for _ in fh)
    except OSError:
        return "unreadable"
    if not 1 <= int(line_no) <= total:
        return f"line-missing (file has {total})"
    return None


def check_line(raw, index, root):
    line = raw.strip()
    if not line:
        return None
    if line.startswith(("#", "|", "```", "---", "<!--")):
        return None
    low = line.lower()
    for g in GENERIC:
        if g in low:
            return {"line": index, "text": line[:160], "reason": f"generic belief ('{g}')"}
    refs = refs_in(line)
    if not refs:
        return {"line": index, "text": line[:160], "reason": "no file:line inside the target"}
    for path, no in refs:
        problem = resolve(root, path, no)
        if problem:
            return {"line": index, "text": line[:160], "reason": f"{path}:{no} {problem}"}
    if not ACTOR_RE.search(line):
        return {"line": index, "text": line[:160], "reason": "no named actor"}
    if not FALSIFIER_RE.search(line):
        return {"line": index, "text": line[:160], "reason": "no falsifier (breaks-if=...)"}
    return None


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command", choices=["check"])
    ap.add_argument("file")
    ap.add_argument("--root", default="targets")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if not os.path.isfile(args.file):
        print(f"refused: no such file {args.file}", file=sys.stderr)
        return 2
    with open(args.file, "r", encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()

    bad, ok = [], 0
    for i, raw in enumerate(lines, 1):
        verdict = check_line(raw, i, args.root)
        if verdict is None:
            if raw.strip() and not raw.strip().startswith(("#", "|", "```", "---")):
                ok += 1
        else:
            bad.append(verdict)

    result = {"file": args.file, "root": args.root, "assumptions": ok, "refused": len(bad), "rows": bad}
    if args.json:
        print(json.dumps(result, indent=1))
    else:
        print(f"{ok} assumption(s) accepted, {len(bad)} refused")
        for row in bad:
            print(f"  line {row['line']}: {row['reason']}")
            print(f"    {row['text']}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
