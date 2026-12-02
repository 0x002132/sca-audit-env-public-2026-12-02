#!/usr/bin/env python3
"""Autonomous driver for the 6-agent lord loop (5 workers + king).

This process never asks whether to continue. It exits only when the room
reaches difficulty 100% (or when a human sends SIGINT/SIGTERM). Missing
submissions, failed model calls and invalid verdicts are retried; the round is
blocked and resumed, never skipped and never silently stopped.

Round pipeline:
    prompts -> 5 workers -> 5 submissions -> king -> verdict -> +0.1% -> repeat

Usage:
    python scripts/lord_runner.py --run-id real6-20261025-1
    python scripts/lord_runner.py --run-id test --dry-run --max-rounds 5
"""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lord_loop import (  # noqa: E402
    LORD,
    WORKERS,
    Room,
    difficulty,
    profile,
    read_json,
    write_json,
)

DEFAULT_MODEL = "opencode/deepseek-v4.1-flash-free"
DEFAULT_ADAPTER = 'opencode run --agent {agent} --model {model} "$(cat {prompt})" > {out} 2>&1'
AGENT_FOR_ROLE = {
    "recon": "audit-deepseek",
    "analyst": "audit-deepseek-2",
    "red": "audit-minimax",
    "blue": "audit-minimax-2",
    "judge": "audit-minimax-openrouter",
    "king": "general",
}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Runner:
    def __init__(self, args):
        self.args = args
        self.room = Room(args.run_id, Path(args.room_root))
        self.log_path = self.room.root / "runner.log"
        self.heartbeat_path = self.room.root / "runner.heartbeat.json"
        self.pid_path = self.room.root / "runner.pid"

    # ---- infrastructure ------------------------------------------------
    def log(self, message: str) -> None:
        line = f"[{now()}] {message}"
        print(line, flush=True)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    def heartbeat(self, state: dict, note: str) -> None:
        write_json(self.heartbeat_path, {
            "pid": os.getpid(),
            "at": now(),
            "round": state.get("round", 0),
            "difficulty": difficulty(state.get("difficulty_milli", 0)),
            "phase": state.get("phase"),
            "note": note,
        })

    def acquire_pid(self) -> None:
        if self.pid_path.is_file():
            try:
                other = int(self.pid_path.read_text().strip())
            except ValueError:
                other = 0
            if other and other != os.getpid() and Path(f"/proc/{other}").exists():
                raise SystemExit(f"another runner is alive for this room: pid {other}")
        self.pid_path.write_text(str(os.getpid()), encoding="utf-8")

    def release_pid(self) -> None:
        try:
            if self.pid_path.is_file() and self.pid_path.read_text().strip() == str(os.getpid()):
                self.pid_path.unlink()
        except OSError:
            pass

    # ---- prompts -------------------------------------------------------
    def worker_prompt(self, role: str) -> str:
        state = self.room.load()
        number = state["round"] + 1
        prof = profile(state["difficulty_milli"])
        last = state.get("last_verdict") or {}
        attacks = [item for item in last.get("attacks", []) if item.get("target") == role]
        return (
            f"You are {role.upper()}, worker {WORKERS.index(role) + 1}/5 in a 6-agent lord loop.\n"
            f"Round {number}. Difficulty {prof['percent']}% ({prof['review_depth']}).\n"
            f"Goal: {state['goal']}\n"
            f"Target: {state['target']}\n"
            f"Constraints this round: evidence checks per claim >= {prof['evidence_checks_per_claim']}, "
            f"required tests >= {prof['required_tests']}, adversarial cases >= {prof['adversarial_cases']}, "
            f"pass threshold {prof['pass_threshold']}.\n"
            f"King attacks against you from the last round: {json.dumps(attacks, ensure_ascii=False)}\n"
            "Deliver your strongest evidence-backed submission for this round. "
            "Never claim a fetch, execution, or measurement you did not perform. "
            "Mark every synthetic record explicitly. Output only the submission content."
        )

    def king_prompt(self, number: int) -> str:
        state = self.room.load()
        prof = profile(state["difficulty_milli"])
        last = state.get("last_verdict") or {}
        blocks = []
        for role in WORKERS:
            path = self.room.submission_path(number, role)
            content = path.read_text(encoding="utf-8") if path.is_file() else "(missing)"
            if len(content) > 6000:
                content = content[:6000] + "\n[truncated]"
            blocks.append(f"### {role}\n{content}")
        return (
            f"You are the KING, the 6th agent. Round {number}. Difficulty {prof['percent']}%.\n"
            f"Goal: {state['goal']}\n"
            f"Previous king verdict: {json.dumps(last, ensure_ascii=False)[:2000]}\n"
            "Judge the five submissions below. Attack the weakest evidence and demand the next 0.1% increase.\n\n"
            + "\n\n".join(blocks)
            + "\n\nOutput ONLY valid JSON with keys: verdict (insufficient|regression|breakthrough), "
            "scores {recon,analyst,red,blue,judge} in [0,1], attacks [{target,attack,required_fix}] with at least 3, "
            "global_attacks [string], raise_required true, next_focus [string], "
            f"difficulty_after_milli {number}. No markdown fences, no prose."
        )

    # ---- model calls ---------------------------------------------------
    def call_model(self, role: str, prompt: str, out_path: Path) -> str:
        if self.args.dry_run:
            return self.dry_output(role)
        agent = AGENT_FOR_ROLE[role]
        prompt_file = out_path.with_suffix(".prompt.txt")
        prompt_file.parent.mkdir(parents=True, exist_ok=True)
        prompt_file.write_text(prompt, encoding="utf-8")
        cmd = self.args.adapter.format(
            agent=agent,
            model=self.args.model,
            prompt=str(prompt_file),
            out=str(out_path),
            role=role,
        )
        self.log(f"invoke {role} via {agent}")
        try:
            result = subprocess.run(
                ["bash", "-lc", cmd],
                capture_output=True,
                text=True,
                timeout=self.args.timeout,
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"{role} timed out after {self.args.timeout}s")
        output = ""
        if out_path.is_file():
            output = out_path.read_text(encoding="utf-8", errors="replace")
        if not output.strip():
            output = (result.stdout or "") + (result.stderr or "")
        if result.returncode != 0 and not output.strip():
            raise RuntimeError(f"{role} exit {result.returncode}: {result.stderr[-400:]}")
        return strip_ansi(output)

    def dry_output(self, role: str) -> str:
        state = self.room.load()
        number = state["round"] + 1
        if role == "king":
            return json.dumps({
                "verdict": "insufficient",
                "scores": {worker: round(0.30 + 0.01 * number, 4) for worker in WORKERS},
                "attacks": [
                    {"target": "recon", "attack": f"dry round {number}: map incomplete", "required_fix": "add flow edge"},
                    {"target": "analyst", "attack": f"dry round {number}: claim untested", "required_fix": "attach falsifier"},
                    {"target": "red", "attack": f"dry round {number}: no negative control", "required_fix": "add control"},
                ],
                "global_attacks": [f"dry round {number}: synthetic data only"],
                "raise_required": True,
                "next_focus": ["real intake", "license allowlist"],
                "difficulty_after_milli": number,
            })
        return (
            f"# {role.upper()} dry round {number}\n"
            f"- difficulty: {profile(state['difficulty_milli'])['percent']}%\n"
            f"- status: synthetic dry-run output\n"
            f"- claim: placeholder with provenance none\n"
            f"- synthetic: true\n"
        )

    # ---- round steps ---------------------------------------------------
    def run_workers(self) -> None:
        state = self.room.load()
        number = state["round"] + 1
        missing = [worker for worker in WORKERS if worker not in state["submissions"]]
        if not missing:
            return
        inbox = self.room.round_dir(number) / "inbox"
        inbox.mkdir(parents=True, exist_ok=True)

        def task(role):
            prompt_path = inbox / f"{role}.md"
            prompt_path.write_text(self.worker_prompt(role), encoding="utf-8")
            out_path = inbox / f"{role}.out.md"
            content = self.call_model(role, prompt_path.read_text(encoding="utf-8"), out_path)
            if not content.strip():
                raise RuntimeError(f"{role} returned empty output")
            return role, content

        failures = []
        with ThreadPoolExecutor(max_workers=min(5, len(missing))) as pool:
            futures = {pool.submit(task, role): role for role in missing}
            for future in as_completed(futures):
                role = futures[future]
                try:
                    role, content = future.result()
                    self.room.submit(role, content)
                    self.log(f"submitted {role} round {number} ({len(content)} chars)")
                except Exception as error:  # noqa: BLE001
                    failures.append(f"{role}: {error}")
                    self.log(f"worker failure {role}: {error}")
        if failures:
            raise RuntimeError("; ".join(failures))

    def run_king(self) -> None:
        state = self.room.load()
        number = state["round"] + 1
        if self.room.verdict_path(number).is_file():
            return
        inbox = self.room.round_dir(number) / "inbox"
        inbox.mkdir(parents=True, exist_ok=True)
        prompt_path = inbox / "king.md"
        out_path = inbox / "king.out.txt"
        prompt_path.write_text(self.king_prompt(number), encoding="utf-8")

        last_error = ""
        for attempt in range(1, self.args.retries + 1):
            prompt = prompt_path.read_text(encoding="utf-8")
            if last_error:
                prompt += f"\n\nYour previous output was invalid: {last_error}. Return only the JSON object."
            prompt_path.write_text(prompt, encoding="utf-8")
            raw = self.call_model("king", prompt, out_path)
            try:
                verdict = extract_json(raw)
                self.room.lord(verdict)
                self.log(f"king verdict round {number}: {verdict.get('verdict')} difficulty_after={verdict.get('difficulty_after')}")
                return
            except (ValueError, SystemExit) as error:
                last_error = str(error)[:500]
                self.log(f"king verdict rejected (attempt {attempt}): {last_error}")
                time.sleep(min(self.args.retry_delay * attempt, 30))
        raise RuntimeError(f"king failed {self.args.retries} times: {last_error}")

    # ---- main loop -----------------------------------------------------
    def run(self) -> int:
        self.acquire_pid()
        self.log(f"runner start pid={os.getpid()} room={self.room.root} dry_run={self.args.dry_run}")
        rounds_done = 0
        try:
            while True:
                state = self.room.load()
                self.heartbeat(state, "loop")
                if state["phase"] == "complete":
                    self.log("COMPLETE at 100%; exiting")
                    return 0
                if state["phase"] == "blocked":
                    self.log(f"resume blocked round: {state.get('blocked_reason')}")
                    self.room.resume()
                    state = self.room.load()
                try:
                    self.run_workers()
                    self.run_king()
                    result = self.room.check()
                    if not result["ok"]:
                        raise RuntimeError("check failed: " + "; ".join(result["errors"]))
                    rounds_done += 1
                    state = self.room.load()
                    self.heartbeat(state, "round-done")
                    self.log(
                        f"round {state['round']} done, difficulty {difficulty(state['difficulty_milli']) * 100:.1f}%"
                    )
                    if self.args.max_rounds and rounds_done >= self.args.max_rounds:
                        self.log(f"max_rounds={self.args.max_rounds} reached (test mode)")
                        return 0
                except Exception as error:  # noqa: BLE001
                    reason = f"{type(error).__name__}: {error}"
                    self.log(f"round failure: {reason}")
                    state = self.room.load()
                    if state["phase"] != "blocked":
                        self.room.block(reason)
                    time.sleep(self.args.retry_delay)
        except KeyboardInterrupt:
            self.log("interrupted by SIGINT (human stop); state is resumable")
            return 130
        finally:
            self.release_pid()


def strip_ansi(text: str) -> str:
    return re.sub(r"\x1b\[[0-9;]*[a-zA-Z]", "", text)


def extract_json(text: str) -> dict:
    cleaned = strip_ansi(text).strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    if start < 0:
        raise ValueError("no JSON object in output")
    depth = 0
    in_string = False
    escape = False
    for index in range(start, len(cleaned)):
        char = cleaned[index]
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                candidate = cleaned[start:index + 1]
                try:
                    value = json.loads(candidate)
                except json.JSONDecodeError as error:
                    raise ValueError(f"invalid JSON: {error}")
                if not isinstance(value, dict):
                    raise ValueError("verdict must be a JSON object")
                return value
    raise ValueError("unterminated JSON object")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Autonomous lord-loop runner (never asks to continue).")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--room-root", default=".state/lord-loop")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--adapter", default=DEFAULT_ADAPTER)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--retry-delay", type=float, default=10.0)
    parser.add_argument("--max-rounds", type=int, default=0, help="0 = run until 100 percent")
    parser.add_argument("--dry-run", action="store_true")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return Runner(args).run()


if __name__ == "__main__":
    raise SystemExit(main())
