#!/usr/bin/env python3
"""hedge_lint — a maybe is not an analysis.

  hedge_lint.py <path...> [--json] [--strict]

Flags hedge words in notes, maps and claims: maybe, perhaps, possibly, might,
could be, seems, likely, probably, potentially, appears to, unclear, uncertain,
"i think", "i believe", "not sure", "suspect".

Exempt: a line that asks a question (`?`), a line that starts with `unknown:`,
`open question:`, `TODO:` or `untested:`, fenced code, inline code spans and
quoted text. Those are not hedges; they are named gaps.

Exit 1 when a hedge survives. A hedge is allowed only where the text says what
is missing and what would settle it.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HEDGES = [
    r"\bmaybe\b", r"\bperhaps\b", r"\bpossibly\b", r"\bmight\b", r"\bcould be\b",
    r"\bseems?\b", r"\blikely\b", r"\bprobably\b", r"\bpotentially\b",
    r"\bappears? to\b", r"\bunclear\b", r"\buncertain\b", r"\bi think\b",
    r"\bi believe\b", r"\bnot sure\b", r"\bwe suspect\b", r"\bsuspects?\b",
    r"\bpresumably\b", r"\bshould be fine\b", r"\bhard to say\b",
    # Indonesian narration of self-doubt (operator, 2026-11-24: "dan juga sering i think like maybe"):
    # an audit states what the code does or writes `unknown: <what settles it>`; "sepertinya" is a
    # missing measurement, not a softer claim.
    r"\bkayaknya\b", r"\bsepertinya\b", r"\bsepertinya\b", r"(?<!tidak )(?<!nggak )\bmungkin\b", r"\bbarangkali\b",
    r"\bkira[- ]kira\b", r"\bmestinya\b", r"\bsaya pikir\b", r"\bmenurut saya\b",
    r"\b(mungkin|sepertinya) (jadi|bisa|akan|ada)\b", r"\bIMO\b", r"\bin my opinion\b",
    r"\bi’d guess\b", r"\bi'd guess\b", r"\bi suspect\b",
]
PAT = re.compile("|".join(HEDGES), re.I)
EXEMPT = re.compile(r"^\s*(unknown|open question|todo|untested|gap)\s*:", re.I)
SKIP_DIRS = {".git", "node_modules", "out", "cache", "lib", "codebook"}
GENERATED = re.compile(r"(?:^|/)(?:CORPUS-[A-Z-]+\.tsv|CORPUS\.tsv|CORPUS-DIGEST\.tsv|FINDINGS-LOGIC\.md|FAULT-IMPLICATIONS\.md|CORPUS-CRITICAL-HIGH\.tsv|scripts-to-rules\.md)$")
# A capture is a program's bytes, not a claim about a target: compiler warnings ("which might be
# unexpected") and copied natspec ("could be") are quoted material, the same category chat-layers
# already sits in. Exempt the capture artefacts by path, never the notes written beside them.
CAPTURE = re.compile(r"(?:^|/)(?:poc|_poc|traces|ONCHAIN)/(?:[^/]+/)*(?:(?:output|trace|log|res)[^/]*$|(?:dep_res|outputs?|res)/[^/]+$)")
EXTS = {".md", ".tsv", ".txt"}


def files(paths: list[str]) -> list[Path]:
    out = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            out.extend(q for q in p.rglob("*")
                       if q.suffix in EXTS and not any(s in SKIP_DIRS for s in q.parts)
                       and "chat-layers" not in q.parts
                       and not GENERATED.search(str(q).replace("\\", "/"))
                       and not CAPTURE.search(str(q).replace("\\", "/")))
        elif p.is_file():
            if GENERATED.search(str(p).replace("\\", "/")):
                continue
            # A chat-layer file is a record of a dialogue, not a claim about a target: doc_hygiene
            # already exempts it for the same reason (it quotes other people's words).
            if "chat-layers" in p.parts:
                continue
            out.append(p)
    return sorted(set(out))


def strip_noise(line: str) -> str:
    line = re.sub(r"`[^`]*`", " ", line)
    line = re.sub(r'"[^"]{0,200}"', " ", line)
    # A word that is NAMED is not a word that is used: *maybe* in italics is a quotation of the
    # rule, exactly like `maybe` in a code span (measured 2026-11-23: six of eight hits in the
    # environment docs were the rule quoting itself).
    line = re.sub(r"\*[^*]{1,120}\*", " ", line)
    return line


def scan(text: str) -> list[tuple[int, int, str]]:
    hits, fenced = [], False
    for i, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith("```"):
            fenced = not fenced
            continue
        if fenced or "?" in line or EXEMPT.search(line):
            continue
        # A line that names the linter is documentation of the rule, not a hedge in a claim;
        # docs/chat-layers/ are dialogue records, exempt for the same reason doc_hygiene exempts them.
        if re.search(r"hedge_lint|hedge word", line, re.I):
            continue
        if re.search(r"Order \(m\d+\)|operator \(m\d+\)", line, re.I):
            continue
        clean = strip_noise(line)
        for m in PAT.finditer(clean):
            hits.append((i, m.start() + 1, m.group(0)))
    return hits


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--text", help="lint a string instead of files (the guard tools pass prose)")
    a = ap.parse_args()
    if a.text is not None:
        hits = scan(a.text)
        if a.json:
            print(json.dumps({"files": 1, "hits": len(hits), "report": {"<text>": hits}}, indent=2))
        else:
            print(f"files=1 hits={len(hits)}")
            for line, col, word in hits[:10]:
                print(f"  HEDGE <text>:{line}:{col} {word!r} — assert it, cite a line, or write `unknown: <what settles it>`")
        return 0 if not hits else 1
    if not a.paths:
        print("usage: hedge_lint.py [--text <string>] [--json] paths...", file=sys.stderr)
        return 2
    total, report = 0, {}
    for f in files(a.paths):
        hits = scan(f.read_text(errors="replace"))
        if hits:
            report[str(f)] = hits
            total += len(hits)
    if a.json:
        print(json.dumps({"files": len(report), "hits": total, "report": report}, indent=2))
    else:
        print(f"files={len(files(a.paths))} hits={total}")
        for f, hits in list(report.items())[:10]:
            for line, col, word in hits[:6]:
                print(f"  HEDGE {f}:{line}:{col} {word!r} — assert it, cite a line, or write `unknown: <what settles it>`")
    return 0 if total == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
