#!/usr/bin/env python3
"""Probe the 59 Code4rena contests that exist only on code4rena.com.

351 of 412 contests still have a github.com/code-423n4 repo and are handled by
download_code4rena.py. The other 59 (8 in 2024, 45 in 2025, 6 in 2026) point at
https://code4rena.com/audits/<slug>/submissions instead.

This reports, per candidate page, how much finding text is actually reachable
and through which route, so the downloader is written against observed
structure rather than a guess.
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from probe_sources import flight_payload  # noqa: E402

UA = {"User-Agent": "Mozilla/5.0 (corpus-builder)"}
INDEX = Path("_raw/c4_reports.jsonl")
OUT = Path("_raw/probe")
OUT.mkdir(parents=True, exist_ok=True)


def get(url, timeout=45):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def main():
    rows = [json.loads(l) for l in INDEX.read_text(encoding="utf-8").splitlines() if l.strip()]
    site = [r for r in rows if (r.get("findings") or "").startswith("https://code4rena.com/")]
    print(f"kontes hanya-di-situs: {len(site)}")

    sample = [r for r in site if r["slug"].startswith(("2024", "2025", "2026"))]
    pick = [sample[0], sample[len(sample) // 2], sample[-1]] if len(sample) >= 3 else sample

    for r in pick:
        slug = r["slug"]
        print(f"\n--- {slug}  ({r.get('date')})  {r.get('title')}")
        for suffix in ("/submissions", "", "/findings"):
            url = f"https://code4rena.com/audits/{slug}{suffix}"
            try:
                html = get(url)
            except Exception as e:
                print(f"  {suffix or '/':14s} ERR {str(e)[:50]}")
                continue
            flight = flight_payload(html)
            (OUT / f"c4_site_{slug}{suffix.replace('/', '_') or '_root'}.txt").write_text(
                flight, encoding="utf-8")
            keys = sorted(set(re.findall(r'"(severity|title|slug|id|report|finding[a-z_]*)"\s*:',
                                         flight)))
            sev = re.findall(r'"severity"\s*:\s*"([^"]+)"', flight)
            print(f"  {suffix or '/':14s} html={len(html):>8,} flight={len(flight):>9,} "
                  f"sev={len(sev):>4} {sorted(set(sev))[:6]} kunci={keys[:8]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
