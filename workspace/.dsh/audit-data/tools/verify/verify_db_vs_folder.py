#!/usr/bin/env python3
"""Decide whether thin content lives in the DB, in the folder, or in both.

Every finding is stored twice: in the `content` column and again as a .md file
under solodit/. Those can drift independently -- a build can write a row and
skip the file, or a repair can rewrite one and not the other -- so "which side
is broken" cannot be answered from either side alone. For each thin row this
reads the file, isolates the body after the metadata header, and compares the
two lengths, then buckets the result.
"""
import sqlite3
from collections import Counter
from pathlib import Path

DB = Path("solodit.db")
THIN = 400


def body_of(path):
    """Length of the text after the metadata block, excluding the header."""
    try:
        t = Path(path).read_text(encoding="utf-8", errors="replace")
    except Exception:
        return None, None
    # Header is "# title" + "- **Key:** value" lines, closed by a --- rule.
    lines = t.splitlines()
    cut = 0
    for i, ln in enumerate(lines[:40]):
        if ln.strip() == "---":
            cut = i + 1
            break
    body = "\n".join(lines[cut:]).strip()
    return len(t), len(body)


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id, impact, title, content, md_path, LENGTH(content) L "
        "FROM findings WHERE md_path IS NOT NULL").fetchall()

    buckets = Counter()
    samples = {}
    for r in rows:
        db_len = r["L"] or 0
        p = Path(r["md_path"])
        if not p.exists():
            buckets["file hilang"] += 1
            samples.setdefault("file hilang", []).append((r["impact"], r["title"], db_len, 0))
            continue
        total, body = body_of(p)
        body = body or 0
        db_thin = db_len < THIN
        file_thin = body < THIN
        if not db_thin and not file_thin:
            buckets["keduanya sehat"] += 1
        elif db_thin and file_thin:
            key = "keduanya tipis (sumbernya memang pendek)"
            buckets[key] += 1
            samples.setdefault(key, []).append((r["impact"], r["title"], db_len, body))
        elif db_thin:
            key = "DB tipis, file sehat"
            buckets[key] += 1
            samples.setdefault(key, []).append((r["impact"], r["title"], db_len, body))
        else:
            key = "file tipis, DB sehat"
            buckets[key] += 1
            samples.setdefault(key, []).append((r["impact"], r["title"], db_len, body))

    print(f"=== perbandingan kolom content vs badan file .md  ({len(rows):,} baris) ===")
    for k, v in buckets.most_common():
        print(f"  {v:>7,}  {k}")

    for key in ("file hilang", "DB tipis, file sehat", "file tipis, DB sehat",
                "keduanya tipis (sumbernya memang pendek)"):
        if key in samples and samples[key]:
            print(f"\n=== {key} — contoh ===")
            for sev, title, dl, fl in samples[key][:5]:
                print(f"  {sev:9s} DB={dl:>6}B  file={fl:>6}B  {str(title)[:50]}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
