#!/usr/bin/env python3
"""harness_doctor — the missing door: the environment assesses and improves itself.

Why this exists: every gate in this workspace is a filter on audit output (rule 22);
none of them measures the harness, so defects in the plugins themselves were only
found when an operator asked. This script runs the environment's own checks, scores
them, and emits the single next improvement action with a concrete patch — so the
answer to "what is broken in my own tools" is a command, not a memory.

Checks (each with the command whose exit code is the verdict):
  selftest     node plugins/selftest.mjs        — every registered tool loads and runs
  agents_audit scripts/agents_audit.py          — AGENTS.md names files that exist
  rule_cover   scripts/rule_coverage.py         — every --check gate is named by a rule
  skill_lint   scripts/skill_frontmatter.py     — skill frontmatter parses
  drift        inline                           — one implementation per guard (no JS copy)
  gaps         env/ENV-DIRECTION.md             — open H-rows with tickets

usage: harness_doctor.py [--json]
exit 0 when every check passes; exit 1 with the improvement queue otherwise.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd, timeout=120):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout or "")[-600:]


def check_drift():
    """A guard implemented twice is a guard that will drift; find JS re-implementations."""
    hits = []
    for js in list((ROOT / "plugins").rglob("*.mjs")) + list((ROOT / "plugins").rglob("*.js")):
        if "node_modules" in str(js):
            continue
        src = js.read_text(errors="replace")
        if "runScript(" in src or "spawnSync" in src:
            continue  # delegating copy is fine
        for name in ("REVERT = /", "HEDGE = /", "by.get(String(f).split", "tercover"):
            if name in src:
                hits.append(f"{js.relative_to(ROOT)}: re-implements guard logic ({name.strip()})")
    return hits


def gap_rows():
    p = ROOT / "env" / "ENV-DIRECTION.md"
    if not p.exists():
        return []
    out = []
    for line in p.read_text(errors="replace").splitlines():
        m = re.match(r"gaps: (H\d+)\s+(.+?)(?:\s+ticket=(\S+))?$", line.strip())
        if m:
            out.append({"id": m.group(1), "text": m.group(2)[:110], "ticket": m.group(3) or "no-ticket"})
    return out


def main() -> int:
    as_json = "--json" in sys.argv
    checks = []
    code, out = run(["node", "plugins/selftest.mjs"], timeout=120)
    m = re.search(r"(\d+) tool\(s\) exercised, (\d+) failure", out)
    checks.append({"name": "selftest", "exit": code, "detail": m.group(0) if m else out[-80:].strip()})
    code, out = run([sys.executable, "scripts/agents_audit.py"])
    checks.append({"name": "agents_audit", "exit": code, "detail": out.strip().splitlines()[-1] if out.strip() else ""})
    code, out = run([sys.executable, "scripts/rule_coverage.py"])
    checks.append({"name": "rule_cover", "exit": code, "detail": out.strip().splitlines()[-1] if out.strip() else ""})
    code, out = run([sys.executable, "scripts/skill_frontmatter.py", "--check"])
    checks.append({"name": "skill_lint", "exit": code, "detail": out.strip().splitlines()[-1] if out.strip() else ""})
    drift = check_drift()
    checks.append({"name": "drift", "exit": 1 if drift else 0, "detail": drift[0] if drift else "one implementation per guard"})
    gaps = gap_rows()
    checks.append({"name": "gaps", "exit": 1 if gaps else 0, "detail": f"{len(gaps)} open: " + ", ".join(g["id"] for g in gaps[:6])})

    failed = [c for c in checks if c["exit"] != 0]
    if as_json:
        print(json.dumps({"checks": checks, "open_gaps": gaps, "improvement_queue": failed}, indent=2))
    else:
        for c in checks:
            mark = "ok  " if c["exit"] == 0 else "FAIL"
            print(f"{mark} {c['name']}: exit={c['exit']} {c['detail']}")
        print(f"harness_doctor: {len(checks) - len(failed)}/{len(checks)} checks pass, {len(gaps)} open gap rows")
        if failed:
            top = failed[0]
            print(f"next improvement: {top['name']} — {top['detail']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
