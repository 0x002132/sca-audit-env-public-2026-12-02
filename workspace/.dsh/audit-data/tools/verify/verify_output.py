import json
import sqlite3
from pathlib import Path

root = Path("solodit")
print("=== FOLDER TREE (depth 2) ===")
for sev in ["GAS", "LOW", "MEDIUM", "HIGH"]:
    p = root / sev
    if not p.exists():
        print(f"{sev}: MISSING")
        continue
    subs = sorted([d.name for d in p.iterdir() if d.is_dir()])
    files = sum(1 for d in p.iterdir() if d.is_dir()
                for f in d.iterdir() if f.suffix == ".md")
    print(f"{sev:7s} subfolders={len(subs):4d}  md_files={files:>6,}")
    print(f"        contoh subfolder: {subs[:4]}")

sample = next(root.glob("HIGH/*/*.md"))
print("\n=== CONTOH FILE ===", sample)
print(sample.read_text(encoding="utf-8")[:600])

print("\n=== solodit.db ===")
db = Path("solodit.db")
print("size MB:", round(db.stat().st_size / 1048576, 1))
conn = sqlite3.connect(db)
print("tables:", [r[0] for r in conn.execute(
    "SELECT name FROM sqlite_master WHERE type IN ('table','view') ORDER BY name")])
print("integrity:", conn.execute("PRAGMA integrity_check").fetchone()[0])
print("rows:", conn.execute("SELECT COUNT(*) FROM findings").fetchone()[0])
print("fts rows:", conn.execute("SELECT COUNT(*) FROM findings_fts").fetchone()[0])

print("\n=== UJI PENCARIAN FTS5 (kode) ===")
for q in ["reentrancy", "access control", "integer overflow"]:
    n = conn.execute(
        "SELECT COUNT(*) FROM findings_fts WHERE findings_fts MATCH ?", (q,)
    ).fetchone()[0]
    print(f"  MATCH '{q}': {n:,} findings")

print("\n=== CONTOH HASIL: cari 'reentrancy' severity HIGH ===")
rows = conn.execute(
    """
    SELECT f.id, f.impact, substr(f.title,1,60),
           snippet(findings_fts, 1, '[', ']', '...', 18)
    FROM findings_fts JOIN findings f ON f.id = findings_fts.rowid
    WHERE findings_fts MATCH 'reentrancy' AND f.impact='HIGH'
    LIMIT 2
    """
).fetchall()
for r in rows:
    print(" ", r)

print("\n=== DISTRIBUSI FIRM (top 8) ===")
for firm, n in conn.execute(
    "SELECT COALESCE(NULLIF(firm_name,''),'(unknown)'), COUNT(*) c "
    "FROM findings GROUP BY 1 ORDER BY c DESC LIMIT 8"
):
    print(f"  {n:>6,}  {firm}")

print("\n=== MANIFEST ===")
print(json.dumps(json.load(open("manifest.json", encoding="utf-8")), indent=2)[:500])
conn.close()
