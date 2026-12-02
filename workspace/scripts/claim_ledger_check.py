#!/usr/bin/env python3
"""Cross-check a run's quoted close numbers against its authoritative rows ledger.

A close note is prose; the rows TSV is the gate of record. When the two drift, a
run can report claims it no longer holds (or hold claims it never published).
This check reads the ledger, reads the last quoted count line in ROUND-CLOSE.md,
and refuses a mismatch. It also reports packages that exist under a program's
findings root while the ledger names no converted row for them, because that is
the same drift in the other direction.

Usage:
  python3 scripts/claim_ledger_check.py --run audits/<run>
  python3 scripts/claim_ledger_check.py --run audits/<run> --program 1inch-smartcontract
  python3 scripts/claim_ledger_check.py --run audits/<run> --rows <file> --json

Exit 0 = ledger and close agree (warnings allowed).
Exit 1 = at least one disagreement.
Exit 2 = inputs missing or unparseable.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

KEYS = ("rows_total", "converted", "analysed", "refuted", "blocked", "untouched")
VERDICTS = ("converted", "refuted", "analysed", "blocked", "untouched", "skipped")
COUNT_RE = re.compile(r"\b(rows_total|converted|analysed|refuted|blocked|untouched|skipped)\s*[=:]\s*(\d+)")


def find_rows(run: Path, explicit: str | None) -> tuple[Path, list[str], int]:
    if explicit:
        candidates = [Path(explicit)]
    else:
        candidates = [run / "COVERAGE.tsv", run / "ROWS.tsv"]
        candidates += sorted(run.glob("*-rows.tsv")) + sorted(run.glob("rows-*.tsv"))
    for path in candidates:
        if not path.exists():
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        if not lines:
            continue
        header = lines[0].split("\t")
        if "verdict" not in header or "id" not in header:
            continue
        return path, header, len(lines) - 1
    raise SystemExit(f"claim_ledger_check: no rows file with id+verdict under {run}")


def verdict_counts(rows: Path, header: list[str]) -> tuple[dict[str, int], list[str], list[str]]:
    vix = header.index("verdict")
    counts = {v: 0 for v in VERDICTS}
    converted: list[str] = []
    all_ids: list[str] = []
    for line in rows.read_text(encoding="utf-8", errors="replace").splitlines()[1:]:
        cells = line.split("\t")
        if len(cells) <= vix:
            continue
        if cells[0].strip():
            all_ids.append(cells[0].strip())
        verdict = cells[vix].strip()
        if verdict in counts:
            counts[verdict] += 1
        if verdict == "converted":
            converted.append(cells[0].strip())
    counts["rows_total"] = sum(counts.values())
    counts["claims"] = counts["converted"]
    return counts, converted, all_ids


def row_ids(path: Path) -> list[str]:
    """Ids of a row table, header-bearing or a header-less legacy table (verdict word sniffed in the first rows).

    The id cell is the column named `id`, else `unit` (older arm tables used it as the id), else the first
    column. A header line is never an id: the sniffing branch only fires for tables whose first line is data
    (measured 2026-11-22: two header-only matches made `unit` count as an unmerged row id).
    """
    lines = [l for l in path.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
    if not lines:
        return []
    head = [c.strip().lower() for c in lines[0].split("\t")]
    if "verdict" in head:
        idx = head.index("id") if "id" in head else (head.index("unit") if "unit" in head else 0)
        out = []
        for l in lines[1:]:
            cells = l.split("\t")
            rid = cells[idx].strip() if idx < len(cells) else ""
            if rid:
                out.append(rid)
        return out
    for probe in lines[:3]:
        cells = [c.strip().lower() for c in probe.split("\t")]
        for i in range(5, min(len(cells), 30)):
            if cells[i] in VERDICTS:
                first = lines[0].split("\t", 1)[0].strip()
                # A path or a sentence is not a row id: a header-less table's first cell is a short
                # id token (measured 2026-11-22: IN-SCOPE-MAP.tsv, whose cells include a verdicts
                # column, was counted as 689 unmerged row ids).
                if "/" in first or " " in first or len(first) > 40 or not any(ch.isdigit() for ch in first):
                    return []
                return [l.split("\t", 1)[0].strip() for l in lines if l.split("\t", 1)[0].strip()]
    return []


def unknown_verdicts(path: Path) -> list[str]:
    """A verdict outside the contract is drift: counting only legal words hides the row that carries it.

    Measured 2026-11-22: a ledger row with verdict `parked` disappeared from every count until this check
    named it, so the run read CONSISTENT while the row had no disposition the gate accepts.
    """
    lines = [l for l in path.read_text(encoding="utf-8", errors="replace").split("\n") if l.strip() and not l.startswith("#")]
    if not lines:
        return []
    head = [h.strip().lower() for h in lines[0].split("\t")]
    if "verdict" not in head:
        return []
    vi = head.index("verdict")
    out = []
    for n, line in enumerate(lines[1:], 2):
        cells = line.split("\t")
        v = cells[vi].strip() if vi < len(cells) else ""
        if v and v.lower() not in VERDICTS:
            out.append(f"row {n}: verdict {v!r} is not a contract verdict")
    return out


def quoted_counts(close: Path) -> tuple[dict[str, int] | None, list[str]]:
    """The canonical count line starts at column 0 with rows_total=.

    A close is an append log; historical counts stay in the file, so the
    indented or fenced copies are history. The last column-0 line is the
    authoritative quote, and any earlier column-0 line with different numbers
    is reported as stale.
    """
    if not close.exists():
        return None, []
    lines = close.read_text(encoding="utf-8", errors="replace").splitlines()
    quoted: list[dict[str, int]] = []
    for line in lines:
        if not re.match(r"^rows_total\s*[=:]", line):
            continue
        found = {k: int(n) for k, n in COUNT_RE.findall(line)}
        if found:
            quoted.append(found)
    if not quoted:
        return None, []
    drift = []
    for i, q in enumerate(quoted[:-1]):
        if q != quoted[-1]:
            drift.append(f"line {i + 1}: historical count {q}")
    return quoted[-1], drift


def packages(root: Path) -> list[Path]:
    if not root.exists():
        return []
    return sorted(d for d in root.iterdir() if d.is_dir() and (d / "report.md").exists())


def runs_with_rows(root: Path) -> list[Path]:
    """Every run directory that carries a row table (id + verdict), close record or not.

    The old sweep globbed `*/ROUND-CLOSE.md`, so a run carrying a ledger but no close was
    invisible to the consistency check. Measured 2026-11-22: six of twelve runs
    (1inch-20261117, aqua-20261117, ember-20261117, nado-20261117, solutils-20261117,
    swapvm-20261117) had a COVERAGE.tsv and no ROUND-CLOSE.md and never appeared in a sweep.
    A run that cannot quote its own counts is drift, never silence.
    """
    out: list[Path] = []
    if not root.exists():
        return out
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        names = ["COVERAGE.tsv", "ROWS.tsv"]
        names += [p.name for p in d.glob("*-rows.tsv")] + [p.name for p in d.glob("rows-*.tsv")]
        for n in names:
            f = d / n
            if not f.exists():
                continue
            try:
                head = f.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            if head:
                cols = head[0].split("\t")
                if "verdict" in cols and "id" in cols:
                    out.append(d)
                    break
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run")
    ap.add_argument("--sweep-root", default=None,
                    help="check every <root>/*/ROUND-CLOSE.md run; exit 1 when any run drifts")
    ap.add_argument("--rows")
    ap.add_argument("--program")
    ap.add_argument("--findings-root", default=".dsh/findings")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.sweep_root:
        root = Path(args.sweep_root)
        runs = runs_with_rows(root)
        drift = 0
        for r in runs:
            if not (r / "ROUND-CLOSE.md").exists():
                drift += 1
                print(f"{r.name}: DRIFT :: no ROUND-CLOSE.md: the run carries a row table but quotes no "
                      f"counts; add a close record (a legacy ledger declares its ticket there)")
                continue
            sub = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--run", str(r)],
                capture_output=True, text=True)
            line = next((l for l in sub.stdout.splitlines() if l.startswith("claim_ledger_check:")), "")
            state = "DRIFT" if sub.returncode else "CONSISTENT"
            drift += 1 if sub.returncode else 0
            print(f"{r.name}: {state}" + (f" :: {line}" if line else ""))
        print(f"sweep: runs={len(runs)} drift={drift}")
        return 1 if drift else 0
    if not args.run:
        ap.error("--run is required unless --sweep-root is used")

    run = Path(args.run)
    if not run.is_dir():
        print(f"claim_ledger_check: not a run directory: {run}", file=sys.stderr)
        return 2
    rows, header, _ = find_rows(run, args.rows)
    ledger, converted_ids, ledger_ids = verdict_counts(rows, header)
    quoted, history = quoted_counts(run / "ROUND-CLOSE.md")

    problems: list[str] = []
    warnings: list[str] = []
    problems.extend(unknown_verdicts(rows))
    # Two files can both look like the ledger (a canonical 14-column ROWS.tsv and a legacy
    # 24-column COVERAGE.tsv): every tool then cites a different arithmetic. Measured
    # 2026-11-22 on audits/1inch-20261121 after a merge seeded from the wrong file. Two
    # ledgers that disagree are a problem, never a warning.
    for other in (run / "ROWS.tsv", run / "COVERAGE.tsv"):
        if not other.exists() or other.resolve() == rows.resolve():
            continue
        lines = [l for l in other.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
        if not lines:
            continue
        ohead = [c.strip() for c in lines[0].split("\t")]
        if "verdict" not in ohead or "id" not in ohead:
            warnings.append(f"{other.name} is not a rows contract (no id+verdict); {rows.name} is authoritative")
            continue
        ocounts, _, _ = verdict_counts(other, ohead)
        diff = {k: (ledger.get(k, 0), ocounts.get(k, 0)) for k in KEYS if ledger.get(k, 0) != ocounts.get(k, 0)}
        if diff:
            shown = ", ".join(f"{k} {a} vs {b}" for k, (a, b) in list(diff.items())[:4])
            problems.append(f"two ledgers disagree: {rows.name} vs {other.name} ({shown}); one file must be a preserved legacy export, not a second ledger")
    if quoted is None:
        warnings.append("ROUND-CLOSE.md quotes no rows_total/converted/analysed count")
    else:
        for key in KEYS:
            if key in quoted and quoted[key] != ledger.get(key, 0):
                problems.append(
                    f"close quotes {key}={quoted[key]} but the ledger {rows.name} has {key}={ledger.get(key, 0)}"
                )
    for line in history:
        warnings.append(f"ROUND-CLOSE.md carries a stale count ({line}); the last quoted line is authoritative")

    unmerged: dict[str, int] = {}
    # A row file is a file whose verdict vocabulary is the coverage contract. Every other
    # id+verdict table in the run directory (PRIVILEGE.tsv carries verdicts unprivileged /
    # capability-closed, LINE-ATTENTION tables carry their own words) is a different report
    # and must not be counted as an unmerged ledger: measured on audits/ember-20261123
    # 2026-11-23, PRIVILEGE.tsv contributed 48 phantom row ids to a 27-row run.
    for f in sorted(run.glob("*.tsv")):
        if f.resolve() == rows.resolve() or f.name.startswith("COVERAGE") or f.name.endswith(".pre-merge.tsv"):
            continue
        head = [c.strip() for c in f.read_text(encoding="utf-8", errors="replace").splitlines()[0].split("\t")] if f.stat().st_size else []
        if "verdict" not in head:
            continue
        vi = head.index("verdict")
        body = [l for l in f.read_text(encoding="utf-8", errors="replace").splitlines()[1:] if l.strip()]
        words = {l.split("\t")[vi].strip() for l in body if len(l.split("\t")) > vi}
        if not words & set(KEYS):
            continue
        ids = [i for i in row_ids(f) if i not in set(ledger_ids)]
        if ids:
            unmerged[f.name] = len(ids)
    if unmerged:
        warnings.append(
            f"run dir holds {sum(unmerged.values())} row id(s) from {len(unmerged)} row file(s) not in the ledger "
            f"({', '.join(list(unmerged)[:4])}); the ledger understates the run until they are merged and gated"
        )

    pkg_dir = Path(args.findings_root) / args.program if args.program else None
    pkg_list = packages(pkg_dir) if pkg_dir else []
    if args.program:
        if ledger["converted"] > 0 and not pkg_list:
            problems.append(
                f"ledger has {ledger['converted']} converted row(s) but {pkg_dir} holds no package with report.md"
            )
        if ledger["converted"] == 0 and pkg_list:
            warnings.append(
                f"ledger has 0 converted rows but {pkg_dir} holds {len(pkg_list)} package(s): "
                + ", ".join(p.name for p in pkg_list)
            )
        declared = dict(re.findall(
            r"converted-package:\s*([A-Za-z0-9_.-]+)\s*(?:->|=>)\s*([^\s`]+)",
            (run / "ROUND-CLOSE.md").read_text(encoding="utf-8", errors="replace")
        ))
        for cid in converted_ids:
            hits = [p for p in pkg_list if cid.lower() in p.name.lower()]
            target = declared.get(cid)
            if not hits and target:
                hits = [p for p in pkg_list if p.name == target]
            if not hits:
                warnings.append(
                    f"converted row {cid} has no package whose name carries the id and no "
                    f"`converted-package: {cid} -> <dir>` line in ROUND-CLOSE.md"
                )

    result = {
        "run": str(run),
        "rows_file": str(rows),
        "ledger": ledger,
        "close_quoted": quoted,
        "packages": [p.name for p in pkg_list],
        "unmerged_row_files": unmerged,
        "problems": problems,
        "warnings": warnings,
    }
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"claim_ledger_check: rows={rows} total={ledger['rows_total']} " + " ".join(
            f"{v}={ledger[v]}" for v in VERDICTS if ledger[v]))
        if quoted:
            print("close quotes: " + " ".join(f"{k}={quoted[k]}" for k in KEYS if k in quoted))
        for w in warnings:
            print(f"  warn: {w}")
        for p in problems:
            print(f"  FAIL: {p}")
        print("VERDICT: " + ("DRIFT" if problems else "CONSISTENT"))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
