#!/usr/bin/env python3
"""One control call for an audit run: gate, loop objective, skill plan.

Prints a single compact JSON line (decision, objective, gate exit, skill state) so
the agent never has to read `COVERAGE.tsv`, `LOOP.jsonl` or a full gate dump to know
where the audit stands. Every step's complete stdout/stderr goes to
`.state/ctl/<run>-<ts>.log`, which stays inside the workspace and is what
context-mode indexes; only the summary enters the context window.

Exit 0 only when every control passes. A run with zero converted claims fails the
gate by design (`eval.py --close`), so `pass: false` here is the correct signal to
keep auditing, not a broken tool.
"""
import argparse
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT / ".state" / "ctl"
PY = sys.executable


def newest_run() -> Path | None:
    runs = [p.parent for p in sorted((ROOT / "audits").glob("*/COVERAGE.tsv"))]
    return runs[-1] if runs else None


def call(name: str, argv: list[str], log: list[str]) -> dict:
    proc = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True)
    log.append(f"$ {' '.join(argv)}\nexit={proc.returncode}\n{proc.stdout}{proc.stderr}\n")
    fail = ""
    for line in proc.stdout.splitlines():
        if line.strip().startswith(("FAIL", "ERROR", "fail:", "missing:", "stale:")):
            fail = line.strip()
            break
    return {"name": name, "exit": proc.returncode, "fail": fail, "stdout": proc.stdout}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", help="run directory (default: newest audits/*/COVERAGE.tsv)")
    parser.add_argument("--full", action="store_true", help="print every check, not the summary")
    parser.add_argument("--skip-global", action="store_true", help="skip corpus and skill-sync checks")
    args = parser.parse_args()

    run = Path(args.run) if args.run else newest_run()
    if run is None:
        print(json.dumps({"pass": False, "why": "no run with COVERAGE.tsv under audits/"}))
        return 1
    run = run if run.is_absolute() else ROOT / run

    log: list[str] = []
    checks = [
        call("gate", [PY, str(run / "eval.py"), "--rows", str(run / "COVERAGE.tsv"), "--close"], log),
        call("loop", [PY, str(ROOT / "scripts" / "loop_next.py"), "--run", str(run)], log),
        call("skills", [PY, str(ROOT / "scripts" / "skill_compose.py"), "--run", str(run), "--check"], log),
    ]
    if not args.skip_global:
        checks += [
            call("corpus", [PY, str(ROOT / "scripts" / "critical_skills.py"), "--check"], log),
            call("sync", [PY, str(ROOT / "scripts" / "skills_sync.py"), "--check"], log),
        ]

    parsed: dict[str, dict] = {}
    for check in checks:
        text = check["stdout"]
        start = text.find("{")
        if start >= 0:
            try:
                parsed[check["name"]] = json.JSONDecoder().raw_decode(text[start:])[0]
            except json.JSONDecodeError:
                pass

    gate = parsed.get("gate", {})
    loop = parsed.get("loop", {})
    coverage = loop.get("coverage", {})
    summary = {
        "run": os.path.relpath(run, ROOT),
        "pass": all(check["exit"] == 0 for check in checks),
        "gate": gate.get("rows_valid", 0) if gate else None,
        "claims": gate.get("claims") if gate else None,
        "untouched": len(coverage.get("untouched") or []),
        "files_unopened": len(coverage.get("coverage_gaps") or []),
        "decision": loop.get("decision"),
        "objective": loop.get("next_objective"),
    }

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
    path = LOG_DIR / f"{run.name}-{stamp}.log"
    path.write_text("\n".join(log), encoding="utf-8")
    summary["log"] = os.path.relpath(path, ROOT)

    if args.full:
        summary["checks"] = [{"name": c["name"], "exit": c["exit"], "fail": c["fail"]} for c in checks]
        print(json.dumps(summary, indent=1))
    else:
        print(json.dumps(summary, separators=(",", ":")))
    return 0 if summary["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
