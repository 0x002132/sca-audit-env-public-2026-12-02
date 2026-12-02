#!/usr/bin/env python3
"""directive_lint — no menus, no permission loops, no deferral.

An instruction file that ends with "would you like A or B?" hands the work back to
the operator. This lint refuses that shape in the files this workspace owns:
AGENTS.md, prompts/*.md and the skills listed in config/skill-dispatch.json
(vendored skills are exempt by name).

It also refuses a file that deleted its stop gate: every own skill must carry the
`## Directive` block, and AGENTS.md must still mention `stop:`.

Exit 0 clean, 1 problems, 2 nothing to scan.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDORED = {"diagram-design", "floorplan", "find-skills", "ctx-doctor", "ctx-stats",
            "ctx-upgrade"}

BANNED = [
    r"would you like", r"do you want me", r"let me know", r"feel free",
    r"if you want", r"if you prefer", r"shall i\b", r"you can choose",
    r"choose one", r"which one", r"stop here", r"you may stop", r"anything else",
    r"menunggu keputusan", r"menunggu arah", r"putuskan:", r"tunggu keputusan",
    r"menunggu anda", r"waiting for (your )?(direction|decision|input)",
    r"sudah cukup", r"cukup sampai", r"cukup untuk", r"that is enough", r"done enough",
    r"merasa cukup", r"sudah puas", r"cukup banyak", r"nemu beberapa", r"enough findings",
]
FENCE = re.compile(r"```.*?```", re.S)
QUOTED = re.compile(r"`[^`]*`|\"[^\"]*\"")
TABLE = re.compile(r"^\s*\|")


def strip(text: str) -> str:
    text = FENCE.sub(" ", text)
    text = QUOTED.sub(" ", text)
    text = re.sub(r"(?ms)^## Directive\s*$.*?(?=^## |\Z)", " ", text)
    return "\n".join(l for l in text.splitlines() if not TABLE.match(l))


def scan(path: Path) -> list[str]:
    body = strip(path.read_text())
    low = body.lower()
    out = []
    for pat in BANNED:
        for m in re.finditer(pat, low):
            line = low[:m.start()].count("\n") + 1
            out.append(f"{path.relative_to(ROOT)}:{line}: banned phrase {m.group(0)!r}")
    return out


def main() -> int:
    dispatch = json.loads((ROOT / "config" / "skill-dispatch.json").read_text())
    own = [k for k in dispatch["skills"] if k not in VENDORED]
    targets = [ROOT / "AGENTS.md", *sorted((ROOT / "prompts").glob("*.md"))]
    targets += [ROOT / ".dsh" / "skills" / k / "SKILL.md" for k in own]
    targets += sorted((ROOT / ".dsh" / "plugins").glob("*/prompts.ts"))
    targets += [ROOT / "scripts" / "targets_mcp.py"]
    targets += sorted((ROOT / "docs").rglob("*.md")) + [ROOT / "README.md"]
    if not targets:
        print("REFUSED: nothing to scan", file=sys.stderr)
        return 2
    problems: list[str] = []
    for p in targets:
        if not p.exists():
            problems.append(f"{p.relative_to(ROOT)}: missing")
            continue
        problems.extend(scan(p))
    for k in own:
        p = ROOT / ".dsh" / "skills" / k / "SKILL.md"
        if p.exists() and "## Directive" not in p.read_text():
            problems.append(f"{p.relative_to(ROOT)}: missing ## Directive block")
    agents = (ROOT / "AGENTS.md").read_text()
    if "stop:" not in agents:
        problems.append("AGENTS.md: stop gate sentence removed")
    for p in problems:
        print(f"FAIL {p}")
    print(f"files={len(targets)} own_skills={len(own)} problems={len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
