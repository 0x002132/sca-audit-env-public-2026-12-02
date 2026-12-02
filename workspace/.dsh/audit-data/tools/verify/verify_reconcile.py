#!/usr/bin/env python3
"""Reconcile solodit.db against the solodit/ tree, in both directions.

A corpus is only trustworthy when the index and the payload agree, and after
large ingestions they routinely drift: a row can point at a file that was
moved, and a file can exist without any row. Checking one direction hides the
other, so this reports both, plus the byte totals and the per-source and
per-severity breakdowns on each side.

Exit code is non-zero when the two sides disagree, so it can gate a release.
"""
import collections
import sqlite3
import sys
from pathlib import Path

DB = Path("solodit.db")
TREE = Path("solodit")
SEVERITIES = {"CRITICAL", "HIGH", "MEDIUM", "LOW", "GAS", "INSIGHT", "UNKNOWN"}


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row

    rows = conn.execute(
        "SELECT id, source, native_id, impact, md_path, content, LENGTH(content) AS clen "
        "FROM findings").fetchall()

    db_paths = {}
    orphan_path = []
    for r in rows:
        mp = r["md_path"]
        if not mp:
            orphan_path.append((r["source"], r["native_id"], "md_path kosong"))
            continue
        key = str(Path(mp))
        db_paths[key] = db_paths.get(key, 0) + 1
        if not Path(mp).exists():
            orphan_path.append((r["source"], r["native_id"], mp))

    disk_files = [p for p in TREE.rglob("*.md") if p.is_file()]
    disk_set = {str(p) for p in disk_files}
    db_set = set(db_paths)

    missing_on_disk = sorted(db_set - disk_set)
    extra_on_disk = sorted(disk_set - db_set)
    shared = db_set & disk_set

    dup_paths = {k: v for k, v in db_paths.items() if v > 1}
    disk_bytes = sum(p.stat().st_size for p in disk_files)
    db_chars = sum(r["clen"] or 0 for r in rows)

    print("=" * 74)
    print("REKONSILIASI solodit.db  <->  solodit/")
    print("=" * 74)
    print(f"baris findings (DB)        : {len(rows):>12,}")
    print(f"file .md (disk)            : {len(disk_files):>12,}")
    print(f"md_path cocok di disk      : {len(shared):>12,}")
    print(f"md_path TIDAK ada di disk  : {len(missing_on_disk):>12,}")
    print(f"file tanpa baris DB        : {len(extra_on_disk):>12,}")
    print(f"md_path dipakai >1 baris   : {len(dup_paths):>12,}")
    print()
    print(f"total byte di disk         : {disk_bytes:>12,}  ({disk_bytes/1024/1024:,.1f} MiB)")
    print(f"total char di kolom content: {db_chars:>12,}  ({db_chars/1024/1024:,.1f} MiB)")
    ratio = db_chars / disk_bytes if disk_bytes else 0
    print(f"rasio char/byte            : {ratio:>12.3f}  (1.0 = isi identik)")

    print("\n=== per sumber (DB) ===")
    print(f"{'source':16s} {'baris':>9} {'file unik':>10} {'hilang':>7}")
    per = collections.defaultdict(lambda: [0, set(), 0])
    miss_src = collections.Counter(str(x[0]) for x in orphan_path)
    for r in rows:
        e = per[r["source"]]
        e[0] += 1
        if r["md_path"]:
            e[1].add(str(Path(r["md_path"])))
    for src, (n, paths, _) in sorted(per.items(), key=lambda x: -x[1][0]):
        print(f"{src:16s} {n:>9,} {len(paths):>10,} {miss_src.get(src,0):>7,}")

    print("\n=== per severity (DB vs disk path) ===")
    print(f"{'severity':12s} {'baris DB':>9} {'folder disk':>12}")
    db_sev = collections.Counter(r["impact"] for r in rows)
    disk_sev = collections.Counter(
        p.relative_to(TREE).parts[0] for p in disk_files
        if len(p.relative_to(TREE).parts) > 1)
    for s in ["CRITICAL", "HIGH", "MEDIUM", "LOW", "GAS", "INSIGHT", "UNKNOWN"]:
        print(f"{s:12s} {db_sev.get(s,0):>9,} {disk_sev.get(s,0):>12,}")

    stray = {k: v for k, v in disk_sev.items() if k not in SEVERITIES}
    if stray:
        print("\nfolder tingkat-1 yang BUKAN severity:")
        for k, v in stray.items():
            print(f"  {k:20s} {v:>6} file")

    ok = not missing_on_disk and not extra_on_disk and not orphan_path
    if missing_on_disk:
        print(f"\n--- contoh md_path hilang ({len(missing_on_disk)}) ---")
        for x in missing_on_disk[:6]:
            print(f"  {x[:130]}")
    if extra_on_disk:
        print(f"\n--- contoh file tanpa baris ({len(extra_on_disk)}) ---")
        for x in extra_on_disk[:6]:
            print(f"  {x[:130]}")
    if dup_paths:
        print(f"\n--- md_path dipakai >1 baris ({len(dup_paths)}) ---")
        for k, v in list(dup_paths.items())[:5]:
            print(f"  {v}x  {k[:110]}")

    print("\n" + "=" * 74)
    print("HASIL:", "SESUAI" if ok else "TIDAK SESUAI — perlu diperbaiki")
    print("=" * 74)
    conn.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
