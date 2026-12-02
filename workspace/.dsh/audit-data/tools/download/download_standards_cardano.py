#!/usr/bin/env python3
"""Cardano CIPs - correct path layout.

There is NO CIP/ subdirectory: the CIP-NNNN/ folders sit directly at the repo
root, so the spec is CIP-NNNN/CIP-NNNN.mediawiki (not CIP/CIP-NNNN/...).
The earlier 404 was my path guess, not missing data - 181 entries exist.
"""
import hashlib
import json
import re
import sqlite3
import urllib.parse
import urllib.request
from pathlib import Path

DB = Path("solodit.db")
UA = {"User-Agent": "Mozilla/5.0 (standards-collector)"}
ECO, REPO, BR = "Cardano-CIP", "cardano-foundation/CIPs", "master"


def fetch(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def list_root():
    html = fetch(f"https://github.com/{REPO}").decode("utf-8", "replace")
    m = re.search(r'"items":(\[.*?\]),"totalCount"', html)
    return [x["name"] for x in json.loads(m[1]) if x.get("contentType") == "directory"]


def safe(s):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (s or "").strip())
    return re.sub(r"-{2,}", "-", re.sub(r"\s+", "-", s)).strip("-._ ")[:100] or "untitled"


def main():
    dirs = [d for d in list_root() if re.fullmatch(r"CIP-\d+", d)]
    print(f"{ECO}: {len(dirs)} CIP directories at repo root")

    conn = sqlite3.connect(DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS knowledge_docs (
        id INTEGER PRIMARY KEY, repo TEXT, path TEXT, url TEXT, note TEXT,
        kind TEXT, chars INTEGER, sha256 TEXT, rel_path TEXT)""")

    got = skipped = 0
    for d in sorted(dirs):
        num = d.split("-")[1].lstrip("0") or "0"
        done = False
        for fname in (f"{d}.mediawiki", f"{d}.md", "README.md", "README.md"):
            path = f"{d}/{fname}"
            url = f"https://raw.githubusercontent.com/{REPO}/{BR}/{urllib.parse.quote(path)}"
            try:
                data = fetch(url)
            except Exception:
                continue
            text = data.decode("utf-8", errors="replace")
            rel = f"standards/{ECO}/{ECO}-{int(num):05d}-{safe(d)}.md"
            dest = Path("knowledge") / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")
            conn.execute(
                "INSERT INTO knowledge_docs(repo,path,url,note,kind,chars,sha256,rel_path) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (REPO, path, url, f"{ECO} standard", "standard",
                 len(text), hashlib.sha256(data).hexdigest(), rel))
            got += 1
            done = True
            break
        if not done:
            skipped += 1

    conn.commit()
    print(f"  -> downloaded {got}   (no spec file: {skipped})")

    fam = {}
    for rel, in conn.execute("SELECT rel_path FROM knowledge_docs WHERE kind='standard'"):
        fam[rel.split("/")[1]] = fam.get(rel.split("/")[1], 0) + 1
    tot = conn.execute("SELECT COUNT(*) FROM knowledge_docs WHERE kind='standard'").fetchone()[0]
    ch = conn.execute("SELECT SUM(chars) FROM knowledge_docs WHERE kind='standard'").fetchone()[0] or 0
    print(f"\n=== TOTAL STANDARDS ===\n  {tot:,} dokumen  {ch:,} karakter (~{ch/1000:.0f}k token)")
    for k, v in sorted(fam.items(), key=lambda x: -x[1]):
        print(f"    {v:>5}  {k}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
