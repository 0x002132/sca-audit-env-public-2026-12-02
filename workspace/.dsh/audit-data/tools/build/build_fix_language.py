#!/usr/bin/env python3
"""Fix the non-English contamination in knowledge/ and de-duplicate knowledge_docs.

Defect found by audit:
  * ConsenSysDiligence/smart-contract-best-practices is the flagship
    methodology entry, yet the English guide lives in docs/*.md (72 files)
    and was never downloaded. What WAS downloaded is README-vi.md (97 KB,
    Vietnamese) and README-zh.md (58 KB, Chinese) -- the full guide in
    translation. Result: ~89% of that entry's characters are not English.
  * slowmist/eos stores the CHINESE README.md as the primary file while an
    English README_EN.md sits unused beside it.
  * knownsec checklist is Chinese-only.
  * knowledge_docs holds 80 duplicate (repo,path) rows and 123 duplicate
    audit_report rows from repeated download runs.

This downloads the real English ConsenSys docs, demotes translations to an
i18n/ subfolder instead of deleting them, swaps slowmist to its English
source, and rebuilds knowledge_docs without duplicate rows.
"""
import hashlib
import re
import shutil
import sqlite3
import urllib.request
from pathlib import Path

ROOT = Path("knowledge")
DB = Path("solodit.db")
UA = {"User-Agent": "Mozilla/5.0 (corpus-builder)"}

CONSENSYS = "methodology/ConsenSysDiligence__smart-contract-best-practices"
CONSENSYS_RAW = (
    "https://raw.githubusercontent.com/ConsenSysDiligence/"
    "smart-contract-best-practices/master/"
)
SLOWMIST = "methodology/slowmist__eos-smart-contract-security-best-practices"

NON_EN = re.compile(
    r"(README-vi\.md|README-zh\.md|README_KR\.md|_kr\.md|_vi\.md|_zh\.md|_cn\.md|_ru\.md)$",
    re.I,
)


def get(url, timeout=40):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def tree_paths():
    url = ("https://api.github.com/repos/ConsenSysDiligence/"
           "smart-contract-best-practices/git/trees/master?recursive=1")
    import json
    d = json.loads(get(url).decode("utf-8", "replace"))
    return [e["path"] for e in d["tree"]
            if e["type"] == "blob" and e["path"].endswith(".md")]


def main():
    stats = {"consensys_downloaded": 0, "consensys_chars": 0,
             "moved_i18n": [], "removed_db_rows": 0}

    # ---- 1. pull the real English ConsenSys guide -------------------------
    docs = [p for p in tree_paths() if p.startswith("docs/")]
    print(f"docs/*.md bahasa Inggris di upstream: {len(docs)}")
    dest_root = ROOT / CONSENSYS
    for rel in docs:
        dest = dest_root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists() and dest.stat().st_size > 200:
            continue
        try:
            body = get(CONSENSYS_RAW + rel)
        except Exception as e:
            print(f"  MISS {rel}: {str(e)[:50]}")
            continue
        if len(body) < 200:
            continue
        dest.write_bytes(body)
        stats["consensys_downloaded"] += 1
        stats["consensys_chars"] += len(body)
    print(f"  terunduh baru : {stats['consensys_downloaded']} file "
          f"({stats['consensys_chars']:,} char)")

    # ---- 2. demote translations to i18n/ (kept, but out of the main path) -
    i18n = ROOT / "methodology" / "_i18n"
    for folder in [CONSENSYS, SLOWMIST]:
        src = ROOT / folder
        if not src.exists():
            continue
        for f in sorted(src.iterdir()):
            if f.is_file() and NON_EN.search(f.name):
                i18n.mkdir(parents=True, exist_ok=True)
                target = i18n / f"{src.name}__{f.name}"
                if not target.exists():
                    shutil.move(str(f), str(target))
                stats["moved_i18n"].append(f"{folder}/{f.name}")

    # ---- 3. slowmist: prefer the English file as the primary README ------
    sm = ROOT / SLOWMIST
    if (sm / "README_EN.md").exists():
        en = (sm / "README_EN.md").read_text(encoding="utf-8", errors="replace")
        zh = (sm / "README.md").read_text(encoding="utf-8", errors="replace")
        if len(en) >= len(zh) * 0.8:
            (sm / "README.md").write_text(en, encoding="utf-8")
            print("  slowmist: README.md diganti dengan versi Inggris (README_EN.md)")

    # ---- 4. rebuild knowledge_docs without duplicate rows ---------------
    conn = sqlite3.connect(DB)
    before = conn.execute("SELECT COUNT(*) FROM knowledge_docs").fetchone()[0]
    conn.execute("""DELETE FROM knowledge_docs
                    WHERE id NOT IN (SELECT MIN(id) FROM knowledge_docs
                                     GROUP BY repo, path, kind)""")
    removed = before - conn.execute("SELECT COUNT(*) FROM knowledge_docs").fetchone()[0]
    stats["removed_db_rows"] = removed
    conn.commit()

    # ---- 5. drop the translation rows and add the English ones -----------
    cur = conn.execute("SELECT id, repo, path, rel_path, url FROM knowledge_docs")
    for _id, repo, path, rel_path, url in cur.fetchall():
        if NON_EN.search(path or ""):
            conn.execute("DELETE FROM knowledge_docs WHERE id=?", (_id,))
            stats["removed_db_rows"] += 1
    conn.commit()

    for f in sorted((ROOT / CONSENSYS / "docs").rglob("*.md")):
        rel_path = f"{CONSENSYS}/docs/{f.relative_to(ROOT / CONSENSYS / 'docs')}"
        rel_path = rel_path.replace("\\", "/")
        body = f.read_text(encoding="utf-8", errors="replace")
        if len(body) < 200:
            continue
        url = CONSENSYS_RAW + "docs/" + str(f.relative_to(ROOT / CONSENSYS / "docs")).replace("\\", "/")
        conn.execute(
            """INSERT INTO knowledge_docs(repo,path,url,note,kind,chars,sha256,rel_path)
               VALUES (?,?,?,?,?,?,?,?)
               ON CONFLICT DO NOTHING""",
            ("ConsenSysDiligence/smart-contract-best-practices", rel_path, url,
             "panduan bahasa Inggris (docs/)", "methodology", len(body),
             hashlib.sha256(f.read_bytes()).hexdigest(), rel_path))
    conn.commit()

    print(f"\nbaris knowledge_docs dibuang : {stats['removed_db_rows']}")
    print(f"file dipindah ke i18n/      : {len(stats['moved_i18n'])}")
    for p in stats["moved_i18n"]:
        print(f"    {p}")
    tot = conn.execute("SELECT COUNT(*), SUM(chars) FROM knowledge_docs").fetchone()
    print(f"\nknowledge_docs akhir        : {tot[0]:,} baris / {tot[1] or 0:,} char")
    dup = conn.execute("""SELECT COUNT(*) FROM (SELECT repo,path FROM knowledge_docs
                          GROUP BY repo,path HAVING COUNT(*)>1)""").fetchone()[0]
    print(f"duplikat (repo,path) tersisa: {dup}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
