#!/usr/bin/env python3
"""Compose the skill set for one target, instead of loading skills by memory.

Every skill carries `area` and `language` in its frontmatter; `config/skill-dispatch.json`
carries the trigger used to decide *when* it fires. This reads both, plus the run's own
target type, and writes `SKILLS.md` beside the run: what to use, in which order, what is
excluded and why, and which lane has no skill at all (the only legitimate reason to run
`skill-creator` for this target).

    python3 scripts/skill_compose.py --run audits/<run> --type vault --language move --write
    python3 scripts/skill_compose.py --run audits/<run> --check
"""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DISPATCH = ROOT / "config" / "skill-dispatch.json"
SKILL_DIRS = [ROOT / ".dsh" / "skills", ROOT / ".agents" / "skills", Path.home() / ".claude" / "skills"]

# The order a round actually uses them in, not alphabetical order.
PHASES = [
    ("recon", {"code-scan", "x-ray", "audit-context-building", "floorplan"}),
    ("frame", {"assumptions", "critical-path"}),
    ("type", {"lending-erc4626-share-inflation", "proxy-initialization", "signature-replay", "rule-overlap", "variant-analysis", "differential-review", "solidity-auditor"}),
    ("verify", {"fp-check", "verification-before-claim", "foundry", "fizz", "property-based-testing"}),
    ("report", {"audit-report", "cvss-scoring"}),
    ("process", {"loop-engineering"}),
]


def frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    if end < 0:
        return {}
    out: dict[str, str] = {}
    for line in text[4:end].splitlines():
        match = re.match(r"^([a-z-]+):\s*(.+)$", line)
        if match:
            out[match.group(1)] = match.group(2).strip().strip('"')
    return out


def inventory() -> dict[str, dict[str, str]]:
    found: dict[str, dict[str, str]] = {}
    for directory in SKILL_DIRS:
        if not directory.is_dir():
            continue
        for path in sorted(directory.iterdir()):
            file = path / "SKILL.md"
            if not file.is_file():
                continue
            meta = frontmatter(file.read_text(encoding="utf-8", errors="replace"))
            name = meta.get("name") or path.name
            if name in found and found[name].get("opt_out") == "yes":
                continue
            found[name] = {
                "area": meta.get("area", ""),
                "language": meta.get("language", ""),
                "status": meta.get("status", ""),
                "description": meta.get("description", ""),
                "opt_out": "yes" if meta.get("disable-model-invocation") == "true" else "",
                "path": str(file.relative_to(ROOT)) if file.is_relative_to(ROOT) else str(file),
            }
    return found


# Skills that predate the `language` field. Explicit, because inferring from the
# description misfires: `code-scan` names Solidity while covering six languages.
LANGUAGE = {
    "solidity-auditor": "solidity",
    "upgrade-solidity-contracts": "solidity",
    "proxy-upgrade-safety": "solidity",
    "fizz": "solidity",
    "foundry": "solidity",
    "lending-erc4626-share-inflation": "solidity",
    "proxy-initialization": "solidity",
    "signature-replay": "solidity",
    "critical-path": "solidity",
}


def infer_language(name: str, meta: dict[str, str]) -> str:
    return meta.get("language") or LANGUAGE.get(name, "any")


def applies(name: str, meta: dict[str, str], language: str, target_type: str) -> tuple[bool, str]:
    lang = infer_language(name, meta)
    area = meta.get("area", "")
    lane = any(name in members for _, members in PHASES)
    if meta.get("opt_out"):
        return False, "opt-out (disable-model-invocation)"
    # A skill written for this run applies by definition; the generic filters do not
    # get to exclude the one artefact that knows this target.
    if meta.get("target"):
        return (True, "") if lang in {"", "any", language} else (False, f"language={lang}, target={language}")
    if not lane and area != target_type:
        return False, "not an audit lane for this target"
    if lang != "any" and lang != language:
        return False, f"language={lang}, target={language}"
    return True, ""


def detect_language(run: Path) -> str:
    """The target's own files decide the language, not a flag the caller remembered."""
    scope = run / "IN-SCOPE.txt"
    if not scope.is_file():
        return "any"
    counts: dict[str, int] = {}
    for line in scope.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        path = line.split()[-1]
        suffix = Path(path).suffix.lstrip(".")
        if suffix:
            counts[suffix] = counts.get(suffix, 0) + 1
    if not counts:
        return "any"
    suffix = max(counts, key=lambda k: counts[k])
    return {"sol": "solidity", "vy": "vyper"}.get(suffix, suffix)


