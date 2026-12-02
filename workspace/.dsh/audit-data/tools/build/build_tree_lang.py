#!/usr/bin/env python3
"""Rebuild solodit/ so the folder path mirrors the DB filters.

Old path:  solodit/<SEVERITY>/<tag>/<file>.md
New path:  solodit/<SEVERITY>/<LANGUAGE>/<tag>/<file>.md

`languages` already lives in the DB (derived from fenced code blocks); this just
makes it a real directory level so the filesystem matches the database filters.
A finding with several languages is placed under its primary one and the full
list stays in the file header. Findings with no detectable language go to
unknown/ rather than being silently dropped.
"""
import re
import sqlite3
import shutil
from pathlib import Path

DB = Path("solodit.db")
TREE = Path("solodit")
BAD_FS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
WS = re.compile(r"\s+")


def safe(s, fallback="untitled"):
    s = BAD_FS.sub("_", (s or "").strip())
    s = WS.sub("-", s)
    s = re.sub(r"-{2,}", "-", s).strip("-._ ")
    return (s or fallback)[:110]


def first_tag(tags):
    t = (tags or "").split(",")[0].strip()
    return safe(t, "untagged") if t else "untagged"


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cols = {r[1] for r in cur.execute("PRAGMA table_info(findings)")}
    if "languages" not in cols:
        print("ERROR: findings.languages missing - run tools/add_filters.py first")
        return 1

    if TREE.exists():
        shutil.rmtree(TREE)
    TREE.mkdir(exist_ok=True)

    written = 0
    lang_dirs, sev_dirs, tag_dirs = {}, {}, set()
    rows = cur.execute("""
        SELECT id, source, native_id, slug, title, impact, impact_rank, firm_name,
               protocol_name, languages, tags, finders, report_date, content,
               source_link, pdf_link, github_link
        FROM findings
        ORDER BY impact_rank, source, id
    """).fetchall()

    for r in rows:
        langs = [x for x in (r["languages"] or "").split(",") if x]
        primary = langs[0] if langs else "unknown"
        sev = r["impact"] if r["impact"] else "UNKNOWN"
        tag = first_tag(r["tags"])
        stem = f'{r["source"]}-{r["native_id"]}-{safe(r["slug"], "finding-" + str(r["id"]))}'

        folder = TREE / sev / primary / tag
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{stem}.md"

        finders = ", ".join(x for x in (r["finders"] or "").split(",") if x.strip())
        head = [
            f"# {r['title']}".strip(), "",
            f"- **Source:** {r['source']}",
            f"- **Native ID:** {r['native_id']}",
            f"- **Severity:** {sev}",
            f"- **Language:** {primary}" + (f" (+{', '.join(langs[1:])})" if len(langs) > 1 else ""),
            f"- **Protocol:** {r['protocol_name'] or '-'}",
            f"- **Audit firm:** {r['firm_name'] or '-'}",
            f"- **Report date:** {r['report_date'] or '-'}",
            f"- **Finders:** {finders or '-'}",
            f"- **Tags:** {r['tags'] or '-'}",
        ]
        if r["source_link"]:
            head.append(f"- **Link:** {r['source_link']}")
        if r["pdf_link"]:
            head.append(f"- **PDF:** {r['pdf_link']}")
        if r["github_link"]:
            head.append(f"- **GitHub:** {r['github_link']}")
        head += ["", "---", "", r["content"] or "", ""]

        path.write_text("\n".join(head), encoding="utf-8")
        cur.execute("UPDATE findings SET md_path=? WHERE id=?", (str(path), r["id"]))
        written += 1
        lang_dirs[primary] = lang_dirs.get(primary, 0) + 1
        sev_dirs[sev] = sev_dirs.get(sev, 0) + 1
        tag_dirs.add(tag)

    conn.commit()

    print(f"markdown written: {written:,}")
    print(f"struktur: solodit/<SEVERITY>/<LANGUAGE>/<tag>/<file>.md")
    print(f"  severity folders : {len(sev_dirs)}")
    print(f"  language folders : {len(lang_dirs)}")
    print(f"  tag folders      : {len(tag_dirs)}")
    print("\n=== PER BAHASA (folder) ===")
    for name, n in sorted(lang_dirs.items(), key=lambda x: -x[1]):
        print(f"  {n:>6,}  {name}")
    print("\n=== PER SEVERITY ===")
    for name, n in sorted(sev_dirs.items(), key=lambda x: -x[1]):
        print(f"  {n:>6,}  {name}")

    # keep the DB and the tree in step
    orphans = 0
    for p in TREE.rglob("*.md"):
        if not cur.execute("SELECT 1 FROM findings WHERE md_path=?", (str(p),)).fetchone():
            orphans += 1
    missing = cur.execute("SELECT COUNT(*) FROM findings WHERE md_path='' OR md_path IS NULL").fetchone()[0]
    print(f"\n=== SINKRONISASI DB <-> TREE ===")
    print(f"  file tanpa baris DB : {orphans}  (harus 0)")
    print(f"  baris DB tanpa file : {missing}  (harus 0)")
    print(f"  contoh path         : {next(TREE.rglob('*.md'))}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
