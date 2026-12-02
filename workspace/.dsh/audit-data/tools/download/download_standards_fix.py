#!/usr/bin/env python3
"""Fetch the three standard families the first pass missed.

They failed for pattern reasons, not missing data:
  Cardano-CIP  CIP/ holds DIRECTORIES (CIP-0001/); the spec sits one level down
  TON-TEP      files are NNNN-<slug>.md, not NNNN-tep.md
  Aptos-AIP    files are aip-NNN-<slug>.md, not aip-NNN.md
"""
import hashlib
import re
import sqlite3
import urllib.parse
import urllib.request
from pathlib import Path

DB = Path("solodit.db")
UA = {"User-Agent": "Mozilla/5.0 (standards-collector)"}


def fetch(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def list_dir(repo, branch, subdir):
    url = f"https://github.com/{repo}/tree/{branch}/{subdir}"
    try:
        html = fetch(url).decode("utf-8", "replace")
    except Exception as e:
        print(f"  cannot list {url}: {str(e)[:60]}")
        return []
    m = re.search(r'"items":(\[.*?\]),"totalCount"', html)
    if not m:
        return []
    import json
    return [(x["name"], x.get("contentType")) for x in json.loads(m[1])]


def safe(s):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (s or "").strip())
    return re.sub(r"-{2,}", "-", re.sub(r"\s+", "-", s)).strip("-._ ")[:100] or "untitled"


def save(conn, eco, repo, branch, path_in_repo, stem, num):
    url = f"https://raw.githubusercontent.com/{repo}/{branch}/{urllib.parse.quote(path_in_repo)}"
    try:
        data = fetch(url)
    except Exception:
        return False
    text = data.decode("utf-8", errors="replace")
    rel = (f"standards/{eco}/{eco}-{int(num):05d}-{safe(stem)}.md"
           if str(num).isdigit() else f"standards/{eco}/{safe(stem)}.md")
    dest = Path("knowledge") / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")
    conn.execute(
        "INSERT INTO knowledge_docs(repo,path,url,note,kind,chars,sha256,rel_path) VALUES (?,?,?,?,?,?,?,?)",
        (repo, path_in_repo, url, f"{eco} standard", "standard",
         len(text), hashlib.sha256(data).hexdigest(), rel))
    return True


def main():
    conn = sqlite3.connect(DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS knowledge_docs (
        id INTEGER PRIMARY KEY, repo TEXT, path TEXT, url TEXT, note TEXT,
        kind TEXT, chars INTEGER, sha256 TEXT, rel_path TEXT)""")

    # --- Cardano: descend one level into each CIP-NNNN/ dir
    eco, repo, br = "Cardano-CIP", "cardano-foundation/CIPs", "master"
    dirs = [n for n, t in list_dir(repo, br, "CIP") if t == "directory" and re.fullmatch(r"CIP-\d+", n)]
    print(f"{eco}: {len(dirs)} CIP directories")
    got = 0
    for d in dirs:
        for fname in (f"{d}.mediawiki", f"{d}.md", "README.md"):
            if save(conn, eco, repo, br, f"CIP/{d}/{fname}", d, d.split("-")[1]):
                got += 1
                break
    print(f"  -> downloaded {got}")

    # --- TON: NNNN-<slug>.md
    eco, repo, br = "TON-TEP", "ton-blockchain/TEPs", "master"
    names = [n for n, t in list_dir(repo, br, "text") if t == "file" and re.fullmatch(r"\d{4}-.+\.md", n)]
    print(f"{eco}: {len(names)} TEP files")
    got = 0
    for n in names:
        num = re.match(r"(\d{4})", n).group(1)
        if save(conn, eco, repo, br, f"text/{n}", n[:-3], num):
            got += 1
    print(f"  -> downloaded {got}")

    # --- Aptos: aip-NNN-<slug>.md
    eco, repo, br = "Aptos-AIP", "aptos-foundation/AIPs", "main"
    names = [n for n, t in list_dir(repo, br, "aips") if t == "file" and re.fullmatch(r"aip-\d+-.+\.md", n)]
    print(f"{eco}: {len(names)} AIP files")
    got = 0
    for n in names:
        num = re.match(r"aip-0*(\d+)", n).group(1)
        if save(conn, eco, repo, br, f"aips/{n}", n[:-3], num):
            got += 1
    print(f"  -> downloaded {got}")

    conn.commit()
    print("\n=== TOTAL STANDARDS (semua keluarga) ===")
    tot = conn.execute("SELECT COUNT(*) FROM knowledge_docs WHERE kind='standard'").fetchone()[0]
    ch = conn.execute("SELECT SUM(chars) FROM knowledge_docs WHERE kind='standard'").fetchone()[0] or 0
    print(f"  {tot:,} dokumen  {ch:,} karakter (~{ch/1000:.0f}k token)")
    rows = conn.execute(
        "SELECT rel_path, COUNT(*) FROM knowledge_docs WHERE kind='standard' "
        "GROUP BY SUBSTR(rel_path,12, INSTR(SUBSTR(rel_path,12),'/')-1)").fetchall()
    fam = {}
    for rel, _ in conn.execute("SELECT rel_path, 1 FROM knowledge_docs WHERE kind='standard'"):
        fam_name = rel.split("/")[1]
        fam[fam_name] = fam.get(fam_name, 0) + 1
    for k, v in sorted(fam.items(), key=lambda x: -x[1]):
        print(f"    {v:>5}  {k}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
