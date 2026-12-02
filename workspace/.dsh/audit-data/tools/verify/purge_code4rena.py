#!/usr/bin/env python3
"""Remove every Code4rena row and file so the source can be rebuilt cleanly.

The first two builds were wrong in opposite directions. Build one added only
2 CRITICAL findings because the heading regex allowed a single "[" while the
era-2021 reports use "[[H-01]", so 104 contests yielded nothing. Build two
added a fallback that treated a whole report file as one finding and graded it
by the word "critical" in the severity-criteria preamble, producing 1613
mislabeled CRITICAL rows titled "report".

Neither set is salvageable by patching individual rows, so the source is wiped
and rebuilt from _raw/c4, which is the verified layer.
"""
import sqlite3
import sys
from pathlib import Path

DB = Path("solodit.db")


def main():
    conn = sqlite3.connect(DB)
    cur = conn.cursor()

    rows = cur.execute(
        "SELECT id, md_path FROM findings WHERE source = 'code4rena'").fetchall()
    removed_files = 0
    for _id, mp in rows:
        if not mp:
            continue
        p = Path(mp)
        if p.exists():
            p.unlink()
            removed_files += 1
            parent = p.parent
            # Prune now-empty severity/language/tag directories upward.
            for _ in range(3):
                if parent == Path("solodit") or not parent.exists():
                    break
                try:
                    parent.rmdir()
                except OSError:
                    break
                parent = parent.parent

    ids = [_id for _id, _ in rows]
    for i in range(0, len(ids), 900):
        chunk = ids[i:i + 900]
        cur.execute("DELETE FROM findings_fts WHERE rowid IN (%s)"
                    % ",".join("?" * len(chunk)), chunk)
    cur.execute("DELETE FROM findings WHERE source = 'code4rena'")
    conn.commit()

    n = cur.execute("SELECT COUNT(*) FROM findings").fetchone()[0]
    print(f"baris code4rena dihapus : {len(rows):,}")
    print(f"file .md dihapus        : {removed_files:,}")
    print(f"sisa findings           : {n:,}")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
