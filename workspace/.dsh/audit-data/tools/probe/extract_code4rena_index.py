#!/usr/bin/env python3
"""Extract the full Code4rena report index from the Next.js flight payload.

code4rena.com/reports is server-rendered as RSC flight data, so no slug ever
appears as an <a href>. The index is instead a series of JSON objects:

  {"slug":"2021-02-slingshot","title":"Slingshot Finance","date":"2021-02-21",
   "findings":"https://github.com/code-423n4/2021-02-slingshot-findings",
   "alt_url":"https://ipfs.io/ipfs/.../report.pdf", ...}

This walks every such object and writes one row per contest to
_raw/c4_reports.jsonl. The `findings` repo is the primary target (raw markdown,
no HTML scraping); `alt_url` is the fallback.
"""
import json
import re
import sys
from pathlib import Path

FLIGHT = Path("_raw/probe/code4rena_flight.txt")
OUT = Path("_raw/c4_reports.jsonl")

KEYS = ("slug", "title", "sponsor", "date", "findings", "alt_url",
        "report", "qa", "start_time", "end_time")


def main():
    text = FLIGHT.read_text(encoding="utf-8", errors="replace")
    found = {}

    # Each index entry is a JSON object that carries a "slug" key. Match on the
    # key rather than on a fixed field order, since optional fields vary by year.
    for m in re.finditer(r"\{[^{}]{20,2000}?\}", text):
        blob = m.group(0)
        if '"slug"' not in blob:
            continue
        try:
            d = json.loads(blob)
        except Exception:
            continue
        slug = d.get("slug")
        if not isinstance(slug, str) or "/" in slug or len(slug) < 6:
            continue
        row = {k: d.get(k) for k in KEYS if d.get(k) is not None}
        row["slug"] = slug
        row.setdefault("title", slug)
        prev = found.get(slug)
        if prev is None or len(row) > len(prev):
            found[slug] = row

    rows = sorted(found.values(), key=lambda r: (r.get("date") or "", r["slug"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    with_gh = sum(1 for r in rows if r.get("findings"))
    with_pdf = sum(1 for r in rows if r.get("alt_url"))
    years = {}
    for r in rows:
        y = (r.get("date") or "?")[:4]
        years[y] = years.get(y, 0) + 1

    print(f"kontes terindeks   : {len(rows):,}")
    print(f"punya repo findings: {with_gh:,}")
    print(f"punya PDF/alt_url  : {with_pdf:,}")
    print(f"tanpa sumber apa pun: {len(rows) - max(with_gh, with_pdf):,}")
    print("\nper tahun:")
    for y in sorted(years):
        print(f"  {y}  {years[y]:>4}")
    print("\ncontoh:")
    for r in rows[:5] + rows[-5:]:
        print(f"  {r.get('date','?'):11s} {r['slug'][:42]:44s} "
              f"{'GH' if r.get('findings') else '  '} "
              f"{'PDF' if r.get('alt_url') else '   '} {r['title'][:36]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
