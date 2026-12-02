#!/usr/bin/env python3
"""Restore the body of thin solodit findings from their own recorded sources.

3,790 source=solodit rows hold under 400 bytes, and 53 hold none at all. Two
measurements drove the design:

  * 481 of them have a longer body sitting in _raw/findings.jsonl, so the loss
    happened during ingest and is recoverable offline;
  * 7 of 8 sampled rows whose export is also thin still read longer at the
    recorded source_link, so the remainder is genuine truncation, not a
    one-line finding.

Recovery runs cheapest-first and stops at the first stage that yields text:
  A. local export, matched on the crawler id carried by native_id;
  B. raw.githubusercontent.com for the solodit/solodit_content reports;
  C. every other host, attempted individually.

Nothing is written before the original is backed up, nothing is invented, and
every row that cannot be recovered is recorded with its reason instead of being
silently dropped or padded.
"""
import hashlib
import json
import re
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

DB = Path("solodit.db")
EXPORT = Path("_raw/findings.jsonl")
BACKUP = Path("_raw/restore/originals.jsonl")
FAILED = Path("_raw/restore/unrecovered.jsonl")
UA = {"User-Agent": "Mozilla/5.0 (corpus-restore)"}
THIN = 400
MAX_BODY = 20_000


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
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"\n{3,}", "\n\n", t)


def extract_finding(doc, title):
    """Take one finding's own section out of a whole report."""
    t = (title or "").strip()
    if not t:
        return ""
    escaped = re.escape(t)
    # Prefer a markdown/HTML heading that carries the title, then the bare text.
    for pat in (rf"^#{{1,6}}\s*\[?\[?{escaped}", rf"^\s*[-*]?\s*\[?{escaped}"):
        m = re.search(pat, doc, re.I | re.M)
        if m:
            start = m.start()
            rest = doc[start:]
            # Cut at the next finding heading, if the doc is structured.
            nxt = re.search(r"\n#{1,6}\s+\S", rest[40:])
            end = 40 + nxt.start() if nxt else len(rest)
            body = rest[:end].strip()
            if len(body) > 60:
                return body[:MAX_BODY]
    m = re.search(escaped, doc, re.I)
    if not m:
        return ""
    return doc[m.start():m.start() + 3000].strip()


def raw_url(blob_url):
    """Turn a github blob URL into its raw equivalent."""
    m = re.match(r"https://github\.com/([^/]+)/([^/]+)/blob/([^/]+)/(.*)$", blob_url)
    if not m:
        return None
    owner, repo, branch, path = m.groups()
    return f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}"


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    BACKUP.parent.mkdir(parents=True, exist_ok=True)

    print("memuat ekspor lokal ...")
    export = {}
    with EXPORT.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            export[d.get("id")] = d

    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    thin = cur.execute(
        "SELECT id, native_id, title, content, md_path, source_link, impact, protocol_name "
        "FROM findings WHERE source='solodit' AND LENGTH(content) < ? "
        "ORDER BY LENGTH(content)", (THIN,)).fetchall()
    if limit:
        thin = thin[:limit]
    print(f"baris tipis diproses: {len(thin):,}\n")

    stats = Counter()
    reasons = Counter()
    bk = BACKUP.open("a", encoding="utf-8", buffering=1)
    fl = FAILED.open("a", encoding="utf-8", buffering=1)
    done = 0
    import time
    t0 = time.time()

    for r in thin:
        row_id = r["id"]
        title = r["title"] or ""
        old_len = len(r["content"] or "")
        body = ""

        # A. local export
        try:
            key = int(str(r["native_id"]).split("-")[0])
        except Exception:
            key = None
        src = export.get(key)
        if src:
            cand = ((src.get("content") or "").strip(),
                    (src.get("summary") or "").strip())
            joined = "\n\n".join(x for x in cand if x)
            if len(joined) > old_len + 50:
                body = joined
                stats["A.ekspor-lokal"] += 1

        # B/C. the recorded source link
        if not body and r["source_link"]:
            url = raw_url(r["source_link"]) or r["source_link"]
            # Report paths contain literal spaces ("2021-01-16-Nord Finance.md"),
            # which urllib rejects as control characters.
            url = urllib.parse.quote(url, safe=":/?&=#%+,@")
            try:
                raw, ctype = fetch(url)
                doc = to_markdown(raw, ctype)
            except urllib.error.HTTPError as e:
                reasons[f"HTTP {e.code}"] += 1
                doc = ""
            except Exception as e:
                reasons[str(e)[:40]] += 1
                doc = ""
            if doc:
                got = extract_finding(doc, title)
                if len(got) > old_len + 50:
                    body = got
                    stats["B.sumber-eksternal"] += 1

        if not body:
            stats["gagal"] += 1
            fl.write(json.dumps({
                "id": row_id, "native_id": r["native_id"], "title": title,
                "old_len": old_len, "source_link": r["source_link"],
                "reason": "tidak ada sumber yang memberi teks lebih panjang",
            }, ensure_ascii=False) + "\n")
            continue

        bk.write(json.dumps({
            "id": row_id, "native_id": r["native_id"],
            "old_content": r["content"], "old_len": old_len,
        }, ensure_ascii=False) + "\n")

        new_content = body
        new_hash = hashlib.sha256(new_content.encode("utf-8")).hexdigest()
        cur.execute("UPDATE findings SET content=?, content_hash=? WHERE id=?",
                    (new_content, new_hash, row_id))
        p = Path(r["md_path"]) if r["md_path"] else None
        if p and p.exists():
            head = p.read_text(encoding="utf-8", errors="replace")
            sep = "\n\n---\n\n"
            head_part = head.split(sep)[0] if sep in head else head
            p.write_text(head_part + sep + new_content + "\n", encoding="utf-8")
        stats["baris diperbarui"] += 1

        # Commit in batches: a single transaction over ~3.8k network fetches
        # would hold the write lock for tens of minutes and lose everything on
        # one failure. Batching bounds both the lock and the loss.
        done += 1
        if done % 100 == 0:
            conn.commit()
            el = time.time() - t0
            rate = done / el if el else 0
            eta = (len(thin) - done) / rate / 60 if rate else 0
            print(f"  {done:>5}/{len(thin)}  pulih={stats['baris diperbarui']:>5}  "
                  f"gagal={stats['gagal']:>5}  {rate:>4.1f} baris/dtk  "
                  f"sisa ~{eta:>4.1f} mnt", flush=True)

    conn.commit()
    bk.close()
    fl.close()

    cur.execute("""INSERT OR IGNORE INTO findings_fts(rowid,title,content,tags,protocol_name,firm_name)
                   SELECT id,title,content,tags,protocol_name,firm_name FROM findings""")
    conn.execute("ANALYZE")
    conn.commit()

    print("=== HASIL ===")
    for k, v in stats.most_common():
        print(f"  {k:22s} {v:>6,}")
    if reasons:
        print("\n=== alasan kegagalan ===")
        for k, v in reasons.most_common(10):
            print(f"  {v:>6,}  {k}")

    left = cur.execute(
        "SELECT COUNT(*) FROM findings WHERE source='solodit' AND LENGTH(content) < ?",
        (THIN,)).fetchone()[0]
    zero = cur.execute(
        "SELECT COUNT(*) FROM findings WHERE source='solodit' AND LENGTH(content)=0").fetchone()[0]
    print(f"\nsisa tipis  : {left:,}")
    print(f"sisa 0B     : {zero:,}")
    print(f"cadangan    : {BACKUP}")
    print(f"gagal       : {FAILED}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
