#!/usr/bin/env python3
"""map_purpose — fill a MAP.md purpose cell from the file's own words.

  map_purpose.py --maps maps/<name> --root targets/<repo> [--check]

`map_gate.py` refuses a MAP.md that still says "purpose not stated". The purpose
must come from the file, not from imagination, so this script reads, in order:
a Solidity NatSpec title, a TS/JS block or line comment, a Rust `//!`/`///`
doc line, or — when the file carries no doc — its exported symbols. A file with
neither gets `data/other file (<ext>), no code`, which is a fact, not a claim.

It only rewrites the purpose cell of rows whose purpose is the placeholder.
--check reports how many rows still need a purpose without writing.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

PLACEHOLDER = "purpose not stated"


def first_doc(text: str, suffix: str) -> str | None:
    lines = text.splitlines()
    if suffix == ".sol":
        for i, raw in enumerate(lines[:120]):
            s = raw.strip()
            if s.startswith("/**"):
                chunk = [s[3:].strip()]
                for nxt in lines[i + 1 : i + 8]:
                    t = nxt.strip().lstrip("*").strip()
                    if t.startswith("/") or t.endswith("*/"):
                        break
                    if t:
                        chunk.append(t)
                    if "*/" in nxt:
                        break
                joined = " ".join(c for c in chunk if c)
                return joined or None
            if s.startswith("///") or s.startswith("//"):
                t = s.lstrip("/").strip()
                if t and not t.startswith("SPDX") and not t.startswith("pragma"):
                    return t
        return None
    if suffix in (".ts", ".tsx", ".js", ".mjs", ".cjs"):
        block = re.search(r"/\*\*(.+?)\*/", text, re.S)
        if block:
            body = " ".join(
                ln.strip().lstrip("*").strip()
                for ln in block.group(1).splitlines()
                if ln.strip().lstrip("*").strip()
            )
            if body:
                return body[:200]
        for raw in lines[:60]:
            s = raw.strip()
            if s.startswith("//") and not s.startswith("//!"):
                t = s.lstrip("/").strip()
                if t:
                    return t
        return None
    if suffix == ".rs":
        for raw in lines[:120]:
            s = raw.strip()
            if s.startswith("//!") or s.startswith("///"):
                t = s.lstrip("/").lstrip("!").strip()
                if t:
                    return t
        return None
    for raw in lines[:60]:
        s = raw.strip()
        if s.startswith("#") and not s.startswith("#!"):
            return s.lstrip("#").strip()
        if s.startswith("//") or s.startswith("--"):
            t = s.lstrip("/").lstrip("-").strip()
            if t:
                return t
    return None


def symbols(text: str, suffix: str) -> list[str]:
    pats = {
        ".sol": r"^\s*(?:function|contract|library|interface|struct|event|error)\s+([A-Za-z_][A-Za-z0-9_]*)",
        ".rs": r"^\s*(?:pub\s+)?(?:fn|struct|enum|trait|impl|const)\s+([A-Za-z_][A-Za-z0-9_]*)",
        ".ts": r"^\s*export\s+(?:default\s+)?(?:async\s+)?(?:function|const|let|class|interface|type|enum)\s+([A-Za-z_][A-Za-z0-9_]*)",
        ".tsx": r"^\s*export\s+(?:default\s+)?(?:async\s+)?(?:function|const|let|class|interface|type|enum)\s+([A-Za-z_][A-Za-z0-9_]*)",
        ".js": r"^\s*(?:export\s+)?(?:async\s+)?(?:function|const|class)\s+([A-Za-z_][A-Za-z0-9_]*)",
        ".py": r"^\s*(?:def|class)\s+([A-Za-z_][A-Za-z0-9_]*)",
        ".move": r"^\s*(?:public\s+)?(?:entry\s+)?fun\s+([A-Za-z_][A-Za-z0-9_]*)",
    }
    pat = pats.get(suffix)
    if not pat:
        return []
    seen: list[str] = []
    for m in re.finditer(pat, text, re.M):
        name = m.group(1)
        if name not in seen:
            seen.append(name)
        if len(seen) >= 6:
            break
    return seen


def purpose_for(path: Path, suffix: str) -> str:
    try:
        text = path.read_text(errors="replace")
    except OSError:
        return f"unreadable file ({suffix or 'no extension'})"
    doc = first_doc(text, suffix)
    if doc:
        return doc.replace("|", "/").strip()[:180]
    syms = symbols(text, suffix)
    if syms:
        return ("exports: " + ", ".join(syms)).replace("|", "/")
    return f"data/other file ({suffix or 'no extension'}), no code declared"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--maps", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    maps = Path(a.maps)
    root = Path(a.root)
    md_path = maps / "MAP.md"
    if not md_path.is_file():
        print(f"no MAP.md under {maps}", file=sys.stderr)
        return 2
    rows = md_path.read_text().splitlines()
    pending = [l for l in rows if l.startswith("| `") and PLACEHOLDER in l]
    if a.check:
        print(f"map_purpose: {len(pending)} row(s) still '{PLACEHOLDER}' in {md_path}")
        return 1 if pending else 0

    filled = 0
    out: list[str] = []
    for line in rows:
        if not (line.startswith("| `") and PLACEHOLDER in line):
            out.append(line)
            continue
        cells = line.split(" | ")
        if len(cells) < 3:
            out.append(line)
            continue
        rel = cells[0].strip().strip("`")
        suffix = Path(rel).suffix
        purpose = purpose_for(root / rel, suffix)
        cells[2] = purpose if purpose else f"data/other file ({suffix or 'none'}), no code declared"
        out.append(" | ".join(cells))
        filled += 1
    md_path.write_text("\n".join(out) + "\n")
    print(f"map_purpose: filled {filled} purpose cell(s) in {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
