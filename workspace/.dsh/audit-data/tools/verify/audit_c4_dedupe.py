#!/usr/bin/env python3
"""Audit why Code4rena findings were rejected as duplicates.

The build added 6,799 and held back 9,788. Solodit already aggregates
Code4rena, so many rejections are expected -- but a dedupe key built from
norm_title + protocol collides on generic titles ("impact", "proof of concept")
and would silently discard real findings. This samples the rejections and shows
which existing row each one matched, so over-aggressive dedupe is visible
instead of hidden behind a single counter.
"""
import hashlib
import re
import sqlite3
from collections import Counter
from pathlib import Path

DB = Path("solodit.db")
RAW = Path("_raw/c4")


def norm_title(s):
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", (s or "").lower()).split())


def norm_proto(s):
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", (s or "").lower()).split())


def dedupe_key(title, proto):
    return hashlib.sha256((norm_title(title) + "|" + norm_proto(proto)).encode()).hexdigest()


SECT_RE = re.compile(r"^#{1,4}\s*(Critical|High|Medium|Low|Gas|QA)\b", re.I | re.M)
FINDING_RE = re.compile(r"^##\s*\[+\s*([CHMLQGI]-\d{1,3})\s*\]?\s*(.*)$", re.M)


def split_report(md):
    heads = list(FINDING_RE.finditer(md))
    out = []
    for i, m in enumerate(heads):
        fid, title = m.group(1), (m.group(2) or "").strip()
        end = heads[i + 1].start() if i + 1 < len(heads) else len(md)
        title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title).strip("` ")
        out.append((fid, title or fid, md[m.end():end].strip()))
    return out


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    existing = {}
    for r in conn.execute("SELECT dedupe_key, source, title, protocol_name, impact "
                          "FROM findings WHERE dedupe_key IS NOT NULL AND source <> 'code4rena'"):
        # source='code4rena' is excluded on purpose: this build created those
        # rows, so counting them would report the build's own output as its own
        # duplicates and hide the real signal.
        existing.setdefault(r["dedupe_key"], []).append(r)

    held, added_titles = [], Counter()
    generic = Counter()
    for marker in sorted(RAW.glob("*/_done.json")):
        import json
        meta = json.loads(marker.read_text(encoding="utf-8"))
        slug, seed = meta["slug"], (meta.get("title") or meta.get("sponsor") or meta["slug"])
        for f in sorted(marker.parent.glob("*.md")):
            text = f.read_text(encoding="utf-8", errors="replace")
            items = split_report(text) if SECT_RE.search(text) else [
                (f.stem, f.stem.replace("-", " ").replace("_", " "), text)]
            for fid, ftitle, _ in items:
                dk = dedupe_key(ftitle, seed)
                if dk in existing:
                    held.append((slug, fid, ftitle, existing[dk]))
                else:
                    added_titles[norm_title(ftitle)] += 1

    print(f"ditahan sebagai duplikat : {len(held):,}")
    print(f"judul unik yang ditahan  : {len(set(norm_title(h[2]) for h in held)):,}")

    src = Counter()
    for _, _, _, rows in held:
        src[rows[0]["source"]] += 1
    print("\nsumber baris yang cocok:")
    for k, v in src.most_common():
        print(f"  {v:>6,}  {k}")

    print("\n=== 15 judul yang paling sering ditahan ===")
    for t, n in Counter(norm_title(h[2]) for h in held).most_common(15):
        print(f"  {n:>5}x  {t[:80]}")

    print("\n=== 10 contoh penahanan, ditampilkan dengan baris yang cocok ===")
    for slug, fid, ftitle, rows in held[:10]:
        r = rows[0]
        print(f"  {slug}#{fid}")
        print(f"    judul C4 : {ftitle[:88]}")
        print(f"    cocok dgn: [{r['source']}] {str(r['title'])[:80]} ({r['impact']})")

    print("\n=== 15 judul paling sering yang JADI tambahan ===")
    for t, n in added_titles.most_common(15):
        print(f"  {n:>5}x  {t[:80]}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
