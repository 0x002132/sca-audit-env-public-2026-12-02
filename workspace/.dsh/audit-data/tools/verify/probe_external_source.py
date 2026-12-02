#!/usr/bin/env python3
"""Test whether the 3,308 still-thin findings are truncated or genuinely short.

For 481 rows the local export holds a longer body, so those are unambiguous
data loss. The remaining 3,308 are thin in the export too -- but a QA finding
titled "Unused import" may simply be one line at the source. Removing or
padding them without checking would either destroy valid findings or invent
text, so this fetches a sample and compares the source text against what the
corpus already holds.
"""
import re
import sqlite3
import urllib.request
from pathlib import Path

DB = Path("solodit.db")
UA = {"User-Agent": "Mozilla/5.0 (corpus-audit)"}
THIN = 400


def fetch(url, timeout=45):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        return raw.decode("utf-8", "replace"), r.headers.get("content-type", "")


def to_text(html):
    t = re.sub(r"<(script|style|nav|header|footer|aside|form)[\s\S]*?</\1>", " ",
               html, flags=re.I)
    t = re.sub(r"<(p|div|li|tr|h[1-6]|br)[^>]*>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    import html as _h
    t = _h.unescape(t)
    return re.sub(r"[ \t]+", " ", t)


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT native_id, title, content, source_link, LENGTH(content) L "
        "FROM findings WHERE source='solodit' AND LENGTH(content) < ? "
        "AND source_link <> '' LIMIT 40", (THIN,)).fetchall()

    host_counts = {}
    allrows = conn.execute(
        "SELECT source_link FROM findings WHERE source='solodit' "
        "AND LENGTH(content) < ?", (THIN,)).fetchall()
    for r in allrows:
        m = re.match(r"https?://([^/]+)", r[0] or "")
        h = m.group(1) if m else "(kosong)"
        host_counts[h] = host_counts.get(h, 0) + 1
    print("=== host source_link untuk 3.308 baris tipis ===")
    for h, n in sorted(host_counts.items(), key=lambda x: -x[1])[:10]:
        print(f"  {n:>6,}  {h}")

    print("\n=== uji 8 sampel: apakah sumbernya lebih panjang? ===")
    longer = shorter = same = fail = 0
    for r in rows[:8]:
        title = (r["title"] or "").strip()
        try:
            body, ctype = fetch(r["source_link"])
        except Exception as e:
            print(f"  GAGAL {str(e)[:40]}  {title[:40]}")
            fail += 1
            continue
        text = to_text(body) if "html" in (ctype or "") else body
        # Locate the finding's own paragraph in the source document.
        probe = re.escape(title[:40])
        m = re.search(probe, text, re.I)
        if m:
            ctx = text[m.start():m.start() + 900].strip()
        else:
            ctx = ""
        verdict = "LEBIH PANJANG" if len(ctx) > r["L"] + 80 else (
            "SAMA/LEBIH PENDEK" if ctx else "judul tidak ditemukan")
        if verdict == "LEBIH PANJANG":
            longer += 1
        elif verdict.startswith("SAMA"):
            same += 1
        else:
            fail += 1
        print(f"  {r['L']:>4}B -> sumber {len(ctx):>4}B  {verdict:16s} {title[:38]}")
        if ctx:
            print(f"        {ctx[:120].replace(chr(10),' ')}")

    print(f"\nlebih panjang={longer}  sama/pendek={same}  gagal/tidak ketemu={fail}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
