#!/usr/bin/env python3
"""Keep dsh compaction manual.

dsh's web app ships four agent-preset bundles (standard, ptc, minimal,
cordis).  Each one contains a `compaction` group with:

  - compaction-basic          automatic threshold compaction
  - command-compact           the manual /compact command
  - tool-result-pruner        automatic pruning of large tool results

The user wants no automatic ceiling: /compact should be the only way history
is compacted.  The loader's patch layer cannot target these nested preset
children by id, so this script edits the installed preset bundle files in
place.  It is idempotent and safe to run on every dsh launch; it backs up the
original once as `<file>.bak-compaction`.

Run:
    python3 scripts/patch_dsh_compaction.py [--quiet]
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from pathlib import Path

PRESET_FILES = (
    "standard.patch.yml",
    "ptc.patch.yml",
    "minimal.patch.yml",
    "cordis.patch.yml",
)

COMPACTION_ID = "compaction-basic"
COMPACTION_NAME = "'@deepseek-ai/dsh-compaction-basic'"
PRUNER_NAME = "'@deepseek-ai/dsh-compaction-tool-result-pruner'"


def find_presets_dir() -> Path | None:
    env = os.environ.get("DSH_WEB_APP_PRESETS")
    if env:
        candidate = Path(env)
        if (candidate / "standard.patch.yml").is_file():
            return candidate

    candidates: list[Path] = []
    dsh_bin = shutil.which("dsh")
    if dsh_bin:
        resolved = Path(dsh_bin).resolve()
        # dsh is normally <pkg>/bin/dsh; also accept a symlink to the pkg root.
        for parent in (resolved.parent, resolved.parent.parent):
            candidates.extend(
                [
                    parent / "node_modules/@deepseek-ai/dsh-web-app/presets",
                    parent / "dsh-web-app/presets",
                    parent
                    / "node_modules/@deepseek-ai/dsh/node_modules/@deepseek-ai/dsh-web-app/presets",
                ]
            )
    candidates.append(
        Path(
            "/usr/local/lib/node_modules/@deepseek-ai/dsh/node_modules/"
            "@deepseek-ai/dsh-web-app/presets"
        )
    )
    for candidate in candidates:
        if (candidate / "standard.patch.yml").is_file():
            return candidate
    return None


def collect_entry(lines: list[str], start: int) -> tuple[list[str], int, str]:
    """Collect one YAML list entry and its nested lines."""
    match = re.match(r"^(?P<indent>[ ]*)- ", lines[start])
    indent = match.group("indent") if match else ""
    block = [lines[start]]
    index = start + 1
    while index < len(lines):
        nxt = lines[index]
        if nxt.startswith(indent + "- "):
            break
        block.append(nxt)
        index += 1
    return block, index, indent


def patch_compaction_block(block: list[str], indent: str) -> bool:
    text = "".join(block)
    if "auto: false" in text:
        return False

    for index, line in enumerate(block):
        # Replace an explicit auto: true if a preset ever adds one.
        if re.match(rf"^{indent}    auto:\s*true\s*$", line):
            block[index] = f"{indent}    auto: false\n"
            return True

    for index, line in enumerate(block):
        if line.rstrip() == f"{indent}  config:":
            block.insert(index + 1, f"{indent}    auto: false\n")
            return True

    for index, line in enumerate(block):
        if line.rstrip() == f"{indent}  name: {COMPACTION_NAME}":
            block.insert(index + 1, f"{indent}  config:\n{indent}    auto: false\n")
            return True

    block.append(f"{indent}  config:\n{indent}    auto: false\n")
    return True


def patch_pruner_block(block: list[str], indent: str) -> bool:
    text = "".join(block)
    if "disabled: true" in text:
        return False

    for index, line in enumerate(block):
        if re.match(rf"^{indent}  disabled:\s*false\s*$", line):
            block[index] = f"{indent}  disabled: true\n"
            return True

    for index, line in enumerate(block):
        if line.rstrip() == f"{indent}  name: {PRUNER_NAME}":
            block.insert(index + 1, f"{indent}  disabled: true\n")
            return True

    block.append(f"{indent}  disabled: true\n")
    return True


def patch_text(text: str) -> tuple[str, bool, bool]:
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    changed_auto = False
    changed_pruner = False
    index = 0
    while index < len(lines):
        line = lines[index]
        if re.match(r"^[ ]*- id: compaction-basic\s*$", line):
            block, index, indent = collect_entry(lines, index)
            if patch_compaction_block(block, indent):
                changed_auto = True
            out.extend(block)
            continue
        if re.match(r"^[ ]*- id: tool-result-pruner\s*$", line):
            block, index, indent = collect_entry(lines, index)
            if patch_pruner_block(block, indent):
                changed_pruner = True
            out.extend(block)
            continue
        out.append(line)
        index += 1
    return "".join(out), changed_auto, changed_pruner


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quiet", action="store_true", help="only report changes and warnings")
    args = parser.parse_args(argv)

    presets = find_presets_dir()
    if presets is None:
        print(
            "patch_dsh_compaction: dsh-web-app presets not found; "
            "set DSH_WEB_APP_PRESETS to the presets directory",
            file=sys.stderr,
        )
        return 1

    changed_any = False
    for filename in PRESET_FILES:
        path = presets / filename
        if not path.is_file():
            continue
        original = path.read_text(encoding="utf-8")
        patched, changed_auto, changed_pruner = patch_text(original)
        if patched == original:
            if not args.quiet:
                print(f"patch_dsh_compaction: {filename} already manual")
            continue
        backup = path.with_suffix(path.suffix + ".bak-compaction")
        if not backup.exists():
            backup.write_text(original, encoding="utf-8")
        path.write_text(patched, encoding="utf-8")
        changed_any = True
        parts = []
        if changed_auto:
            parts.append("auto:false")
        if changed_pruner:
            parts.append("pruner:disabled")
        print(f"patch_dsh_compaction: patched {filename} ({', '.join(parts)})")

    if not changed_any and not args.quiet:
        print(f"patch_dsh_compaction: no changes ({presets})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
