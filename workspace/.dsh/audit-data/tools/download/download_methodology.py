#!/usr/bin/env python3
"""Download high-value security methodology repos from GitHub as markdown.

Ranked by stars so the corpus is not padded with low-signal personal repos.
Enumeration walks GitHub's HTML tree pages and bodies come from
raw.githubusercontent.com, so this never competes with the 60 req/hour
unauthenticated REST API quota used elsewhere.

Non-EVM material (EOS, Solana, TON) is included on purpose: an auditor that only
knows Solidity has a blind spot by construction.
"""
import hashlib
import json
import re
import sqlite3
import urllib.parse
import urllib.request
from pathlib import Path

OUT = Path("knowledge/methodology")
DB = Path("solodit.db")
UA = {"User-Agent": "Mozilla/5.0 (methodology-collector)"}
MAX_BYTES = 900_000

REPOS = [
    ("ConsenSysDiligence/smart-contract-best-practices", "master", "7566 stars - kanonik: Secure Contract Development"),
    ("nascentxyz/simple-security-toolkit", "main", "1237 stars - panduan + checklist praktis"),
    ("tamjid0x01/SmartContracts-audit-checklist", "main", "803 stars - checklist audit Solidity"),
    ("harendra-shakya/smart-contract-attack-vectors", "main", "526 stars - katalog vektor serangan"),
    ("Raiders0786/web3-security-resources", "main", "469 stars - peta belajar Web3 security"),
    ("slowmist/eos-smart-contract-security-best-practices", "master", "392 stars - NON-EVM (EOS/WASM)"),
    ("cryptofinlabs/audit-checklist", "main", "368 stars - checklist audit Solidity"),
    ("Quillhash/Smart-contract-Auditing-Methodology-mindmap", "main", "183 stars - mindmap metodologi"),
    ("shanzson/Wicked-Attack-Vectors-Audit-Checklist", "main", "checklist vektor serangan lanjutan"),
    ("AmaiKanshi/AmaiKanshi-Solana-Security", "main", "NON-EVM (Solana)"),
    ("elsvv/ton-best-practices-skill", "main", "NON-EVM (TON/Tolk)"),
    ("0xMacro/awesome-solana-security", "master", "602 stars - NON-EVM (Solana) kumpulan resource"),
    ("Ackee-Blockchain/Solana-Auditors-Bootcamp", "master", "174 stars - NON-EVM (Solana) kurikulum audit"),
    ("amanusk/awesome-starknet-security", "master", "83 stars - NON-EVM (Starknet/Cairo)"),
    ("keep-starknet-strange/starknet-skills", "main", "NON-EVM (Cairo) 24 audit 217 temuan"),
    ("pantheraudits/move-auditor", "main", "NON-EVM (Move/Aptos/Sui)"),
    ("solanabr/auditor-skill", "main", "NON-EVM (Solana/Anchor) panduan audit penuh"),
]


def fetch(url, timeout=90):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def list_dir(repo, branch, subdir=""):
    url = (f"https://github.com/{repo}/tree/{branch}/{subdir}" if subdir
           else f"https://github.com/{repo}/tree/{branch}")
    try:
        html = fetch(url, timeout=60).decode("utf-8", "replace")
    except Exception:
        return []
    m = re.search(r'"items":(\[.*?\]),"totalCount"', html)
    if not m:
        return []
    return [(x["name"], x.get("contentType") == "directory") for x in json.loads(m[1])]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS knowledge_docs (
        id INTEGER PRIMARY KEY, repo TEXT, path TEXT, url TEXT, note TEXT,
        kind TEXT, chars INTEGER, sha256 TEXT, rel_path TEXT)""")

    total_files = total_chars = 0
    for repo, branch, why in REPOS:
        items = list_dir(repo, branch)
        if not items:
            print(f"  MISS {repo}: tidak bisa enumerasi")
            continue
        subdirs = [n for n, d in items if d]
        targets = [(None, [n for n, d in items if not d and n.lower().endswith(".md")])]
        for sd in subdirs[:6]:
            targets.append((sd, [n for n, d in list_dir(repo, branch, sd)
                                 if not d and n.lower().endswith(".md")]))
        got = chars = 0
        for sub, files in targets:
            for name in files:
                repo_path = f"{sub}/{name}" if sub else name
                url = f"https://raw.githubusercontent.com/{repo}/{branch}/{urllib.parse.quote(repo_path)}"
                try:
                    data = fetch(url)
                except Exception:
                    continue
                if len(data) > MAX_BYTES:
                    continue
                text = data.decode("utf-8", "replace")
                rel = f"methodology/{repo.replace('/','__')}/{(sub+'/' if sub else '')}{Path(name).stem}.md"
                dest = Path("knowledge") / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(text, encoding="utf-8")
                conn.execute(
                    "INSERT INTO knowledge_docs(repo,path,url,note,kind,chars,sha256,rel_path) VALUES (?,?,?,?,?,?,?,?)",
                    (repo, repo_path, url, why, "methodology", len(text),
                     hashlib.sha256(data).hexdigest(), rel))
                got += 1
                chars += len(text)
        total_files += got
        total_chars += chars
        print(f"  {repo:56s} {got:>3} file  {chars:>7,} char")

    conn.commit()
    print(f"\nTOTAL: {total_files} dokumen  {total_chars:,} karakter")
    print(f"knowledge_docs: {conn.execute('SELECT COUNT(*) FROM knowledge_docs').fetchone()[0]:,}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
