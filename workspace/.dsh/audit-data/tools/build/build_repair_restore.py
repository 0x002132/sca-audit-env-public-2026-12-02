#!/usr/bin/env python3
"""Repair the 448 files the restore rewrote, without ever shrinking one.

The previous writer (build_restore_thin.py:214-219) rebuilt each file as
"header + one extracted finding". Because it split on a non-unique `---`
separator, any file holding a whole report lost its body: the owner caught one
falling from 189 KB to about 5 KB. Every touched file is now between 413 B and
3,609 B, which confirms the pattern.

This writer is built so it cannot destroy data:
  * it never replaces file text with shorter text -- the new body is applied
    only when it is strictly longer than what is already on disk;
  * the original bytes of every file it does change are copied to
    _raw/restore/files_backup/ first, keyed by row id;
  * the extraction cap is raised from 3,000 to 60,000 characters so a long
    finding is stored whole instead of truncated.

Rows whose file is already at least as long as the recovered text are reported
as unchanged, so a healthy file is never touched on a hunch.
"""
import hashlib
import json
import re
import shutil
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

DB = Path("solodit.db")
BACKUP = Path("_raw/restore/originals.jsonl")
FILE_BK = Path("_raw/restore/files_backup")
FAILED = Path("_raw/restore/still_short.jsonl")
UA = {"User-Agent": "Mozilla/5.0 (corpus-repair)"}
CAP = 60_000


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
    for tag, mark in (("h1", "# "), ("h2", "## "), ("h3", "### "), ("h4", "#### ")):
        t = re.sub(rf"<{tag}[^>]*>", f"\n\n{mark}", t, flags=re.I)
    t = re.sub(r"<li[^>]*>", "\n- ", t, flags=re.I)
    t = re.sub(r"<(p|div|tr|section|ul|ol|pre|blockquote)[^>]*>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    t = _h.unescape(t)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", t))


def raw_url(u):
    """Turn a github blob URL into its raw equivalent.

    The fragment has to be dropped: report links routinely end in
    "#finding-name", and passing that through produced a raw URL that could
    never resolve, which showed up as hundreds of false URLErrors.
    """
    m = re.match(r"https://github\.com/([^/]+)/([^/]+)/blob/([^/]+)/(.*)$", u or "")
    if not m:
        return None
    o, r_, b, p = m.groups()
    p = p.split("#", 1)[0]
    p = urllib.parse.unquote(p)
    parts = [urllib.parse.quote(seg) for seg in p.split("/")]
    return f"https://raw.githubusercontent.com/{o}/{r_}/{b}/" + "/".join(parts)


def extract(doc, title):
    t = (title or "").strip()
    if not t:
        return ""
    esc = re.escape(t)
    for pat in (rf"^#{{1,6}}\s*\[?\[?{esc}", rf"^\s*[-*]?\s*\[?{esc}"):
        m = re.search(pat, doc, re.I | re.M)
        if m:
            rest = doc[m.start():]
            nxt = re.search(r"\n#{1,6}\s+\S", rest[40:])
            body = rest[:40 + nxt.start() if nxt else len(rest)].strip()
            if len(body) > 60:
                return body[:CAP]
    m = re.search(esc, doc, re.I)
    return doc[m.start():m.start() + CAP].strip() if m else ""


