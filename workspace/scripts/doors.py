#!/usr/bin/env python3
"""doors.py — the door cycle, as a command instead of a habit.

The plugins in this workspace are not automatic: a door's exit code exists only when the
door is called. This script holds the ordered door list, checks that the run's DOORS.tsv
carries one row per door for the current cycle with a timestamp and an exit code, and
exits 1 when a door has not been walked in that cycle. It is the receipt for "I walked
the doors", and the reason a close can be refused when a cycle is incomplete.

usage: doors.py --run audits/<run> [--start-cycle N] [--json]
"""
import argparse
import csv
import json
import os
import sys
from datetime import datetime, timezone

# order matters: map before hypothesis, roles before rows, claims before prose, guards before close
DOORS = [
    ("audit_state", "every round, before choosing the area"),
    ("loop_step", "the round's required_tools and objective"),
    ("target_map", "the census and the map"),
    ("role_map", "unprivileged vs privileged, per function"),
    ("lane_plan", "disjoint lanes with an owner"),
    ("skill_research", "a covering skill or a recorded gap"),
    ("skill_factory", "the composed skill plan"),
    ("blind_guard", "artifacts and no judge in the sandbox"),
    ("rule_run", "every gate is quoted by its own exit code"),
    ("severity_guard", "a band-4-5 claim before it is sent"),
    ("prose_guard", "the draft, before it is sent"),
    ("skip_guard", "what the round jumped over"),
    ("close_guard", "a close the numbers can justify"),
    ("env_prune", "no delete outside the allowlist"),
    ("skill_gate", "skill lints after a skill write"),
    ("skill_invariant_check", "a skill's invariant rows"),
    ("knowledge_forge", "mechanisms indexed"),
]


def read_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8", errors="ignore") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--start-cycle", type=int, default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    path = os.path.join(a.run, "DOORS.tsv")
    rows = read_rows(path)
    if not rows:
        print(f"doors: no {path}; a cycle with no ledger has not been walked")
        return 2
    cycles = sorted({int(r.get("cycle") or 0) for r in rows})
    cycle = a.start_cycle if a.start_cycle is not None else (cycles[-1] if cycles else 1)
    have = {}
    for r in rows:
        if int(r.get("cycle") or 0) == cycle:
            have[r.get("door", "")] = r
    missing, walked = [], []
    for door, when in DOORS:
        r = have.get(door)
        if not r:
            missing.append((door, when))
        else:
            walked.append({"door": door, "exit": r.get("exit"), "ts": r.get("ts", "")})
    out = {"run": a.run, "cycle": cycle, "doors": len(DOORS), "walked": len(walked),
           "missing": [{"door": d, "when": w} for d, w in missing],
           "failed": [w for w in walked if str(w["exit"]) not in ("0", "1")],
           "non_zero": [w for w in walked if str(w["exit"]) != "0"]}
    if a.json:
        print(json.dumps(out, indent=2))
    else:
        print(f"doors: {a.run} cycle={cycle} walked={len(walked)}/{len(DOORS)} missing={len(missing)}")
        for d, w in missing:
            print(f"  MISSING {d} (moment: {w})")
        for w in out["non_zero"]:
            print(f"  exit={w['exit']} {w['door']}")
    # a non-zero exit on a gate is a result, not a missing door; only missing doors fail here
    return 0 if not missing else 1


if __name__ == "__main__":
    raise SystemExit(main())
