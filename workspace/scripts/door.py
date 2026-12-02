#!/usr/bin/env python3
"""door — keep a session moving after the assistant's last message.

The runtime ends a turn on the final assistant message; nothing in prose changes
that. This script is the outside handle: it asks `loop_next.py` for one
objective, sends it into the *same* session with `opencode run -c`, and repeats
until the driver says stop. No `/loop` command, no user turn.

Usage:
  python3 scripts/door.py plan --run audits/<run> [--rounds 5]
  python3 scripts/door.py go   --run audits/<run> [--rounds 5] [--agent build]
  python3 scripts/door.py status

`plan` never calls a model; it prints what `go` would send.
`go` refuses while .state/door.stop exists; loop_next writes it after three
identical objectives, so the loop cannot spin on itself.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / ".state"
LOGS = STATE / "logs"


def loop_step(run: str, record: bool) -> dict:
    cmd = [sys.executable, str(ROOT / "scripts" / "loop_next.py"), "--run", run]
    if record:
        cmd.append("--record")
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    try:
        data = json.loads(p.stdout)
    except json.JSONDecodeError:
        data = {"decision": "stop", "why": f"loop_next unreadable: {p.stderr.strip()[:200]}",
                "next_objective": "none"}
    data["exit"] = p.returncode
    return data


def prompt_for(step: dict) -> str:
    return (
        f"[door] {step.get('run')} gate={(step.get('gate') or {}).get('exit')} "
        f"objective: {step.get('next_objective')}\n"
        f"{step.get('feedback', '')}\n"
        "Do not restate the plan. Close one row, run its gate, then "
        f"`python3 scripts/loop_next.py --run {step.get('run')} --record` and act on what it returns.\n"
        "No user input is needed. End with: rows/gate exit/next/stop."
    )


def cmd_plan(args) -> int:
    step = loop_step(args.run, record=False)
    print(json.dumps({"decision": step.get("decision"), "why": step.get("why"),
                      "objective": step.get("next_objective"),
                      "prompt": prompt_for(step) if step.get("decision") == "continue" else None},
                     indent=1))
    return 0 if step.get("decision") == "continue" else 2


def cmd_status(args) -> int:
    out = {
        "door_stop": (STATE / "door.stop").exists(),
        "loop_stop": (STATE / "loop.stop").exists(),
        "loop_done": (STATE / "loop.done").exists(),
        "lead_session": (STATE / "lead-session").read_text().strip()
        if (STATE / "lead-session").exists() else None,
    }
    print(json.dumps(out, indent=1))
    return 0


def cmd_go(args) -> int:
    if (STATE / "door.stop").exists():
        print("door.stop exists: refusing (delete it to re-arm)")
        return 2
    LOGS.mkdir(parents=True, exist_ok=True)
    ran = 0
    for i in range(args.rounds):
        step = loop_step(args.run, record=True)
        if step.get("decision") != "continue":
            (STATE / "door.done").write_text(json.dumps(
                {"why": step.get("why"), "at": int(time.time())}))
            print(f"stop after {ran} round(s): {step.get('why')}")
            return 0
        if (STATE / "loop.stop").exists():
            print("loop.stop exists: stopping")
            return 0
        prompt = prompt_for(step)
        cmd = ["opencode", "run", "-c", "--agent", args.agent, prompt]
        log = LOGS / f"door-{int(time.time())}-{i}.log"
        print(f"round {i + 1}: {step.get('next_objective')} -> {log}")
        with log.open("w") as fh:
            p = subprocess.run(cmd, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT)
        ran += 1
        if p.returncode != 0:
            print(f"opencode exited {p.returncode}; see {log}")
            return p.returncode
        time.sleep(args.interval)
    print(f"rounds exhausted after {ran}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="action", required=True)

    p1 = sub.add_parser("plan")
    p1.add_argument("--run", required=True)
    p1.add_argument("--rounds", type=int, default=5)
    p1.set_defaults(fn=cmd_plan)

    p2 = sub.add_parser("go")
    p2.add_argument("--run", required=True)
    p2.add_argument("--rounds", type=int, default=5)
    p2.add_argument("--agent", default="build")
    p2.add_argument("--interval", type=float, default=2.0)
    p2.set_defaults(fn=cmd_go)

    p3 = sub.add_parser("status")
    p3.set_defaults(fn=cmd_status)

    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
