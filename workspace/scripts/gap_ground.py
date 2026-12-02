#!/usr/bin/env python3
"""Refuse an `untouched` row whose claim names a symbol the named file already handles.

Measured defect (v4lend pass10, 2026-11-21): an arm wrote the gap
`AutoLend.forceExit stale maxRedeem` from the function name, while the function
body already handles a short `maxRedeem` by transferring the residual shares
(src/automators/AutoLend.sol:365-367 comment, :381-382, :415-417). The row was
`untouched`, so no gate looked at it: a gap is exactly where nobody checks.

Rule 27 mechanism: an unread gap is a claim of absence, and a claim of absence is
grounded only by the lines that would have to change. This script reads every
`untouched` row, extracts the code-like symbols from its `claim` cell, resolves
any contract/module name in that claim to a source file, and reports where the
symbol already appears in that file. Exit 1 means the gap must name the site that
covers the symbol, or move to analysed/refuted with that site cited.
"""
from __future__ import annotations

import argparse
import csv
import glob
import os
import re
import sys

CODE_TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]{4,}")
NEEDS_UPPER = re.compile(r"[a-z][A-Z]|_|[A-Z][a-z]+[A-Z]")
STOP = {
    "untested", "position", "positions", "caller", "vault", "stale", "state",
    "value", "values", "health", "check", "before", "after", "first", "third",
    "party", "close", "closing", "configured", "concrete", "hypotheses", "walked",
}


def code_tokens(text: str) -> list[str]:
    out = []
    for tok in CODE_TOKEN.findall(text):
        if tok.lower() in STOP:
            continue
        if any(c.isupper() for c in tok[1:]) or tok.isupper():
            out.append(tok)
    return out


def repo_root(rows_path: str) -> str | None:
    # audits/<run>/<file>.tsv -> look for the target checkout beside the run
    for cand in ("work/v4lend", "targets/revert-v4lend", "targets/v4lend"):
        if os.path.isdir(cand):
            return cand
    return None


def resolve_file(root: str, name: str) -> str | None:
    hits = glob.glob(os.path.join(root, "src", "**", name + ".sol"), recursive=True)
    if not hits:
        hits = glob.glob(os.path.join(root, "src", "**", name.lower() + ".sol"), recursive=True)
    return hits[0] if hits else None


def read_rows(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


CITED = re.compile(r"([A-Za-z0-9_./-]+\.sol):(\d+)")
ACK_WINDOW = 80


def cited_sites(text: str) -> list[tuple[str, int]]:
    return [(m.group(1).split("/")[-1], int(m.group(2))) for m in CITED.finditer(text)]


def grounded(module_path: str, line: int, cites: list[tuple[str, int]]) -> bool:
    """A module the row cites anywhere has been opened; a module it only names has not."""
    base = os.path.basename(module_path)
    return any(base == cfile for cfile, _ in cites)


def grounding_failures(rows_file: str, root: str) -> list[str]:
    problems = []
    for row in read_rows(rows_file):
        if (row.get("verdict") or "").strip() != "untouched":
            continue
        claim = row.get("claim") or ""
        surface = row.get("surface") or ""
        tokens = code_tokens(claim)
        if not tokens:
            continue
        cites = cited_sites(surface) + cited_sites(claim)
        named = []
        seen_files = set()
        for tok in tokens:
            path = resolve_file(root, tok)
            if path and path not in seen_files:
                seen_files.add(path)
                named.append((tok, path))
        reported = 0
        for module, path in named:
            body = open(path, encoding="utf-8").read().splitlines()
            seen = []
            for tok in tokens:
                if tok == module:
                    continue
                code_hit = None
                comment_hit = None
                for i, line in enumerate(body, 1):
                    if not re.search(r"\b" + re.escape(tok) + r"\b", line):
                        continue
                    stripped = line.strip()
                    if stripped.startswith("//") or stripped.startswith("*"):
                        comment_hit = comment_hit or (tok, i, stripped[:110])
                    else:
                        code_hit = (tok, i, stripped[:110])
                        break
                hit = code_hit or comment_hit
                if hit and grounded(path, hit[1], cites):
                    continue
                if not hit:
                    continue
                key = (os.path.basename(path), hit[0])
                if key not in seen:
                    seen.append(key)
                    problems.append(
                        "row {id}: untouched gap claims {sym!r} is unhandled, but {mod} already "
                        "handles it at {path}:{line} ({src}); cite the covering site or move the "
                        "row to analysed/refuted".format(
                            id=row.get("id"), sym=hit[0], mod=module,
                            path=os.path.relpath(path, root), line=hit[1], src=hit[2],
                        )
                    )
                    reported += 1
                    if reported >= 3:
                        return problems
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", help="run directory under audits/")
    ap.add_argument("--rows", help="one rows TSV instead of a run")
    ap.add_argument("--root", help="target checkout (default: discovered)")
    args = ap.parse_args()

    if args.rows:
        files = [args.rows]
    elif args.run:
        files = sorted(glob.glob(os.path.join(args.run, "*-rows.tsv")))
    else:
        print("gap_ground: need --run or --rows", file=sys.stderr)
        return 2
    if not files:
        print("gap_ground: no rows files found", file=sys.stderr)
        return 2

    root = args.root or repo_root(files[0])
    if not root:
        print("gap_ground: no target checkout found; pass --root", file=sys.stderr)
        return 2

    all_problems = []
    for f in files:
        all_problems.extend(grounding_failures(f, root))

    if all_problems:
        print("gap_ground: REFUSED exit=1 - unread absence claims:")
        for p in all_problems:
            print("  " + p)
        return 1
    print("gap_ground: OK exit=0 - every untouched claim is grounded")
    return 0


if __name__ == "__main__":
    sys.exit(main())
