#!/usr/bin/env python3
"""Extract the Code4rena report page for a site-only contest and reveal schema.

code4rena.com/reports/<slug> renders the full writeup as RSC flight data. No
"severity" key exists, so the finding objects have to be located by their
H-xx / M-xx / L-xx / QA-xx identifiers and then read in context.
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from probe_sources import flight_payload  # noqa: E402

UA = {"User-Agent": "Mozilla/5.0 (corpus-builder)"}
OUT = Path("_raw/probe")


def get(url, timeout=120):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def main():
    slug = sys.argv[1] if len(sys.argv) > 1 else "2024-12-benddao-invitational"
    html = get(f"https://code4rena.com/reports/{slug}")
    fl = flight_payload(html)
    (OUT / f"c4_report_{slug}.txt").write_text(fl, encoding="utf-8")
    print(f"{slug}: html={len(html):,} flight={len(fl):,}")

    ids = [m.start() for m in re.finditer(r"\b[HMLQ]-\d{2}\b", fl)]
    print(f"ID temuan: {len(ids)}")
    if not ids:
        return 1
    pos = ids[0]
    print(f"\n=== konteks ID pertama {fl[pos:pos+6]} ===")
    print(repr(fl[max(0, pos - 700):pos + 500]))

    keys = {}
    for m in re.finditer(r'"([A-Za-z_][A-Za-z0-9_]{2,24})"\s*:', fl):
        keys[m.group(1)] = keys.get(m.group(1), 0) + 1
    print("\n=== kunci JSON (urut kemunculan) ===")
    for k, v in sorted(keys.items(), key=lambda x: -x[1])[:30]:
        print(f"  {v:>6,}  {k}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
