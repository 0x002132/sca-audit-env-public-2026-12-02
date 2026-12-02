#!/usr/bin/env python3
"""merge_coverage — one COVERAGE.tsv from per-lane coverage files.

  merge_coverage.py --run audits/<run> [--check]

A round whose arms write `COVERAGE.<lane>.tsv` has no `COVERAGE.tsv`, and every
run-level tool (`skill_compose.py`, `loop_step`, `close_guard`) uses
`COVERAGE.tsv` as the run marker. This script concatenates the lane files under
one header and refuses when the headers disagree or a lane repeats an id: a
merged file whose rows came from two different schemas is not a coverage record,
it is a pile.

--check reports whether the merged file is current without writing it.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

MARKER = "COVERAGE.tsv"


def lanes(run: Path) -> list[Path]:
    return sorted(p for p in run.glob("COVERAGE.*.tsv") if p.name != MARKER)


def arm_drift(run: Path, header: str, merged: dict[str, str]) -> list[str]:
    """Row files an arm wrote but did not merge, whose ids collide with a merged row.

    The merge is by id, so an arm file carrying an id the ledger already holds is
    silently ignored: the file looks merged and its rows are not in the record. The
    collision is only visible by comparing the surface that id resolves to, which is
    what this reports. Warning, never a refusal - the arm may be re-delivering a row
    it already owns.
    """
    out: list[str] = []
    for f in sorted(run.glob("*.tsv")):
        if f.name.startswith("COVERAGE.") or f.name == MARKER:
            continue
        try:
            text = f.read_text().splitlines()
        except OSError:
            continue
        if not text or text[0] != header:
            continue
        for line in text[1:]:
            if not line.strip():
                continue
            p = line.split("\t")
            if len(p) < 2:
                continue
            if p[0] in merged and merged[p[0]] != p[1]:
                out.append(f"{f.name}: id {p[0]} names {p[1]} but the ledger holds {merged[p[0]]}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    run = Path(a.run)
    if not run.is_dir():
        print(f"no run at {run}", file=sys.stderr)
        return 2
    files = lanes(run)
    if not files:
        print(f"merge_coverage: no COVERAGE.<lane>.tsv under {run}")
        return 2

    header = None
    seen_ids: dict[str, str] = {}
    body: list[str] = []
    problems: list[str] = []
    for f in files:
        text = f.read_text().splitlines()
        if not text:
            problems.append(f"{f.name}: empty")
            continue
        if header is None:
            header = text[0]
        elif text[0] != header:
            problems.append(f"{f.name}: header differs from the first lane")
        for line in text[1:]:
            if not line.strip():
                continue
            rid = line.split("\t")[0]
            if rid in seen_ids:
                problems.append(f"duplicate id {rid}: {seen_ids[rid]} and {f.name}")
            seen_ids[rid] = f.name
            body.append(line)

    out = run / MARKER
    if a.check:
        current = out.read_text().splitlines() if out.is_file() else []
        want = ([header] + body) if header else []
        fresh = current == want
        print(f"merge_coverage: {len(files)} lane file(s), {len(body)} row(s), "
              f"{'current' if fresh else 'STALE'} at {out}")
        return 0 if fresh and not problems else 1

    if problems:
        for p in problems:
            print(f"  FAIL {p}")
        print(f"merge_coverage: refused, {len(problems)} problem(s)")
        return 1
    if header is None:
        print("merge_coverage: no header found")
        return 1
    out.write_text("\n".join([header] + body) + "\n")
    print(f"merge_coverage: wrote {out} with {len(body)} row(s) from {len(files)} lane(s)")
    merged = {line.split("\t")[0]: line.split("\t")[1] for line in body if "\t" in line}
    for w in arm_drift(run, header, merged):
        print(f"  WARN arm row not in the ledger: {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
