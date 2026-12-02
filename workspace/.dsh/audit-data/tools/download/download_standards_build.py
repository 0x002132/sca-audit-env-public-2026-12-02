#!/usr/bin/env python3
"""Download the FULL text of blockchain standards (EVM and non-EVM).

The user's ask: not just ERCs — every standards family, EVM and non-EVM, newest
to oldest, full text not link lists.

Enumeration walks GitHub's HTML tree pages (NOT the REST API) so this never
competes with c4_crawl.mjs for the unauthenticated 60 req/hour API quota.
File bodies come from raw.githubusercontent.com, which is unthrottled.

  knowledge/standards/<ecosystem>/<id>.md
"""
import re
import sqlite3
import urllib.parse
import urllib.request
from pathlib import Path

OUT = Path("knowledge/standards")
DB = Path("solodit.db")
UA = {"User-Agent": "Mozilla/5.0 (standards-collector)"}

# ecosystem, repo, branch, dir, file pattern, id regex
FAMILIES = [
    ("Ethereum-EIP", "ethereum/EIPs", "master", "EIPS", r"eip-\d+\.md", r"eip-(\d+)"),
    ("Ethereum-ERC", "ethereum/ercs", "master", "ERCS", r"erc-\d+\.md", r"erc-(\d+)"),
    ("Ethereum-RIP-L2", "ethereum/RIPs", "master", "RIPS", r"rip-\d+\.md", r"rip-(\d+)"),
    ("Bitcoin-BIP", "bitcoin/bips", "master", "", r"bip-\d+\.(mediawiki|md)", r"bip-0*(\d+)"),
    ("Cardano-CIP", "cardano-foundation/CIPs", "master", "CIP", r"CIP-\d+\.mediawiki", r"CIP-0*(\d+)"),
    ("TON-TEP", "ton-blockchain/TEPs", "master", "text", r"\d{4}-tep\.md", r"(\d{4})-tep"),
    ("Aptos-AIP", "aptos-foundation/AIPs", "main", "aips", r"aip-\d+\.md", r"aip-(\d+)"),
    ("NEAR-NEP", "near/neps", "master", "neps", r"nep-\d+\.md", r"nep-0*(\d+)"),
    ("Polkadot-RFC", "polkadot-fellows/RFCs", "main", "text", r"\d{4}-.+\.md", r"(\d{4})"),
]


def fetch(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def list_dir(repo, branch, subdir):
    """Enumerate a GitHub directory through its HTML tree page."""
    url = f"https://github.com/{repo}/tree/{branch}/{subdir}" if subdir else f"https://github.com/{repo}/tree/{branch}"
    try:
        html = fetch(url, timeout=60).decode("utf-8", "replace")
    except Exception as e:
        print(f"    cannot list {url}: {str(e)[:60]}")
        return []
    m = re.search(r'"items":(\[.*?\]),"totalCount"', html)
    if not m:
        return []
    try:
        import json
        return [x["name"] for x in json.loads(m[1]) if x.get("contentType") == "file"]
    except Exception:
        return []


def safe(s):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (s or "").strip())
    return re.sub(r"-{2,}", "-", re.sub(r"\s+", "-", s)).strip("-._ ")[:100] or "untitled"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS knowledge_docs (
        id INTEGER PRIMARY KEY, repo TEXT, path TEXT, url TEXT, note TEXT,
        kind TEXT, chars INTEGER, sha256 TEXT, rel_path TEXT)""")
    conn.execute("DELETE FROM knowledge_docs WHERE kind='standard'")

    import hashlib, json
    rows = []
    for eco, repo, branch, subdir, pat, idpat in FAMILIES:
        names = [n for n in list_dir(repo, branch, subdir) if re.fullmatch(pat, n)]
        print(f"\n{eco:16s} {repo:34s} {len(names):>4} files")
        if not names:
            continue
        got = 0
        for n in names:
            rel_dir = f"{subdir}/{n}" if subdir else n
            url = f"https://raw.githubusercontent.com/{repo}/{branch}/{urllib.parse.quote(rel_dir)}"
            try:
                data = fetch(url)
            except Exception:
                continue
            text = data.decode("utf-8", errors="replace")
            num = (re.search(idpat, n) or [None, n])[1]
            rel = f"standards/{eco}/{eco}-{int(num):05d}-{safe(Path(n).stem)}.md" if str(num).isdigit() \
                else f"standards/{eco}/{safe(Path(n).stem)}.md"
            dest = Path("knowledge") / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")
            rows.append((repo, rel_dir, url, f"{eco} standard", "standard",
                         len(text), hashlib.sha256(data).hexdigest(), rel))
            got += 1
        print(f"    -> downloaded {got}")
        conn.executemany(
            "INSERT INTO knowledge_docs(repo,path,url,note,kind,chars,sha256,rel_path) VALUES (?,?,?,?,?,?,?,?)",
            rows[-got:] if got else [])

    conn.commit()
    tot = conn.execute("SELECT COUNT(*) FROM knowledge_docs WHERE kind='standard'").fetchone()[0]
    ch = conn.execute("SELECT SUM(chars) FROM knowledge_docs WHERE kind='standard'").fetchone()[0] or 0
    print(f"\n=== TOTAL STANDARDS ===")
    print(f"  {tot:,} dokumen, {ch:,} karakter (~{ch/1000:.0f}k token kasar)")
    for eco, n in conn.execute(
            "SELECT SUBSTR(rel_path,12, INSTR(SUBSTR(rel_path,12),'/')-1) e, COUNT(*) "
            "FROM knowledge_docs WHERE kind='standard' GROUP BY 1 ORDER BY 2 DESC"):
        print(f"    {n:>5}  {eco}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
