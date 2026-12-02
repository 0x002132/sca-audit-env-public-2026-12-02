#!/usr/bin/env python3
"""Audit the extracted Code4rena index against its raw flight source.

download_code4rena wrote Putty's report into 2024-05-predy/, so at least one
index row carries the wrong repo URL. This checks, straight from the flight
payload, whether the index extractor mismatched fields between adjacent JSON
objects, and reports how widespread the corruption is.
"""
import json
import re
from collections import Counter
from pathlib import Path

FLIGHT = Path("_raw/probe/code4rena_flight.txt")
INDEX = Path("_raw/c4_reports.jsonl")


def main():
    flight = FLIGHT.read_text(encoding="utf-8", errors="replace")
    rows = [json.loads(l) for l in INDEX.read_text(encoding="utf-8").splitlines() if l.strip()]

    print("=== kasus yang diketahui salah ===")
    for slug in ("2024-05-predy", "2022-06-putty"):
        r = next((x for x in rows if x["slug"] == slug), None)
        print(f"  {slug:16s} findings={r.get('findings') if r else '-'}")

    # In the flight stream each entry is one JSON object; show the real
    # neighbourhood of the predy slug so the mismatch is visible.
    i = flight.find('"slug":"2024-05-predy"')
    if i < 0:
        i = flight.find("2024-05-predy")
    print("\n=== konteks asli 2024-05-predy di flight ===")
    print(repr(flight[max(0, i - 500):i + 400]))

    # How many rows point at a repo whose name disagrees with the slug?
    bad = []
    for r in rows:
        f = r.get("findings") or ""
        m = re.search(r"github\.com/code-423n4/([^/?#]+)", f)
        if not m:
            continue
        repo = m.group(1).strip(". ")
        if r["slug"] not in repo:
            bad.append((r["slug"], repo, f))
    print(f"\n=== baris yang slug-nya tidak cocok dengan nama repo: {len(bad)} ===")
    for slug, repo, f in bad[:25]:
        print(f"  {slug:34s} -> {repo}")
    if len(bad) > 25:
        print(f"  ... dan {len(bad) - 25} lagi")

    print("\n=== sebaran tahun pada baris bermasalah ===")
    print(" ", dict(Counter(s[:4] for s, _, _ in bad)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
