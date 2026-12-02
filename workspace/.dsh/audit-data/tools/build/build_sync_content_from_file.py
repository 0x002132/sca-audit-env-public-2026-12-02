#!/usr/bin/env python3
"""Copy file bodies into the content column where the DB is thinner.

34 findings have a healthy .md on disk while the `content` column is thin, so
full-text search cannot find them even though the text exists. The repair pass
produced this deliberately: its guard skips any file that is already longer
than the recovered text, which protects the file but leaves the column behind.

This is the only repair in this session that touches neither side destructively
-- it reads the file body and writes the column. Files are never opened for
writing, so it cannot shrink anything by construction.
"""
import hashlib
import sqlite3
from pathlib import Path

DB = Path("solodit.db")
THIN = 400


def split_header(text):
    lines = text.splitlines()
    for i, ln in enumerate(lines[:60]):
        if ln.strip() == "---":
            return "\n".join(lines[:i + 1]), "\n".join(lines[i + 1:])
    return "", text


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id, title, impact, md_path, content, LENGTH(content) L "
        "FROM findings WHERE md_path IS NOT NULL").fetchall()

    fixed = 0
    unchanged = 0
    skipped_short = 0
    for r in rows:
        db_len = r["L"] or 0
        p = Path(r["md_path"])
        if not p.exists():
            continue
        head, body = split_header(p.read_text(encoding="utf-8", errors="replace"))
        body = body.strip()
        if len(body) <= max(db_len, THIN):
            if db_len < THIN:
                skipped_short += 1
            continue
        if len(body) <= db_len:
            unchanged += 1
            continue
        conn.execute("UPDATE findings SET content=?, content_hash=? WHERE id=?",
                     (body, hashlib.sha256(body.encode("utf-8")).hexdigest(), r["id"]))
        fixed += 1

    conn.commit()
    cur = conn.cursor()
    cur.execute("""INSERT OR IGNORE INTO findings_fts(rowid,title,content,tags,protocol_name,firm_name)
                   SELECT id,title,content,tags,protocol_name,firm_name FROM findings""")
    conn.execute("ANALYZE")
    conn.commit()

    print(f"kolom content disamakan dengan isi file : {fixed:,}")
    print(f"kolom sudah lebih panjang (tidak diubah) : {unchanged:,}")
    print(f"keduanya masih tipis (sumber memang pendek): {skipped_short:,}")

    zero = conn.execute(
        "SELECT COUNT(*) FROM findings WHERE LENGTH(content)=0").fetchone()[0]
    thin = conn.execute(
        "SELECT COUNT(*) FROM findings WHERE LENGTH(content) < ?", (THIN,)).fetchone()[0]
    tot = conn.execute("SELECT SUM(LENGTH(content)) FROM findings").fetchone()[0]
    print(f"\nbaris content 0B       : {zero:,}")
    print(f"baris content <400B    : {thin:,}")
    print(f"total char content     : {tot:,}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
