#!/usr/bin/env python3
"""Move Cantina findings out of knowledge/ into the findings tree.

knowledge/ is for METHODOLOGY (checklists, standards, primers, decks).
Findings live in solodit/, regardless of source. Cantina was left in
knowledge/cantina/reports by the first download pass, while HackenProof went
straight to solodit/hackenproof/ - inconsistent, and it meant a Cantina finding
was not browsable next to a Solodit one.

Rewrites md_path so every source points into solodit/.
"""
import re
import shutil
import sqlite3
from pathlib import Path

DB = Path("solodit.db")
TREE = Path("solodit")
SRC = Path("knowledge/cantina/reports")
BAD_FS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
WS = re.compile(r"\s+")
RANK = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "GAS": 4, "INSIGHT": 5, "UNKNOWN": 9}


def safe(s, fallback="untitled"):
    s = BAD_FS.sub("_", (s or "").strip())
    s = WS.sub("-", s)
    s = re.sub(r"-{2,}", "-", s).strip("-._ ")
    return (s or fallback)[:110]


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    rows = cur.execute(
        "SELECT id, native_id, slug, title, impact, protocol_name, firm_name, "
        "finders, report_date, source_link, rel_path FROM findings WHERE source='cantina'"
    ).fetchall() if "rel_path" in {r[1] for r in cur.execute("PRAGMA table_info(findings)")} else []
    if not rows:
        # rel_path is not on findings; recover it from cantina_reports
        rows = [dict(r) for r in cur.execute(
            "SELECT f.id, f.native_id, f.slug, f.title, f.impact, f.protocol_name, "
            "f.firm_name, f.finders, f.report_date, f.source_link, c.rel_path "
            "FROM findings f JOIN cantina_reports c ON c.pdf_url=f.native_id "
            "WHERE f.source='cantina'").fetchall()]
    print(f"laporan Cantina dipindahkan: {len(rows)}")

    moved = 0
    for r in rows:
        rel_old = r["rel_path"]
        if not rel_old:
            continue
        src = Path("knowledge") / rel_old
        if not src.exists():
            # already relative to root
            src = Path(rel_old)
        if not src.exists():
            print(f"  sumber tidak ditemukan: {rel_old}")
            continue
        sev = r["impact"] if r["impact"] in RANK else "UNKNOWN"
        tag = "cantina"
        stem = f'cantina-{safe(r["native_id"])[:70]}'
        dest_dir = TREE / sev / tag
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"{stem}.md"
        body = src.read_text(encoding="utf-8", errors="replace")
        head = (f"# {r['title']}\n\n- **Source:** Cantina\n- **Native ID:** {r['native_id']}\n"
                f"- **Severity:** {sev}\n- **Protocol:** {r['protocol_name'] or '-'}\n"
                f"- **Audit firm:** {r['firm_name'] or '-'}\n- **Finders:** {r['finders'] or '-'}\n"
                f"- **Report date:** {r['report_date'] or '-'}\n- **Link:** {r['source_link']}\n\n---\n\n")
        dest.write_text(head + body, encoding="utf-8")
        cur.execute("UPDATE findings SET md_path=? WHERE id=?", (str(dest), r["id"]))
        moved += 1
    conn.commit()

    # knowledge/ is methodology only now
    if SRC.exists():
        shutil.rmtree(SRC)
        parent = SRC.parent
        if parent.exists() and not any(parent.iterdir()):
            parent.rmdir()
    print(f"dipindahkan ke solodit/ : {moved}")
    print(f"knowledge/cantina dihapus: {not SRC.exists()}")

    print("\n=== PREFIX md_path (harus seragam) ===")
    import collections
    pref = collections.Counter()
    for r in cur.execute("SELECT source, md_path FROM findings WHERE md_path<>''"):
        pref[(r[0], r[1].split('/')[0])] += 1
    for (s, p), n in sorted(pref.items()):
        print(f"  {s:11s} -> {p:10s} {n:>7,}")

    print("\n=== knowledge/ sekarang (murni metodologi) ===")
    for p in sorted(Path("knowledge").iterdir()):
        n = sum(1 for _ in p.rglob("*.md")) if p.is_dir() else 0
        print(f"  {p.name:46s} {n:>6,} .md")

    miss = sum(1 for r in cur.execute("SELECT md_path FROM findings WHERE md_path<>''")
               if not Path(r[0]).exists())
    print(f"\nfile hilang: {miss}   file .md di solodit/: {sum(1 for _ in TREE.rglob('*.md')):,}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
