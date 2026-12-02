#!/usr/bin/env python3
"""Verify that each downloaded Code4rena contest actually contains its own text.

A silent mapping bug replicated one report across 349 folders, so a byte count
alone proves nothing. For every contest this checks that the report mentions
its own slug or sponsor/title, and reports any folder that does not.
"""
import json
from pathlib import Path

RAW = Path("_raw/c4")


def main():
    ok, suspect, missing = [], [], []
    for marker in sorted(RAW.glob("*/_done.json")):
        slug = marker.parent.name
        try:
            d = json.loads(marker.read_text(encoding="utf-8"))
        except Exception:
            missing.append((slug, "json rusak"))
            continue
        body = ""
        for f in marker.parent.glob("*.md"):
            body += f.read_text(encoding="utf-8", errors="replace")
        if len(body) < 500:
            missing.append((slug, f"konten tipis {len(body)}"))
            continue

        probes = [slug]
        if d.get("title"):
            probes.append(str(d["title"]).split()[0])
        if d.get("sponsor"):
            probes.append(str(d["sponsor"]).split()[0])
        hay = body.lower()
        hit = next((p for p in probes if len(p) > 3 and p.lower() in hay), None)
        (ok if hit else suspect).append((slug, d.get("route") or d.get("repo"),
                                         len(body), hit))

    print(f"kontes terverifikasi : {len(ok)}")
    print(f"dicurigai bukan isi sendiri: {len(suspect)}")
    print(f"kosong/rusak          : {len(missing)}")
    if suspect:
        print("\n=== dicurigai ===")
        for slug, src, n, _ in suspect[:20]:
            print(f"  {slug:38s} {n:>9,}B  {src}")
    if missing:
        print("\n=== kosong/rusak ===")
        for slug, why in missing[:10]:
            print(f"  {slug:38s} {why}")

    total = sum(n for _, _, n, _ in ok)
    print(f"\ntotal char terverifikasi: {total:,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
