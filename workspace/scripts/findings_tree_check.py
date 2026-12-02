#!/usr/bin/env python3
"""Check that the findings tree holds only deliverables that a run converted.

The tree `.dsh/findings/<program>/<package>/` is the deliverable surface: what a reader
opens when the work is claimed. A package that no run converted, or that carries a
KNOWN/DUP novelty verdict, is a rejected draft and must not sit there (operator
2026-11-22: twelve ember/nado/relay packages were rejected by the venue and were still
in the tree).

Rules, per package directory:
  R1 report.md, output.txt and a poc file (poc.sol / poc.rs / poc/*) exist.
  R2 novelty.md exists and states a verdict. KNOWN and DUP are refused (a duplicate is
     not a deliverable); NOVEL and FIX-RESIDUAL pass.
  R3 the package basename appears on a `converted-package:` line of some
     audits/*/ROUND-CLOSE.md (the ledger's own mapping from row to package).

Exit 0 when every package passes, 1 when any rule fails, 2 on a missing tree.

Usage:
  python3 scripts/findings_tree_check.py --check            # gate
  python3 scripts/findings_tree_check.py                   # report only
  python3 scripts/findings_tree_check.py --root DIR --check  # control/fixture root
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TREE = os.path.join(ROOT, ".dsh", "findings")
VERDICT = re.compile(r"^\s*Verdict:\s*([A-Z][A-Z-]*)", re.M)
ALLOWED = {"NOVEL", "FIX-RESIDUAL"}
REFUSED = {"KNOWN", "DUP"}


def converted_packages(root: str) -> set[str]:
    names: set[str] = set()
    for close in glob.glob(os.path.join(root, "audits", "*", "ROUND-CLOSE.md")):
        with open(close, encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                if "converted-package:" not in line:
                    continue
                tail = line.split("converted-package:", 1)[1].strip()
                if "->" in tail:
                    names.add(tail.rsplit("->", 1)[1].strip().strip("`"))
    return names


def packages(tree: str) -> list[str]:
    found = []
    for program in sorted(os.listdir(tree)):
        pdir = os.path.join(tree, program)
        if not os.path.isdir(pdir) or program.startswith("."):
            continue
        for pkg in sorted(os.listdir(pdir)):
            if os.path.isdir(os.path.join(pdir, pkg)) and not pkg.startswith("."):
                found.append(os.path.join(pdir, pkg))
    return found


def check(root: str, tree: str) -> list[str]:
    if not os.path.isdir(tree):
        return [f"tree absent: {os.path.relpath(tree, root)}"]
    allowed = converted_packages(root)
    problems: list[str] = []
    for pkg in packages(tree):
        rel = os.path.relpath(pkg, root)
        name = os.path.basename(pkg)
        files = set(os.listdir(pkg))
        if "report.md" not in files:
            problems.append(f"{rel}: R1 missing report.md")
        if "output.txt" not in files:
            problems.append(f"{rel}: R1 missing output.txt")
        if not ({"poc.sol", "poc.rs", "poc.ts", "poc.js", "poc.mjs", "poc.go", "poc.move", "poc.cairo"} & files or "poc" in files):
            problems.append(f"{rel}: R1 missing poc file")
        verdict = None
        nov = os.path.join(pkg, "novelty.md")
        if os.path.isfile(nov):
            with open(nov, encoding="utf-8", errors="ignore") as fh:
                m = VERDICT.search(fh.read())
            verdict = m.group(1) if m else None
        if verdict is None:
            problems.append(f"{rel}: R2 novelty.md has no verdict")
        elif verdict in REFUSED:
            problems.append(f"{rel}: R2 novelty verdict {verdict} is not a deliverable")
        elif verdict not in ALLOWED:
            problems.append(f"{rel}: R2 novelty verdict {verdict} is not recognised")
        if name not in allowed:
            problems.append(f"{rel}: R3 no run records it as converted-package")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=ROOT, help="workspace root (default: this checkout)")
    ap.add_argument("--tree", default=None, help="findings tree (default: <root>/.dsh/findings)")
    ap.add_argument("--check", action="store_true", help="exit 1 on any violation")
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    tree = os.path.abspath(args.tree or os.path.join(root, ".dsh", "findings"))
    problems = check(root, tree)
    rel_tree = os.path.relpath(tree, root) if tree.startswith(root) else tree
    if not problems:
        print(f"FINDINGS TREE: {rel_tree} holds {len(packages(tree))} converted package(s), no rejected draft")
        return 0
    print(f"FINDINGS TREE: {rel_tree} has {len(problems)} violation(s)")
    for p in problems:
        print(f"  {p}")
    return 1 if args.check else 0


if __name__ == "__main__":
    raise SystemExit(main())
