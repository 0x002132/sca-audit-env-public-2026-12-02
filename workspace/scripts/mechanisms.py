#!/usr/bin/env python3
"""mechanisms — the DeFi mechanism catalogue this workspace audits against.

`config/defi-mechanisms.tsv` holds one row per mechanism: the invariant it must
keep, the exploit that breaks it, the control that stops it, the test that proves
the control, the target types it fits, and a corpus term that must exist in the
prior-art database.

  list [--area] [--type]   print rows
  show <id>                one row, full
  check                    fail closed on missing fields, duplicate ids,
                           unknown area/type, empty control or test
  verify [--limit N]       ask the corpus whether each term exists (audit_brain)
"""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TSV = ROOT / "config" / "defi-mechanisms.tsv"
COLS = ["id", "area", "mechanism", "invariant", "exploit", "control", "test", "types", "corpus_term"]
AREAS = {"economic", "technical", "logic", "auth", "dos", "liquidation", "centralization",
         "integration", "authority"}
TYPES = {"lending", "perps", "cdp", "dex", "vault", "staking", "bridge", "governance",
         "permit", "aggregator", "proxy", "token", "stablecoin", "all"}


def load() -> list[dict]:
    with TSV.open(newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def cmd_list(args: list[str]) -> int:
    area = _opt(args, "--area")
    typ = _opt(args, "--type")
    rows = [r for r in load()
            if (not area or r["area"] == area)
            and (not typ or typ in r["types"].split(","))]
    for r in rows:
        print(f"{r['id']}  {r['area']:15s} {r['mechanism']:32s} [{r['types']}]")
    print(f"rows={len(rows)}")
    return 0


def cmd_show(args: list[str]) -> int:
    mid = args[0] if args else ""
    row = next((r for r in load() if r["id"] == mid), None)
    if not row:
        print(f"REFUSED: no mechanism {mid}", file=sys.stderr)
        return 2
    for k in COLS:
        print(f"{k:12s} {row[k]}")
    return 0


def cmd_check() -> int:
    rows = load()
    problems: list[str] = []
    if len(rows) < 20:
        problems.append(f"rows={len(rows)} < 20")
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        problems.append("duplicate ids")
    for r in rows:
        for k in COLS:
            if not (r.get(k) or "").strip():
                problems.append(f"{r['id']}: empty {k}")
        if r.get("area") not in AREAS:
            problems.append(f"{r['id']}: unknown area {r.get('area')!r}")
        for t in (r.get("types") or "").split(","):
            if t.strip() and t.strip() not in TYPES:
                problems.append(f"{r['id']}: unknown type {t!r}")
    for p in problems:
        print(f"FAIL {p}")
    print(f"rows={len(rows)} areas={len({r['area'] for r in rows})} problems={len(problems)}")
    return 1 if problems else 0


def cmd_verify(args: list[str]) -> int:
    limit = int(_opt(args, "--limit") or 0)
    rows = load()
    if limit:
        rows = rows[:limit]
    bad = 0
    for r in rows:
        term = r["corpus_term"]
        try:
            out = subprocess.run(
                ["python3", str(ROOT / "scripts" / "audit_brain.py"), "prior-art",
                 "--query", term, "--runtime", "evm", "--mode", "all", "--limit", "1"],
                capture_output=True, text=True, timeout=120).stdout
            n = json.loads(out).get("match_count", 0)
        except Exception as exc:  # a dead corpus is a failed verification, not a pass
            print(f"{r['id']} {term:24s} ERROR {exc}")
            bad += 1
            continue
        ok = n > 0
        bad += not ok
        print(f"{r['id']} {term:24s} matches={n} {'ok' if ok else 'MISSING'}")
    print(f"checked={len(rows)} missing={bad}")
    return 1 if bad else 0


def _opt(args: list[str], name: str) -> str:
    if name in args:
        i = args.index(name)
        return args[i + 1] if i + 1 < len(args) else ""
    return ""


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in {"list", "show", "check", "verify"}:
        print(__doc__, file=sys.stderr)
        return 2
    cmd, rest = argv[0], argv[1:]
    if cmd == "list":
        return cmd_list(rest)
    if cmd == "show":
        return cmd_show(rest)
    if cmd == "verify":
        return cmd_verify(rest)
    return cmd_check()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
