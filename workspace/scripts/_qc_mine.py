#!/usr/bin/env python3
"""Data-quality report for the root-cause mining columns in solodit.db."""
import sqlite3
import os

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                  "..", ".dsh", "audit-data", "solodit.db")

db = sqlite3.connect(DB)
c = db.cursor()

print("=== kelengkapan kolom mechanism ===")
for col in ["root_cause_code", "vuln_details", "content", "summary", "tags"]:
    n = c.execute(
        "SELECT COUNT(*) FROM findings WHERE length(COALESCE(%s,'')) > 40" % col
    ).fetchone()[0]
    print("  %-18s terisi >40 char: %d" % (col, n))

print("\n=== total ===")
print("  findings:", c.execute("SELECT COUNT(*) FROM findings").fetchone()[0])

print("\n=== per bahasa (root_cause_code terisi) ===")
rows = c.execute(
    "SELECT COALESCE(NULLIF(languages,''),'?') AS lang, COUNT(*) AS n,"
    " SUM(CASE WHEN length(COALESCE(root_cause_code,''))>40 THEN 1 ELSE 0 END) AS rc"
    " FROM findings GROUP BY lang ORDER BY n DESC LIMIT 8"
).fetchall()
for lang, n, rc in rows:
    print("  %-16s n=%-6d root_cause_code terisi=%d" % (lang, n, rc))

print("\n=== impact x ada_root_cause ===")
rows = c.execute(
    "SELECT impact,"
    " SUM(CASE WHEN length(COALESCE(root_cause_code,''))>40 THEN 1 ELSE 0 END),"
    " COUNT(*) FROM findings GROUP BY impact ORDER BY 3 DESC"
).fetchall()
for imp, rc, n in rows:
    print("  %-12s rc=%-6d total=%d" % (imp, rc, n))

print("\n=== contoh isi root_cause_code (SC, panjang) ===")
for rid, title, rc in c.execute(
    "SELECT id, title, root_cause_code FROM findings"
    " WHERE length(COALESCE(root_cause_code,''))>200"
    " AND lower(COALESCE(languages,'')) LIKE '%sol%' LIMIT 3"
):
    print("\n  [%s] %s" % (rid, title[:90]))
    print("   ", rc[:400].replace("\n", " "))

print("\n=== contoh isi vuln_details (SC) ===")
for rid, title, vd in c.execute(
    "SELECT id, title, vuln_details FROM findings"
    " WHERE length(COALESCE(vuln_details,''))>200"
    " AND lower(COALESCE(languages,'')) LIKE '%sol%' LIMIT 3"
):
    print("\n  [%s] %s" % (rid, title[:90]))
    print("   ", vd[:400].replace("\n", " "))

db.close()
