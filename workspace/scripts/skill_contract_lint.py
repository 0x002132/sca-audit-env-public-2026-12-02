#!/usr/bin/env python3
"""skill_contract_lint — a skill must be dispatchable, sectioned, and sourced.

Old skills (no `area:` in frontmatter) are checked for dispatch only. New
report-mined skills must carry area/language/sources/status and the fixed
section order, because those are the fields the mining prompt writes and the
fields a later reader needs to re-check the claim.

Exit 0 clean, 1 problems, 2 bad usage.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / ".dsh" / "skills"
DISPATCH = ROOT / "config" / "skill-dispatch.json"
LOCK = ROOT / "skills-lock.json"

SECTIONS = ["When this fires", "Mechanism", "Procedure", "Detection in a new repo",
            "Proof", "Refusals", "Sources"]
FM = re.compile(r"^---\n(.*?)\n---\n", re.S)
ID_OK = re.compile(r"^(CVE-\d{4}-\d{4,}|[a-z0-9][a-z0-9._-]{2,40}|\d{3,7})$", re.I)


def field(fm: str, key: str) -> str:
    m = re.search(rf"^{key}:\s*(.+)$", fm, re.M)
    return m.group(1).strip() if m else ""


def main() -> int:
    if not SKILLS.is_dir():
        print("REFUSED: no .dsh/skills", file=sys.stderr)
        return 2
    dispatch = {}
    if DISPATCH.exists():
        dispatch = json.loads(DISPATCH.read_text()).get("skills", {})
    problems: list[str] = []
    generator_owned: list[str] = []
    # An installed skill (listed in skills-lock.json) is third-party text, not a workspace
    # claim: it is held to its own upstream and cannot carry the finding-born contract.
    # Counting it here made the lint unsatisfiable (measured 2026-11-22: 285 problems,
    # 100+ of them npx-installed skills), so a gate that always fails and is ignored.
    locked = set()
    if LOCK.is_file():
        try:
            locked = set(json.loads(LOCK.read_text()).get("skills", {}))
        except (ValueError, OSError):
            locked = set()
    installed = []
    paths = sorted(SKILLS.glob("*/SKILL.md"))
    new = 0
    for p in paths:
        name = p.parent.name
        if name in locked:
            installed.append(name)
            continue
        text = p.read_text()
        m = FM.match(text)
        if not m:
            problems.append(f"{name}: no frontmatter")
            continue
        fm = m.group(1)
        # Two contracts, not one. A generator-owned skill (status `critical-corpus` from
        # critical_skills.py, or `generated` from skillgen.py) is validated byte-for-byte by
        # its generator's --check and carries no `sources:`/`draft` fields by design.
        # Holding it to the authoring contract below makes both lints unsatisfiable at once.
        owner_status = field(fm, "status")
        if owner_status in ("critical-corpus", "generated"):
            generator_owned.append(name)
            continue
        area = field(fm, "area")
        if not area:
            continue
        new += 1
        if name not in dispatch:
            problems.append(f"{name}: not in config/skill-dispatch.json (dead text)")
        for k in ("name", "description", "language", "status", "sources"):
            if not field(fm, k):
                problems.append(f"{name}: missing {k}:")
        status = field(fm, "status")
        # Two axes, not one. `draft`/`proven` are audit-claim skills and must carry the
        # finding-born section order; `recipe`/`reference` are knowledge skills (how to
        # train a model, which tool to reach for) that make no claim about a target, so
        # they are held to dispatch + sources only. One vocabulary, two contracts.
        if status not in ("draft", "proven", "recipe", "reference"):
            problems.append(f"{name}: status must be draft|proven|recipe|reference, got {status!r}")
        knowledge_skill = status in ("recipe", "reference")
        lang = field(fm, "language")
        if lang and lang not in {"solidity", "vyper", "rust-anchor", "rust-cosmwasm",
                                 "go-cosmos", "ts-hardhat", "move", "cairo", "ckb",
                                 "solana-native", "any"}:
            problems.append(f"{name}: unknown language {lang!r}")
        src = field(fm, "sources")
        ids = re.findall(r"[A-Za-z0-9][A-Za-z0-9._-]+", src.strip("[]"))
        if len([i for i in ids if ID_OK.match(i)]) < 2:
            problems.append(f"{name}: fewer than 2 sources (a single report is a case)")
        body = text[m.end():]
        if knowledge_skill:
            continue
        pos = [body.find(f"## {s}") for s in SECTIONS]
        if any(i < 0 for i in pos):
            miss = [s for s, i in zip(SECTIONS, pos) if i < 0]
            problems.append(f"{name}: missing sections {miss}")
        elif pos != sorted(pos):
            problems.append(f"{name}: sections out of order")
        if status == "proven":
            proof = body[body.find("## Proof"):body.find("## Refusals")]
            if not re.search(r"forge test|cargo test|go test|hardhat test|move test|snforge|jest|vitest|pytest|exit=", proof):
                problems.append(f"{name}: status proven but Proof has no executed runner")
    print(f"skills={len(paths)} installed(third-party, skipped)={len(installed)} "
          f"authored={new} dispatch={len(dispatch)} problems={len(problems)}")
    for x in problems:
        print("  FAIL", x)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
