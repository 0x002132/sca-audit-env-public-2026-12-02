#!/usr/bin/env python3
"""Hunt for anomalies in solodit.db.

Reports anything that would confuse a consumer: rows missing files, files missing
rows, duplicate identities, orphaned foreign keys, NULL/blank critical fields,
severity values outside the known set, and encoding damage in titles.
"""
import re
import sqlite3
from pathlib import Path

DB = Path("solodit.db")
KNOWN_SEV = {"CRITICAL", "HIGH", "MEDIUM", "LOW", "GAS", "INSIGHT", "UNKNOWN"}


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    total = c.execute("SELECT COUNT(*) FROM findings").fetchone()[0]
    print(f"findings: {total:,}\n")

    print("=== 1. IDENTITAS GANDA ===")
    for label, q in (
        ("dedupe_key sama", "SELECT COUNT(*) FROM (SELECT dedupe_key FROM findings GROUP BY dedupe_key HAVING COUNT(*)>1)"),
        ("source+native_id sama", "SELECT COUNT(*) FROM (SELECT source,native_id FROM findings GROUP BY source,native_id HAVING COUNT(*)>1)"),
        ("md_path sama", "SELECT COUNT(*) FROM (SELECT md_path FROM findings WHERE md_path<>'' GROUP BY md_path HAVING COUNT(*)>1)"),
        ("judul sama (lintas sumber)", "SELECT COUNT(*) FROM (SELECT lower(title) FROM findings WHERE title<>'' GROUP BY 1 HAVING COUNT(*)>1)"),
    ):
        print(f"  {label:28s} {c.execute(q).fetchone()[0]:>6,}")

    print("\n=== 2. KOLOM KRITIS KOSONG ===")
    for col in ("title", "impact", "slug", "firm_name", "protocol_name", "content", "report_date"):
        n = c.execute(f"SELECT COUNT(*) FROM findings WHERE {col} IS NULL OR trim({col})=''").fetchone()[0]
        flag = "  <-- ANOMALI" if n > total * 0.5 else ""
        print(f"  {col:18s} kosong {n:>7,}  ({n*100//total}%){flag}")

    print("\n=== 3. IMPACT DI LUAR KAMUS ===")
    for v, n in c.execute("SELECT impact, COUNT(*) FROM findings GROUP BY 1 ORDER BY 2 DESC"):
        if v not in KNOWN_SEV:
            print(f"  {v!r:20s} {n:>7,}  <-- ANOMALI")

    print("\n=== 4. FILE vs BARIS ===")
    missing = c.execute("SELECT COUNT(*) FROM findings WHERE md_path<>'' AND md_path IS NOT NULL").fetchone()[0]
    exist = 0
    for r in c.execute("SELECT md_path FROM findings WHERE md_path<>''"):
        if Path(r["md_path"]).exists():
            exist += 1
    print(f"  baris dengan md_path : {missing:>7,}")
    print(f"  file benar-benar ada : {exist:>7,}")
    print(f"  hilang di disk        : {missing-exist:>7,}  <-- ANOMALI jika > 0")

    tree = Path("solodit")
    on_disk = sum(1 for _ in tree.rglob("*.md")) if tree.exists() else 0
    print(f"  file .md di solodit\\ : {on_disk:>7,}")
    print(f"  baris tanpa file      : {total-exist:>7,}  <-- kemungkinan besar Immunefi/standards yang tidak punya path")

    print("\n=== 5. TEKS RUSAK (mojibake / surrogate) ===")
    bad = 0
    samples = []
    for r in c.execute("SELECT id, title FROM findings"):
        t = r["title"] or ""
        if "�" in t or re.search(r"[\ud800-\udfff]", t):
            bad += 1
            if len(samples) < 5:
                samples.append((r["id"], t[:70]))
    print(f"  judul terindikasi rusak: {bad}")
    for i, t in samples:
        print(f"    id={i}  {t!r}")

    print("\n=== 6. KONSISTENSI TABEL TURUNAN ===")
    tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    print(f"  tabel: {', '.join(tables)}")
    for jt, master in (("finding_tags", "findings"), ("finding_languages", "findings"),
                       ("finding_finders", "findings"), ("finding_vuln_tags", "findings"),
                       ("standard_refs", "findings")):
        col = "finding_id"
        orphan = c.execute(
            f"SELECT COUNT(*) FROM {jt} x WHERE NOT EXISTS (SELECT 1 FROM {master} m WHERE m.id=x.{col})").fetchone()[0]
        rows_n = c.execute(f"SELECT COUNT(*) FROM {jt}").fetchone()[0]
        flag = "  <-- ANOMALI" if orphan else ""
        print(f"  {jt:22s} {rows_n:>8,} baris   yatim: {orphan}{flag}")

    for t in ("checklist_items", "checklist_references", "checklist_links", "knowledge_docs", "cantina_reports"):
        if t in tables:
            n = c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            print(f"  {t:22s} {n:>8,} baris")

    print("\n=== 7. PANJANG KONTEN ===")
    for lo, hi, label in ((0, 200, "sangat pendek"), (200, 1000, "pendek")):
        n = c.execute(f"SELECT COUNT(*) FROM findings WHERE length(content) BETWEEN {lo} AND {hi}").fetchone()[0]
        print(f"  content {label:14s} ({lo}-{hi} char): {n:>6,}")

    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
