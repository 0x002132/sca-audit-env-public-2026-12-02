#!/usr/bin/env python3
"""Build a structured methodology knowledge base (knowledge/) alongside the
findings corpus.

Findings tell an AI what HAS gone wrong; this tells it HOW to look. Sources are
already public markdown plus PDF slide decks that we convert to text.

Design notes:
  * Enumeration uses raw.githubusercontent.com and GitHub's HTML tree pages,
    NOT the REST API, so this never competes with c4_crawl.mjs for the
    unauthenticated 60 req/hour API quota.
  * PDFs are converted with pypdf; page breaks become markdown separators and
    every document keeps its provenance (repo, path, url, sha of source bytes).
"""
import hashlib
import json
import re
import sqlite3
import urllib.request
from pathlib import Path

OUT = Path("knowledge")
DB = Path("solodit.db")
UA = {"User-Agent": "Mozilla/5.0 (knowledge-builder)"}

# repo, branch, path, note
SOURCES = [
    ("spearbit/portfolio", "master", "content/bridges/BridgeSecurityChecklist.md", "Spearbit bridge audit checklist"),
    ("spearbit/portfolio", "master", "content/bridges/BridgeSecurityIntroduction.md", "Spearbit bridge security primer"),
    ("spearbit/portfolio", "master", "README.md", "Spearbit audit portfolio + checklists"),
    ("nascentxyz/simple-security-toolkit", "main", "README.md", "Practical security guides and checklists"),
    ("tamjid0x01/SmartContracts-audit-checklist", "main", "README.md", "Solidity audit checklist"),
    ("cryptofinlabs/audit-checklist", "main", "README.md", "Solidity audit checklist"),
    ("TradMod/awesome-audits-checklists", "main", "README.md", "Curated audit checklists index"),
    ("immunefi-team/Web3-Security-Library", "main", "README.md", "Immunefi web3 security library index"),
    ("knownsec/Ethereum-Smart-Contracts-Security-CheckList", "main", "README.md", "Knownsec 404 team checklist"),
]

# PDF slide decks under spearbit/portfolio
PDF_SLIDES = [
    "Circuit safety and an Introduction to Noir.pdf",
    "Deep_Dive_Into_Seaport.pdf",
    "From Exploit to Recovery_ Unraveling DeFi Incidents.pdf",
    "Huff-Spearbit-Demo.pdf",
    "Numerical Reasoning For DeFi Audits.pdf",
    "Optimal_Frontrunning_Attacks_and_How_to_Stop_Them_2.pdf",
    "Spearbit Seminar_ Clober.pdf",
    "Spearbit-Astaria-Workshop.pdf",
    "SpearbitZK.pdf",
    "Spearbit_Maple_Workshop.pdf",
    "Thinking_Through_Economic_Security.pdf",
    "WhatsABI_ 𐃆 Spearbit Seminar 2023.pdf",
]


def fetch(url, timeout=90):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def safe(s):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (s or "").strip())
    return re.sub(r"-{2,}", "-", re.sub(r"\s+", "-", s)).strip("-._ ")[:110] or "untitled"


def clean_text(s):
    """Drop lone surrogates: some PDFs embed fonts that yield them, and utf-8
    refuses to encode them."""
    return (s or "").encode("utf-8", "ignore").decode("utf-8", "ignore")


def pdf_to_md(data, title):
    import io
    from pypdf import PdfReader
    rdr = PdfReader(io.BytesIO(data))
    pages = []
    for i, pg in enumerate(rdr.pages, 1):
        try:
            txt = clean_text(pg.extract_text()).strip()
        except Exception:
            txt = ""
        if txt:
            pages.append(f"\n\n---\n\n**[page {i}]**\n\n{txt}")
    body = "".join(pages).strip()
    if not body:
        body = "_(no extractable text - this deck is image-based)_"
    return clean_text(f"# {title}\n\n"
                      f"_Source: PDF slide deck converted to text with pypdf. "
                      f"Layout, figures and speaker notes are not preserved._\n\n{body}\n")


def main():
    OUT.mkdir(exist_ok=True)
    docs = []

    for repo, branch, path, note in SOURCES:
        url = f"https://raw.githubusercontent.com/{repo}/{branch}/{path}"
        data = None
        for cand in dict.fromkeys([branch, "main", "master"]):
            u = f"https://raw.githubusercontent.com/{repo}/{cand}/{path}"
            try:
                data = fetch(u)
                url = u
                break
            except Exception:
                continue
        if data is None:
            print(f"  MISS {repo}/{path}: no readable branch")
            continue
        text = clean_text(data.decode("utf-8", errors="replace"))
        rel = f"{repo.replace('/', '__')}/{safe(Path(path).stem)}.md"
        dest = OUT / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        docs.append({
            "repo": repo, "path": path, "url": url, "note": note,
            "kind": "markdown", "chars": len(text),
            "sha256": hashlib.sha256(data).hexdigest(), "rel": rel,
        })
        print(f"  OK  {repo}/{path}  ({len(text):,} chars)")

    print("\nPDF slide decks:")
    for name in PDF_SLIDES:
        url = ("https://raw.githubusercontent.com/spearbit/portfolio/master/content/slides/"
               + urllib.request.quote(name))
        try:
            data = fetch(url, timeout=180)
        except Exception as e:
            print(f"  MISS {name}: {str(e)[:60]}")
            continue
        md = pdf_to_md(data, Path(name).stem)
        rel = f"spearbit__portfolio/slides/{safe(Path(name).stem)}.md"
        dest = OUT / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(md, encoding="utf-8")
        docs.append({
            "repo": "spearbit/portfolio", "path": f"content/slides/{name}", "url": url,
            "note": "Spearbit seminar deck (PDF->md)", "kind": "pdf",
            "chars": len(md), "sha256": hashlib.sha256(data).hexdigest(), "rel": rel,
            "pdf_bytes": len(data),
        })
        print(f"  OK  {Path(name).stem}  ({len(data)/1048576:.1f} MB pdf -> {len(md):,} chars)")

    conn = sqlite3.connect(DB)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS knowledge_docs (
            id INTEGER PRIMARY KEY, repo TEXT, path TEXT, url TEXT, note TEXT,
            kind TEXT, chars INTEGER, sha256 TEXT, rel_path TEXT);
    """)
    conn.execute("DELETE FROM knowledge_docs")
    conn.executemany(
        "INSERT INTO knowledge_docs(repo,path,url,note,kind,chars,sha256,rel_path) VALUES (?,?,?,?,?,?,?,?)",
        [(d["repo"], d["path"], d["url"], d["note"], d["kind"], d["chars"], d["sha256"], d["rel"]) for d in docs])
    conn.commit()

    total = sum(d["chars"] for d in docs)
    pdfs = [d for d in docs if d["kind"] == "pdf"]
    print(f"\n=== HASIL ===")
    print(f"dokumen   : {len(docs)}  ({len(pdfs)} dari PDF)")
    print(f"total karakter: {total:,}  (~{total/1000:.0f}k token kasar)")
    print(f"folder    : knowledge/")
    for r, n in conn.execute("SELECT repo, COUNT(*) FROM knowledge_docs GROUP BY 1 ORDER BY 2 DESC"):
        print(f"  {n:>3}  {r}")
    conn.close()
    Path("_raw/knowledge_docs.json").write_text(json.dumps(docs, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
