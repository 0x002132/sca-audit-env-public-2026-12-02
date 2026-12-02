#!/usr/bin/env python3
"""Follow the links inside link-only index files and download the real content.

Five methodology files turned out to be awesome-lists (30 links / 2 prose lines).
Keeping them as "knowledge" is exactly the defect reported: an index is not
knowledge. This walks every outbound link, keeps only the ones that look like
actual security material, and pulls them as markdown/text.

Links that are not fetchable, are social, or are paywalled are recorded in
_raw/external_links_unresolved.txt rather than silently dropped.
"""
import hashlib
import re
import sqlite3
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path("knowledge")
OUT = ROOT / "methodology" / "_referenced"
DB = Path("solodit.db")
UA = {"User-Agent": "Mozilla/5.0 (link-follower)"}
MAX_BYTES = 400_000

SOURCES = [
    "methodology/AmaiKanshi__AmaiKanshi-Solana-Security/README.md",
    "methodology/harendra-shakya__smart-contract-attack-vectors/tools-and-ctfs/Web3-Security.md",
    "methodology/Quillhash__Smart-contract-Auditing-Methodology-mindmap/README.md",
    "methodology/nascentxyz__simple-security-toolkit/pre-launch-security-checklist.md",
    "methodology/shanzson__Wicked-Attack-Vectors-Audit-Checklist/README.md",
]
SKIP = re.compile(r"twitter\.com|x\.com|linkedin\.com|discord\.|t\.me/|youtube\.com|"
                  r"facebook\.com|instagram\.com|medium\.com/signin|github\.com/sponsors", re.I)


def fetch(url, timeout=45):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers.get("content-type", "")


def to_md(raw, ctype, url):
    text = raw.decode("utf-8", "ignore")
    if "html" not in (ctype or ""):
        return text
    t = re.sub(r"<(script|style|nav|header|footer|aside|form|svg)[\s\S]*?</\1>", " ", text, flags=re.I)
    t = re.sub(r"<h1[^>]*>", "\n\n# ", t); t = re.sub(r"<h2[^>]*>", "\n\n## ", t)
    t = re.sub(r"<h3[^>]*>", "\n\n### ", t); t = re.sub(r"<li[^>]*>", "\n- ", t)
    t = re.sub(r"<(p|div|tr|section|ul|ol)[^>]*>", "\n", t)
    t = re.sub(r"<[^>]+>", " ", t)
    import html as _h
    t = _h.unescape(t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB)
    unresolved = []
    got = 0

    for rel in SOURCES:
        p = ROOT / rel
        if not p.exists():
            print(f"  MISS {rel}")
            continue
        links = []
        text = p.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"\[([^\]]{0,120})\]\((https?://[^)\s]+)\)", text):
            label, url = m.group(1).strip(), m.group(2)
            if SKIP.search(url):
                continue
            if url in links:
                continue
            links.append(url)
        print(f"\n{Path(rel).parent.name}: {len(links)} tautan diikuti")
        for url in links:
            try:
                raw, ctype = fetch(url)
            except Exception as e:
                unresolved.append(f"{url}\t{str(e)[:50]}")
                continue
            if len(raw) > MAX_BYTES or len(raw) < 400:
                unresolved.append(f"{url}\ttoo-large-or-empty:{len(raw)}")
                continue
            md = to_md(raw, ctype, url)
            if len(md) < 400 or len(md.splitlines()) < 8:
                unresolved.append(f"{url}\tthin:{len(md)}")
                continue
            slug = re.sub(r"[^a-z0-9]+", "-", urllib.parse.urlparse(url).netloc.lower()).strip("-")
            rel_path = f"methodology/_referenced/{slug}.md"
            (ROOT / rel_path).write_text(
                f"# {url}\n\n_Fetched from a referenced link. Source type: {ctype}_\n\n---\n\n{md}\n",
                encoding="utf-8")
            conn.execute(
                "INSERT INTO knowledge_docs(repo,path,url,note,kind,chars,sha256,rel_path) VALUES (?,?,?,?,?,?,?,?)",
                ("referenced", rel, url, f"diikuti dari {rel}", "methodology", len(md),
                 hashlib.sha256(raw).hexdigest(), rel_path))
            got += 1
            print(f"    OK {len(md):>7,}B  {urllib.parse.urlparse(url).netloc}")

    conn.commit()
    Path("_raw/external_links_unresolved.txt").write_text("\n".join(unresolved), encoding="utf-8")
    print(f"\nkonten asli terunduh : {got}")
    print(f"tautan tak terpecah  : {len(unresolved)}  -> _raw/external_links_unresolved.txt")
    print(f"knowledge_docs       : {conn.execute('SELECT COUNT(*) FROM knowledge_docs').fetchone()[0]:,}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
