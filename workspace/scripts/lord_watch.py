#!/usr/bin/env python3
"""Live dashboard for the 6-agent lord loop.

Reads the room state, the running `opencode run` processes and the runner log,
then renders one frame (--once) or refreshes in place (default live mode).

    python scripts/lord_watch.py --run-id real6-20261025-1 --once
    python scripts/lord_watch.py --run-id real6-20261025-1
    python scripts/lord_watch.py --run-id real6-20261025-1 --html dashboard.html --once
"""

from __future__ import annotations

import argparse
import html
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(".state/lord-loop")
WORKERS = ("recon", "analyst", "red", "blue", "judge")
AGENT_FOR_ROLE = {
    "recon": "audit-deepseek",
    "analyst": "audit-deepseek-2",
    "red": "audit-minimax",
    "blue": "audit-minimax-2",
    "judge": "audit-minimax-openrouter",
    "king": "general",
}
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"
DIM = "\033[2m"
BOLD = "\033[1m"
RESET = "\033[0m"


def color(text: str, code: str, enabled: bool) -> str:
    return f"{code}{text}{RESET}" if enabled else text


def read_json(path: Path, default=None):
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return default


def iso_age(value: str | None) -> float | None:
    if not value:
        return None
    try:
        then = datetime.fromisoformat(value)
        if then.tzinfo is None:
            then = then.replace(tzinfo=timezone.utc)
        return max(0.0, (datetime.now(timezone.utc) - then).total_seconds())
    except ValueError:
        return None


def human_age(seconds: float | None) -> str:
    if seconds is None:
        return "?"
    if seconds < 60:
        return f"{int(seconds)}s"
    if seconds < 3600:
        return f"{int(seconds // 60)}m{int(seconds % 60):02d}s"
    return f"{int(seconds // 3600)}h{int((seconds % 3600) // 60):02d}m"


def mtime_age(path: Path) -> float | None:
    try:
        return max(0.0, time.time() - path.stat().st_mtime)
    except OSError:
        return None


def process_elapsed(agent: str) -> int | None:
    try:
        found = subprocess.run(
            ["pgrep", "-f", f"opencode run --agent {agent} "],
            capture_output=True, text=True, timeout=3,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    pids = [pid for pid in found.stdout.split() if pid.isdigit()]
    if not pids:
        return None
    try:
        ps = subprocess.run(
            ["ps", "-o", "etimes=", "-p", ",".join(pids)],
            capture_output=True, text=True, timeout=3,
        )
    except (OSError, subprocess.SubprocessError):
        return 0
    values = [int(item) for item in ps.stdout.split() if item.strip().isdigit()]
    return min(values) if values else 0


def bar(fraction: float, width: int = 32) -> str:
    fraction = max(0.0, min(1.0, fraction))
    filled = int(round(fraction * width))
    return "█" * filled + "░" * (width - filled)


def load(room: Path) -> dict:
    state = read_json(room / "state.json", {}) or {}
    heartbeat = read_json(room / "runner.heartbeat.json", {}) or {}
    round_no = state.get("round", 0) + 1
    submissions = room / "rounds" / f"{round_no:04d}" / "submissions"
    inbox = room / "rounds" / f"{round_no:04d}" / "inbox"
    workers = {}
    for role in WORKERS:
        agent = AGENT_FOR_ROLE[role]
        submitted = (submissions / f"{role}.json").is_file()
        elapsed = process_elapsed(agent)
        out_file = inbox / f"{role}.out.md"
        size = out_file.stat().st_size if out_file.is_file() else 0
        if submitted:
            status = "submitted"
        elif elapsed is not None:
            status = "running"
        else:
            status = "waiting"
        workers[role] = {"agent": agent, "status": status, "elapsed": elapsed, "bytes": size}

    king_elapsed = process_elapsed("general")
    verdict_path = room / "rounds" / f"{round_no:04d}" / "verdict.json"
    king_status = "done" if verdict_path.is_file() else ("running" if king_elapsed is not None else "waiting")

    rounds = []
    for path in sorted((room / "rounds").glob("*/verdict.json")):
        verdict = read_json(path, {}) or {}
        rounds.append({
            "round": int(path.parent.name),
            "verdict": verdict.get("verdict", "?"),
            "attacks": len(verdict.get("attacks", [])),
            "difficulty": verdict.get("difficulty_after", 0.0),
        })
    rounds = rounds[-8:]

    log_path = room / "runner.log"
    log_lines = []
    if log_path.is_file():
        try:
            log_lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-6:]
        except OSError:
            pass

    pid = heartbeat.get("pid")
    alive = bool(pid) and Path(f"/proc/{pid}").exists()
    ages = [iso_age(heartbeat.get("at")), mtime_age(room / "state.json"), mtime_age(room / "runner.log")]
    ages += [mtime_age(path) for path in inbox.glob("*.out.md")] if inbox.is_dir() else []
    activity = [age for age in ages if age is not None]
    return {
        "state": state,
        "heartbeat": heartbeat,
        "round": round_no,
        "workers": workers,
        "king": {"status": king_status, "elapsed": king_elapsed},
        "rounds": rounds,
        "log": log_lines,
        "pid": pid,
        "alive": alive,
        "heartbeat_age": min(activity) if activity else None,
    }


