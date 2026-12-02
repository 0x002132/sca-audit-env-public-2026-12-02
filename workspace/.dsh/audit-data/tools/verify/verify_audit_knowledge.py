#!/usr/bin/env python3
"""Audit every knowledge file for link-only content and truncation.

Measures, per file:
  chars          total size
  link_count     outbound http(s) links
  prose_lines    lines that are actual sentences (not list/link/table chrome)
  link_density   links per 1000 chars - high means it is a directory, not content
  truncated      ends mid-sentence, or carries an obvious cut marker

A file is flagged LINK_HEAVY when links dominate and prose is thin.
"""
import re
import sqlite3
from pathlib import Path

ROOT = Path("knowledge")
URL = re.compile(r"https?://")
CHROME = re.compile(r"^\s*(-|\*||\d+\.|\||\[|!|>|#{1,6}\s|<)")


def audit(p: Path):
    t = p.read_text(encoding="utf-8", errors="replace")
    chars = len(t)
    links = len(URL.findall(t))
    lines = t.splitlines()
    prose = [l for l in lines
             if l.strip() and not CHROME.match(l) and not URL.search(l) and len(l.strip()) > 40]
    # truncation heuristics
    tail = t.rstrip()[-160:]
    truncated = bool(re.search(r"\.\.\.\s*$", tail)) or "..." in t[-40:]
    emptyish = chars < 900
    density = round(links * 1000 / chars, 1) if chars else 0
    return {
        "path": str(p.relative_to(ROOT)), "chars": chars, "links": links,
        "prose_lines": len(prose), "density": density,
        "link_heavy": links >= 8 and len(prose) < 25,
        "truncated": truncated, "emptyish": emptyish,
        "prose_ratio": round(len(prose) * 1000 / chars, 1) if chars else 0,
    }


def main():
    files = sorted(ROOT.rglob("*.md"))
    rows = [audit(p) for p in files]
    flagged = [r for r in rows if r["link_heavy"]]
    trunc = [r for r in rows if r["truncated"]]
    thin = [r for r in rows if r["emptyish"]]

    print(f"total files: {len(rows)}")
    print(f"  LINK_HEAVY (isi utamanya link) : {len(flagged)}")
    print(f"  TRUNCATED (terpotong)          : {len(trunc)}")
    print(f"  THIN (<900 char)               : {len(thin)}")
    print(f"  total char                     : {sum(r['chars'] for r in rows):,}")

    print("\n=== LINK_HEAVY ===")
    for r in sorted(flagged, key=lambda x: -x["density"])[:20]:
        print(f"  {r['density']:>7.1f} link/1k | prose {r['prose_lines']:>4} | {r['chars']:>7,} | {r['path'][:78]}")

    print("\n=== TRUNCATED (paling besar) ===")
    for r in sorted(trunc, key=lambda x: -x["chars"])[:15]:
        print(f"  {r['chars']:>7,} | links {r['links']:>4} | {r['path'][:80]}")

    print("\n=== THIN (<900 char) ===")
    for r in sorted(thin, key=lambda x: x["chars"])[:15]:
        print(f"  {r['chars']:>6,} | links {r['links']:>4} | {r['path'][:80]}")

    print("\n=== 8 FILE TERBAIK (paling berisi prosa) ===")
    good = sorted(rows, key=lambda x: -x["prose_lines"])[:8]
    for r in good:
        print(f"  prose {r['prose_lines']:>5} | {r['chars']:>7,} | {r['path'][:78]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
