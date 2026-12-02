#!/usr/bin/env python3
"""Download and convert Trail of Bits public audit reports to markdown.

The /reports page lists 453 PDFs, all hosted in the GitHub repo
trailofbits/publications/blob/master/reviews/*.pdf, so they can be pulled from
raw.githubusercontent.com without touching any rate limit.

Reports are bucketed by the domain in the page metadata (Blockchain/Ethereum,
Crypto, AppSec, AI/ML, Supply Chain) so EIP- and EVM-related material is
separable instead of buried in a mixed pile.
"""
import hashlib
import io
import re
import sqlite3
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

PAGE = "https://trailofbits.com/reports"
REPO_RAW = "https://raw.githubusercontent.com/trailofbits/publications/master/reviews/"
OUT = Path("knowledge/trailofbits/reviews")
DB = Path("solodit.db")
UA = {"User-Agent": "Mozilla/5.0 (tob-reports)"}


def fetch(url, timeout=180):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def safe(s):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (s or "").strip())
    return re.sub(r"-{2,}", "-", re.sub(r"\s+", "-", s)).strip("-._ ")[:95] or "untitled"


def pdf_to_md(data, title):
    from pypdf import PdfReader
    try:
        rdr = PdfReader(io.BytesIO(data))
    except Exception:
        return None, 0
    pages = []
    for i, pg in enumerate(rdr.pages, 1):
        try:
            t = (pg.extract_text() or "").encode("utf-8", "ignore").decode("utf-8", "ignore").strip()
        except Exception:
            t = ""
        if t:
            pages.append(f"\n\n---\n\n**[page {i}]**\n\n{t}")
    body = "".join(pages).strip() or "_(no extractable text - this report is image-based)_"
    md = (f"# {title}\n\n"
          f"_Trail of Bits public audit report. PDF converted to text with pypdf; "
          f"figures, tables and layout are not preserved._\n\n{body}\n")
    return md.encode("utf-8", "ignore").decode("utf-8", "ignore"), len(rdr.pages)


def bucket(fname):
    f = fname.lower()
    if any(k in f for k in ("ethereum", "evm", "defi", "vault", "token", "bridge", "sequencer",
                            "rollup", "l2", "arbitrum", "optimism", "staking", "amm", "lending")):
        return "Blockchain-EVM"
    if any(k in f for k in ("crypto", "zk", "snark", "stark", "cryptography", "post-quantum", "ciphers")):
        return "Crypto"
    if any(k in f for k in ("ai", "ml", "llm", "model")):
        return "AI-ML"
    if "supply" in f or "pypi" in f or "npm" in f:
        return "SupplyChain"
    return "Other"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    html = fetch(PAGE, timeout=120).decode("utf-8", "replace")
    urls = sorted({u for u in re.findall(r"https?://[^\"'\s)]+\.pdf", html)
                   if "trailofbits/publications" in u})
    print(f"PDF ditemukan di halaman /reports: {len(urls)}")

    conn = sqlite3.connect(DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS knowledge_docs (
        id INTEGER PRIMARY KEY, repo TEXT, path TEXT, url TEXT, note TEXT,
        kind TEXT, chars INTEGER, sha256 TEXT, rel_path TEXT)""")

    ok = fail = empty = 0
    buckets = Counter()
    for u in urls:
        name = urllib.parse.unquote(u.rsplit("/", 1)[-1])
        raw = REPO_RAW + urllib.parse.quote(name)
        try:
            data = fetch(raw)
        except Exception:
            fail += 1
            continue
        title = re.sub(r"-\d{4}-\d{2}-", " ", Path(name).stem)
        title = re.sub(r"-(securityreview|crypto-securityreview|diffreview|letterofattestation|finalreport)$",
                       "", title, flags=re.I).replace("-", " ").strip() or Path(name).stem
        md, npages = pdf_to_md(data, title)
        if md is None:
            fail += 1
            continue
        b = bucket(name)
        buckets[b] += 1
        if len(md) < 400:
            empty += 1
        rel = f"trailofbits/reviews/{b}/{safe(Path(name).stem)}.md"
        dest = Path("knowledge") / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(md, encoding="utf-8")
        conn.execute(
            "INSERT INTO knowledge_docs(repo,path,url,note,kind,chars,sha256,rel_path) VALUES (?,?,?,?,?,?,?,?)",
            ("trailofbits/publications", f"reviews/{name}", u,
             f"Trail of Bits audit report ({b})", "audit_report",
             len(md), hashlib.sha256(data).hexdigest(), rel))
        ok += 1
        if ok % 25 == 0:
            print(f"  {ok}/{len(urls)} ... ({b})")

    conn.commit()
    print(f"\nberhasil : {ok}   gagal: {fail}   tanpa teks: {empty}")
    print("per domain:")
    for b, n in buckets.most_common():
        print(f"  {n:>4}  {b}")
    tot = conn.execute("SELECT COUNT(*) FROM knowledge_docs WHERE kind='audit_report'").fetchone()[0]
    ch = conn.execute("SELECT SUM(chars) FROM knowledge_docs WHERE kind='audit_report'").fetchone()[0] or 0
    print(f"\nlaporan tersimpan: {tot:,}  {ch:,} karakter")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
