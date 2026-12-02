#!/usr/bin/env python3
"""Download advanced security checklists and convert HTML -> markdown.

knowledge/ already holds the Solodit checklist (370 items) plus methodology
repos. This adds the wider web: long-form audit checklists that are published as
HTML rather than as a GitBook/GitHub markdown file.

HTML is converted with a small, deliberate extractor (headings, lists, tables,
code, paragraphs). Navigation, scripts and CSS are dropped, so what lands on disk
is the article body, not the site chrome.
"""
import hashlib
import html as htmlmod
import re
import sqlite3
import urllib.request
from pathlib import Path

OUT = Path("knowledge/advanced-checklists")
DB = Path("solodit.db")
UA = {"User-Agent": "Mozilla/5.0 (checklist-collector)"}

SOURCES = [
    ("theledgermind", "Crypto Security Audit Checklist 2026",
     "https://theledgermind.com/crypto-security-audit-checklist/",
     "10 bagian: code security, arsitektur, ekonomi/game-theory, infra, formal verification, oracle, akses, upgrade"),
]


def fetch(url, timeout=90):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def html_to_md(raw: str) -> str:
    body = re.search(r"<article[\s\S]*?</article>|<main[\s\S]*?</main>", raw, re.I)
    text = body.group(0) if body else raw
    text = re.sub(r"<(script|style|nav|header|footer|aside|form)[\s\S]*?</\1>", " ", text, flags=re.I)
    text = re.sub(r"<h1[^>]*>", "\n\n# ", text)
    text = re.sub(r"<h2[^>]*>", "\n\n## ", text)
    text = re.sub(r"<h3[^>]*>", "\n\n### ", text)
    text = re.sub(r"<h4[^>]*>", "\n\n#### ", text)
    text = re.sub(r"<li[^>]*>", "\n- ", text)
    text = re.sub(r"<(tr|p|div|section|ul|ol|blockquote)[^>]*>", "\n", text)
    text = re.sub(r"</t[dh]>", " | ", text)
    text = re.sub(r"<(strong|b)>", "**", text)
    text = re.sub(r"</(strong|b)>", "**", text)
    text = re.sub(r"<(em|i)>", "*", text)
    text = re.sub(r"</(em|i)>", "*", text)
    text = re.sub(r"<a[^>]*href=[\"']([^\"']+)[\"'][^>]*>", r"[\1](", text)
    text = re.sub(r"</a>", ")", text)
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = htmlmod.unescape(text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n[ \t]+", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS knowledge_docs (
        id INTEGER PRIMARY KEY, repo TEXT, path TEXT, url TEXT, note TEXT,
        kind TEXT, chars INTEGER, sha256 TEXT, rel_path TEXT)""")
    conn.execute("DELETE FROM knowledge_docs WHERE kind='checklist'")

    got = 0
    for slug, title, url, note in SOURCES:
        try:
            raw = fetch(url).decode("utf-8", "replace")
        except Exception as e:
            print(f"  MISS {url}: {str(e)[:60]}")
            continue
        md = html_to_md(raw)
        rel = f"advanced-checklists/{slug}.md"
        (Path("knowledge") / rel).write_text(
            f"# {title}\n\n- **Source:** {url}\n- **Scope:** {note}\n\n---\n\n{md}\n", encoding="utf-8")
        conn.execute(
            "INSERT INTO knowledge_docs(repo,path,url,note,kind,chars,sha256,rel_path) VALUES (?,?,?,?,?,?,?,?)",
            (slug, url, url, note, "checklist", len(md),
             hashlib.sha256(raw.encode()).hexdigest(), rel))
        heads = len(re.findall(r"^#{1,4} ", md, flags=re.M))
        bullets = len(re.findall(r"^\s*[-*] ", md, flags=re.M))
        print(f"  OK  {slug}: {len(md):,} char, {heads} heading, {bullets} butir")
        got += 1
    conn.commit()
    print(f"\nchecklist terunduh: {got}")
    print(f"total di knowledge_docs: {conn.execute('SELECT COUNT(*) FROM knowledge_docs').fetchone()[0]:,}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
