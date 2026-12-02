#!/usr/bin/env python3
"""Tell genuinely terse findings from still-truncated ones after the restore.

"<400 bytes" was a proxy for damage, but the Nimbus Zokyo report proves the
proxy is wrong: its Low Risk findings are bare headings in a 2,203-byte source,
so 97 bytes is the complete finding. Reporting those as still-broken would be
false. This fetches each thin row's own source, extracts that finding, and
compares -- so the residue splits into "source is also short" (nothing to fix)
and "source is longer" (real remaining loss).
"""
import re
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

DB = Path("solodit.db")
UA = {"User-Agent": "Mozilla/5.0 (corpus-fidelity)"}
THIN = 400


def fetch(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers.get("content-type", "")


def to_markdown(raw, ctype):
    text = raw.decode("utf-8", "replace")
    if "html" not in (ctype or ""):
        return text
    import html as _h
    t = re.sub(r"<(script|style|svg|nav|header|footer|aside|form)[\s\S]*?</\1>", " ",
               text, flags=re.I)
    for tag, mark in (("h1", "# "), ("h2", "## "), ("h3", "### ")):
        t = re.sub(rf"<{tag}[^>]*>", f"\n\n{mark}", t, flags=re.I)
    t = re.sub(r"<li[^>]*>", "\n- ", t, flags=re.I)
    t = re.sub(r"<(p|div|tr|section|ul|ol|pre)[^>]*>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    t = _h.unescape(t)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", t))


def raw_url(u):
    m = re.match(r"https://github\.com/([^/]+)/([^/]+)/blob/([^/]+)/(.*)$", u or "")
    if not m:
        return None
    o, r_, b, p = m.groups()
    return f"https://raw.githubusercontent.com/{o}/{r_}/{b}/{p}"


def section(doc, title):
    t = (title or "").strip()
    if not t:
        return ""
    m = re.search(rf"^#{{1,6}}\s*\[?\[?{re.escape(t)}", doc, re.I | re.M)
    if not m:
        m = re.search(re.escape(t), doc, re.I)
        if not m:
            return ""
        return doc[m.start():m.start() + 3000]
    rest = doc[m.start():]
    nxt = re.search(r"\n#{1,6}\s+\S", rest[40:])
    return rest[:40 + nxt.start() if nxt else len(rest)].strip()


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id, title, content, source_link, LENGTH(content) L "
        "FROM findings WHERE source='solodit' AND LENGTH(content) < ? "
        "ORDER BY LENGTH(content) DESC LIMIT ?", (THIN, limit)).fetchall()

    buckets = Counter()
    samples = {"sumber juga pendek": [], "masih terpotong": [], "tidak bisa diambil": []}

    for r in rows:
        url = raw_url(r["source_link"]) or r["source_link"]
        if not url:
            buckets["tanpa source_link"] += 1
            continue
        try:
            raw, ctype = fetch(urllib.parse.quote(url, safe=":/?&=#%+,@"))
            doc = to_markdown(raw, ctype)
        except Exception as e:
            buckets[f"gagal {type(e).__name__}"] += 1
            if len(samples["tidak bisa diambil"]) < 5:
                samples["tidak bisa diambil"].append((r["title"], str(e)[:40]))
            continue
        src = section(doc, r["title"])
        if not src:
            buckets["judul tak ditemukan di sumber"] += 1
            continue
        if len(src) > r["L"] + 120:
            buckets["MASIH TERPOTONG"] += 1
            if len(samples["masih terpotong"]) < 6:
                samples["masih terpotong"].append((r["title"], r["L"], len(src)))
        else:
            buckets["sumber juga pendek"] += 1
            if len(samples["sumber juga pendek"]) < 6:
                samples["sumber juga pendek"].append((r["title"], r["L"], len(src)))

    print(f"=== FIDELITAS ISI (sampel {len(rows)} baris tipis terpanjang) ===")
    for k, v in buckets.most_common():
        print(f"  {v:>5}  {k}")

    for name, key in (("sumber juga pendek", "sumber juga pendek"),
                      ("masih terpotong", "masih terpotong")):
        if samples[key]:
            print(f"\n=== {name} ===")
            for row in samples[key]:
                if len(row) == 3:
                    print(f"  {row[1]:>5}B vs sumber {row[2]:>5}B  {str(row[0])[:52]}")
                else:
                    print(f"  {str(row[0])[:46]:48s} {row[1][:40]}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