def detect_type(run: Path) -> str:
    """A written TARGET-TYPE.md wins; otherwise the directory names are the only signal."""
    typed = run / "TARGET-TYPE.md"
    if typed.is_file():
        match = re.search(r"^\s*\**type\**\s*:\s*([a-z-]+)", typed.read_text(encoding="utf-8", errors="replace"), re.M | re.I)
        if match:
            return match.group(1).lower()
    names = " ".join(sorted(p.name.lower() for p in run.glob("COVERAGE*.tsv")))
    scope = run / "IN-SCOPE.txt"
    text = names + " " + (scope.read_text(encoding="utf-8", errors="replace") if scope.is_file() else "")
    for kind in ("vault", "lending", "dex", "bridge", "oracle", "perps", "staking", "governance", "payments", "cex"):
        if kind in text.lower():
            return kind
    return "unknown"


def areas(run: Path) -> list[tuple[str, int]]:
    """Each directory of the in-scope list is an area the skills have to cover."""
    scope = run / "IN-SCOPE.txt"
    if not scope.is_file():
        return []
    counts: dict[str, int] = {}
    for line in scope.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = Path(line.split()[-1]).parts
        if len(parts) < 2:
            continue
        area = parts[-2] if parts[-2] != "sources" else (parts[-3] if len(parts) > 2 else parts[-2])
        counts[area] = counts.get(area, 0) + 1
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))


LANGUAGES = {
    ".sol": "solidity",
    ".vy": "vyper",
    ".rs": "rust",
    ".go": "go",
    ".move": "move",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".py": "python",
    ".cairo": "cairo",
    ".sway": "sway",
    ".clar": "clarity",
    ".tact": "tact",
}

# One definition pattern per language; the count is what makes an area a unit of work.
DEFINITION = {
    "move": r"^\s*(?:public\s*(?:\([^)]*\))?\s*)?(?:entry\s+)?fun\s+([A-Za-z0-9_]+)",
    "solidity": r"^\s*(?:function|modifier|constructor|fallback|receive)\s+([A-Za-z0-9_]*)",
    "vyper": r"^\s*(?:@[A-Za-z0-9_]+\s*)*def\s+([A-Za-z0-9_]+)",
    "rust": r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn\s+([A-Za-z0-9_]+)",
    "go": r"^\s*func\s+(?:\([^)]*\)\s*)?([A-Za-z0-9_]+)",
    "typescript": r"^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z0-9_]+)",
    "javascript": r"^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z0-9_]+)",
    "python": r"^\s*(?:async\s+)?def\s+([A-Za-z0-9_]+)",
    "cairo": r"^\s*(?:pub\s+)?fn\s+([A-Za-z0-9_]+)",
}


