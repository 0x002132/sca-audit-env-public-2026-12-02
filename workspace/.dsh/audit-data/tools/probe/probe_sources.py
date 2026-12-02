#!/usr/bin/env python3
"""Probe candidate audit-report sources and report what is actually reachable.

Run first, download second. Prints reachability, size, and the extraction
pattern that worked, so a source is only wired into the corpus when its
content really is public and machine-readable.
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0 (corpus-builder)"}
RAW = Path("_raw/probe")
RAW.mkdir(parents=True, exist_ok=True)


def get(url, timeout=35):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def flight_payload(html):
    """Next.js RSC flight data: self.__next_f.push([1,"...escaped..."])."""
    out = []
    for m in re.finditer(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', html):
        try:
            out.append(json.loads('"' + m.group(1) + '"'))
        except Exception:
            pass
    return "".join(out)


def probe_code4rena():
    print("\n=== code4rena.com/reports ===")
    h = get("https://code4rena.com/reports")
    (RAW / "code4rena_reports.html").write_text(h, encoding="utf-8")
    flight = flight_payload(h)
    (RAW / "code4rena_flight.txt").write_text(flight, encoding="utf-8")
    print(f"  html={len(h):,}  flight={len(flight):,}")
    slug = sorted(set(re.findall(r"20\d\d-(?:Q[1-4]|0[1-9]|1[0-2])-[a-z0-9][a-z0-9\-]{2,50}", flight)))
    if not slug:
        slug = sorted(set(re.findall(r'reports/([a-z0-9][a-z0-9\-]{4,60})', flight)))
    print(f"  kandidat slug={len(slug)}  contoh={slug[:8]}")
    return slug


def probe_simple(name, url, linkpat):
    print(f"\n=== {name} ===")
    try:
        h = get(url)
    except Exception as e:
        print(f"  GAGAL {str(e)[:70]}")
        return []
    (RAW / (name + ".html")).write_text(h, encoding="utf-8")
    links = sorted(set(re.findall(linkpat, h, re.I)))
    print(f"  {len(h):,}B  link cocok={len(links)}  contoh={links[:6]}")
    return links


def probe_api(name, url):
    print(f"\n=== API {name} ===")
    try:
        t = get(url)
    except Exception as e:
        print(f"  GAGAL {str(e)[:70]}")
        return None
    (RAW / (name + ".json")).write_text(t, encoding="utf-8")
    print(f"  {len(t):,}B  prefix={t[:160]!r}")
    try:
        d = json.loads(t)
        if isinstance(d, list):
            print(f"  list n={len(d)}  keys contoh={list(d[0])[:12] if d and isinstance(d[0], dict) else None}")
        elif isinstance(d, dict):
            print(f"  dict keys={list(d)[:15]}")
        return d
    except Exception as e:
        print(f"  bukan JSON valid: {str(e)[:50]}")
        return None


if __name__ == "__main__":
    probe_code4rena()
    probe_api("sherlock", "https://api.sherlock.xyz/v1/audits?limit=5")
    probe_api("sherlock2", "https://app.sherlock.xyz/api/audits?limit=5")
    probe_simple("ottersec", "https://osec.io/audits", r'href="([^"]*audit[^"]*)"')
    probe_simple("dedaub_index", "https://dedaub.com/audits/", r'href="(/audits/[a-z0-9][a-z0-9\-]{2,40}/)"')
    probe_simple("runtimeverification", "https://runtimeverification.com/audits/", r'href="([^"]+)"')
    probe_simple("informal", "https://informal.systems/audits/", r'href="([^"]+)"')
    probe_api("hats", "https://api.hats.finance/graphql")
    sys.exit(0)
