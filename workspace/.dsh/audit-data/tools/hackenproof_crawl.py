#!/usr/bin/env python3
"""Harvest HackenProof findings from the all-time leaderboard.

Pipeline (no API key, public pages only):
  /leaderboard            -> 5 pages x 20 = 100 top hackers   (client-side paging)
  /hackers/<handle>       -> disclosed report IDs
  /reports/<ID>           -> full report body (Vulnerability Details, Root Cause, code)

The leaderboard paginates in the client, so the handle list is supplied by
tools/hackenproof_leaders.json (captured once from the rendered DOM).

Severity is read from the report's own "Severity" field when present, not
inferred from keyword frequency.
"""
import html as htmlmod
import json
import re
import sqlite3
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

BASE = "https://hackenproof.com"
OUT = Path("knowledge/hackenproof")
DB = Path("solodit.db")
HANDLERS = Path("tools/hackenproof_leaders.json")
UA = {"User-Agent": "Mozilla/5.0 (hackenproof-collector)"}

SEV_FIELD = re.compile(r"Severity[:\s]*</?[^>]*>?\s*(Critical|High|Medium|Low)", re.I)
SEV_ANY = re.compile(r"\b(Critical|High|Medium|Low)\b")
NAV_MARK = "Vulnerability Details"
RANK = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "UNKNOWN": 9}


def fetch(url, timeout=120):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def to_text(fragment):
    t = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", fragment)
    t = re.sub(r"<br\s*/?>", "\n", t)
    t = re.sub(r"</(p|div|li|h[1-6]|tr)>", "\n", t)
    t = re.sub(r"</t[dh]>", " | ", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = htmlmod.unescape(t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def safe(s):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (s or "").strip())
    return re.sub(r"-{2,}", "-", re.sub(r"\s+", "-", s)).strip("-._ ")[:100] or "untitled"


def main():
    handles = json.loads(HANDLERS.read_text(encoding="utf-8"))
    print(f"hackers dari leaderboard: {len(handles)}")

    OUT.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS hackenproof_reports (
        report_id TEXT PRIMARY KEY, handle TEXT, title TEXT, severity TEXT,
        chars INTEGER, rel_path TEXT, url TEXT)""")

    seen = set()
    got = fail = 0
    sevs = Counter()
    for i, handle in enumerate(handles, 1):
        try:
            page = fetch(f"{BASE}/hackers/{urllib.parse.quote(handle)}").decode("utf-8", "replace")
        except Exception as e:
            print(f"  [{i}/{len(handles)}] {handle}: {str(e)[:40]}")
            continue
        ids = sorted({m for m in re.findall(r"\/reports\/([A-Z0-9]{3,12}-\d+)", page)})
        for rid in ids:
            if rid in seen:
                continue
            seen.add(rid)
            try:
                body = fetch(f"{BASE}/reports/{rid}").decode("utf-8", "replace")
            except Exception:
                fail += 1
                continue
            anchor = body.find(NAV_MARK)
            raw = body[anchor:] if anchor >= 0 else body
            text = to_text(raw)
            title = (text.split("\n", 1)[0] or rid)[:180]
            sev_m = SEV_FIELD.search(raw) or SEV_ANY.search(text[:4000])
            sev = (sev_m.group(1) if sev_m else "unknown").upper()
            rel = f"hackenproof/{handle}/{safe(rid + '-' + title[:60])}.md"
            dest = Path("knowledge") / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(
                f"# {title}\n\n- **Source:** HackenProof\n- **Researcher:** {handle}\n"
                f"- **Report ID:** {rid}\n- **Severity:** {sev}\n"
                f"- **URL:** {BASE}/reports/{rid}\n\n---\n\n{text}\n", encoding="utf-8")
            conn.execute("INSERT OR REPLACE INTO hackenproof_reports VALUES (?,?,?,?,?,?,?)",
                         (rid, handle, title, sev, len(text), rel, f"{BASE}/reports/{rid}"))
            sevs[sev] += 1
            got += 1
        if i % 25 == 0:
            conn.commit()
            print(f"  [{i}/{len(handles)}] {handle} -> {got} laporan")

    conn.commit()
    print(f"\n=== HASIL ===")
    print(f"hackers        : {len(handles)}")
    print(f"laporan unik   : {got}   gagal: {fail}")
    print("severity:", dict(sevs))
    ch = conn.execute("SELECT SUM(chars) FROM hackenproof_reports").fetchone()[0] or 0
    print(f"total karakter : {ch:,}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
