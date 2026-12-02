#!/usr/bin/env python3
"""Ingest Trail of Bits publications: the findings taxonomy CSVs plus the
public audit report index.

  3 CSVs  -> category/severity/detectability taxonomy (how findable each class is)
  README  -> parsed for every audit-report PDF link, resolved to a raw URL

PDFs are converted to markdown with pypdf, same as the Spearbit decks.
"""
import csv
import hashlib
import io
import re
import sqlite3
import urllib.request
from pathlib import Path

RAW = "https://raw.githubusercontent.com/trailofbits/publications/master/"
OUT = Path("knowledge/trailofbits")
DB = Path("solodit.db")
UA = {"User-Agent": "Mozilla/5.0 (tob-collector)"}

CSVS = [
    "datasets/smart_contract_audit_findings/initial_findings.csv",
    "datasets/smart_contract_audit_findings/other_audit_sources/chainsecurity.csv",
    "datasets/smart_contract_audit_findings/other_audit_sources/consensys.csv",
]


def fetch(url, timeout=90):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def pdf_to_md(data, title):
    from pypdf import PdfReader
    rdr = PdfReader(io.BytesIO(data))
    pages = []
    for i, pg in enumerate(rdr.pages, 1):
        try:
            txt = (pg.extract_text() or "").encode("utf-8", "ignore").decode("utf-8", "ignore").strip()
        except Exception:
            txt = ""
        if txt:
            pages.append(f"\n\n---\n\n**[page {i}]**\n\n{txt}")
    body = "".join(pages).strip() or "_(no extractable text - this deck is image-based)_"
    return (f"# {title}\n\n_Trail of Bits public audit report, PDF converted to text with pypdf. "
            f"Figures and layout are not preserved._\n\n{body}\n").encode("utf-8", "ignore").decode("utf-8", "ignore")


def safe(s):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (s or "").strip())
    return re.sub(r"-{2,}", "-", re.sub(r"\s+", "-", s)).strip("-._ ")[:95] or "untitled"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS knowledge_docs (
        id INTEGER PRIMARY KEY, repo TEXT, path TEXT, url TEXT, note TEXT,
        kind TEXT, chars INTEGER, sha256 TEXT, rel_path TEXT)""")

    # ---------- CSV taxonomy ----------
    print("=== TAXONOMY CSV ===")
    for rel in CSVS:
        try:
            data = fetch(RAW + rel)
        except Exception as e:
            print(f"  MISS {rel}: {str(e)[:60]}")
            continue
        text = data.decode("utf-8", "replace")
        rows = list(csv.reader(io.StringIO(text)))
        hdr = rows[0] if rows else []
        stem = Path(rel).stem
        dest = OUT / f"{stem}.csv"
        dest.write_text(text, encoding="utf-8")
        # also emit a readable markdown digest
        md = [f"# {stem}", "", f"_Source: Trail of Bits publications, {len(rows)-1} findings._", "",
              "| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
        for r in rows[1:60]:
            md.append("| " + " | ".join(r) + " |")
        (OUT / f"{stem}.md").write_text("\n".join(md), encoding="utf-8")
        conn.execute(
            "INSERT INTO knowledge_docs(repo,path,url,note,kind,chars,sha256,rel_path) VALUES (?,?,?,?,?,?,?,?)",
            ("trailofbits/publications", rel, RAW + rel,
             "Trail of Bits findings taxonomy (type/severity/detectability)", "taxonomy",
             len(text), hashlib.sha256(data).hexdigest(), f"trailofbits/{stem}.csv"))
        print(f"  OK  {stem}: {len(rows)-1} baris, kolom={hdr}")

    # ---------- report index from README ----------
    print("\n=== REPORT INDEX ===")
    readme = fetch(RAW + "README.md").decode("utf-8", "replace")
    links = set(re.findall(r"https?://[^\s)\]\"']+", readme))
    pdfs = sorted({u for u in links if ".pdf" in u.lower()})
    print(f"README: {len(readme):,} char, {len(links)} link, {len(pdfs)} PDF")
    for u in pdfs[:8]:
        print("   ", u[:110])
    Path("_raw/tob_report_pdfs.txt").write_text("\n".join(pdfs), encoding="utf-8")

    conn.commit()
    conn.close()
    print(f"\n-> _raw/tob_report_pdfs.txt ({len(pdfs)} PDF siap diunduh)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
