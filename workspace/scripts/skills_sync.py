#!/usr/bin/env python3
"""Point the runtime's skill directories at `.dsh/skills` without copying.

OpenCode 2.2.3 resolves skills from `.agents/skills` and `.claude/skills` (and the
same two under $HOME). It does not read `.dsh/skills`, and there is no config
key that adds a path. The loader does follow symlinks (measured: a link at
`.agents/skills/<name>` resolves and `skill <name>` returns the file from
`.dsh/skills/<name>`), so the source stays inside `.dsh` and only a
relative pointer lives in the scanned directory.

    python3 scripts/skills_sync.py            # create or repair the pointers
    python3 scripts/skills_sync.py --check    # exit 1 on a wrong or orphan pointer
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / ".dsh" / "skills"
SCANNED = ROOT / ".agents" / "skills"


def source_skills() -> list[str]:
    if not SOURCE.is_dir():
        return []
    return sorted(p.name for p in SOURCE.iterdir() if (p / "SKILL.md").is_file())


def expected_link(name: str) -> str:
    # A symlink target is resolved from the directory holding the link, so the base
    # is the scanned directory, not the link path itself.
    return os.path.relpath(SOURCE / name, SCANNED)


def link_state(name: str) -> str:
    """ok | missing | wrong | copied | external"""
    path = SCANNED / name
    if not path.exists() and not path.is_symlink():
        return "missing"
    if path.is_symlink():
        want = expected_link(name)
        got = os.readlink(path)
        return "ok" if got == want and (path / "SKILL.md").is_file() else "wrong"
    if (path / "SKILL.md").is_file():
        return "copied"
    return "external"


def main(argv: list[str]) -> int:
    check = "--check" in argv
    names = source_skills()
    if not names:
        print(f"no skills at {SOURCE.relative_to(ROOT)}")
        return 1
    SCANNED.mkdir(parents=True, exist_ok=True)

    repaired: list[str] = []
    problems: list[str] = []
    for name in names:
        state = link_state(name)
        if check:
            if state in {"missing", "wrong", "copied"}:
                problems.append(f"{state}: {name}")
            continue
        if state in {"missing", "wrong", "copied"}:
            path = SCANNED / name
            if path.is_symlink() or path.is_dir():
                if path.is_symlink():
                    path.unlink()
                else:
                    import shutil

                    shutil.rmtree(path)
            path.symlink_to(expected_link(name))
            repaired.append(name)

    if check:
        for line in problems:
            print(line)
        print(f"skills={len(names)} problems={len(problems)}")
        return 1 if problems else 0

    print(f"skills={len(names)} repaired={len(repaired)}")
    for name in repaired:
        print(f"  -> {name} -> {expected_link(name)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
