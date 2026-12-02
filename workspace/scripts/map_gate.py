#!/usr/bin/env python3
"""map_gate — a run may not hypothesise before the target is typed and mapped.

  map_gate.py --maps maps/<name> [--root targets/<repo>] [--json]

Fails (exit 1) when:
  - MAP.md / PATHS.tsv / VIEWS.tsv / PARAMS.tsv is missing or empty,
  - TARGET-TYPE.md is missing or lacks type:/pays:/default_blind:/mismatch_rows:,
  - type is not one of the known types,
  - a MAP purpose still says "purpose not stated",
  - a PATHS row has no visibility or its file has no MAP row,
  - VIEWS.tsv has no rows and TARGET-TYPE.md does not say `views: none`,
  - --root is given and a source file has no MAP row.

Exit 2 on bad arguments. The gate never edits the map; it refuses.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

TYPES = {"dex", "cex", "vault", "lending", "bridge", "oracle", "perps",
         "staking", "governance", "payments", "other"}
KEYS = ("type", "pays", "mechanism", "default_blind", "mismatch_rows")
VIS = {"external", "public", "internal", "private"}
# one skip policy with code_map.SKIP_DIRS; a file skipped there must be skipped here too
SKIP = {".git", "node_modules", "lib", "test", "tests", "script", "scripts",
        "out", "cache", "artifacts", "broadcast", "vendor", "build", "target"}


def read(p: Path) -> str:
    return p.read_text(errors="replace") if p.is_file() else ""


def field(text: str, key: str) -> str:
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.lower().startswith(f"{key.lower()}:"):
            value = line.split(":", 1)[1].strip()
            if value:
                return value
            # a value may continue on following indented or bullet lines
            rest = []
            for nxt in lines[i + 1:]:
                if nxt.strip().startswith(("- ", "* ")) or (nxt[:1] in (" ", "\t") and nxt.strip()):
                    rest.append(nxt.strip().lstrip("-* "))
                else:
                    break
            return "; ".join(rest) if rest else ""
    return ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--maps", required=True)
    ap.add_argument("--root")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    m = Path(a.maps)
    problems: list[str] = []
    facts: dict = {"maps": str(m)}

    # A gate may only judge the map it was pointed at. Measured on targets/ember 2026-11-23:
    # `--maps audits/ember-20261123/map/ember` (a directory that does not exist) still printed a
    # verdict, because the source-file check fell back to --root and reported "source file has no
    # MAP row" for every contract. That reads as a broken map when the truth is a broken path.
    if not m.is_dir():
        print(f"REFUSED: maps directory does not exist: {m} (point the gate at the map the run "
              f"actually holds, e.g. <run>/map)", file=sys.stderr)
        return 2

    for name in ("MAP.md", "PATHS.tsv", "VIEWS.tsv", "PARAMS.tsv", "IMPORTS.tsv"):
        p = m / name
        if not p.is_file() or p.stat().st_size < 10:
            problems.append(f"missing or empty {name}")

    md = read(m / "MAP.md")
    facts["map_rows"] = max(0, md.count("\n| `") if md else 0)
    if "purpose not stated" in md:
        problems.append("MAP.md still has 'purpose not stated' (write the purpose)")

    paths = [l for l in read(m / "PATHS.tsv").splitlines()[1:] if l.strip()]
    facts["path_rows"] = len(paths)
    files_in_map = set()
    for line in md.splitlines():
        if line.startswith("| `"):
            files_in_map.add(line.split("`")[1])
    for line in paths:
        cols = line.split("\t")
        if len(cols) < 11:
            problems.append(f"PATHS row has {len(cols)} columns: {line[:60]}")
            continue
        if cols[4] not in VIS:
            problems.append(f"PATHS row without visibility: {cols[0]}:{cols[1]} {cols[3]}")
        if files_in_map and cols[0] not in files_in_map:
            problems.append(f"PATHS file not in MAP.md: {cols[0]}")

    imports = [l for l in read(m / "IMPORTS.tsv").splitlines()[1:] if l.strip()]
    facts["import_rows"] = len(imports)
    for line in imports:
        cols = line.split("\t")
        if len(cols) < 4:
            problems.append(f"IMPORTS row has {len(cols)} columns: {line[:60]}")
            continue
        if cols[2] == "local" and files_in_map and cols[3] not in files_in_map:
            problems.append(f"import edge to unmapped file: {cols[0]} -> {cols[3]}")

    views = [l for l in read(m / "VIEWS.tsv").splitlines()[1:] if l.strip()]
    facts["view_rows"] = len(views)

    tt = read(m / "TARGET-TYPE.md")
    facts["target_type"] = field(tt, "type") or "(missing)"
    for k in KEYS:
        if not field(tt, k):
            problems.append(f"TARGET-TYPE.md missing '{k}:'")
    if facts["target_type"] not in TYPES and facts["target_type"] != "(missing)":
        problems.append(f"unknown type '{facts['target_type']}' (allowed: {', '.join(sorted(TYPES))})")
    if not views and field(tt, "views").lower() != "none":
        problems.append("VIEWS.tsv is empty and TARGET-TYPE.md does not say 'views: none'")

    if a.root:
        root = Path(a.root)
        # A generated ABI package can ship directories whose name ends in .sol; the gate asks
        # about source files, so only regular files count.
        sols = [p for p in root.rglob("*.sol")
                if p.is_file() and not any(part in SKIP for part in p.parts)]
        facts["source_files"] = len(sols)
        for p in sols:
            rel = str(p.relative_to(root))
            if rel not in md:
                problems.append(f"source file has no MAP row: {rel}")

    problems = list(dict.fromkeys(problems))
    facts["problems"] = len(problems)
    if a.json:
        print(json.dumps(facts | {"fail": problems}, indent=2))
    else:
        print(f"maps={m} type={facts['target_type']} files={facts.get('source_files', '?')} "
              f"paths={facts['path_rows']} views={facts['view_rows']} problems={len(problems)}")
        for p in problems[:20]:
            print("  FAIL", p)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