def scope_files(run: Path) -> list[str]:
    scope = run / "IN-SCOPE.txt"
    if not scope.is_file():
        return []
    return [
        line.split()[-1]
        for line in scope.read_text(encoding="utf-8", errors="replace").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def find_root(files: list[str]) -> Path | None:
    targets = ROOT / "targets"
    if not targets.is_dir() or not files:
        return None
    for candidate in sorted(targets.iterdir()):
        if candidate.is_dir() and (candidate / files[0]).is_file():
            return candidate
    return None


def scan(root: Path | None, files: list[str]) -> dict[str, dict[str, object]]:
    """Language, definition count and definition names per in-scope file."""
    out: dict[str, dict[str, object]] = {}
    for rel in files:
        lang = LANGUAGES.get(Path(rel).suffix.lower(), Path(rel).suffix.lstrip(".") or "unknown")
        names: list[str] = []
        if root is not None and (root / rel).is_file():
            pattern = DEFINITION.get(lang)
            if pattern:
                regex = re.compile(pattern, re.M)
                for line in (root / rel).read_text(encoding="utf-8", errors="replace").splitlines():
                    match = regex.match(line)
                    if match:
                        names.append(match.group(1) or "<anon>")
        out[rel] = {"language": lang, "definitions": names}
    return out


def compose(run: Path, language: str, target_type: str) -> str:
    skills = inventory()
    # Target-local skills live with the run, so a round can create one and have the next
    # compose see it without touching the shared tree.
    for path in sorted((run / "skills").glob("*/SKILL.md")):
        meta = frontmatter(path.read_text(encoding="utf-8", errors="replace"))
        name = meta.get("name") or path.parent.name
        skills[name] = {
            "area": meta.get("area", ""),
            "language": meta.get("language", ""),
            "status": meta.get("status", ""),
            "description": meta.get("description", ""),
            "opt_out": "",
            "path": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
            "target": "yes",
        }
    dispatch = json.loads(DISPATCH.read_text()).get("skills", {}) if DISPATCH.is_file() else {}
    used: dict[str, list[tuple[str, str]]] = {phase: [] for phase, _ in PHASES}
    excluded: list[tuple[str, str]] = []

    for name, meta in sorted(skills.items()):
        ok, why = applies(name, meta, language, target_type)
        if not ok:
            excluded.append((name, why))
            continue
        phase = next((p for p, members in PHASES if name in members), "process")
        trigger = dispatch.get(name, {}).get("trigger") or meta.get("description", "").split(".")[0][:80]
        used[phase].append((name, trigger))

    lines = [
        f"# Skill plan — {run.name}",
        "",
        f"target type: {target_type}   language: {language}",
        f"source of truth: `config/skill-dispatch.json` + skill frontmatter (`area`, `language`)",
        "",
    ]
    for phase, _ in PHASES:
        rows = used[phase]
        if not rows:
            continue
        lines += [f"## {phase}", "", "| skill | trigger | file |", "|---|---|---|"]
        for name, trigger in rows:
            lines.append(f"| `{name}` | {trigger} | `{skills[name]['path']}` |")
        lines.append("")

    lines += ["## Excluded", "", "| skill | reason |", "|---|---|"]
    for name, why in excluded:
        lines.append(f"| `{name}` | {why} |")
    lines.append("")

    lanes = {
        "recon": any(n in {s for s, _ in used["recon"]} for n in ("code-scan", "x-ray")),
        "frame": bool(used["frame"]),
        # A generic skill that also happens to sit in the type phase does not cover the
        # lane: coverage here means a skill whose `area` equals the target type.
        "type": any(meta.get("area") == target_type for meta in skills.values()),
        "verify": bool(used["verify"]),
        "report": bool(used["report"]),
    }
    files = scope_files(run)
    scanned = scan(find_root(files), files)

    by_language: dict[str, dict[str, int]] = {}
    for meta_file in scanned.values():
        row = by_language.setdefault(str(meta_file["language"]), {"files": 0, "definitions": 0})
        row["files"] += 1
        row["definitions"] += len(meta_file["definitions"])  # type: ignore[arg-type]

    lines += ["## Languages in this target", "", "| language | files | definitions |", "|---|---|---|"]
    for lang, row in sorted(by_language.items(), key=lambda item: -item[1]["files"]):
        lines.append(f"| {lang} | {row['files']} | {row['definitions']} |")
    lines.append("")

    by_area: dict[str, dict[str, object]] = {}
    for rel, meta_file in scanned.items():
        parts = Path(rel).parts
        area = parts[-2] if parts[-2] != "sources" else (parts[-3] if len(parts) > 2 else parts[-2])
        row = by_area.setdefault(area, {"files": 0, "definitions": 0, "names": []})
        row["files"] = int(row["files"]) + 1
        names = meta_file["definitions"]  # type: ignore[assignment]
        row["definitions"] = int(row["definitions"]) + len(names)
        row["names"] = list(row["names"]) + list(names)[:4]  # type: ignore[arg-type]

    lines += ["## Areas and their code", "", "| area | files | definitions | sample | covering skill |", "|---|---|---|---|---|"]
    for area, row in sorted(by_area.items(), key=lambda item: -int(item[1]["files"])):
        pattern = re.compile(rf"\b{re.escape(area)}s?\b", re.I)
        covering = [
            name
            for name, meta in skills.items()
            if pattern.search(f"{name} {meta.get('description', '')}") and applies(name, meta, language, target_type)[0]
        ]
        unique = list(dict.fromkeys(row["names"]))  # type: ignore[arg-type]
        sample = ", ".join(f"`{n}`" for n in unique[:4])
        lines.append(
            f"| `{area}` | {row['files']} | {row['definitions']} | {sample} | "
            f"{', '.join(f'`{c}`' for c in covering) or '**gap**'} |"
        )
    lines.append("")

    uncovered: list[str] = []
    for area in by_area:
        pattern = re.compile(rf"\b{re.escape(area)}s?\b", re.I)
        covered = any(
            pattern.search(f"{name} {meta.get('description', '')}")
            for name, meta in skills.items()
            if applies(name, meta, language, target_type)[0]
        )
        if not covered:
            uncovered.append(area)
    gaps = [lane for lane, covered in lanes.items() if not covered]
    lines += ["## Gaps", ""]
    lines += [f"- lane `{lane}` has no applicable skill; only this justifies `skill-creator` for this target" for lane in gaps] or []
    lines += [f"- area `{area}` has no covering skill; write one for this target before opening it" for area in uncovered]
    if not gaps and not uncovered:
        lines.append("- none")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--type", default="")
    parser.add_argument("--language", default="")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    run = Path(args.run)
    if not run.is_absolute():
        run = ROOT / run
    if not (run / "COVERAGE.tsv").is_file():
        print(f"no run at {run}: COVERAGE.tsv is the marker")
        return 2
    language = args.language or detect_language(run)
    target_type = args.type or detect_type(run)
    text = compose(run, language, target_type)
    target = run / "SKILLS.md"

    if args.check:
        current = target.read_text() if target.is_file() else ""
        if current != text:
            print(f"stale: {target.relative_to(ROOT)} differs from the composed plan")
            return 1
        print(f"ok: {target.relative_to(ROOT)} matches {target_type}/{language}")
        return 0
    if args.write:
        target.write_text(text)
        print(f"wrote {target.relative_to(ROOT)}")
        return 0
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
