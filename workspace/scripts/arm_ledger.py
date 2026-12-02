#!/usr/bin/env python3
"""The arm ledger: a launched arm that produced no artifact is visible, not forgotten.

Measured incident (2026-11-21): three blind arms and a wave-3 unit were launched on
`audits/v4lend-20261121`; installing a plugin reloaded the host and killed four child
sessions at once. Two had written nothing, one had written a PoC file but no output, and
the only trace was a chat notice. A worker that dies leaves no row, so the run cannot
tell "not started" from "started and lost".

    python3 scripts/arm_ledger.py add    --run audits/<run> --id <id> --lane <lane> --brief <path>
    python3 scripts/arm_ledger.py close  --run audits/<run> --id <id> --artifact <path> [--output <path>]
    python3 scripts/arm_ledger.py check  --run audits/<run>
    python3 scripts/arm_ledger.py merge  --run audits/<run>
    python3 scripts/arm_ledger.py list   --run audits/<run>

Rows rule (added 2026-11-21, receipt audits/v4lend-20261121): nine passes of that run reported
117 rows in prose notes and never wrote a machine-readable row file, so `scripts/eval.py --rows`
never ran and `rows_valid` was never computed. Prose cannot be gated. An arm launched at or after
ROWS_CUTOVER must write `<run>/<id>-rows.tsv` (the eval.py schema) and `close` refuses without it;
`check` re-runs eval.py on each such file, and `merge` concatenates them into `<run>/COVERAGE.tsv`.
Arms launched before the cutover stay closable (`--legacy-note-only`) so the rule does not rewrite history.
A close also refuses an artifact that admits a named strongest form was not executed unless the
note resolves it (`strongest-form=resolved:<row id>`) or defeats it (`strongest-form=defeat:<file:line>`).

Exit 0 answered, 1 unfinished arms (the gate), 2 refused (unknown id, missing artifact, missing rows,
or a rows file eval.py rejects), 3 bad input.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEDGER = "ARMS.tsv"
COLS = ["id", "lane", "status", "launched", "closed", "brief", "artifact", "output", "note", "rows"]
ROWS_CUTOVER = "2026-11-21T21:00:00"

# A close may not leave a named-but-unexecuted strongest form behind: the arm that names one
# must resolve it (a row that executes it) or defeat it (a file:line or measured reason).
STRONGEST_FORM_ADMISSION = re.compile(r"strongest[ -]form\s+(?:is\s+)?not\s+executed", re.I)


def rows_path(run: str, arm_id: str) -> str:
    return os.path.join(ROOT, run, f"{arm_id}-rows.tsv")


def eval_rows(path: str) -> tuple[int, str]:
    """Run the run's gate of record on one row file. Returns (exit code, last line)."""
    import subprocess
    proc = subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", "eval.py"), "--rows", path],
        capture_output=True, text=True,
    )
    out = (proc.stdout + proc.stderr).strip().splitlines()
    return proc.returncode, (out[-1] if out else "")


def needs_rows(row: dict) -> bool:
    return row.get("launched", "") >= ROWS_CUTOVER


def ledger_path(run: str) -> str:
    return os.path.join(ROOT, run, LEDGER)


VERDICTS = {"converted", "refuted", "analysed", "blocked", "untouched", "skipped"}


def verdict_col(path: str):
    """Return (header_present, index) for a row table's verdict cell, or None when the file is not a row table."""
    try:
        lines = [l for l in open(path, encoding="utf-8", errors="ignore").read().splitlines() if l.strip()]
    except OSError:
        return None
    if not lines:
        return None
    cells = lines[0].split("\t")
    low = [c.strip().lower() for c in cells]
    if "verdict" in low:
        return True, low.index("verdict")
    if len(cells) < 6:
        return None
    for row in lines[:3]:
        rc = [c.strip().lower() for c in row.split("\t")]
        for i in range(5, min(len(rc), 30)):
            if rc[i] in VERDICTS:
                return False, i
    return None


