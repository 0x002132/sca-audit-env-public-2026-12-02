#!/usr/bin/env python3
"""Download the 59 Code4rena contests that exist only on code4rena.com.

Their index rows point at https://code4rena.com/audits/<slug>/submissions, which
is only a leaderboard of handles. The real writeup is served at
https://code4rena.com/reports/<slug> and embedded in the Next.js RSC flight
stream as text nodes of the form:

    15:Te14,<exactly 0xe14 characters of report HTML>

Reading the declared hex length (rather than regex-scraping) keeps chunk
boundaries exact, so the report reassembles without corruption. The HTML is
then converted to markdown and stored beside the GitHub-sourced contests.
"""
import html as htmlmod
import json
import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "probe"))
from probe_sources import flight_payload  # noqa: E402

UA = {"User-Agent": "Mozilla/5.0 (corpus-builder)"}
INDEX = Path("_raw/c4_reports.jsonl")
OUT = Path("_raw/c4")
SKIP = re.compile(r"<(script|style|svg|nav|header|footer|aside|form)[\s\S]*?</\1>",
                  re.I)


def get(url, timeout=150):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def text_nodes(flight):
    """Yield the payload of every RSC text node, honouring the declared length."""
    out = []
    i = 0
    n = len(flight)
    while True:
        j = flight.find(":T", i)
        if j < 0:
            break
        k = flight.find(",", j)
        if k < 0:
            break
        try:
            length = int(flight[j + 2:k], 16)
        except ValueError:
            i = k + 1
            continue
        body = flight[k + 1:k + 1 + length]
        if len(body) == length and length > 200:
            out.append(body)
        i = k + 1 + length
    return out


def span_extract(flight):
    """Slice the report out of the flight by its own heading boundaries.

    Text-node framing recovers BendDAO (361 KB) and Morpheus (577 KB) but only
    6 KB of Monad and 60 KB of K2, because those pages carry the report as
    inline HTML rather than as a framed node. Measured against the four cases,
    slicing from the first report heading to the last finding heading recovers
    Monad at 272 KB / 18 PoC and K2 at 3.2 MB / 216 PoC.
    """
    starts = [flight.find(t) for t in ("<h1", "<h2") if flight.find(t) >= 0]
    if not starts:
        return ""
    start = min(starts)
    end = flight.rfind("</h2>")
    if end < start:
        end = len(flight)
    tail = flight.find("</p>", end)
    if tail > 0:
        end = min(tail + 4, len(flight))
    return flight[start:end]


def report_html(flight):
    framed = "".join(text_nodes(flight))
    span = span_extract(flight)
    return span if len(span) > len(framed) else framed


def to_markdown(doc):
    t = SKIP.sub(" ", doc)
    for tag, mark in (("h1", "# "), ("h2", "## "), ("h3", "### "),
                      ("h4", "#### "), ("h5", "##### ")):
        t = re.sub(rf"<{tag}[^>]*>", f"\n\n{mark}", t, flags=re.I)
    t = re.sub(r"<li[^>]*>", "\n- ", t, flags=re.I)
    t = re.sub(r"<(p|div|tr|section|ul|ol|pre|blockquote|table)[^>]*>", "\n", t,
               flags=re.I)
    t = re.sub(r"<br\s*/?>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    t = htmlmod.unescape(t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


SECT = re.compile(
    r"^#{1,4}\s*(Critical|High|Medium|Low|Gas|QA)\b"
    r"(?:\s+Risk)?"
    r"(?:\s+(?:and\s+Non-Critical\s+)?(?:Findings?|Issues|"
    r"Optimisations?|Optimizations?|Severity\s+Findings))?"
    r"(?:\s*\((\d+)\))?\s*$",
    re.I | re.M)


def main():
    only = set(sys.argv[1:])
    rows = [json.loads(l) for l in INDEX.read_text(encoding="utf-8").splitlines() if l.strip()]
    site = [r for r in rows if (r.get("findings") or "").startswith("https://code4rena.com/")]
    if only:
        site = [r for r in site if r["slug"] in only]

    ok = fail = 0
    total = 0
    sev_totals = {}
    failures = []
    for idx, r in enumerate(site, 1):
        slug = r["slug"]
        dest = OUT / slug
        if (dest / "_done.json").exists() and not only:
            ok += 1
            continue
        try:
            html = get(f"https://code4rena.com/reports/{slug}")
            doc = report_html(flight_payload(html))
        except Exception as e:
            failures.append((slug, str(e)[:60]))
            fail += 1
            continue
        if not doc:
            failures.append((slug, "flight tidak berisi laporan"))
            fail += 1
            continue

        md = to_markdown(doc)
        if len(md) < 2000:
            failures.append((slug, f"terlalu pendek {len(md)}"))
            fail += 1
            continue

        sev = {}
        for m in SECT.finditer(md):
            k = m.group(1).lower()
            sev[k] = sev.get(k, 0) + 1

        dest.mkdir(parents=True, exist_ok=True)
        (dest / "report-site.md").write_text(md, encoding="utf-8")
        (dest / "_done.json").write_text(json.dumps({
            "slug": slug, "title": r.get("title"), "date": r.get("date"),
            "route": f"https://code4rena.com/reports/{slug}",
            "flight_bytes": len(html), "chars": len(md), "sections": sev,
        }, ensure_ascii=False), encoding="utf-8")
        ok += 1
        total += len(md)
        for k, v in sev.items():
            sev_totals[k] = sev_totals.get(k, 0) + v
        if ok % 10 == 0:
            print(f"  [{idx}/{len(site)}] {ok} kontes, {total:,} char, {fail} gagal",
                  flush=True)

    Path("_raw/c4_site_failures.json").write_text(
        json.dumps(failures, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nkontes sukses : {ok}")
    print(f"gagal         : {fail}  -> _raw/c4_site_failures.json")
    print(f"total char    : {total:,}")
    print(f"bagian severity: {sev_totals}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
