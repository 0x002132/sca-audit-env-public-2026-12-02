#!/usr/bin/env python3
"""Investigate the 286 groups whose rows share a byte-identical content_hash.

The owner's rule is that sources must not duplicate each other, and the
title+protocol key already holds at zero. But 286 content hashes still appear
more than once, which means identical text is stored under more than one row.
This separates same-source repeats from cross-source repeats and shows the
shortest offenders, because two stub-length findings can coincide by accident
while two long ones almost never do.
"""
import collections
import sqlite3
from pathlib import Path

DB = Path("solodit.db")
MIN_LEN = 400  # below this, coincidence is plausible and removal is unsafe


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row

    groups = conn.execute("""
        SELECT content_hash, COUNT(*) n FROM findings
        WHERE content_hash IS NOT NULL
        GROUP BY content_hash HAVING COUNT(*) > 1
        ORDER BY n DESC""").fetchall()

    total_rows = sum(g["n"] for g in groups)
    print(f"grup content_hash kembar : {len(groups):,}")
    print(f"baris di dalamnya        : {total_rows:,}")
    print(f"grup berisi >2 baris     : {sum(1 for g in groups if g['n'] > 2):,}")

    cross = same = 0
    examples = []
    short_groups = 0
    for g in groups:
        rows = conn.execute(
            "SELECT source, native_id, title, impact, LENGTH(content) L "
            "FROM findings WHERE content_hash = ?", (g["content_hash"],)).fetchall()
        sources = {r["source"] for r in rows}
        if len(sources) > 1:
            cross += 1
        else:
            same += 1
        if max(r["L"] for r in rows) < MIN_LEN:
            short_groups += 1
        if len(examples) < 8:
            examples.append((g["n"], max(r["L"] for r in rows), sources, rows))

    print(f"\ngrup lintas sumber       : {cross:,}   <-- melanggar aturan no-duplikat")
    print(f"grup dalam satu sumber   : {same:,}")
    print(f"grup semua isinya <{MIN_LEN}B  : {short_groups:,}   (kebetulan, tidak aman dihapus)")

    print("\n=== 8 contoh ===")
    for n, maxlen, sources, rows in examples:
        print(f"  {n}x  panjang maks {maxlen:,}B  sumber={sorted(sources)}")
        for r in rows[:3]:
            print(f"      [{r['source']:10s}] {r['impact']:8s} {str(r['title'])[:64]}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
