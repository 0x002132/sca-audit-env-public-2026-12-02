#!/usr/bin/env python3
"""Count how many C-xx findings actually exist in the downloaded corpus.

The rebuild added zero CRITICAL Code4rena findings, but Code4rena definitely
publishes critical findings, so before accepting that number the supply has to
be measured. This walks every downloaded contest, counts findings by their
identifier prefix, and compares that against what reached the database.
"""
import json
import re
import sqlite3
from collections import Counter
from pathlib import Path

RAW = Path("_raw/c4")
SECT_RE = re.compile(r"^#{1,4}\s*(Critical|High|Medium|Low|Gas|QA)\b", re.I | re.M)
FINDING_RE = re.compile(r"^##\s*\[+\s*([CHMLQGI]-\d{1,3})\s*\]?\s*(.*)$", re.M)


def main():
    supply = Counter()
    per_contest = Counter()
    no_id = []
    for marker in sorted(RAW.glob("*/_done.json")):
        slug = json.loads(marker.read_text(encoding="utf-8"))["slug"]
        found = 0
        for f in sorted(marker.parent.glob("*.md")):
            text = f.read_text(encoding="utf-8", errors="replace")
            ids = FINDING_RE.findall(text)
            if not ids and not SECT_RE.search(text):
                continue
            for fid, _title in ids:
                supply[fid[0].upper()] += 1
                found += 1
        if found == 0:
            no_id.append(slug)
        else:
            per_contest[slug] = found

    print("=== PASOKAN di _raw/c4 (berdasar pengenal temuan) ===")
    label = {"C": "CRITICAL", "H": "HIGH", "M": "MEDIUM", "L": "LOW",
             "G": "GAS", "Q": "GAS(QA)", "I": "INSIGHT"}
    for k in "CHMLGQI":
        print(f"  {label[k]:10s} {supply.get(k,0):>7,}")
    print(f"  {'TOTAL':10s} {sum(supply.values()):>7,}")
    print(f"  kontes dengan pengenal : {len(per_contest):>5}")
    print(f"  kontes tanpa pengenal  : {len(no_id):>5}")
    if no_id:
        print(f"    contoh: {no_id[:8]}")

    conn = sqlite3.connect("solodit.db")
    print("\n=== yang MASUK solodit.db (source=code4rena) ===")
    for r in conn.execute("""SELECT impact, COUNT(*) FROM findings
                             WHERE source='code4rena' GROUP BY 1 ORDER BY 2 DESC"""):
        print(f"  {str(r[0]):10s} {r[1]:>7,}")
    tot = conn.execute("SELECT COUNT(*) FROM findings WHERE source='code4rena'").fetchone()[0]
    print(f"  {'TOTAL':10s} {tot:>7,}")

    print("\n=== CRITICAL Code4rena yang masuk, contoh ===")
    rows = conn.execute("""SELECT native_id, title, md_path FROM findings
                           WHERE source='code4rena' AND impact='CRITICAL'
                           LIMIT 8""").fetchall()
    if not rows:
        print("  (tidak ada)")
    for nid, t, mp in rows:
        print(f"  {nid:28s} {str(t)[:60]}")
        print(f"      {mp}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
