import json
import sqlite3
from pathlib import Path

root = Path("solodit")
print("=== FOLDER TREE ===")
for sev in ["CRITICAL", "HIGH", "MEDIUM", "LOW", "GAS", "INSIGHT"]:
    p = root / sev
    if not p.exists():
        print(f"{sev:9s} MISSING")
        continue
    subs = sorted(d.name for d in p.iterdir() if d.is_dir())
    files = sum(1 for d in p.iterdir() if d.is_dir() for f in d.iterdir() if f.suffix == ".md")
    print(f"{sev:9s} subfolder={len(subs):4d}  md={files:>6,}   e.g. {subs[:3]}")

print("\n=== DB ===")
db = Path("solodit.db")
print("size MB:", round(db.stat().st_size / 1048576, 1))
c = sqlite3.connect(db)
print("integrity:", c.execute("PRAGMA integrity_check").fetchone()[0])
print("rows:", f"{c.execute('SELECT COUNT(*) FROM findings').fetchone()[0]:,}")
print("fts rows:", f"{c.execute('SELECT COUNT(*) FROM findings_fts').fetchone()[0]:,}")

print("\n=== TABLES ===")
for (n,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
    print("  ", n)

print("\n=== DEDUPE PROOF (all must be 0) ===")
print("  dup dedupe_key :", c.execute(
    "SELECT COUNT(*) FROM (SELECT dedupe_key FROM findings GROUP BY dedupe_key HAVING COUNT(*)>1)").fetchone()[0])
print("  dup source+id  :", c.execute(
    "SELECT COUNT(*) FROM (SELECT source,native_id FROM findings GROUP BY source,native_id HAVING COUNT(*)>1)").fetchone()[0])
print("  dup md_path    :", c.execute(
    "SELECT COUNT(*) FROM (SELECT md_path FROM findings GROUP BY md_path HAVING COUNT(*)>1)").fetchone()[0])
print("  dup finding_tag:", c.execute(
    "SELECT COUNT(*) FROM (SELECT finding_id,tag_id FROM finding_tags GROUP BY 1,2 HAVING COUNT(*)>1)").fetchone()[0])
print("  dup vuln_tag   :", c.execute(
    "SELECT COUNT(*) FROM (SELECT finding_id,vuln_tag_id FROM finding_vuln_tags GROUP BY 1,2 HAVING COUNT(*)>1)").fetchone()[0])

print("\n=== SEVERITY x SOURCE ===")
for sev, src, n in c.execute(
        "SELECT impact, source, COUNT(*) FROM findings GROUP BY impact, source ORDER BY impact_rank, source"):
    print(f"  {sev:9s} {src:10s} {n:>7,}")
print(f"  TOTAL {c.execute('SELECT COUNT(*) FROM findings').fetchone()[0]:>20,}")

print("\n=== FACET LINTAS SUMBER ===")
tot, lang, cat, vt = c.execute("""
    SELECT COUNT(*), SUM(languages<>''), SUM(protocol_category<>''),
           (SELECT COUNT(DISTINCT finding_id) FROM finding_vuln_tags)
    FROM findings""").fetchone()
print(f"  languages   : {lang:,}/{tot:,} ({lang*100//tot}%)")
print(f"  vuln tags   : {vt:,}/{tot:,} ({vt*100//tot}%)")
print(f"  categories  : {cat:,}/{tot:,} (tidak tersedia offline - butuh API key Solodit)")

print("\n=== TOP BAHASA (per source) ===")
for src in ("solodit", "immunefi"):
    rs = c.execute("""
        SELECT l.name, COUNT(*) c FROM finding_languages fl
        JOIN languages l ON l.id=fl.language_id JOIN findings f ON f.id=fl.finding_id
        WHERE f.source=? GROUP BY 1 ORDER BY c DESC LIMIT 3""", (src,)).fetchall()
    print(f"  {src:9s} " + ", ".join(f"{n}={c}" for n, c in rs))

print("\n=== CONTOH FILTER NYATA ===")
q = """
    SELECT f.source, COUNT(*) FROM findings f
    JOIN finding_vuln_tags vt ON vt.finding_id=f.id
    JOIN vuln_tags t ON t.id=vt.vuln_tag_id
    WHERE t.name=? AND f.impact=? GROUP BY 1
"""
for tag, sev in (("Access Control", "CRITICAL"), ("Reentrancy", "CRITICAL"), ("Centralization", "HIGH")):
    rs = dict(c.execute(q, (tag, sev)).fetchall())
    print(f"  {tag} + {sev}: solodit={rs.get('solodit',0):,}  immunefi={rs.get('immunefi',0):,}")

print("\n=== CONTOH FILE CRITICAL ===")
row = c.execute(
    "SELECT md_path, title, protocol_name, report_date FROM findings "
    "WHERE impact='CRITICAL' AND source='immunefi' LIMIT 1").fetchone()
print(" ", row[0])
print("  title:", row[1][:80], "| protocol:", row[2], "| date:", row[3])
txt = Path(row[0]).read_text(encoding="utf-8")
print("  isi (240 char):", txt[:240].replace("\n", " / "))
print("  ada kode solidity:", "```solidity" in txt)

c.close()
print("\n=== MANIFEST ===")
print(json.dumps(json.load(open("manifest.json", encoding="utf-8")), indent=2)[:300])