def render(data: dict, use_color: bool = True) -> str:
    state = data["state"]
    milli = state.get("difficulty_milli", 0)
    percent = milli / 10.0
    lines = []
    width = 68
    lines.append("┌─ LORD LOOP " + "─" * (width - 12) + "┐")
    lines.append(f"│ run     {state.get('run_id', '?')}")
    lines.append(f"│ round   {data['round']} / 1000")
    lines.append(f"│ level   [{bar(percent / 100)}] {percent:5.1f}%   phase={state.get('phase')}")
    runner = color(f"alive pid {data['pid']}", GREEN, use_color) if data["alive"] else color("DEAD", RED, use_color)
    lines.append(f"│ runner  {runner}   last activity {human_age(data['heartbeat_age'])} ago")
    lines.append("├─ WORKERS " + "─" * (width - 10))
    for role in WORKERS:
        item = data["workers"][role]
        if item["status"] == "submitted":
            status = color("SUBMITTED", GREEN, use_color)
        elif item["status"] == "running":
            status = color(f"RUNNING {human_age(item['elapsed'])}", YELLOW, use_color)
        else:
            status = color("waiting", DIM, use_color)
        lines.append(f"│ {role:<8} {item['agent']:<26} {status:<28} {item['bytes']:>7} B")
    lines.append("├─ KING " + "─" * (width - 7))
    king = data["king"]
    king_text = color(f"RUNNING {human_age(king['elapsed'])}", YELLOW, use_color) if king["status"] == "running" else king["status"]
    lines.append(f"│ {king_text}")
    last = state.get("last_verdict") or {}
    if last:
        lines.append(f"│ last: round {last.get('round')} {last.get('verdict')} -> {last.get('difficulty_after', 0) * 100:.1f}%")
    if data["rounds"]:
        timeline = "  ".join(f"r{item['round']}:{item['difficulty'] * 100:.1f}%" for item in data["rounds"])
        lines.append(f"│ {timeline}")
    lines.append("├─ LOG " + "─" * (width - 6))
    for line in data["log"]:
        text = line
        if len(text) > width + 2:
            text = text[: width - 1] + "…"
        lines.append(f"│ {text}")
    lines.append("└" + "─" * (width + 1) + "┘")
    return "\n".join(lines)


def render_html(data: dict) -> str:
    state = data["state"]
    percent = state.get("difficulty_milli", 0) / 10.0
    rows = []
    for role in WORKERS:
        item = data["workers"][role]
        rows.append(
            f"<tr><td>{html.escape(role)}</td><td>{html.escape(item['agent'])}</td>"
            f"<td class='{item['status']}'>{html.escape(item['status'])}"
            f"{' ' + human_age(item['elapsed']) if item['status'] == 'running' else ''}</td>"
            f"<td>{item['bytes']}</td></tr>"
        )
    last = state.get("last_verdict") or {}
    log = "\n".join(html.escape(line) for line in data["log"])
    return f"""<!doctype html>
<meta charset="utf-8">
<meta http-equiv="refresh" content="2">
<title>Lord loop {html.escape(state.get('run_id', ''))}</title>
<style>
body {{ background:#0b0f14; color:#d7e0ea; font:14px/1.5 ui-monospace,monospace; padding:24px; }}
h1 {{ font-size:18px; margin:0 0 4px; }}
.bar {{ background:#1b2430; height:18px; border-radius:9px; overflow:hidden; margin:10px 0 18px; }}
.fill {{ background:linear-gradient(90deg,#2f81f7,#3fb950); height:100%; width:{percent:.1f}%; }}
table {{ border-collapse:collapse; width:100%; margin:12px 0; }}
td,th {{ border-bottom:1px solid #1f2a37; padding:6px 8px; text-align:left; }}
.submitted {{ color:#3fb950; }} .running {{ color:#d29922; }} .waiting {{ color:#6e7681; }}
pre {{ background:#111820; padding:12px; overflow:auto; border-radius:8px; }}
.muted {{ color:#6e7681; }}
</style>
<h1>LORD LOOP — {html.escape(state.get('run_id', ''))}</h1>
<div class="muted">round {data['round']} / 1000 · phase {html.escape(str(state.get('phase')))} · runner {'alive' if data['alive'] else 'DEAD'} · last activity {human_age(data['heartbeat_age'])} ago</div>
<div class="bar"><div class="fill"></div></div>
<div><b>{percent:.1f}%</b> difficulty</div>
<table><tr><th>worker</th><th>agent</th><th>status</th><th>bytes</th></tr>{''.join(rows)}</table>
<div><b>king</b>: {html.escape(data['king']['status'])}{' ' + human_age(data['king']['elapsed']) if data['king']['status'] == 'running' else ''}</div>
<div><b>last verdict</b>: {html.escape(str(last.get('verdict', '-')))} → {last.get('difficulty_after', 0) * 100:.1f}%</div>
<h3>log</h3><pre>{log}</pre>
"""


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Live dashboard for the lord loop.")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--room-root", default=str(ROOT))
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--no-color", action="store_true")
    parser.add_argument("--html", help="write a self-refreshing HTML dashboard to this path")
    args = parser.parse_args(argv)

    room = Path(args.room_root) / args.run_id
    if not (room / "state.json").is_file():
        raise SystemExit(f"room not found: {room}")
    use_color = not args.no_color and sys.stdout.isatty()

    while True:
        data = load(room)
        frame = render(data, use_color)
        if args.html:
            Path(args.html).write_text(render_html(data), encoding="utf-8")
        if args.once:
            print(frame)
            return 0
        print("\033[H\033[2J" + frame, flush=True)
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
