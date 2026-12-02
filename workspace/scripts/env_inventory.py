#!/usr/bin/env python3
"""Pin the OpenCode environment itself, not just the corpus.

The inventory hashes every active environment file under the roots declared in
``env/envspec.json``: OpenCode config, plugins, commands, skills, project
scripts, and the agent rules. Dependency trees, generated corpus/report state,
bytecode, and inactive backups are excluded with a recorded reason.

    python3 scripts/env_inventory.py --out env/opencode-inventory.json
    python3 scripts/env_inventory.py --check

The benchmark calls the same builder, so an unrecorded edit to the environment
fails closed instead of silently changing what was measured.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
ENVSPEC = PROJECT / "env" / "envspec.json"
SCHEMA = "opencode-inventory/1"


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def kind_of(relative: str) -> str:
    name = os.path.basename(relative)
    if relative == "AGENTS.md":
        return "policy"
    if name in {"opencode.json", "opencode.jsonc", "package.json", "package-lock.json", "tsconfig.json", "skills-lock.json"}:
        return "config"
    if "/plugins/" in f"/{relative}":
        return "plugin"
    if "/commands/" in f"/{relative}":
        return "command"
    if "/skills/" in f"/{relative}":
        return "skill"
    if relative.endswith(".py") or "/scripts/" in f"/{relative}":
        return "script"
    return "asset"


def is_excluded(relative: str, excludes) -> bool:
    for item in excludes:
        pattern = str(item.get("path") or "").strip().strip("/")
        if not pattern:
            continue
        if fnmatch.fnmatch(relative, pattern) or fnmatch.fnmatch(relative, f"{pattern}/**"):
            return True
        if fnmatch.fnmatch(os.path.basename(relative), pattern.split("/")[-1]):
            return True
        if relative == pattern or relative.startswith(f"{pattern}/"):
            return True
    return False


def build_inventory(envspec: dict, project: Path = PROJECT) -> dict:
    target = envspec.get("target", {})
    inventory = target.get("inventory", {})
    roots = inventory.get("roots") or []
    excludes = inventory.get("exclude") or []
    if not roots:
        raise ValueError("envspec target.inventory.roots is empty")

    entries = []
    excluded_dirs = {}
    excluded_files = 0
    missing_roots = []
    for root in roots:
        path = project / root
        if not path.exists():
            missing_roots.append(root)
            continue
        if path.is_file():
            candidates = [path]
        else:
            candidates = []
            for directory, dirnames, filenames in os.walk(path):
                relative_directory = Path(directory).relative_to(project).as_posix()
                kept = []
                for name in sorted(dirnames):
                    relative = f"{relative_directory}/{name}" if relative_directory != "." else name
                    if (Path(directory) / name).is_symlink():
                        excluded_dirs[relative] = "symlink directory"
                        continue
                    if is_excluded(relative, excludes):
                        excluded_dirs[relative] = "excluded by envspec"
                        continue
                    kept.append(name)
                dirnames[:] = kept
                for name in sorted(filenames):
                    relative = f"{relative_directory}/{name}" if relative_directory != "." else name
                    if is_excluded(relative, excludes):
                        excluded_files += 1
                        continue
                    candidates.append(Path(directory) / name)

        for candidate in candidates:
            relative = candidate.relative_to(project).as_posix()
            if is_excluded(relative, excludes):
                excluded_files += 1
                continue
            link_to = None
            if candidate.is_symlink():
                resolved = Path(os.path.realpath(candidate))
                try:
                    link_to = resolved.relative_to(project).as_posix()
                except ValueError:
                    link_to = str(resolved)
            entries.append({
                "path": relative,
                "kind": kind_of(relative),
                "size_bytes": candidate.stat().st_size,
                "sha256": sha256_file(candidate),
                "link_to": link_to,
            })

    unique = {entry["path"]: entry for entry in entries}
    entries = [unique[key] for key in sorted(unique)]
    lines = "\n".join(
        f"{entry['path']}:{entry['sha256']}:{entry['link_to'] or ''}" for entry in entries
    )
    by_kind = {}
    for entry in entries:
        by_kind[entry["kind"]] = by_kind.get(entry["kind"], 0) + 1
    return {
        "schema": SCHEMA,
        "project": ".",
        "roots": roots,
        "file_count": len(entries),
        "by_kind": by_kind,
        "aggregate_sha256": hashlib.sha256(lines.encode("utf-8")).hexdigest(),
        "excluded_files": excluded_files,
        "excluded_dirs": dict(sorted(excluded_dirs.items())),
        "missing_roots": missing_roots,
        "entries": entries,
    }


def verify_inventory(envspec: dict, project: Path = PROJECT) -> dict:
    pinned_path = envspec.get("target", {}).get("inventory", {}).get("path")
    if not pinned_path:
        return {"ok": False, "error": "envspec target.inventory.path is missing"}
    pinned_file = project / pinned_path
    if not pinned_file.is_file():
        return {"ok": False, "error": f"pinned inventory missing: {pinned_path}"}
    try:
        pinned = json.loads(pinned_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {"ok": False, "error": f"pinned inventory is not JSON: {exc}"}
    current = build_inventory(envspec, project)

    pinned_entries = {entry["path"]: entry["sha256"] for entry in pinned.get("entries", [])}
    current_entries = {entry["path"]: entry["sha256"] for entry in current["entries"]}
    added = sorted(set(current_entries) - set(pinned_entries))
    removed = sorted(set(pinned_entries) - set(current_entries))
    changed = sorted(
        path for path in set(current_entries) & set(pinned_entries)
        if current_entries[path] != pinned_entries[path]
    )
    aggregate_ok = pinned.get("aggregate_sha256") == current["aggregate_sha256"]
    ok = aggregate_ok and not added and not removed and not changed
    return {
        "ok": ok,
        "pinned_path": pinned_path,
        "file_count": current["file_count"],
        "by_kind": current["by_kind"],
        "aggregate_sha256": current["aggregate_sha256"],
        "pinned_aggregate_sha256": pinned.get("aggregate_sha256"),
        "added": added[:20],
        "removed": removed[:20],
        "changed": changed[:20],
        "truncated": len(added) > 20 or len(removed) > 20 or len(changed) > 20,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Inventory and pin the OpenCode environment")
    parser.add_argument("--out", default=None)
    parser.add_argument("--check", action="store_true", help="Compare current files with the pin")
    args = parser.parse_args(argv)

    envspec = json.loads(ENVSPEC.read_text(encoding="utf-8"))
    if args.check:
        result = verify_inventory(envspec)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result.get("ok") else 1

    inventory = build_inventory(envspec)
    out = Path(args.out) if args.out else PROJECT / envspec["target"]["inventory"]["path"]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(inventory, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "ok": True,
        "out": str(out.relative_to(PROJECT)) if out.is_relative_to(PROJECT) else str(out),
        "file_count": inventory["file_count"],
        "by_kind": inventory["by_kind"],
        "aggregate_sha256": inventory["aggregate_sha256"],
        "excluded_files": inventory["excluded_files"],
        "excluded_dirs": len(inventory["excluded_dirs"]),
        "missing_roots": inventory["missing_roots"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
