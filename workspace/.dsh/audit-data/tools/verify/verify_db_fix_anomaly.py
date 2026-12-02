#!/usr/bin/env python3
"""Fix two defects found by db_anomaly_check.py.

1. Ligature damage in titles. The source files carry typographic ligatures
   (U+FB00 ff, U+FB01 fi, U+FB02 fl, U+FB03 ffi, U+FB04 ffl, U+FB05/06 st)
   which survive into titles, so text search for "overflow" misses "overﬂow".
   They are expanded in both title and content.

2. Cantina md_path was written relative to knowledge/ but is read relative to
   the workspace root, so 102 rows pointed at files that do not exist.

Both counts are re-measured afterwards so the result is verified, not assumed.
"""
import sqlite3
from pathlib import Path

DB = Path("solodit.db")

LIGATURES = {
    "\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl",
    "\ufb03": "ffi", "\ufb04": "ffl", "\ufb05": "st", "\ufb06": "st",
    "\u0153": "oe", "\u00e6": "ae",
}
LIG_SQL = ("title LIKE '%\ufb00%' OR title LIKE '%\ufb01%' OR title LIKE '%\ufb02%' "
           "OR title LIKE '%\ufb03%' OR title LIKE '%\ufb04%' OR title LIKE '%\ufb05%' "
           "OR title LIKE '%\ufb06%' OR title LIKE '%\u0153%' OR title LIKE '%\u00e6%'")


def de_ligature(s):
    if not s:
        return s
    for k, v in LIGATURES.items():
        if k in s:
            s = s.replace(k, v)
    return s


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    before = cur.execute(f"SELECT COUNT(*) FROM findings WHERE {LIG_SQL}").fetchone()[0]
    print(f"judul terdampak ligatur : {before:,}")

    fixed = 0
    for r in cur.execute("SELECT id, title, content FROM findings").fetchall():
        nt = de_ligature(r["title"])
        nc = de_ligature(r["content"])
        if nt != r["title"] or nc != r["content"]:
            cur.execute("UPDATE findings SET title=?, content=?, title_norm=? WHERE id=?",
                        (nt, nc, (nt or "").lower(), r["id"]))
            fixed += 1
    print(f"baris diperbaiki        : {fixed:,}")

    wrong = cur.execute(
        "SELECT COUNT(*) FROM findings WHERE source='cantina' AND md_path<>'' "
        "AND md_path NOT LIKE 'knowledge/%'").fetchone()[0]
    cur.execute("UPDATE findings SET md_path='knowledge/'||md_path "
                "WHERE source='cantina' AND md_path<>'' AND md_path NOT LIKE 'knowledge/%'")
    conn.commit()
    print(f"md_path Cantina dikoreksi: {wrong:,}")

    present = 0
    missing = []
    for r in cur.execute("SELECT id, md_path FROM findings WHERE md_path<>''"):
        if Path(r["md_path"]).exists():
            present += 1
        else:
            missing.append((r["id"], r["md_path"]))
    total_paths = cur.execute("SELECT COUNT(*) FROM findings WHERE md_path<>''").fetchone()[0]
    print(f"\nmd_path total            : {total_paths:,}")
    print(f"  file ada               : {present:,}")
    print(f"  file hilang            : {len(missing):,}")
    for i, p in missing[:6]:
        print(f"    id={i}  {p[:82]}")

    print("\n=== VERIFIKASI ===")
    left = cur.execute(f"SELECT COUNT(*) FROM findings WHERE {LIG_SQL}").fetchone()[0]
    print(f"  sisa judul ber-ligatur : {left}  (harus 0)")
    n = cur.execute("SELECT COUNT(*) FROM findings WHERE lower(title) LIKE '%overflow%'").fetchone()[0]
    print(f"  judul cocok 'overflow' : {n:,}  (sebelumnya terpotong ligatur)")
    print(f"  duplikat dedupe_key    : "
          f"{cur.execute('SELECT COUNT(*) FROM (SELECT dedupe_key FROM findings GROUP BY dedupe_key HAVING COUNT(*)>1)').fetchone()[0]}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
