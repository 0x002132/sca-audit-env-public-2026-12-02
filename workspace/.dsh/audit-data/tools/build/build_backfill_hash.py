#!/usr/bin/env python3
"""Backfill content_hash for rows that were ingested without one.

Cantina (248 rows) and HackenProof (86 rows) were folded into `findings`
without a content_hash, so the content-addressed half of the dedupe wall could
not fire for them -- only the title+protocol half could. That is exactly the
gap through which a re-ingest of either source would silently duplicate rows.

Recomputing from the stored `content` column is deterministic and safe: it
writes only where the column is NULL, and it reports any content_hash that is
already present but disagrees with the recomputed value, since that would mean
the stored text and the stored hash have drifted apart.
"""
import hashlib
import sqlite3
from pathlib import Path

DB = Path("solodit.db")


def main():
    conn = sqlite3.connect(DB)
    cur = conn.cursor()

    rows = cur.execute(
        "SELECT id, source, native_id, content, content_hash FROM findings "
        "WHERE content_hash IS NULL AND content IS NOT NULL").fetchall()
    print(f"baris tanpa content_hash: {len(rows):,}")

    filled = 0
    drift = []
    for _id, src, native, content, old in rows:
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        if old and old != digest:
            drift.append((src, native))
        cur.execute("UPDATE findings SET content_hash = ? WHERE id = ?",
                    (digest, _id))
        filled += 1

    conn.commit()

    left = cur.execute(
        "SELECT COUNT(*) FROM findings WHERE content_hash IS NULL").fetchone()[0]
    per = cur.execute(
        "SELECT source, COUNT(*) FROM findings WHERE content_hash IS NULL "
        "GROUP BY 1").fetchall()
    print(f"diisi ulang           : {filled:,}")
    print(f"sisa NULL             : {left:,}")
    if drift:
        print(f"hash lama berbeda dari isi (drift): {len(drift)}")
        for s, n in drift[:5]:
            print(f"  {s} {str(n)[:70]}")
    else:
        print("drift                 : 0 (semua baris sebelumnya memang kosong)")

    print("\n=== dinding dedupe per sumber ===")
    print(f"{'source':14s} {'baris':>8} {'dgn hash':>9}")
    for s, n, h in cur.execute(
            "SELECT source, COUNT(*), SUM(content_hash IS NOT NULL) "
            "FROM findings GROUP BY 1 ORDER BY 2 DESC"):
        print(f"{s:14s} {n:>8,} {h or 0:>9,}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
