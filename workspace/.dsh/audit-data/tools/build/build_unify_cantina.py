#!/usr/bin/env python3
"""Fold Cantina reports into the main findings table so one filter surface covers
every source.

Cantina was ingested into its own table with a different shape. That means
severity / protocol / firm / FTS filters only worked on Solodit and Immunefi.
Here each report becomes a normal finding row with source='cantina', carrying:

  impact      highest severity actually present (critical > high > medium > ...)
  firm_name   auditor named in the filename (Spearbit, Trail of Bits, Cantina...)
  protocol    protocol token recovered from the filename
  report_date month/year parsed out of the filename when present
  content     the full converted markdown

Rebuilds the FTS index and the dedupe wall afterwards.
"""
import hashlib
import re
import sqlite3
from collections import Counter
from pathlib import Path

DB = Path("solodit.db")
RANK = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "GAS": 4, "INSIGHT": 5, "UNKNOWN": 9}

FIRM_PATTERNS = [
    (r"spearbit", "Spearbit"),
    (r"trail[_ ]of[_ ]bits|trailofbits", "Trail of Bits"),
    (r"cantina", "Cantina"),
    (r"sherlock", "Sherlock"),
    (r"code4rena|code-423n4", "Code4rena"),
    (r"openzeppelin", "OpenZeppelin"),
    (r"consensys", "Consensys Diligence"),
    (r"zokyo", "Zokyo"),
    (r"pashov", "Pashov Audit Group"),
    (r"ottersec", "OtterSec"),
    (r"trust(?= )", "Trust Security"),
    (r"arbitrum", "Offchain Labs"),
]
MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"


def norm_title(s):
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", (s or "").lower()).split())


def dedupe_key(title, proto):
    return hashlib.sha256((norm_title(title) + "|" + norm_proto(proto)).encode()).hexdigest()


def norm_proto(s):
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", (s or "").lower()).split())


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cols = {r[1] for r in cur.execute("PRAGMA table_info(findings)")}
    for c in ("critical_count", "high_count", "medium_count"):
        if c not in cols:
            cur.execute(f"ALTER TABLE findings ADD COLUMN {c} INTEGER DEFAULT 0")

    rows = cur.execute(
        "SELECT pdf_url, user, title, severity, rel_path, chars, sha256, "
        "critical_count, high_count, medium_count FROM cantina_reports").fetchall()
    print(f"laporan Cantina: {len(rows):,}")

    known = {r[0] for r in cur.execute("SELECT dedupe_key FROM findings")}
    known_native = {r[0] for r in cur.execute("SELECT source||':'||native_id FROM findings")}

    added = dup = 0
    firms = Counter()
    for r in rows:
        title = r["title"] or ""
        fname = Path(r["rel_path"]).stem.lower()

        firm = "Cantina"
        for pat, name in FIRM_PATTERNS:
            if re.search(pat, fname):
                firm = name
                break
        firms[firm] += 1

        # protocol: token before the audit marker, else the filename body
        m = re.split(r"[-_](?:security[-_]?review|audit|report|engagement|retainer|cantina|spearbit|trail)", fname)
        proto = (m[0] if m else fname).replace("-", " ").replace("_", " ").strip()
        proto = re.sub(r"\b(20\d{2})\b", "", proto).strip() or "unknown"

        dm = re.search(rf"({MONTHS})[-_ ]?(20\d{{2}})", fname)
        date = f"{dm.group(2)}-{dm.group(1)[:3]}" if dm else ""

        impact = "UNKNOWN"
        for k in ("critical", "high", "medium"):
            if (r[f"{k}_count"] or 0) > 0:
                impact = k.upper()
                break
        else:
            impact = (r["severity"] or "unknown").upper()

        dk = dedupe_key(title, proto)
        if dk in known or f"cantina:{r['pdf_url']}" in known_native:
            dup += 1
            continue
        known.add(dk)

        p = Path("knowledge") / r["rel_path"]
        content = p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""

        cur.execute(
            """INSERT OR IGNORE INTO findings (
                source, native_id, slug, title, impact, impact_rank, firm_name,
                protocol_name, content, summary, tags, finders, finders_count,
                source_link, report_date, origin, dedupe_key, md_path,
                critical_count, high_count, medium_count)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            ("cantina", r["pdf_url"], Path(r["rel_path"]).stem, title, impact,
             RANK.get(impact, 9), firm, proto, content, "",
             "cantina", r["user"], 1, r["pdf_url"], date, "cantina-cdn",
             dk, r["rel_path"], r["critical_count"] or 0,
             r["high_count"] or 0, r["medium_count"] or 0))
        added += 1

    conn.commit()

    # FTS must cover the new rows
    cur.execute("""INSERT OR IGNORE INTO findings_fts(rowid,title,content,tags,protocol_name,firm_name)
                   SELECT id,title,content,tags,protocol_name,firm_name FROM findings""")
    conn.execute("ANALYZE")
    conn.commit()

    print(f"ditambahkan ke findings : {added}")
    print(f"tertahan (duplikat)     : {dup}")
    print("\n=== FIRM (Cantina) ===")
    for f, n in firms.most_common(8):
        print(f"  {n:>4}  {f}")

    print("\n=== SEVERITY x SOURCE (seluruh korpus) ===")
    for sev, src, n in cur.execute(
            "SELECT impact, source, COUNT(*) FROM findings GROUP BY 1,2 ORDER BY impact_rank, source"):
        print(f"  {sev:9s} {src:10s} {n:>7,}")
    tot = cur.execute("SELECT COUNT(*) FROM findings").fetchone()[0]
    print(f"  {'TOTAL':20s} {tot:>7,}")

    print("\n=== UJI FILTER (identik untuk semua sumber) ===")
    for q in ("CRITICAL", "HIGH", "MEDIUM"):
        n = cur.execute("SELECT COUNT(*) FROM findings WHERE impact=?", (q,)).fetchone()[0]
        print(f"  impact={q:8s} -> {n:>6,}")
    n = cur.execute("SELECT COUNT(*) FROM findings_fts WHERE findings_fts MATCH 'reentrancy'").fetchone()[0]
    print(f"  FTS 'reentrancy'  -> {n:>6,}")
    n = cur.execute("SELECT COUNT(*) FROM findings WHERE impact='CRITICAL' AND source='cantina'").fetchone()[0]
    print(f"  CRITICAL+Cantina  -> {n:>6,}")
    dup2 = cur.execute("SELECT COUNT(*) FROM (SELECT dedupe_key FROM findings GROUP BY dedupe_key HAVING COUNT(*)>1)").fetchone()[0]
    print(f"\nduplikat dedupe_key (harus 0): {dup2}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
