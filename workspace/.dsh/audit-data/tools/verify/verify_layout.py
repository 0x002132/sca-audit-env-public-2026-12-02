#!/usr/bin/env python3
"""Report the corpus layout by top-level folder, normalising path separators.

md_path stores Windows separators, so comparing against 'solodit/CRITICAL/'
matches nothing and every row looks misplaced. This normalises first, then
shows where each severity's files actually live, which is what decides whether
the severity filter behaves the same for every source.
"""
import collections
import sqlite3
from pathlib import Path

DB = Path("solodit.db")


def main():
    conn = sqlite3.connect(DB)
    rows = conn.execute(
        "SELECT source, impact, md_path FROM findings WHERE md_path IS NOT NULL").fetchall()

    layout = collections.Counter()
    stray_crit = []
    for src, imp, mp in rows:
        parts = mp.replace("\\", "/").split("/")
        lvl1 = parts[1] if len(parts) > 1 else "?"
        layout[lvl1] += 1
        if imp == "CRITICAL" and lvl1 != "CRITICAL":
            stray_crit.append((src, mp))

    print("=== folder tingkat-1 (dihitung dari md_path, separator dinormalkan) ===")
    for k, v in layout.most_common():
        flag = "" if k in {"CRITICAL", "HIGH", "MEDIUM", "LOW", "GAS", "INSIGHT", "UNKNOWN"} \
            else "   <-- BUKAN severity"
        print(f"  {k:14s} {v:>7,}{flag}")

    print(f"\n=== baris CRITICAL yang TIDAK di bawah solodit/CRITICAL/: {len(stray_crit)} ===")
    by_src = collections.Counter(s for s, _ in stray_crit)
    for k, v in by_src.most_common():
        print(f"  {v:>5}  {k}")
    for s, mp in stray_crit[:5]:
        print(f"    {s:12s} {mp}")

    # Does the severity filter still work for those rows?
    print("\n=== apakah filter severity tetap bekerja? ===")
    for sev in ("CRITICAL", "HIGH", "MEDIUM"):
        n_db = conn.execute("SELECT COUNT(*) FROM findings WHERE impact=?",
                            (sev,)).fetchone()[0]
        n_tree = conn.execute(
            "SELECT COUNT(*) FROM findings WHERE impact=? AND "
            "(md_path LIKE ? OR md_path LIKE ?)",
            (sev, f"%/{sev}/%", f"%\\{sev}\\%")).fetchone()[0]
        print(f"  {sev:9s} baris DB={n_db:>6,}  file di folder severity={n_tree:>6,}"
              f"  selisih={n_db - n_tree:>5}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
