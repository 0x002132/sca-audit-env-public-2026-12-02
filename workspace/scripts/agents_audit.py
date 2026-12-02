#!/usr/bin/env python3
"""agents_audit — does AGENTS.md still describe this repo?

Checks the instruction file the way a later session reads it:

  * hard rules are numbered 1..N without a gap or a repeat
  * every scripts/<name>.py it names exists
  * every docs/<name>.md it names exists
  * every .dsh/skills/<id> it names exists
  * no bidi-override or zero-width characters hide text in AGENTS.md or skills

Exit 0 clean, 1 problems, 2 no AGENTS.md.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENTS = ROOT / "AGENTS.md"
HIDDEN = re.compile("[\u202a-\u202e\u2066-\u2069\u200b-\u200f\u2060\ufeff]")


def main() -> int:
    if not AGENTS.exists():
        print("REFUSED: no AGENTS.md", file=sys.stderr)
        return 2
    text = AGENTS.read_text()
    problems: list[str] = []

    m = re.search(r"(?ms)^## Hard rules\s*$(.*?)(?=^## )", text)
    section = m.group(1) if m else ""
    nums = [int(n) for n in re.findall(r"(?m)^(\d+)\. \*\*", section)]
    head = nums
    for i, n in enumerate(head, 1):
        if n != i:
            problems.append(f"rule numbering breaks at position {i}: found {n}")
            break

    for m in sorted(set(re.findall(r"scripts/([A-Za-z0-9_.-]+\.py)", text))):
        if not (ROOT / "scripts" / m).exists():
            problems.append(f"names missing script: scripts/{m}")
    for m in sorted(set(re.findall(r"docs/([A-Za-z0-9_.-]+\.md)", text))):
        if not (ROOT / "docs" / m).exists():
            problems.append(f"names missing doc: docs/{m}")
    for m in sorted(set(re.findall(r"\.dsh/skills/([A-Za-z0-9_.-]+)", text))):
        if not (ROOT / ".dsh" / "skills" / m).is_dir():
            problems.append(f"names missing skill: {m}")

    for path in [AGENTS, *sorted((ROOT / ".dsh" / "skills").glob("*/SKILL.md"))]:
        body = path.read_text()
        if HIDDEN.search(body):
            problems.append(f"hidden control character in {path.relative_to(ROOT)}")

    for p in problems:
        print(f"FAIL {p}")
    print(f"rules={max(nums) if nums else 0} problems={len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
