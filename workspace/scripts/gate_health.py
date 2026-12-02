#!/usr/bin/env python3
"""gate_health — a gate that is always red is a gate nobody runs.

`rule_coverage.py` asks whether a gate is *named*. It cannot see whether the gate
has ever passed. A lint that counts the wrong population fails every run, everyone
learns to read its exit as noise, and the rule it enforces is back to prose. This
script runs the self-contained gates (those whose exit 0 means "this invariant
holds now", with no run argument) and keeps a streak per gate: a gate that is red
for three consecutive recorded runs is reported as IGNORED, which is the defect a
number can show and a sentence cannot.

usage:
  gate_health.py            # run the manifest once, print a table, no record
  gate_health.py --record   # run, print, and append one row per gate to .state/gate-health.jsonl
  gate_health.py --check    # run and exit 1 when a gate is red now or has a streak >= 3

A gate that needs an argument (a run directory, a map) belongs in the run's door
ledger, not here; the manifest carries only self-contained gates.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.path.join(ROOT, "config", "gate-health.tsv")
STATE = os.path.join(ROOT, ".state", "gate-health.jsonl")
STREAK_LIMIT = 3


def load_manifest(path: str) -> list[tuple[str, str, str]]:
    rows = []
    if not os.path.isfile(path):
        return rows
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        gate, command = parts[0].strip(), parts[1].strip()
        note = parts[2].strip() if len(parts) > 2 else ""
        if gate and command and gate != "gate":
            rows.append((gate, command, note))
    return rows


def streaks() -> dict:
    out: dict = {}
    if not os.path.isfile(STATE):
        return out
    for line in open(STATE, encoding="utf-8"):
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        gate = rec.get("gate")
        if gate:
            out[gate] = int(rec.get("streak", 0))
    return out


def run_gate(gate: str, command: str, timeout: int) -> tuple:
    started = time.time()
    try:
        proc = subprocess.run(command, shell=True, cwd=ROOT, capture_output=True,
                              text=True, timeout=timeout)
        code = proc.returncode
        tail = (proc.stdout or proc.stderr or "").strip().splitlines()
    except subprocess.TimeoutExpired:
        code = 124
        tail = [f"timeout after {timeout}s"]
    return code, round(time.time() - started, 1), tail[-1] if tail else ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=MANIFEST)
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    manifest = load_manifest(a.manifest)
    if not manifest:
        print(f"gate_health: no manifest at {a.manifest} (a gate list that does not exist is not a gate)")
        return 2
    prior = streaks()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    red_now, ignored = [], []
    print("gate\texit\tstreak\tlast output line")
    for gate, command, _note in manifest:
        code, secs, tail = run_gate(gate, command, a.timeout)
        streak = prior.get(gate, 0) + 1 if code != 0 else 0
        print(f"{gate}\t{code}\t{streak}\t{tail[:120]}  ({secs}s)")
        if code != 0:
            red_now.append((gate, code))
            if streak >= STREAK_LIMIT:
                ignored.append((gate, streak))
        if a.record:
            with open(STATE, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"ts": now, "gate": gate, "exit": code,
                                     "streak": streak, "command": command}) + "\n")

    print(f"\ngates={len(manifest)} red={len(red_now)} ignored={len(ignored)}")
    if a.check and ignored:
        print("REFUSED exit=1: a gate red for %d consecutive runs is ignored: %s"
              % (STREAK_LIMIT, ", ".join(f"{g}({s})" for g, s in ignored)))
        return 1
    if a.check and red_now:
        print("REFUSED exit=1: gate(s) red now: " + ", ".join(f"{g}(exit {c})" for g, c in red_now))
        return 1
    if a.check:
        print("OK: every self-contained gate passes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
