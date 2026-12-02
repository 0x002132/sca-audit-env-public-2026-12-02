#!/usr/bin/env python3
"""corpus_section.py - deterministic section extraction from a corpus finding.

The corpus bodies are markdown but the structure is inconsistent. A 48-row
sample: average 4,739 chars (min 724, max 30,000), 15/48 with no heading at
all, and `## Root cause` appearing twice. The common headings are `Proof of
Concept`, `Recommended Mitigation Steps`, `Description`, `Impact`. So the
extractor does not require a section; it records which one it used, so the
CORPUS-MAP can cite the source and the body hash.

Usage:
  python3 scripts/corpus_section.py --id 23103
  python3 scripts/corpus_section.py --body-file /tmp/body.txt
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
AUDIT_BRAIN = os.path.join(HERE, "audit_brain.py")

ROOT_CAUSE_HEADINGS = (
    "root cause",
    "vulnerability detail",
    "vulnerability details",
    "description",
    "summary",
    "impact details",
    "impact",
    "brief/intro",
    "context",
)
HEADING_RE = re.compile(r"(?m)^(#{1,4})\s*(.+?)\s*$")


def split_sections(content: str) -> dict:
    sections = {}
    matches = list(HEADING_RE.finditer(content or ""))
    for index, match in enumerate(matches):
        title = match.group(2).strip()
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(content)
        sections.setdefault(title, content[start:end].strip())
    return sections


def pick_root_cause(content: str, sections: dict):
    for wanted in ROOT_CAUSE_HEADINGS:
        for title, text in sections.items():
            if title.lower().startswith(wanted) and len(text.strip()) >= 20:
                return text.strip(), title
    for paragraph in re.split(r"\n\s*\n", content or ""):
        value = (paragraph or "").strip()
        if value and not value.startswith("#") and not value.startswith("[") and len(value) >= 40:
            return value[:4000], "(body)"
    return "", ""


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract sections and the body hash from a corpus finding.")
    parser.add_argument("--id", type=int, dest="finding_id")
    parser.add_argument("--body-file")
    parser.add_argument("--max-chars", type=int, default=20000)
    args = parser.parse_args()

    if args.finding_id:
        proc = subprocess.run(
            [sys.executable, AUDIT_BRAIN, "finding", "--id", str(args.finding_id), "--max-chars", str(args.max_chars)],
            capture_output=True,
            text=True,
        )
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError as error:
            print(json.dumps({"error": f"cannot fetch finding {args.finding_id}: {error}"}))
            return 1
    elif args.body_file:
        with open(args.body_file, encoding="utf-8", errors="ignore") as handle:
            content = handle.read()
        data = {"content": content}
    else:
        parser.error("--id or --body-file is required")
        return 2

    content = data.get("content") or ""
    sections = split_sections(content)
    root_cause, source = pick_root_cause(content, sections)
    result = {
        "finding_id": data.get("finding_id") or args.finding_id,
        "impact": data.get("impact"),
        "protocol": data.get("protocol"),
        "content_chars": data.get("content_chars") or len(content),
        "content_sha256": data.get("content_sha256") or hashlib.sha256(content.encode()).hexdigest(),
        "sections": {key: value[:4000] for key, value in sections.items()},
        "root_cause": root_cause[:4000],
        "root_cause_source": source,
    }
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
