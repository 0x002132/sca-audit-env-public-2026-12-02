#!/usr/bin/env python3
"""Measure how much of the thin-content gap can be recovered locally.

Two candidate sources exist, ordered cheapest-first:
  1. _raw/findings.jsonl -- the 177 MB crawler export that seeded every
     source=solodit row. If the export carries a longer body than what reached
     the database, the loss happened during ingest and is fully recoverable
     offline.
  2. github.com/solodit/solodit_content -- what the thin rows' own source_link
     points at. Needed only for rows the export also leaves empty.

This reports the split before anything is written, so the recovery plan is
chosen on measurement rather than assumption.
"""
import json
import sqlite3
from collections import Counter
from pathlib import Path

EXPORT = Path("_raw/findings.jsonl")
DB = Path("solodit.db")
THIN = 400


def main():
    print("memuat ekspor ...")
    export = {}
    with EXPORT.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            export[d.get("id")] = d
    print(f"baris ekspor: {len(export):,}")

    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    thin = conn.execute(
        "SELECT id, native_id, title, content, LENGTH(content) L, origin "
        "FROM findings WHERE source='solodit' AND LENGTH(content) < ?",
        (THIN,)).fetchall()
    print(f"baris solodit tipis (<{THIN}B): {len(thin):,}")

    # native_id in the corpus carries the original crawler id.
    def key_of(native):
        try:
            return int(str(native).split("-")[0])
        except Exception:
            return None

    recoverable_local = 0
    still_empty = 0
    no_match = 0
    gains = Counter()
    samples_local, samples_remote = [], []

    for r in thin:
        k = key_of(r["native_id"])
        src = export.get(k)
        if src is None:
            no_match += 1
            continue
        body = (src.get("content") or "") + "\n\n" + (src.get("summary") or "")
        if len(body) > r["L"] + 50:
            recoverable_local += 1
            gains[min(len(body) // 1000 * 1000, 5000)] += 1
            if len(samples_local) < 4:
                samples_local.append((r["title"], r["L"], len(body)))
        else:
            still_empty += 1
            if len(samples_remote) < 6 and r["origin"]:
                samples_remote.append((r["title"], r["L"], src.get("source_link") or ""))

    print(f"\n=== HASIL ===")
    print(f"pulih dari ekspor lokal : {recoverable_local:,}")
    print(f"ekspor juga kosong      : {still_empty:,}")
    print(f"id tidak cocok          : {no_match:,}")

    print("\n=== contoh yang bisa dipulih lokal ===")
    for t, old, new in samples_local:
        print(f"  {old:>5}B -> {new:>6}B  {str(t)[:52]}")

    print("\n=== contoh yang perlu diambil dari sumber luar ===")
    for t, old, link in samples_remote:
        print(f"  {old:>5}B  {str(t)[:44]}")
        print(f"        {str(link)[:100]}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
