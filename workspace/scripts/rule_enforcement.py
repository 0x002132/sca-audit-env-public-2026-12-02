#!/usr/bin/env python3
"""rule_enforcement — which AGENTS.md rules are enforced by something, and which are only prose.

The lesson this measures (operator 2026-11-21): an agent forgets like a human, so a rule that
exists only as a sentence is a rule that will be broken in a long session. This script crosses
every numbered rule against the enforcement surface that exists for it: a script the rule names,
or a tool that refuses the violation. A rule with neither is PROSE — measured, not assumed.

usage:
  rule_enforcement.py                       # table, exit 0
  rule_enforcement.py --must 6,7,2,3        # exit 1 if any listed rule is PROSE
  rule_enforcement.py --json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULE = re.compile(r"^(\d+[a-z]?)\.\s+\*\*(.+?)\*\*", re.M)
SCRIPT = re.compile(r"scripts/([A-Za-z0-9_-]+\.py)")
TOOL = re.compile(r"`([a-z][a-z0-9_]{2,})`")

# Tools that exist in the runtime, so a backticked name counts as an enforceable check.
KNOWN_TOOLS = {
    "target_map", "blind_guard", "rule_run", "rule_list", "rule_map", "skill_gate", "skill_link",
    "skill_read", "skill_list", "skill_check", "severity_guard", "prose_guard", "skip_guard",
    "close_guard", "env_prune", "skill_factory", "skill_research", "role_map", "lane_plan",
    "audit_state", "knowledge_forge", "directive_normalize", "line_attention", "relation",
    "goal_create", "goal_update", "plan_enter", "plan_exit", "schedule_create", "plugin_list",
    "skill_catalog", "actor_census", "skill_scaffold", "skill_invariant_check", "run_check",
    "poc_lint", "sight_pack", "fixture_scaffold", "lead_review", "loop_step", "research_grow",
    "record_guard",
}

# Rules enforced by a RUNTIME HOOK rather than by a script named in the text. Each entry was
# verified by a live refusal (see docs/anti-maybe.md §7), not by reading the plugin.
RUNTIME_GUARDS = {
    "hard-rules:6": "harness-guards (permission.hook: write/edit/patch under targets/)",
    "hard-rules:3": "harness-guards (permission.hook: shell command invoking sqlite3)",
    "hard-rules:7": "harness-guards (permission.hook: git push / gh pr|issue create / npm publish / POST off-host)",
}


def section_of(text: str, offset: int) -> str:
    heading = ""
    for match in re.finditer(r"^##+\s+(.+)$", text[:offset], re.M):
        heading = match.group(1)
    slug = re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-") or "top"
    # a stable short slug: first two words are enough to tell the sections apart
    return "-".join(slug.split("-")[:2])


def rules(text: str) -> list[dict]:
    hits = list(RULE.finditer(text))
    out = []
    for index, match in enumerate(hits):
        end = hits[index + 1].start() if index + 1 < len(hits) else len(text)
        body = text[match.start():end]
        rule_id = f"{section_of(text, match.start())}:{match.group(1)}"
        scripts = sorted({name for name in SCRIPT.findall(body)})
        if rule_id in RUNTIME_GUARDS:
            scripts = scripts + ["harness-guards(hook)"]
        tools = sorted({name for name in TOOL.findall(body) if name in KNOWN_TOOLS})
        out.append(
            {
                "rule": f"{section_of(text, match.start())}:{match.group(1)}",
                "title": " ".join(match.group(2).split()),
                "scripts": scripts,
                "tools": tools,
                "verdict": "ENFORCED" if (scripts or tools or f"{section_of(text, match.start())}:{match.group(1)}" in RUNTIME_GUARDS) else "PROSE",
            }
        )
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--must", default="", help="comma-separated rule ids that must be ENFORCED")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    rows = rules((ROOT / "AGENTS.md").read_text())
    if args.json:
        print(json.dumps(rows, indent=1))
    else:
        enforced = [r for r in rows if r["verdict"] == "ENFORCED"]
        prose = [r for r in rows if r["verdict"] == "PROSE"]
        print(f"rules: {len(rows)} | enforced: {len(enforced)} | prose-only: {len(prose)}")
        for row in rows:
            surface = ", ".join(row["scripts"] + row["tools"]) or "-"
            print(f"  {row['verdict']:<8} {row['rule']:>3}  {row['title'][:62]:<62} {surface[:44]}")
        if prose:
            print("\nPROSE-ONLY (a sentence nothing refuses): " + ", ".join(r["rule"] for r in prose))

    if args.must:
        wanted = {item.strip() for item in args.must.split(",") if item.strip()}
        by_id = {r["rule"]: r for r in rows}
        missing = [rid for rid in sorted(wanted) if by_id.get(rid, {}).get("verdict") != "ENFORCED"]
        if missing:
            print(f"\nREFUSED: rules with no enforcement: {', '.join(missing)}")
            return 1
        print(f"\nOK: every required rule is enforced ({', '.join(sorted(wanted))})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
