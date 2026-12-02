#!/usr/bin/env python3
"""lead_state -- the Lead's idleness is a gate failure (operator 2026-11-17, rule 27).

The hunt runs on units. A unit is (id, lane, target, note) in state UNITS.tsv. This script
records them and CHECKS saturation: `--check` exits 1 when fewer than the required number of
units are active. A Lead that cannot show N active units is idle regardless of what it says.

usage:
  lead_state.py add --id U1 --lane lop-core --target <surface> --note "..."
  lead_state.py done --id U1
  lead_state.py check [--min 3]
"""
import argparse
import csv
import os
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEDGER = os.path.join(ROOT, ".state", "UNITS.tsv")
FIELDS = ["id", "lane", "target", "note", "started", "status", "map"]


def load():
    if not os.path.exists(LEDGER):
        return []
    return list(csv.DictReader(open(LEDGER, newline="", encoding="utf-8"), delimiter="\t"))


def save(rows):
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["add", "done", "check"])
    ap.add_argument("--id")
    ap.add_argument("--lane")
    ap.add_argument("--target")
    ap.add_argument("--note", default="")
    ap.add_argument("--map", default="", help="map evidence: lane_plan/code_map/repo-flow ids built BEFORE this unit")
    ap.add_argument("--min", type=int, default=3)
    a = ap.parse_args()
    rows = load()
    if a.action == "add":
        rows.append({"id": a.id, "lane": a.lane, "target": a.target, "note": a.note,
                     "map": a.map,
                     "started": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "status": "active"})
        save(rows)
        print(f"lead_state: unit {a.id} active ({sum(1 for r in rows if r['status']=='active')} active)")
        return 0
    if a.action == "done":
        for r in rows:
            if r["id"] == a.id and r["status"] == "active":
                r["status"] = "done"
        save(rows)
        print(f"lead_state: unit {a.id} done ({sum(1 for r in rows if r['status']=='active')} active)")
        return 0
    active = [r for r in rows if r["status"] == "active"]
    nomap = [r["id"] for r in active if not (r.get("map") or "").strip()]
    if nomap:
        print(f"NO-MAP-EVIDENCE: unit(s) {', '.join(nomap)} ran no map before hunting - build lane_plan/code_map/repo-flow and record map=<ids> (the dispatch path gate)")
    mandate_path = os.path.join(ROOT, ".state", "MANDATE.txt")
    mandated = []
    if os.path.exists(mandate_path):
        mandated = [l.strip() for l in open(mandate_path, encoding="utf-8") if l.strip() and not l.startswith("#")]
    off = []
    if mandated:
        for r in active:
            blob = (r.get("target", "") + " " + r.get("note", "") + " " + r.get("lane", "") + " " + r.get("id", "")).lower()
            if not any(
                m.lower().split("/")[-1] in blob
                or m.lower() in blob
                or any(part in blob for part in m.lower().split("/")[-1].split("-") if len(part) > 3)
                for m in mandated
            ):
                off.append(r["id"])
        if off:
            print(f"OFF-MANDATE: unit(s) {', '.join(off)} do not target the active mandate - re-task or close them")
    on_mandate = [r for r in active if r["id"] not in off]
    counted = on_mandate if mandated else active
    print(f"lead_state: {len(counted)} active units (required >= {a.min})")
    for r in counted:
        print(f"  {r['id']} | {r['lane']} | {r['target']} | {r['note'][:60]}")
    for r in active:
        if r["id"] in off:
            print(f"  (off-mandate, not counted) {r['id']} | {r['target']}")
    if len(counted) < a.min:
        print(
            f"IDLE LEAD: only {len(counted)} on-mandate active units (mandate={','.join(mandated) or 'unset'}) "
            f"- dispatch the next unit NOW (rule 27)"
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
