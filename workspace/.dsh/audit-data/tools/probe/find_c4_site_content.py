#!/usr/bin/env python3
"""Find where the actual finding text lives for site-only Code4rena contests.

/submissions is a leaderboard of handles and the audit root is sponsor copy, so
neither holds the writeups. Two things are checked here:

  1. the context of H-xx / M-xx / L-xx tokens on the submissions page -- if
     they are finding IDs, an API endpoint probably resolves them;
  2. whether code4rena.com/reports/<slug> still serves the writeup directly.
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


def get(url, timeout=45):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def main():
    rows = [json.loads(l) for l in INDEX.read_text(encoding="utf-8").splitlines() if l.strip()]
    site = [r for r in rows if (r.get("findings") or "").startswith("https://code4rena.com/")]

    sub = Path("_raw/probe/c4_site_2026-04-k2_submissions.txt").read_text(
        encoding="utf-8", errors="replace")
    print("=== konteks H-xx pada halaman submissions ===")
    hits = [(m.start(), m.group(0)) for m in re.finditer(r"\b[HMLQ]-\d{2}\b", sub)]
    print(f"  {len(hits)} kemunculan; contoh konteks:")
    for pos, tok in hits[:3]:
        print(f"  [{tok}] " + repr(sub[max(0, pos - 200):pos + 120]))

    print("\n=== coba code4rena.com/reports/<slug> ===")
    for r in [site[0], site[len(site) // 2], site[-1]]:
        slug = r["slug"]
        for url in (f"https://code4rena.com/reports/{slug}",
                    f"https://code4rena.com/audits/{slug}/report"):
            try:
                html = get(url)
            except Exception as e:
                print(f"  {url:62s} ERR {str(e)[:40]}")
                continue
            fl = flight_payload(html)
            sev = re.findall(r'"severity"\s*:\s*"([^"]+)"', fl)
            ids = re.findall(r"\b[HMLQ]-\d{2}\b", fl)
            print(f"  {url:62s} html={len(html):>8,} flight={len(fl):>8,} "
                  f"sev={sorted(set(sev))[:5]} id={len(ids)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
