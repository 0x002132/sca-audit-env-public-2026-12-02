#!/usr/bin/env python3
"""Lord loop: 5 workers + 1 lord, difficulty rises 0.1% per round to 100%.

The room is an append-only, hash-chained state directory:

    .state/lord-loop/<run_id>/
        state.json
        ledger.jsonl
        rounds/0001/
            submissions/{recon,analyst,red,blue,judge}.json
            verdict.json

Rules enforced by ``check``:
  * difficulty starts at 0 and rises exactly 0.1% (1 milli-point) per round
  * every round has 5 submissions and exactly 1 lord verdict
  * the lord must attack (>= 3 attacks) and must raise the difficulty
  * the only terminal state is difficulty == 100% (1000 rounds)
  * blocked rounds do not advance; the same round is retried

Usage:
    python scripts/lord_loop.py init --run-id demo --target . --goal "..."
    python scripts/lord_loop.py status --run-id demo
    python scripts/lord_loop.py prompt --run-id demo --agent recon
    python scripts/lord_loop.py submit --run-id demo --agent recon --content "..."
    python scripts/lord_loop.py lord --run-id demo --verdict-file verdict.json
    python scripts/lord_loop.py check --run-id demo
    python scripts/lord_loop.py simulate --rounds 1000
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

WORKERS = ("recon", "analyst", "red", "blue", "judge")
LORD = "lord"
ALL_AGENTS = WORKERS + (LORD,)
STEP_MILLI = 1
MAX_MILLI = 1000
DEFAULT_ROOT = Path(".state/lord-loop")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256(value) -> str:
    return hashlib.sha256(value if isinstance(value, bytes) else canonical(value)).hexdigest()


def difficulty(milli: int) -> float:
    return round(milli / MAX_MILLI, 3)


def profile(milli: int) -> dict:
    """Map difficulty to concrete constraints the workers and lord must obey."""
    d = milli / MAX_MILLI
    return {
        "difficulty": difficulty(milli),
        "percent": round(d * 100, 1),
        "evidence_checks_per_claim": 1 + int(d * 9),
        "required_tests": 1 + int(d * 19),
        "max_context_ratio": round(1.0 - 0.5 * d, 3),
        "noise_ratio": round(0.30 * d, 3),
        "adversarial_cases": int(d * 50),
        "pass_threshold": round(0.50 + 0.50 * d, 3),
        "review_depth": "basic" if d < 0.1 else "strict" if d < 0.4 else "adversarial" if d < 0.7 else "extreme",
    }


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def write_json(path: Path, value) -> None:
    atomic_write(path, (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8"))


def read_json(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


@contextmanager
def locked(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open("a+")
    try:
        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield
    finally:
        try:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()


class Room:
    def __init__(self, run_id: str, root: Path = DEFAULT_ROOT):
        self.run_id = run_id
        self.root = root / run_id
        self.state_path = self.root / "state.json"
        self.ledger_path = self.root / "ledger.jsonl"
        self.lock_path = self.root / ".lock"

    # ---- state ---------------------------------------------------------
    def exists(self) -> bool:
        return self.state_path.is_file()

    def load(self) -> dict:
        if not self.exists():
            raise SystemExit(f"room not found: {self.root} (run init first)")
        return read_json(self.state_path)

    def save(self, state: dict) -> None:
        state["updated_at"] = utc_now()
        write_json(self.state_path, state)

    def ledger(self, state: dict, event: str, payload) -> dict:
        payload_hash = sha256(payload)
        prev = state.get("ledger_head") or "0" * 64
        seq = state.get("ledger_seq", 0) + 1
        record = {
            "seq": seq,
            "at": utc_now(),
            "event": event,
            "payload_sha256": payload_hash,
            "prev": prev,
        }
        record["hash"] = sha256({"seq": seq, "event": event, "payload": payload_hash, "prev": prev})
        with self.ledger_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        state["ledger_seq"] = seq
        state["ledger_head"] = record["hash"]
        return record

    # ---- paths ---------------------------------------------------------
    def round_dir(self, number: int) -> Path:
        return self.root / "rounds" / f"{number:04d}"

    def submission_path(self, number: int, agent: str) -> Path:
        return self.round_dir(number) / "submissions" / f"{agent}.json"

    def verdict_path(self, number: int) -> Path:
        return self.round_dir(number) / "verdict.json"

    # ---- operations ----------------------------------------------------
    def init(self, target: str, goal: str) -> dict:
        with locked(self.lock_path):
            if self.exists():
                raise SystemExit(f"room already exists: {self.root}")
            state = {
                "version": 1,
                "run_id": self.run_id,
                "created_at": utc_now(),
                "updated_at": utc_now(),
                "target": target,
                "goal": goal,
                "workers": list(WORKERS),
                "lord": LORD,
                "difficulty_milli": 0,
                "step_milli": STEP_MILLI,
                "max_milli": MAX_MILLI,
                "round": 0,
                "phase": "collecting",
                "blocked_reason": None,
                "submissions": {},
                "last_verdict": None,
                "ledger_seq": 0,
                "ledger_head": None,
            }
            self.save(state)
            self.ledger(state, "init", {"target": target, "goal": goal})
            self.save(state)
            return state

    def submit(self, agent: str, content: str, evidence_refs=None, cost=None) -> dict:
        if agent not in WORKERS:
            raise SystemExit(f"agent must be one of {', '.join(WORKERS)}")
        if not isinstance(content, str) or not content.strip():
            raise SystemExit("content must be a non-empty string")
        with locked(self.lock_path):
            state = self.load()
            if state["phase"] == "complete":
                raise SystemExit("run is complete at 100% difficulty; no further submissions")
            if state["phase"] == "blocked":
                raise SystemExit(f"run is blocked: {state['blocked_reason']}")
            number = state["round"] + 1
            if agent in state["submissions"]:
                raise SystemExit(f"{agent} already submitted for round {number}")
            payload = {
                "round": number,
                "agent": agent,
                "difficulty_milli": state["difficulty_milli"],
                "difficulty": difficulty(state["difficulty_milli"]),
                "content": content,
                "evidence_refs": list(evidence_refs or []),
                "cost": cost or {},
                "submitted_at": utc_now(),
            }
            payload["content_sha256"] = sha256(content)
            write_json(self.submission_path(number, agent), payload)
            state["submissions"][agent] = {
                "content_sha256": payload["content_sha256"],
                "path": str(self.submission_path(number, agent)),
                "at": payload["submitted_at"],
            }
            self.ledger(state, "submit", {"round": number, "agent": agent, "sha256": payload["content_sha256"]})
            self.save(state)
            return {"round": number, "agent": agent, "sha256": payload["content_sha256"], "submitted": sorted(state["submissions"])}

    def lord(self, verdict: dict) -> dict:
        with locked(self.lock_path):
            state = self.load()
            if state["phase"] == "complete":
                raise SystemExit("run is complete at 100% difficulty")
            if state["phase"] == "blocked":
                raise SystemExit(f"run is blocked: {state['blocked_reason']}")
            number = state["round"] + 1
            missing = [worker for worker in WORKERS if worker not in state["submissions"]]
            if missing:
                raise SystemExit("cannot judge before all workers submit; missing: " + ", ".join(missing))

            expected_after = number * state["step_milli"]
            if state["difficulty_milli"] != expected_after - state["step_milli"]:
                raise SystemExit("state difficulty is inconsistent with the round number")
            required = ("verdict", "scores", "attacks", "global_attacks", "raise_required", "next_focus")
            absent = [key for key in required if key not in verdict]
            if absent:
                raise SystemExit("verdict missing: " + ", ".join(absent))
            if verdict["verdict"] not in {"insufficient", "regression", "breakthrough"}:
                raise SystemExit("verdict.verdict must be insufficient|regression|breakthrough")
            scores = verdict["scores"]
            if not isinstance(scores, dict) or set(scores) != set(WORKERS):
                raise SystemExit("scores must cover exactly: " + ", ".join(WORKERS))
            for worker, score in scores.items():
                if not isinstance(score, (int, float)) or not 0 <= float(score) <= 1:
                    raise SystemExit(f"score for {worker} must be in [0,1]")
            if not isinstance(verdict["attacks"], list) or len(verdict["attacks"]) < 3:
                raise SystemExit("the lord must issue at least 3 attacks")
            for index, attack in enumerate(verdict["attacks"]):
                if not isinstance(attack, dict) or not {"target", "attack", "required_fix"} <= set(attack):
                    raise SystemExit(f"attack[{index}] needs target, attack, required_fix")
                if not str(attack["attack"]).strip() or not str(attack["required_fix"]).strip():
                    raise SystemExit(f"attack[{index}] must be substantive")
            if verdict["raise_required"] is not True:
                raise SystemExit("the lord must raise difficulty every round (raise_required=true)")
            if not isinstance(verdict["next_focus"], list) or not verdict["next_focus"]:
                raise SystemExit("next_focus must be a non-empty list")

            after = expected_after
            if "difficulty_after_milli" in verdict and int(verdict["difficulty_after_milli"]) != after:
                raise SystemExit(f"difficulty_after_milli must be {after}")
            verdict["difficulty_before_milli"] = after - state["step_milli"]
            verdict["difficulty_after_milli"] = after
            verdict["difficulty_before"] = difficulty(after - state["step_milli"])
            verdict["difficulty_after"] = difficulty(after)
            verdict["round"] = number
            verdict["judged_at"] = utc_now()
            verdict["verdict_sha256"] = sha256({key: value for key, value in verdict.items() if key != "verdict_sha256"})

            write_json(self.verdict_path(number), verdict)
            state["last_verdict"] = {
                "round": number,
                "verdict": verdict["verdict"],
                "difficulty_after": verdict["difficulty_after"],
                "sha256": verdict["verdict_sha256"],
            }
            state["difficulty_milli"] = after
            state["round"] = number
            state["submissions"] = {}
            state["phase"] = "complete" if after >= state["max_milli"] else "collecting"
            self.ledger(
                state,
                "lord",
                {
                    "round": number,
                    "verdict": verdict["verdict"],
                    "difficulty_after": verdict["difficulty_after"],
                    "attacks": len(verdict["attacks"]),
                },
            )
            self.save(state)
            return {
                "round": number,
                "difficulty_after": verdict["difficulty_after"],
                "percent": round(verdict["difficulty_after"] * 100, 1),
                "phase": state["phase"],
                "next_round": None if state["phase"] == "complete" else number + 1,
            }

    def block(self, reason: str) -> dict:
        with locked(self.lock_path):
            state = self.load()
            if not reason.strip():
                raise SystemExit("blocked reason must be non-empty")
            state["phase"] = "blocked"
            state["blocked_reason"] = reason
            self.ledger(state, "block", {"round": state["round"] + 1, "reason": reason})
            self.save(state)
            return {"round": state["round"] + 1, "phase": "blocked", "reason": reason}

    def resume(self) -> dict:
        with locked(self.lock_path):
            state = self.load()
            if state["phase"] != "blocked":
                raise SystemExit("run is not blocked")
            state["phase"] = "collecting"
            state["blocked_reason"] = None
            self.ledger(state, "resume", {"round": state["round"] + 1})
            self.save(state)
            return {"round": state["round"] + 1, "phase": "collecting"}

    def prompt(self, agent: str) -> dict:
        state = self.load()
        if agent == "king":
            agent = LORD
        if agent not in ALL_AGENTS:
            raise SystemExit(f"agent must be one of {', '.join(ALL_AGENTS)} (king is an alias for lord)")
        number = state["round"] + 1
        prof = profile(state["difficulty_milli"])
        previous = state.get("last_verdict") or {}
        attacks = previous.get("attacks", [])
        return {
            "run_id": self.run_id,
            "round": number,
            "agent": agent,
            "difficulty": prof,
            "goal": state["goal"],
            "target": state["target"],
            "last_attacks": attacks,
            "instruction": (
                "You are the LORD. Judge every worker submission, attack the weakest evidence, "
                "and demand the next 0.1% difficulty increase. Never approve a stop before 100%."
                if agent == LORD
                else "Deliver your strongest evidence-backed work at this difficulty. "
                "A claim without a target ref or an executed artifact is rejected."
            ),
            "submit_command": (
                f"python scripts/lord_loop.py lord --run-id {self.run_id} --verdict-file <verdict.json>"
                if agent == LORD
                else f"python scripts/lord_loop.py submit --run-id {self.run_id} --agent {agent} --content-file <file>"
            ),
        }

    def check(self, stall_seconds: int = 900) -> dict:
        state = self.load()
        errors = []
        warnings = []
        if state["phase"] == "collecting" and stall_seconds > 0:
            try:
                updated = datetime.fromisoformat(state["updated_at"])
                age = (datetime.now(timezone.utc) - updated).total_seconds()
                if age > stall_seconds:
                    errors.append(
                        f"loop stalled: no progress for {int(age)}s (limit {stall_seconds}s); "
                        "start scripts/lord_runner.py instead of waiting"
                    )
            except (TypeError, ValueError):
                warnings.append("could not evaluate stall age")

        if state["step_milli"] != STEP_MILLI:
            errors.append("step_milli must be 1 (0.1%)")
        if state["max_milli"] != MAX_MILLI:
            errors.append("max_milli must be 1000 (100%)")
        if not 0 <= state["difficulty_milli"] <= MAX_MILLI:
            errors.append("difficulty out of range")
        completed = state["round"]
        if state["phase"] != "blocked" and state["difficulty_milli"] != completed * STEP_MILLI:
            errors.append("difficulty does not match completed rounds")
        if state["phase"] == "complete" and state["difficulty_milli"] != MAX_MILLI:
            errors.append("terminal state reached before 100%")

        total_rounds = completed + (0 if state["phase"] == "complete" else 1)
        for number in range(1, total_rounds + 1):
            round_dir = self.round_dir(number)
            if not round_dir.is_dir():
                if number == completed + 1 and state["phase"] == "collecting":
                    warnings.append(f"round {number}: not started yet")
                    continue
                errors.append(f"round {number}: directory missing")
                continue
            for worker in WORKERS:
                if not self.submission_path(number, worker).is_file():
                    if number == completed + 1 and state["phase"] == "collecting":
                        warnings.append(f"round {number}: {worker} not submitted yet")
                    else:
                        errors.append(f"round {number}: missing submission {worker}")
            verdict_path = self.verdict_path(number)
            if number <= completed:
                if not verdict_path.is_file():
                    errors.append(f"round {number}: missing lord verdict")
                else:
                    verdict = read_json(verdict_path)
                    if verdict.get("difficulty_after_milli") != number * STEP_MILLI:
                        errors.append(f"round {number}: verdict difficulty mismatch")
                    if len(verdict.get("attacks", [])) < 3:
                        errors.append(f"round {number}: lord issued fewer than 3 attacks")
                    if verdict.get("raise_required") is not True:
                        errors.append(f"round {number}: lord did not raise difficulty")

        # ledger hash chain
        if self.ledger_path.is_file():
            prev = "0" * 64
            seq = 0
            for line in self.ledger_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                record = json.loads(line)
                seq += 1
                if record.get("seq") != seq:
                    errors.append(f"ledger sequence broken at {seq}")
                if record.get("prev") != prev:
                    errors.append(f"ledger prev-hash broken at {seq}")
                expected = sha256(
                    {
                        "seq": record.get("seq"),
                        "event": record.get("event"),
                        "payload": record.get("payload_sha256"),
                        "prev": record.get("prev"),
                    }
                )
                if record.get("hash") != expected:
                    errors.append(f"ledger hash invalid at {seq}")
                prev = record.get("hash")
            if state.get("ledger_head") != prev:
                errors.append("ledger head does not match state")
        else:
            warnings.append("ledger missing")

        return {
            "run_id": self.run_id,
            "round": completed,
            "difficulty": difficulty(state["difficulty_milli"]),
            "percent": round(difficulty(state["difficulty_milli"]) * 100, 1),
            "phase": state["phase"],
            "ok": not errors,
            "errors": errors,
            "warnings": warnings,
            "next_action": (
                "complete" if state["phase"] == "complete" else
                "resume" if state["phase"] == "blocked" else
                f"collect round {completed + 1}"
            ),
        }


def cmd_init(args) -> int:
    room = Room(args.run_id, Path(args.room_root))
    state = room.init(args.target, args.goal)
    print(json.dumps({"run_id": state["run_id"], "room": str(room.root), "difficulty": 0.0, "phase": state["phase"]}, indent=2))
    return 0


def cmd_status(args) -> int:
    room = Room(args.run_id, Path(args.room_root))
    state = room.load()
    print(json.dumps({
        "run_id": state["run_id"],
        "round": state["round"],
        "difficulty": difficulty(state["difficulty_milli"]),
        "percent": round(difficulty(state["difficulty_milli"]) * 100, 1),
        "phase": state["phase"],
        "submitted": sorted(state["submissions"]),
        "missing": [worker for worker in WORKERS if worker not in state["submissions"]],
        "blocked_reason": state["blocked_reason"],
        "room": str(room.root),
    }, indent=2))
    return 0


def cmd_prompt(args) -> int:
    room = Room(args.run_id, Path(args.room_root))
    print(json.dumps(room.prompt(args.agent), indent=2, ensure_ascii=False))
    return 0


def read_content(args) -> str:
    if args.content_file:
        return Path(args.content_file).read_text(encoding="utf-8")
    if args.content is not None:
        return args.content
    if not sys.stdin.isatty():
        return sys.stdin.read()
    raise SystemExit("provide --content or --content-file or pipe stdin")


def cmd_submit(args) -> int:
    room = Room(args.run_id, Path(args.room_root))
    content = read_content(args)
    refs = [item for item in (args.evidence_ref or []) if item]
    print(json.dumps(room.submit(args.agent, content, refs), indent=2))
    return 0


def cmd_lord(args) -> int:
    room = Room(args.run_id, Path(args.room_root))
    if args.verdict_file:
        verdict = read_json(Path(args.verdict_file))
    else:
        verdict = json.loads(sys.stdin.read())
    print(json.dumps(room.lord(verdict), indent=2))
    return 0


def cmd_check(args) -> int:
    room = Room(args.run_id, Path(args.room_root))
    result = room.check(stall_seconds=args.stall_seconds)
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


def _synthetic_submission(round_number: int, agent: str, milli: int) -> str:
    return (
        f"round={round_number} agent={agent} difficulty={difficulty(milli)} "
        f"target_refs=contracts/Example.sol:{round_number % 97 + 1} "
        f"tests=forge test --match-test test_round_{round_number} (exit 0) "
        f"claim=invariant holds under {profile(milli)['adversarial_cases']} adversarial cases"
    )


def cmd_simulate(args) -> int:
    root = Path(args.room_root)
    run_id = args.run_id or f"sim-{int(time.time())}-{secrets.token_hex(3)}"
    room = Room(run_id, root)
    room.init(args.target, args.goal)
    for number in range(1, args.rounds + 1):
        milli_before = (number - 1) * STEP_MILLI
        for worker in WORKERS:
            room.submit(worker, _synthetic_submission(number, worker, milli_before))
        before = room.load()
        verdict = {
            "verdict": "insufficient",
            "scores": {worker: round(0.40 + 0.0005 * number, 4) for worker in WORKERS},
            "attacks": [
                {"target": "recon", "attack": f"round {number}: map misses a mutable surface", "required_fix": "add the edge and re-hash the map"},
                {"target": "analyst", "attack": f"round {number}: claim lacks a discriminating test", "required_fix": "attach the falsifier"},
                {"target": "red", "attack": f"round {number}: PoC could pass on the fixed build", "required_fix": "add the negative control"},
            ],
            "global_attacks": [f"round {number}: evidence depth below the new difficulty"],
            "raise_required": True,
            "next_focus": ["increase adversarial cases", "tighten evidence"],
            "difficulty_after_milli": number * STEP_MILLI,
        }
        if before["difficulty_milli"] != milli_before:
            raise SystemExit("simulation drifted")
        room.lord(verdict)
        if args.verbose and (number % 100 == 0 or number == args.rounds):
            state = room.load()
            print(f"round {number:04d}  difficulty {difficulty(state['difficulty_milli'])*100:6.1f}%  phase={state['phase']}", flush=True)
    result = room.check()
    print(json.dumps({"run_id": room.run_id, "room": str(room.root), "rounds": room.load()["round"], "check": result}, indent=2))
    return 0 if result["ok"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Lord loop: 5 workers + 1 lord, 0.1% per round to 100%.")
    parser.add_argument("--room-root", default=str(DEFAULT_ROOT), help="room root (default: .state/lord-loop)")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init")
    init.add_argument("--run-id", required=True)
    init.add_argument("--target", required=True)
    init.add_argument("--goal", required=True)
    init.set_defaults(func=cmd_init)

    status = sub.add_parser("status")
    status.add_argument("--run-id", required=True)
    status.set_defaults(func=cmd_status)

    prompt = sub.add_parser("prompt")
    prompt.add_argument("--run-id", required=True)
    prompt.add_argument("--agent", required=True, choices=list(ALL_AGENTS) + ["king"])
    prompt.set_defaults(func=cmd_prompt)

    submit = sub.add_parser("submit")
    submit.add_argument("--run-id", required=True)
    submit.add_argument("--agent", required=True, choices=list(WORKERS))
    submit.add_argument("--content")
    submit.add_argument("--content-file")
    submit.add_argument("--evidence-ref", action="append")
    submit.set_defaults(func=cmd_submit)

    lord = sub.add_parser("lord")
    lord.add_argument("--run-id", required=True)
    lord.add_argument("--verdict-file")
    lord.set_defaults(func=cmd_lord)

    check = sub.add_parser("check")
    check.add_argument("--run-id", required=True)
    check.add_argument("--stall-seconds", type=int, default=900, help="0 disables the stall check")
    check.set_defaults(func=cmd_check)

    simulate = sub.add_parser("simulate")
    simulate.add_argument("--rounds", type=int, default=1000)
    simulate.add_argument("--run-id")
    simulate.add_argument("--target", default=".")
    simulate.add_argument("--goal", default="lord-loop simulation")
    simulate.add_argument("--verbose", action="store_true")
    simulate.set_defaults(func=cmd_simulate)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
