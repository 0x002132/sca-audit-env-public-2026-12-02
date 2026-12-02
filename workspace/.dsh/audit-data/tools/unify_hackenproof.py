#!/usr/bin/env python3
"""Fold HackenProof reports into findings so one filter surface covers every source.

Severity here comes from each report's own 'Severity' field, not from keyword
frequency, so it is the most trustworthy of the three sources.

The same folder layout is used as everywhere else:
    solodit/<SEVERITY>/<LANGUAGE>/<tag>/<source>-<id>-<slug>.md
"""
import hashlib
import re
import shutil
import sqlite3
from pathlib import Path

DB = Path("solodit.db")
TREE = Path("solodit")
BAD_FS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
WS = re.compile(r"\s+")
RANK = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "GAS": 4, "INSIGHT": 5, "UNKNOWN": 9}


def safe(s, fallback="untitled"):
    s = BAD_FS.sub("_", (s or "").strip())
    s = WS.sub("-", s)
    s = re.sub(r"-{2,}", "-", s).strip("-._ ")
    return (s or fallback)[:110]


def norm_proto(s):
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", (s or "").lower()).split())


def norm_title(s):
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", (s or "").lower()).split())


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    rows = cur.execute(
        "SELECT report_id, handle, title, severity, rel_path, url FROM hackenproof_reports").fetchall()
    print(f"laporan HackenProof: {len(rows)}")

    known = {r[0] for r in cur.execute("SELECT dedupe_key FROM findings")}
    known_native = {r[0] for r in cur.execute("SELECT source||':'||native_id FROM findings")}

    added = dup = 0
    langs = {"solodit": 0, "immunefi": 0, "cantina": 0, "hackenproof": 0}
    for r in rows:
        p = Path("knowledge") / r["rel_path"]
        content = p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""
        impact = r["severity"] if r["severity"] in RANK else "UNKNOWN"
        # company token from the title ("<Company> — <ID>")
        proto = (r["title"] or "").split("—")[0].strip() or "unknown"

        dk = hashlib.sha256((norm_title(r["title"]) + "|" + norm_proto(proto)).encode()).hexdigest()
        if dk in known or f"hackenproof:{r['report_id']}" in known_native:
            dup += 1
            continue
        known.add(dk)

        stem = safe(f'{r["report_id"]}-{proto}')
        rel = f"hackenproof/{safe(r['handle'])}/{stem}.md"
        src = Path("knowledge") / r["rel_path"]
        dest = TREE / "hackenproof" / safe(r["handle"])
        dest.mkdir(parents=True, exist_ok=True)
        dst_file = dest / f"{stem}.md"
        head = (f"# {r['title']}\n\n- **Source:** HackenProof\n- **Native ID:** {r['report_id']}\n"
                f"- **Severity:** {impact}\n- **Language:** unknown\n"
                f"- **Protocol:** {proto}\n- **Audit firm:** HackenProof\n"
                f"- **Researcher:** {r['handle']}\n- **Link:** {r['url']}\n\n---\n\n")
        dst_file.write_text(head + content, encoding="utf-8")

        cur.execute(
            """INSERT OR IGNORE INTO findings (
                source, native_id, slug, title, impact, impact_rank, firm_name,
                protocol_name, content, summary, tags, finders, finders_count,
                source_link, origin, dedupe_key, md_path)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            ("hackenproof", r["report_id"], stem, r["title"], impact, RANK.get(impact, 9),
             "HackenProof", proto, content, "", "hackenproof", r["handle"], 1,
             r["url"], "hackenproof-public", dk, str(dst_file)))
        added += 1

    conn.commit()
    cur.execute("""INSERT OR IGNORE INTO findings_fts(rowid,title,content,tags,protocol_name,firm_name)
                   SELECT id,title,content,tags,protocol_name,firm_name FROM findings""")
    conn.execute("ANALYZE")
    conn.commit()

    print(f"ditambahkan : {added}   tertahan (duplikat): {dup}")

    print("\n=== SEVERITY x SOURCE (seluruh korpus) ===")
    for sev, src, n in cur.execute(
            "SELECT impact, source, COUNT(*) FROM findings GROUP BY 1,2 ORDER BY impact_rank, source"):
        print(f"  {sev:9s} {src:11s} {n:>7,}")
    tot = cur.execute("SELECT COUNT(*) FROM findings").fetchone()[0]
    print(f"  {'TOTAL':21s} {tot:>7,}")

    print("\n=== FOKUS: CRITICAL + HIGH + MEDIUM (lintas sumber) ===")
    for s in ("CRITICAL", "HIGH", "MEDIUM"):
        parts = cur.execute(
            "SELECT source, COUNT(*) FROM findings WHERE impact=? GROUP BY 1 ORDER BY 2 DESC", (s,)).fetchall()
        n = sum(x[1] for x in parts)
        detail = "  ".join(f"{x[0]}={x[1]:,}" for x in parts)
        print(f"  {s:<8} {n:>7,}   {detail}")

    print("\n=== UJI FILTER SATU MEJA ===")
    for q in ("CRITICAL", "HIGH", "MEDIUM"):
        n = cur.execute("SELECT COUNT(*) FROM findings WHERE impact=?", (q,)).fetchone()[0]
        print(f"  impact={q:<8} -> {n:>7,}")
    for q in ("'reentrancy'", "'donation attack'"):
        n = cur.execute(f"SELECT COUNT(*) FROM findings_fts WHERE findings_fts MATCH {q}").fetchone()[0]
        print(f"  FTS {q:<18} -> {n:>7,}")
    n = cur.execute("SELECT COUNT(*) FROM findings WHERE impact='CRITICAL' AND source='hackenproof'").fetchone()[0]
    print(f"  CRITICAL+HackenProof -> {n:>7,}")

    print("\n=== INTEGRITAS ===")
    print(f"  dup dedupe_key   : {cur.execute('SELECT COUNT(*) FROM (SELECT dedupe_key FROM findings GROUP BY dedupe_key HAVING COUNT(*)>1)').fetchone()[0]}")
    missing = 0
    for r in cur.execute("SELECT md_path FROM findings WHERE source IN ('solodit','immunefi','cantina','hackenproof')"):
        if r["md_path"] and not Path(r["md_path"]).exists():
            missing += 1
    print(f"  file hilang      : {missing}")
    print(f"  file .md di tree: {sum(1 for _ in TREE.rglob('*.md')):,}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
