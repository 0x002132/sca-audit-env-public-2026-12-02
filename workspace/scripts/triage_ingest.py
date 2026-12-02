#!/usr/bin/env python3
"""Manage triage feedback as global mechanism rules, not as edits to one finding.

Usage:
  triage_ingest.py add --program <name> --decision <informative|duplicate|...> \
      --mechanism M27 --rule "<target-independent rule>" [--source "<file:line or quote>"] \
      [--url <link>]
  triage_ingest.py list
  triage_ingest.py check        # every rule must be mechanism-anchored and target-free
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "config" / "triage-lessons.tsv"
MECH = ROOT / "config" / "defi-mechanisms.tsv"
FIELDS = ["id", "received", "program", "decision", "mechanism", "rule", "source", "url"]

MIN_RULE = 60
TARGET_NAME = re.compile(
    r"\b(cetus|vaults\.move|0x[0-9a-f]{8,}|append-only run id|W0\d{3}|E0\d{3})\b", re.I
)


def known_mechanisms() -> set[str]:
    ids = set()
    with MECH.open() as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            ids.add(row["id"])
    return ids


def load() -> list[dict]:
    if not STORE.exists():
        return []
    with STORE.open() as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def save(rows: list[dict]) -> None:
    tmp = STORE.with_suffix(".tsv.tmp")
    with tmp.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    tmp.replace(STORE)


def cmd_add(a) -> int:
    problems = []
    if a.mechanism not in known_mechanisms():
        problems.append(f"unknown mechanism {a.mechanism!r}; add it to config/defi-mechanisms.tsv first")
    if len(a.rule.strip()) < MIN_RULE:
        problems.append(f"rule is {len(a.rule.strip())} chars; a rule needs >= {MIN_RULE}")
    hit = TARGET_NAME.search(a.rule)
    if hit:
        problems.append(
            f"rule names the finding or target ({hit.group(0)!r}); a rule survives deletion of the "
            "finding and must be written as a mechanism, not as this report"
        )
    if not a.source.strip():
        problems.append("--source is required: the file:line, command or quote the rule came from")
    if problems:
        for p in problems:
            print(f"FAIL {p}")
        return 1
    rows = load()
    rid = f"T{len(rows) + 1:02d}"
    rows.append(
        {
            "id": rid,
            "received": a.received or dt.date.today().isoformat(),
            "program": a.program,
            "decision": a.decision,
            "mechanism": a.mechanism,
            "rule": a.rule.strip(),
            "source": a.source.strip(),
            "url": a.url or "",
        }
    )
    save(rows)
    print(f"added {rid} mechanism={a.mechanism} decision={a.decision} rows={len(rows)}")
    return 0


def cmd_list(_a) -> int:
    rows = load()
    for r in rows:
        print(f"{r['id']} {r['received']} {r['program']:<12} {r['decision']:<12} "
              f"{r['mechanism']:<5} {r['rule'][:90]}")
    print(f"rows={len(rows)}")
    return 0


def cmd_check(_a) -> int:
    rows = load()
    mech = known_mechanisms()
    bad = 0
    for r in rows:
        if r["mechanism"] not in mech:
            print(f"FAIL {r['id']}: mechanism {r['mechanism']} not in defi-mechanisms.tsv")
            bad += 1
        if len(r["rule"]) < MIN_RULE:
            print(f"FAIL {r['id']}: rule shorter than {MIN_RULE} chars")
            bad += 1
        hit = TARGET_NAME.search(r["rule"])
        if hit:
            print(f"FAIL {r['id']}: rule is target-bound ({hit.group(0)!r}); it will die with the finding")
            bad += 1
        if not r["source"]:
            print(f"FAIL {r['id']}: no source")
            bad += 1
    print(f"rows={len(rows)} problems={bad}")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="action", required=True)
    add = sub.add_parser("add")
    add.add_argument("--program", required=True)
    add.add_argument("--decision", required=True)
    add.add_argument("--mechanism", required=True)
    add.add_argument("--rule", required=True)
    add.add_argument("--source", default="")
    add.add_argument("--url", default="")
    add.add_argument("--received", default="")
    add.set_defaults(fn=cmd_add)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    sub.add_parser("check").set_defaults(fn=cmd_check)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