def split_header(text):
    lines = text.splitlines()
    for i, ln in enumerate(lines[:60]):
        if ln.strip() == "---":
            return "\n".join(lines[:i + 1]), "\n".join(lines[i + 1:])
    return "", text


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    FILE_BK.mkdir(parents=True, exist_ok=True)
    ids = sorted({json.loads(l)["id"] for l in
                  BACKUP.read_text(encoding="utf-8", errors="replace").splitlines()
                  if l.strip()})
    print(f"baris tersentuh restore: {len(ids):,}")

    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    rows = []
    for i in range(0, len(ids), 900):
        chunk = ids[i:i + 900]
        rows += conn.execute(
            "SELECT id, impact, title, md_path, content, LENGTH(content) L, source_link "
            "FROM findings WHERE id IN (%s)" % ",".join("?" * len(chunk)),
            chunk).fetchall()
    if limit:
        rows = rows[:limit]
    print(f"baris diproses         : {len(rows):,}\n")

    stats = Counter()
    fl = FAILED.open("a", encoding="utf-8", buffering=1)
    t0 = time.time()
    done = 0

    for r in rows:
        p = Path(r["md_path"]) if r["md_path"] else None
        if not p or not p.exists():
            stats["file hilang"] += 1
            continue
        on_disk = p.read_text(encoding="utf-8", errors="replace")
        head, cur_body = split_header(on_disk)
        cur_len = len(cur_body.strip())

        url = raw_url(r["source_link"]) or r["source_link"]
        got = ""
        if url:
            try:
                # raw_url() already percent-encodes each path segment; quoting
                # the whole URL again would double-encode and break it.
                raw, ctype = fetch(url)
                got = extract(to_markdown(raw, ctype), r["title"])
            except urllib.error.HTTPError as e:
                stats[f"HTTP {e.code}"] += 1
            except Exception as e:
                stats[type(e).__name__] += 1

        if not got:
            fl.write(json.dumps({"id": r["id"], "title": r["title"],
                                 "source_link": r["source_link"],
                                 "reason": "sumber tidak memberi teks"},
                                ensure_ascii=False) + "\n")
            stats["tanpa teks"] += 1
        elif len(got) <= cur_len:
            # Never replace longer text with shorter text.
            stats["file sudah lebih panjang"] += 1
        else:
            shutil.copy2(p, FILE_BK / f"{r['id']}.md")
            body = got
            if r["L"] and len(r["content"]) > len(body):
                body = r["content"]  # keep DB text if it is longer still
            if not head:
                # No `---` rule was found, so there is no header to keep; build
                # one from the row rather than writing a bare body that would
                # lose the title the rest of the corpus relies on.
                head = (f"# {r['title'] or r['id']}\n\n"
                        f"- **Source:** solodit\n"
                        f"- **Native ID:** {r['id']}\n"
                        f"- **Severity:** {r['impact'] or 'UNKNOWN'}\n"
                        f"- **Link:** {r['source_link'] or '-'}")
            new_text = head + "\n\n---\n\n" + body + "\n"
            p.write_text(new_text, encoding="utf-8")
            conn.execute("UPDATE findings SET content=?, content_hash=? WHERE id=?",
                         (body, hashlib.sha256(body.encode()).hexdigest(), r["id"]))
            stats["berkas dipulihkan"] += 1

        done += 1
        if done % 100 == 0:
            conn.commit()
            el = time.time() - t0
            rate = done / el if el else 0
            print(f"  {done:>5}/{len(rows)}  pulih={stats['berkas dipulihkan']:>4}  "
                  f"skip={stats['file sudah lebih panjang']:>4}  "
                  f"tanpa-teks={stats['tanpa teks']:>4}  "
                  f"{rate:>4.1f}/dtk", flush=True)

    conn.commit()
    fl.close()
    cur = conn.cursor()
    cur.execute("""INSERT OR IGNORE INTO findings_fts(rowid,title,content,tags,protocol_name,firm_name)
                   SELECT id,title,content,tags,protocol_name,firm_name FROM findings""")
    conn.execute("ANALYZE")
    conn.commit()

    print("\n=== HASIL ===")
    for k, v in stats.most_common():
        print(f"  {k:26s} {v:>6,}")
    tot = sum(p.stat().st_size for p in Path("solodit").rglob("*.md"))
    print(f"\ndisk solodit/ : {tot:,} B ({tot/1024/1024:,.1f} MiB)")
    print(f"cadangan berkas: {FILE_BK}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
