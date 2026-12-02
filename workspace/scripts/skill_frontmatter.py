#!/usr/bin/env python3
"""skill_frontmatter.py — keep SKILL.md frontmatter parseable by a strict YAML 1.2 reader.

Why this exists: OpenCode tolerates a plain (unquoted) `description:` whose value
contains ": ", because its frontmatter reader is lenient. The YAML 1.2 parser the
DeepSeek Harness ships (`dsh-skill-filesystem` -> `yaml`) refuses it with

    YAMLParseError: Nested mappings are not allowed in compact mappings

and then *drops the skill silently* (one logger.warn, no skill in the registry).
A skill that the model cannot see is a skill that was not moved, so the frontmatter
has to satisfy the strictest reader in the stack.

    python3 scripts/skill_frontmatter.py --check          # exit 1 on any unreadable file
    python3 scripts/skill_frontmatter.py --check --json
    python3 scripts/skill_frontmatter.py --fix            # quote the offending scalars

Roots scanned: .dsh/skills/*/SKILL.md and .agents/skills/*/SKILL.md, plus the
same two under $HOME. Symlinked entries are followed.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
ROOTS = [
    REPO / ".dsh/skills",
    REPO / ".agents/skills",
    Path.home() / ".dsh/skills",
    Path.home() / ".agents/skills",
]


def skill_files() -> list[Path]:
    seen: dict[str, Path] = {}
    for root in ROOTS:
        if not root.is_dir():
            continue
        for entry in sorted(root.iterdir()):
            for candidate in (entry / "SKILL.md", entry if entry.suffix == ".md" else None):
                if candidate is None or not candidate.is_file():
                    continue
                seen.setdefault(str(candidate.resolve()), candidate)
    return [seen[key] for key in sorted(seen)]


def split_frontmatter(text: str) -> tuple[str | None, str, str]:
    """Return (frontmatter, body, rest) with frontmatter None when absent."""
    if not text.startswith("---"):
        return None, "", text
    end = text.find("\n---", 3)
    if end < 0:
        return None, "", text
    close = text.find("\n", end + 1)
    if close < 0:
        close = len(text)
    return text[3:end], text[close:], ""


def read_skill(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    frontmatter, _body, _ = split_frontmatter(text)
    if frontmatter is None:
        return {"path": path, "text": text, "error": "no frontmatter block", "data": None}
    try:
        data = yaml.safe_load(frontmatter)
    except yaml.YAMLError as error:
        first = str(error).split("\n")[0]
        return {"path": path, "text": text, "error": f"yaml: {first}", "data": None}
    if not isinstance(data, dict):
        return {"path": path, "text": text, "error": "frontmatter is not a mapping", "data": None}
    for key in ("name", "description"):
        value = data.get(key)
        if not isinstance(value, str) or not value.strip():
            return {"path": path, "text": text, "error": f"missing {key}", "data": data}
    return {"path": path, "text": text, "error": None, "data": data}


def quote_description(text: str) -> str | None:
    """Single-quote the `description:` scalar when it is a bare multi-token line.

    Returns None when the line is already quoted or the value spans lines, so the
    caller can report it instead of guessing.
    """
    lines = text.split("\n")
    for index, line in enumerate(lines):
        if not line.startswith("description:"):
            continue
        value = line[len("description:"):].strip()
        if not value:
            return None
        if value[0] in "'\"|>&*":
            return None
        lines[index] = "description: '" + value.replace("'", "''") + "'"
        return "\n".join(lines)
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="report unreadable frontmatter (exit 1 when any)")
    group.add_argument("--fix", action="store_true", help="quote the offending description scalars in place")
    parser.add_argument("--json", action="store_true", help="machine-readable report")
    args = parser.parse_args()

    files = skill_files()
    broken = [entry for entry in (read_skill(path) for path in files) if entry["error"]]

    if args.fix:
        fixed, unrepairable = [], []
        for entry in broken:
            if entry["error"] == "no frontmatter block":
                unrepairable.append(entry)
                continue
            rewritten = quote_description(entry["text"])
            if rewritten is None or read_skill_text(rewritten) is None:
                unrepairable.append(entry)
                continue
            entry["path"].write_text(rewritten, encoding="utf-8")
            fixed.append(entry)
        for entry in fixed:
            if read_skill(entry["path"])["error"]:
                unrepairable.append(entry)
        print(f"fixed {len(fixed)} skill file(s), {len(unrepairable)} left")
        for entry in unrepairable:
            print(f"  unresolved: {entry['path']} ({entry['error']})")
        return 1 if unrepairable else 0

    if args.json:
        print(json.dumps([
            {"path": str(entry["path"]), "error": entry["error"]} for entry in broken
        ], indent=2))
    else:
        print(f"skills scanned: {len(files)}  unreadable: {len(broken)}")
        for entry in broken:
            print(f"  {entry['path']}: {entry['error']}")
    if broken:
        print("run: python3 scripts/skill_frontmatter.py --fix", file=sys.stderr)
        return 1
    return 0


def read_skill_text(text: str) -> str | None:
    """Return the description value when `text` parses strictly, else None."""
    frontmatter, _body, _ = split_frontmatter(text)
    if frontmatter is None:
        return None
    try:
        data = yaml.safe_load(frontmatter)
    except yaml.YAMLError:
        return None
    if not isinstance(data, dict):
        return None
    value = data.get("description")
    return value if isinstance(value, str) and value.strip() else None


if __name__ == "__main__":
    raise SystemExit(main())
