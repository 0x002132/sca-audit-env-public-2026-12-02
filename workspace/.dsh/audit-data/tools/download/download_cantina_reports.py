#!/usr/bin/env python3
"""Download every Cantina audit report from the full leaderboard, one .md per report.

Flow:
  /leaderboard            -> every ranked researcher handle
  /u/<handle>             -> every PDF that researcher links
  cdn.cantina.xyz/*.pdf   -> pulled and converted with pypdf, one .md each

Severity strings (Critical/High/Medium/Low/Insight) are read from the PDF text
when present and recorded, so the report can be filed by severity later.
GitHub-hosted PDFs are collected but reported separately: their hosts vary and
they are not on Cantina's CDN.
"""
import hashlib
import io
import json
import re
import sqlite3
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

LEADERBOARD = "https://cantina.xyz/leaderboard"
OUT = Path("knowledge/cantina/reports")
DB = Path("solodit.db")
LEADERS = Path("tools/cantina_leaders.json")   # full 1560, captured from rendered DOM
UA = {"User-Agent": "Mozilla/5.0 (cantina-collector)"}
SEV = re.compile(r"\b(Critical|High|Medium|Low|Insight|Informational)\b", re.I)


def fetch(url, timeout=180):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def safe(s):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (s or "").strip())
    return re.sub(r"-{2,}", "-", re.sub(r"\s+", "-", s)).strip("-._ ")[:100] or "untitled"


def pdf_to_md(data, title, user, src):
    from pypdf import PdfReader
    try:
        rdr = PdfReader(io.BytesIO(data))
    except Exception:
        return None, "", 0
    pages = []
    text_for_sev = []
    for i, pg in enumerate(rdr.pages, 1):
        try:
            t = (pg.extract_text() or "").encode("utf-8", "ignore").decode("utf-8", "ignore").strip()
        except Exception:
            t = ""
        if t:
            text_for_sev.append(t)
            pages.append(f"\n\n---\n\n**[page {i}]**\n\n{t}")
    body = "".join(pages).strip() or "_(no extractable text - this report is image-based)_"
    blob = "\n".join(text_for_sev)[:200000]
    sev = Counter(m.group(1).lower() for m in SEV.finditer(blob))
    top_sev = sev.most_common(1)[0][0] if sev else "unknown"
    md = (f"# {title}\n\n"
          f"- **Source:** Cantina\n"
          f"- **Researcher:** {user}\n"
          f"- **Original PDF:** {src}\n"
          f"- **Detected severity words:** {', '.join(f'{k}={v}' for k, v in sev.most_common(4)) or '-'}\n\n"
          f"_Cantina audit report. PDF converted to text with pypdf; figures and tables are not preserved._\n\n"
          f"{body}\n")
    return md.encode("utf-8", "ignore").decode("utf-8", "ignore"), top_sev, len(rdr.pages)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    html = fetch(LEADERBOARD, timeout=120).decode("utf-8", "replace")
    scraped = list(dict.fromkeys(re.findall(r"/u/([A-Za-z0-9._-]{2,40})", html)))
    users = json.loads(LEADERS.read_text(encoding="utf-8")) if LEADERS.exists() else scraped
    print(f"peringkat leaderboard: {len(users)} peneliti "
          f"(HTML statis hanya {len(scraped)}; sisanya lewat paginasi klien)")

    conn = sqlite3.connect(DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS knowledge_docs (
        id INTEGER PRIMARY KEY, repo TEXT, path TEXT, url TEXT, note TEXT,
        kind TEXT, chars INTEGER, sha256 TEXT, rel_path TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS cantina_reports (
        pdf_url TEXT PRIMARY KEY, user TEXT, title TEXT, severity TEXT,
        pages INTEGER, chars INTEGER, sha256 TEXT, rel_path TEXT, host TEXT)""")

    seen_pdf = set()
    ok = fail = ext = 0
    hosts = Counter()
    sevs = Counter()
    for i, user in enumerate(users, 1):
        try:
            page = fetch(f"https://cantina.xyz/u/{urllib.parse.quote(user)}", timeout=120).decode("utf-8", "replace")
        except Exception as e:
            print(f"  [{i}/{len(users)}] {user}: page ERR {str(e)[:40]}")
            continue
        pdfs = [u for u in re.findall(r"https?://[^\"'\s)\\]+\.pdf", page) if u not in seen_pdf]
        for u in pdfs:
            seen_pdf.add(u)
            host = urllib.parse.urlparse(u).netloc
            hosts[host] += 1
            if host not in ("cdn.cantina.xyz",):
                ext += 1
            try:
                data = fetch(u)
            except Exception as e:
                fail += 1
                print(f"    MISS {u.rsplit('/',1)[-1][:50]}: {str(e)[:40]}")
                continue
            fname = urllib.parse.unquote(u.rsplit("/", 1)[-1])
            title = Path(fname).stem.replace("-", " ").replace("_", " ").strip()
            md, top_sev, pages = pdf_to_md(data, title, user, u)
            if md is None:
                fail += 1
                continue
            rel = f"cantina/reports/{safe(user)}/{safe(Path(fname).stem)}.md"
            dest = Path("knowledge") / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(md, encoding="utf-8")
            conn.execute(
                "INSERT OR REPLACE INTO cantina_reports "
                "(pdf_url, user, title, severity, pages, chars, sha256, rel_path, host) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (u, user, title, top_sev, pages, len(md),
                 hashlib.sha256(data).hexdigest(), rel, host))
            conn.execute(
                "INSERT INTO knowledge_docs(repo,path,url,note,kind,chars,sha256,rel_path) VALUES (?,?,?,?,?,?,?,?)",
                ("cantina", f"reports/{fname}", u, f"Cantina report by {user}", "audit_report",
                 len(md), hashlib.sha256(data).hexdigest(), rel))
            sevs[top_sev] += 1
            ok += 1
        if i % 15 == 0:
            conn.commit()
            print(f"  [{i}/{len(users)}] {user} -> {ok} laporan")

    conn.commit()
    print(f"\n=== HASIL ===")
    print(f"pengguna dipindai : {len(users)}")
    print(f"PDF diunduh       : {ok}   gagal: {fail}   non-CDN: {ext}")
    print("per host:", dict(hosts))
    print("severity terdeteksi:", dict(sevs))
    n = conn.execute("SELECT COUNT(*) FROM cantina_reports").fetchone()[0]
    ch = conn.execute("SELECT SUM(chars) FROM cantina_reports").fetchone()[0] or 0
    print(f"\ntotal di database : {n:,} laporan  {ch:,} karakter")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
