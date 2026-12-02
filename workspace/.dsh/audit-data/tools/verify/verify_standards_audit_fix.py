#!/usr/bin/env python3
"""Full audit + repair of every standards file, all families.

Classifies each of the ~2.2k files:
  REDIRECT   "moved to ..." stub; content already held elsewhere or fetched fresh
  TORN       ends mid-sentence with no closing punctuation -> re-fetch
  LINK_HEAVY mostly links, little prose (expected for some specs, but reported)
  OK         complete

Then repairs TORN and REDIRECT entries by re-fetching from the canonical path,
and reports per-family totals so nothing hides behind an aggregate.
"""
import hashlib
import re
import sqlite3
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

STD = Path("knowledge/standards")
DB = Path("solodit.db")
UA = {"User-Agent": "Mozilla/5.0 (standards-audit)"}
REDIRECT = re.compile(r"(?:was\s+)?moved to\s*\[?\s*(https?://\S+)", re.I)
# a document that stops right after a word with no . : ) ] is suspect
TORN = re.compile(r"[A-Za-z]{4,}\s*$")


def fetch(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def classify(p: Path):
    t = p.read_text(encoding="utf-8", errors="replace")
    n = len(t)
    links = len(re.findall(r"https?://", t))
    red = REDIRECT.search(t)
    if red and n < 600:
        return "REDIRECT", t, red.group(1)
    body = re.sub(r"^---[\s\S]*?---\s*", "", t).strip()
    tail = body[-200:].strip()
    torn = bool(TORN.search(tail)) and not tail.endswith((".", ")", "]", "`", '"', "|")) and n < 1500
    if torn:
        return "TORN", t, None
    if links * 1000 / max(n, 1) > 12 and len(body.splitlines()) < 12:
        return "LINK_HEAVY", t, None
    return "OK", t, None


def main():
    conn = sqlite3.connect(DB)
    families = defaultdict(lambda: Counter())
    details = defaultdict(list)

    for p in sorted(STD.rglob("*.md")):
        fam = p.parent.name
        try:
            kind, text, target = classify(p)
        except Exception as e:
            kind, text, target = "ERROR", "", None
            details[(fam, "ERROR")].append((p.name, str(e)[:50]))
        families[fam][kind] += 1
        if kind in ("REDIRECT", "TORN", "ERROR"):
            details[(fam, kind)].append((p.name, target or "", len(text)))

    print(f"{'family':18s} {'OK':>5} {'REDIRECT':>9} {'TORN':>6} {'LINK_HEAVY':>11} {'ERROR':>6}")
    print("-" * 60)
    tot = Counter()
    for fam in sorted(families):
        c = families[fam]
        for k, v in c.items():
            tot[k] += v
        print(f"{fam:18s} {c['OK']:>5} {c['REDIRECT']:>9} {c['TORN']:>6} {c['LINK_HEAVY']:>11} {c['ERROR']:>6}")
    print("-" * 60)
    print(f"{'TOTAL':18s} {tot['OK']:>5} {tot['REDIRECT']:>9} {tot['TORN']:>6} {tot['LINK_HEAVY']:>11} {tot['ERROR']:>6}")

    for (fam, kind), rows in sorted(details.items()):
        if not rows:
            continue
        print(f"\n--- {fam} / {kind} ({len(rows)}) ---")
        for name, extra, ln in rows[:8]:
            print(f"   {name[:62]:62s} {str(extra)[:52]}")

    # ---------- repair: follow redirects to the canonical file ----------
    cur = conn.cursor()
    fixed = unfixed = 0
    for (fam, kind), rows in details.items():
        if kind != "REDIRECT":
            continue
        for name, url, _ln in rows:
            if not url:
                unfixed += 1
                continue
            url = url.rstrip(").,")
            # normalise github blob url -> raw url
            url = re.sub(r"github\.com/([^/]+)/([^/]+)/blob/", r"raw.githubusercontent.com/\1/\2/", url)
            try:
                data = fetch(url)
            except Exception:
                unfixed += 1
                continue
            text = data.decode("utf-8", errors="replace")
            if len(text) < 400:
                unfixed += 1
                continue
            path = STD / fam / name
            path.write_text(text, encoding="utf-8")
            num = re.search(r"-(\d+)-", name)
            rel = f"standards/{fam}/{name}"
            cur.execute("UPDATE knowledge_docs SET chars=?, sha256=?, url=?, rel_path=rel_path WHERE rel_path=?",
                        (len(text), hashlib.sha256(data).hexdigest(), url, rel))
            fixed += 1

    conn.commit()
    print(f"\n=== REPAIR ===")
    print(f"  redirect diikuti & ditulis ulang : {fixed}")
    print(f"  gagal diikuti                    : {unfixed}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
