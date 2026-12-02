#!/usr/bin/env python3
"""Find which files the restore rewrote, and whether any shrank.

Net disk size rose by 130,136 bytes and no file was deleted, so a global
comparison hides a single file collapsing from 189 KB to 5 KB. The only rows
the restore touched are the ones in _raw/restore/originals.jsonl, so this
walks exactly those, reports the file size now against the new content length,
and flags any file whose body is far smaller than its own source report.
"""
import json
import sqlite3
from pathlib import Path

BACKUP = Path("_raw/restore/originals.jsonl")
DB = Path("solodit.db")


def main():
    ids = []
    for line in BACKUP.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip():
            ids.append(json.loads(line)["id"])
    ids = sorted(set(ids))
    print(f"baris yang disentuh restore: {len(ids):,}")

    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    rows = []
    for i in range(0, len(ids), 900):
        chunk = ids[i:i + 900]
        rows += conn.execute(
            "SELECT id, impact, title, md_path, LENGTH(content) L, source_link "
            "FROM findings WHERE id IN (%s)" % ",".join("?" * len(chunk)),
            chunk).fetchall()

    sizes = []
    for r in rows:
        p = Path(r["md_path"]) if r["md_path"] else None
        if not p or not p.exists():
            sizes.append((0, r, "FILE HILANG"))
            continue
        sizes.append((p.stat().st_size, r, "ada"))

    sizes.sort(key=lambda x: x[0])
    print(f"ukuran berkas hasil restore, 12 terkecil:")
    for sz, r, note in sizes[:12]:
        print(f"  {sz:>8,}B  {r['impact']:8s} content={r['L']:>6}B  {note}  "
              f"{str(r['title'])[:40]}")

    print(f"\nukuran berkas hasil restore, 6 terbesar:")
    for sz, r, note in sizes[-6:]:
        print(f"  {sz:>8,}B  {r['impact']:8s} content={r['L']:>6}B  {str(r['title'])[:44]}")

    missing = [r for _, r, n in sizes if n == "FILE HILANG"]
    print(f"\nfile hilang di antara baris tersentuh: {len(missing)}")

    # Any touched file that is now tiny while its title is long is the suspect.
    suspect = [(sz, r) for sz, r, _ in sizes if sz < 1200 and (r["L"] or 0) > 200]
    print(f"file <1.200B padahal content lebih panjang: {len(suspect)}")
    for sz, r in suspect[:8]:
        print(f"  file={sz:>6}B content={r['L']:>6}B  {str(r['title'])[:52]}")
        print(f"      {r['source_link']}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
