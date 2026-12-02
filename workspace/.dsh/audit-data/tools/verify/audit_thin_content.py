#!/usr/bin/env python3
"""Measure how many findings have empty or stub content, per source.

A finding whose `content` is empty cannot be searched, read or audited, so it
is a row without a payload -- exactly what "semua finding harus ada isinya"
rules out. The 286 shared content_hash groups turned out to be 781 such stubs
colliding by accident, all inside `solodit`, so this widens the check to the
whole corpus and reports the true size of the gap per source.
"""
import collections
import sqlite3
from pathlib import Path

DB = Path("solodit.db")
BUCKETS = [(0, 0, "kosong (0B)"), (1, 99, "1-99B"), (100, 399, "100-399B"),
           (400, 1999, "400B-1.999B"), (2000, 10**9, ">=2.000B (sehat)")]


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT source, LENGTH(content) L FROM findings").fetchall()

    per = collections.defaultdict(collections.Counter)
    for src, L in rows:
        L = L or 0
        for lo, hi, name in BUCKETS:
            if lo <= L <= hi:
                per[src][name] += 1
                break

    names = [n for _, _, n in BUCKETS]
    print(f"{'source':14s}" + "".join(f"{n:>18}" for n in names) + f"{'TOTAL':>9}")
    totals = collections.Counter()
    for src, cnt in sorted(per.items(), key=lambda x: -sum(x[1].values())):
        tot = sum(cnt.values())
        print(f"{src:14s}" + "".join(f"{cnt.get(n,0):>18,}" for n in names) + f"{tot:>9,}")
        for n in names:
            totals[n] += cnt.get(n, 0)
    print(f"{'TOTAL':14s}" + "".join(f"{totals[n]:>18,}" for n in names)
          + f"{sum(totals.values()):>9,}")

    thin = totals["kosong (0B)"] + totals["1-99B"] + totals["100-399B"]
    print(f"\nfinding TANPA isi berguna (<400B): {thin:,}")
    pct = thin * 100 / max(sum(totals.values()), 1)
    print(f"proporsi                        : {pct:.2f}%")

    print("\n=== contoh baris paling tipis per sumber ===")
    for src in per:
        r = conn.execute(
            "SELECT native_id, title, impact, LENGTH(content) L, md_path "
            "FROM findings WHERE source=? ORDER BY LENGTH(content) LIMIT 2",
            (src,)).fetchall()
        for x in r:
            print(f"  {src:11s} {x['L']:>5}B  {x['impact']:8s} {str(x['title'])[:52]}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