def read_rows(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    rows: list[dict] = []
    with open(path, encoding="utf-8") as fh:
        head = fh.readline().rstrip("\n").split("\t")
        for line in fh:
            cells = line.rstrip("\n").split("\t")
            if not any(cells):
                continue
            rows.append({c: (cells[i] if i < len(cells) else "") for i, c in enumerate(head)})
    return rows


def write_rows(path: str, rows: list[dict]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\t".join(COLS) + "\n")
        for row in rows:
            fh.write("\t".join(row.get(c, "") for c in COLS) + "\n")


def stamp() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def cmd_add(args) -> int:
    path = ledger_path(args.run)
    rows = read_rows(path)
    if any(r["id"] == args.id for r in rows):
        print(f"REFUSED exit=2: arm id {args.id} already in {path}")
        return 2
    if args.brief and not os.path.exists(os.path.join(ROOT, args.brief)):
        print(f"REFUSED exit=2: brief {args.brief} does not exist")
        return 2
    rows.append({
        "id": args.id, "lane": args.lane, "status": "launched", "launched": stamp(),
        "closed": "", "brief": args.brief or "", "artifact": "", "output": "", "note": "",
    })
    write_rows(path, rows)
    print(f"launched {args.id} lane={args.lane} -> {path}")
    return 0


def cmd_close(args) -> int:
    path = ledger_path(args.run)
    rows = read_rows(path)
    hit = [r for r in rows if r["id"] == args.id]
    if not hit:
        print(f"REFUSED exit=2: arm id {args.id} not in {path}")
        return 2
    row = hit[0]
    artifact = args.artifact
    if not os.path.exists(os.path.join(ROOT, artifact)):
        print(f"REFUSED exit=2: artifact {artifact} does not exist on disk")
        return 2
    if os.path.getsize(os.path.join(ROOT, artifact)) == 0:
        print(f"REFUSED exit=2: artifact {artifact} is empty")
        return 2
    if args.output and not os.path.exists(os.path.join(ROOT, args.output)):
        print(f"REFUSED exit=2: output {args.output} does not exist on disk")
        return 2
    text = open(os.path.join(ROOT, artifact), encoding="utf-8", errors="replace").read()
    m = STRONGEST_FORM_ADMISSION.search(text)
    if m and "strongest-form=" not in (args.note or ""):
        line = text[: m.start()].count("\n") + 1
        print(
            f"REFUSED exit=2: {artifact}:{line} admits a strongest form was not executed; "
            "execute it and name the row, or name the defeat -- the close note must carry "
            "strongest-form=resolved:<row id> or strongest-form=defeat:<file:line>"
        )
        return 2
    row["rows"] = args.rows or (f"{args.run}/{args.id}-rows.tsv" if needs_rows(row) else "")
    if needs_rows(row) and not args.legacy_note_only:
        rp = os.path.join(ROOT, row["rows"])
        if not os.path.exists(rp):
            print(f"REFUSED exit=2: arm launched after {ROWS_CUTOVER} must write machine rows at {row['rows']}; "
                  "prose rows cannot be gated (see the ARM-BRIEF output contract)")
            return 2
        if os.path.getsize(rp) == 0:
            print(f"REFUSED exit=2: rows file {row['rows']} is empty")
            return 2
        rc, last = eval_rows(rp)
        if rc != 0:
            print(f"REFUSED exit=2: eval.py --rows {row['rows']} exit={rc} :: {last}")
            return 2
    elif needs_rows(row):
        row["rows"] = "prose-only"
    row["status"] = "closed"
    row["closed"] = stamp()
    row["artifact"] = artifact
    row["output"] = args.output or ""
    row["note"] = args.note or ""
    write_rows(path, rows)
    print(f"closed {args.id} artifact={artifact} rows={row['rows'] or '-'}")
    return 0


def cmd_check(args) -> int:
    path = ledger_path(args.run)
    rows = read_rows(path)
    if not rows:
        print(f"REFUSED exit=2: no ledger at {path}")
        return 2
    open_rows = []
    problems = []
    for row in rows:
        if row["status"] == "closed":
            if not os.path.exists(os.path.join(ROOT, row["artifact"])):
                problems.append(f"{row['id']}: closed but artifact missing ({row['artifact']})")
            if needs_rows(row):
                if not row.get("rows") or row["rows"] == "prose-only":
                    problems.append(f"{row['id']}: closed note-only after the rows cutover {ROWS_CUTOVER}")
                else:
                    rp = os.path.join(ROOT, row["rows"])
                    if not os.path.exists(rp) or os.path.getsize(rp) == 0:
                        problems.append(f"{row['id']}: closed without machine rows ({row['rows']})")
                    else:
                        rc, last = eval_rows(rp)
                        if rc != 0:
                            problems.append(f"{row['id']}: rows rejected by eval.py exit={rc} :: {last}")
                        gp = os.path.join(ROOT, "scripts", "gap_ground.py")
                        sub = subprocess.run(
                            [sys.executable, gp, "--rows", rp], capture_output=True, text=True
                        )
                        if sub.returncode != 0:
                            detail = " | ".join(sub.stdout.splitlines()[1:3]) or sub.stderr.strip()
                            problems.append(
                                f"{row['id']}: untouched gap not grounded (gap_ground exit={sub.returncode}) :: {detail}"
                            )
            continue
        open_rows.append(row["id"])
        if not row["artifact"]:
            problems.append(f"{row['id']}: launched, no artifact recorded (died before writing?)")
        elif not os.path.exists(os.path.join(ROOT, row["artifact"])):
            problems.append(f"{row['id']}: artifact recorded but absent ({row['artifact']})")
    print(f"arms={len(rows)} closed={len(rows) - len(open_rows)} open={len(open_rows)}")
    for pid in open_rows:
        print(f"open  {pid}")
    for problem in problems:
        print(f"FAIL  {problem}")
    print("VERDICT: " + ("OPEN arms remain" if open_rows else "all arms closed"))
    return 1 if problems or open_rows else 0


def cmd_merge(args) -> int:
    """Concatenate the arms' machine rows into a ledger and gate the result.

    --base FILE  ledger whose rows seed the output (default <run>/COVERAGE.tsv)
    --out FILE   output path (default <run>/COVERAGE.tsv)
    --keep-schema  only merge sources whose header equals the base header; other
                   schemas are listed as skipped instead of aborting the merge
    """
    out = os.path.join(ROOT, args.out) if getattr(args, "out", "") else os.path.join(ROOT, args.run, "COVERAGE.tsv")
    # The arm ledger (ARMS.tsv) is not the coverage ledger: a merge seeded from it replaced a
    # run's 14-column COVERAGE.tsv with arm-bookkeeping rows (measured 2026-11-22 on v4lend).
    base = os.path.join(ROOT, args.base) if getattr(args, "base", "") else os.path.join(ROOT, args.run, "COVERAGE.tsv")
    header = None
    body: list[str] = []
    sources: list[str] = []
    seen_rows: set[str] = set()
    base_pos: dict[str, int] = {}
    if os.path.exists(base):
        raw = [l for l in open(base, encoding="utf-8", errors="ignore").read().splitlines() if l.strip()]
        if raw:
            head_cells = [c.strip().lower() for c in raw[0].split("\t")]
            if "verdict" not in head_cells:
                print(f"REFUSED exit=2: --base {os.path.relpath(base, ROOT)} is not a row contract (no verdict column); pass the run's 14-column COVERAGE.tsv or ROWS.tsv")
                return 2
            header = raw[0]
            for line in raw[1:]:
                rid = line.split("\t", 1)[0].strip()
                if rid and rid not in seen_rows:
                    seen_rows.add(rid)
                    base_pos[rid] = len(body)
                    body.append(line)
            sources.append(f"{os.path.basename(base)}={len(raw) - 1}(base)")
    path = ledger_path(args.run)
    rows = read_rows(path)
    files: list[str] = []
    for row in rows:
        rel = row.get("rows", "")
        if rel and rel != "prose-only" and os.path.exists(os.path.join(ROOT, rel)):
            files.append(rel)
    run_dir = os.path.join(ROOT, args.run)
    # A ledger is not an arm artifact. ROWS.tsv is a mirror of COVERAGE.tsv and COVERAGE.tsv is the
    # output itself; merging either one inflates the ledger with the same sites under a second id
    # (measured 2026-11-22: 29 duplicate site groups, R01 vs ARMLOP-R01).
    skip_names = {os.path.basename(base), os.path.basename(out), "ROWS.tsv", "COVERAGE.tsv", "ledger-base.tsv"}
    for name in sorted(os.listdir(run_dir)):
        if not name.endswith(".tsv") or name.startswith("COVERAGE") or name.endswith(".pre-merge.tsv"):
            continue
        if name in skip_names:
            continue
        if verdict_col(os.path.join(run_dir, name)) is not None:
            files.append(os.path.join(args.run, name))
    items = []
    schema_skipped: list[str] = []
    for rel in dict.fromkeys(files):
        rp = os.path.join(ROOT, rel)
        if not os.path.exists(rp):
            continue
        lines = [l for l in open(rp, encoding="utf-8").read().splitlines() if l.strip()]
        col = verdict_col(rp)
        if not lines or col is None:
            continue
        has_header = col[0]
        sig = lines[0] if has_header else "<no-header>"
        if getattr(args, "keep_schema", False) and header is not None and sig != header:
            schema_skipped.append(os.path.basename(rel))
            continue
        items.append((rel, lines, has_header, sig))
    if not items:
        print("REFUSED exit=2: no arm rows files exist yet (arms write <id>-rows.tsv)")
        return 2
    groups: dict[str, list[str]] = {}
    for rel, _lines, _has_header, sig in items:
        groups.setdefault(sig, []).append(os.path.basename(rel))
    if len(groups) > 1:
        print(f"REFUSED exit=2: the row files carry {len(groups)} different schemas, so a concatenation would corrupt rows; convert them to one contract first (or pass --keep-schema with --base):")
        for sig, names in groups.items():
            label = "no-header legacy table" if sig == "<no-header>" else " | ".join(sig.split("\t")[:4])
            print(f"  {len(names)} file(s) [{label}]: " + ", ".join(names[:6]) + (" ..." if len(names) > 6 else ""))
        return 2
    if header is None:
        header = next(iter(groups))
    if header == "<no-header>":
        print("REFUSED exit=2: the only row files are header-less legacy tables; write the 14-column header before merging")
        return 2
    for rel, lines, has_header, _sig in items:
        kept = 0
        for line in lines[1:] if has_header else lines:
            rid = line.split("\t", 1)[0].strip()
            if not rid:
                continue
            if rid in base_pos:
                # The lane that wrote a row is its authority: a repaired lane must replace the copy
                # the previous merge left in the ledger (measured 2026-11-26: nine repaired rows kept
                # only their old text, and the merged ledger still failed 15 defects afterwards).
                body[base_pos[rid]] = line
                print(f"REFRESH row id {rid} from {rel}")
                kept += 1
                continue
            if rid in seen_rows:
                print(f"SKIP duplicate row id {rid} from {rel}")
                continue
            seen_rows.add(rid)
            body.append(line)
            kept += 1
        sources.append(f"{os.path.basename(rel)}={kept}")
    # A legacy run's COVERAGE.tsv can be the only ledger it has: on audits/1inch-20261121 the
    # 256-row ledger is COVERAGE.tsv itself, so the first merge of a 16-row arm file replaced it
    # and the run's numbers silently fell to the arm's. Refuse unless --force, and keep a copy.
    if os.path.exists(out):
        old_ids = []
        for line in open(out, encoding="utf-8", errors="ignore").read().splitlines()[1:]:
            if line.strip():
                old_ids.append(line.split("\t", 1)[0].strip())
        missing = [rid for rid in old_ids if rid and rid not in seen_rows]
        if missing:
            backup = out + ".pre-merge.tsv"
            with open(backup, "w", encoding="utf-8") as fh:
                fh.write(open(out, encoding="utf-8").read())
            if not getattr(args, "force", False):
                print(f"REFUSED exit=2: {len(missing)} row(s) in the existing {args.run}/COVERAGE.tsv are not in the merged sources (first: {missing[0]}); merge would drop them. Copy kept at {os.path.relpath(backup, ROOT)}; pass --force to overwrite")
                return 2
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(header + "\n")
        for line in body:
            fh.write(line + "\n")
    if len(sources) <= 1 and not body:
        print("REFUSED exit=2: no rows files found beside the ledger (arms write <run>/<id>-rows.tsv)")
        return 2
    if schema_skipped:
        print(f"SKIP {len(schema_skipped)} source(s) with a different schema: " + ", ".join(schema_skipped[:6]) + (" ..." if len(schema_skipped) > 6 else ""))
    print(f"merged {len(body)} row(s) -> {os.path.relpath(out, ROOT)} :: " + " ".join(sources))
    rc, last = eval_rows(out)
    print(f"gate: eval.py --rows {os.path.relpath(out, ROOT)} -> exit={rc} :: {last}")
    return rc


def cmd_list(args) -> int:
    rows = read_rows(ledger_path(args.run))
    if not rows:
        print(f"no ledger at {ledger_path(args.run)}")
        return 0
    for row in rows:
        print(f"{row['id']}\t{row['status']}\t{row['lane']}\t{row['artifact'] or '-'}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="arm ledger: a launched arm that produced no artifact is visible")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--run", required=True)
    a.add_argument("--id", required=True)
    a.add_argument("--lane", required=True)
    a.add_argument("--brief", default="")
    a.set_defaults(func=cmd_add)
    c = sub.add_parser("close")
    c.add_argument("--run", required=True)
    c.add_argument("--id", required=True)
    c.add_argument("--artifact", required=True)
    c.add_argument("--output", default="")
    c.add_argument("--note", default="")
    c.add_argument("--rows", default="", help="rows TSV; defaults to <run>/<id>-rows.tsv")
    c.add_argument("--legacy-note-only", action="store_true",
                   help="pre-cutover arm: close from its note (recorded as rows=prose-only)")
    c.set_defaults(func=cmd_close)
    m = sub.add_parser("merge")
    m.add_argument("--run", required=True)
    m.add_argument("--base", default="", help="ledger whose rows seed the output (default <run>/COVERAGE.tsv)")
    m.add_argument("--out", default="", help="output ledger (default <run>/COVERAGE.tsv)")
    m.add_argument("--keep-schema", action="store_true",
                   help="merge only sources whose header equals the base header; list the rest as skipped")
    m.add_argument("--force", action="store_true",
                   help="overwrite a COVERAGE.tsv that carries rows no merged source reproduces (a copy is kept)")
    m.set_defaults(func=cmd_merge)
    k = sub.add_parser("check")
    k.add_argument("--run", required=True)
    k.set_defaults(func=cmd_check)
    l = sub.add_parser("list")
    l.add_argument("--run", required=True)
    l.set_defaults(func=cmd_list)
    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
