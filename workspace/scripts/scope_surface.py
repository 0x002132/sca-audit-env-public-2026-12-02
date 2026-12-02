#!/usr/bin/env python3
"""Which in-scope files are audit surface, and which are generated or context?

An IN-SCOPE list generated from a checkout mixes three kinds of file: hand-written
production code (surface), generated bindings and build config (context), and test
or deploy scaffolding (context).  A coverage ratio computed over the whole list
inflates the denominator with files no finding can live in, and a row whose surface
is a generated binding claims an audit of code nobody wrote.

This script classifies the list by path shape only (no target names), writes the
two lists beside the run, and refuses a ledger row whose surface is context.

Usage:
    python3 scripts/scope_surface.py --run audits/<run>            # report
    python3 scripts/scope_surface.py --run audits/<run> --write    # write the two lists
    python3 scripts/scope_surface.py --run audits/<run> --check    # exit 1 on a context row
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import sys

CONTEXT_DIRS = (
    "typechain-types/", "typechain/", "/generated/", "/gen/", "/codegen/",
    "_deps/", "node_modules/", "/vendor/", "/third_party/", "/third-party/",
    "/test/", "/tests/", "/test-utils/", "/scripts/", "/deploy/", "/deployments/",
    "/tasks/", "/mocks/", "/mock/", "/fixtures/", "/bench/", "/examples/",
)
CONTEXT_NAMES = (
    ".eslintrc", "hardhat.config.", "foundry.toml", "package.json", "package-lock.json",
    "tsconfig", "pnpm-lock", "yarn.lock", "hardhat.d.ts", "index.ts", "common.ts",
)
CONTEXT_SUFFIXES = (".d.ts", ".json", ".md", ".lock", ".snap", ".toml")
SURFACE_SUFFIXES = (".sol", ".rs", ".move", ".vy", ".cairo", ".sway", ".go", ".func", ".tact", ".clar", ".daml")


LINE_SUFFIX = re.compile(r":\d+(?:-\d+)?$")


def classify(path: str) -> str:
    low = LINE_SUFFIX.sub("", path.lower())
    base = os.path.basename(low)
    if any(d in low for d in CONTEXT_DIRS):
        return "context"
    if any(n in base for n in CONTEXT_NAMES):
        return "context"
    if low.endswith(CONTEXT_SUFFIXES):
        return "context"
    if low.endswith(SURFACE_SUFFIXES):
        return "surface"
    return "context"


def ledger_surfaces(run: str) -> list[tuple[str, str, str]]:
    out = []
    for name in ("COVERAGE.tsv", "ROWS.tsv"):
        path = os.path.join(run, name)
        if not os.path.isfile(path):
            continue
        with open(path, newline="", encoding="utf-8", errors="replace") as fh:
            rd = csv.DictReader(fh, delimiter="\t")
            for r in rd:
                rid = (r.get("id") or "").strip()
                surf = (r.get("surface") or "").strip()
                verdict = (r.get("verdict") or "").strip().lower()
                if rid and surf and ":" in surf:
                    out.append((rid, surf, verdict))
        break
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    scope = os.path.join(a.run, "IN-SCOPE.txt")
    if not os.path.isfile(scope):
        print(f"scope_surface: {scope} not found")
        return 1
    files = [l.strip() for l in open(scope, encoding="utf-8", errors="replace") if l.strip()]
    surface = [f for f in files if classify(f) == "surface"]
    context = [f for f in files if classify(f) != "surface"]
    print(f"scope_surface: {a.run} files={len(files)} surface={len(surface)} context={len(context)}")
    by_ext: dict[str, int] = {}
    for f in surface:
        by_ext[os.path.splitext(f)[1] or "(none)"] = by_ext.get(os.path.splitext(f)[1] or "(none)", 0) + 1
    print("  surface by suffix: " + ", ".join(f"{k}={v}" for k, v in sorted(by_ext.items())))
    if a.write:
        with open(os.path.join(a.run, "IN-SCOPE-SURFACE.txt"), "w") as fh:
            fh.write("\n".join(surface) + "\n")
        with open(os.path.join(a.run, "IN-SCOPE-CONTEXT.txt"), "w") as fh:
            fh.write("\n".join(context) + "\n")
        print(f"  wrote {a.run}/IN-SCOPE-SURFACE.txt ({len(surface)}) and IN-SCOPE-CONTEXT.txt ({len(context)})")
    rows = ledger_surfaces(a.run)
    on_context = [(rid, surf, v) for rid, surf, v in rows if classify(surf) == "context"]
    bad = [(rid, surf) for rid, surf, v in on_context if v == "converted"]
    print(f"  ledger rows checked={len(rows)} rows_on_context={len(on_context)} "
          f"converted_on_context={len(bad)}")
    for rid, surf in bad[:10]:
        print(f"    converted row on a context path: {rid} -> {surf}")
    if a.check and bad:
        print(f"REFUSED: {len(bad)} converted row(s) sit on a generated or scaffold path; "
              "a finding cannot live there (an analysed declaration row on a config file is legal)")
        return 1
    print("scope_surface: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
