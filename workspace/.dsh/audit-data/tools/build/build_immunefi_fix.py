#!/usr/bin/env python3
"""Re-parse the raw Immunefi markdown fetched by immunefi_fetch.mjs.

GitBook appends an `# Agent Instructions` block after a `---` separator at the
END of every page. The earlier parser split on `---` and kept that trailer
instead of the report. The full original markdown is retained in `content`, so
this fixes the records in place without re-fetching.
"""
import json
import re
from collections import Counter
from pathlib import Path

SRC = Path("_raw/immunefi.jsonl")
TRAILER = re.compile(r"\n-{3,}\s*\n\s*# Agent Instructions\s*\n.*$", re.S)
FIRST_H1 = re.compile(r"^#\s+(.+)$", re.M)
UNESC = re.compile(r"\\([\\`*_{}\[\]()<>#+\-.!|~])")


def unescape(s: str) -> str:
    return UNESC.sub(r"\1", (s or "").replace("\\_", "_")).strip()


def parse(md: str) -> dict:
    body = TRAILER.sub("", md).strip()
    # Drop GitBook's own preamble line about llms.txt.
    body = re.sub(r"^> For the complete documentation index.*?\n\n", "", body, flags=re.S).strip()

    def star(label: str) -> str:
        m = re.search(rf"^\*?\s*\*\*{re.escape(label)}:\*\*\s*(.+)$", body, re.M)
        if not m:
            return ""
        return m.group(1).strip().strip("<>").strip()

    h1 = FIRST_H1.search(body)
    title = unescape(h1.group(1)) if h1 else ""
    # Headings look like "# #46930 \[SC-Low] `depositNat()` ..."; strip the id prefix.
    title = re.sub(r"^#\s*\d+\s*-?\s*", "", title).strip()

    sub = re.search(
        r"Submitted on\s+(.+?)\s+by\s+(?:\*\*)?@?([^\s*]+?)\s*(?:\*\*)?for\*{0,2}\s*\[+\*{0,2}([^\]\n]+?)\*{0,2}\]",
        body,
    )
    impacts = ""
    m = re.search(r"\*\*Impacts:\*\*(.*?)(?:\n\*|\n#|\n---|\Z)", body, re.S)
    if m:
        impacts = re.sub(r"\s+", " ", m.group(1).replace("\n*", " | ")).strip(" |")

    return {
        "body": body,
        "title": title,
        "report_id": (re.search(r"Report ID:\*\*\s*#?(\d+)", body) or [None, ""])[1] or None,
        "report_type": star("Report Type"),
        "severity": unescape(star("Report severity")).strip("\\").lower(),
        "target": star("Target"),
        "submitted_on": sub.group(1).strip() if sub else "",
        "submitted_by": (sub.group(2).lstrip("@") if sub else ""),
        "program": (sub.group(3).strip() if sub else ""),
        "impacts": impacts,
    }


def main() -> int:
    out = []
    sev = Counter()
    title_ok = 0
    body_lens = []
    for line in SRC.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        md = rec.get("content") or ""
        p = parse(md)
        impact = (p["severity"] or "").upper() or (rec.get("impact") or "UNKNOWN").upper()
        sev[impact] += 1
        if p["title"]:
            title_ok += 1
        body_lens.append(len(p["body"]))
        out.append({
            "source": "immunefi",
            "report_id": p["report_id"] or rec.get("report_id"),
            "protocol": rec.get("protocol", ""),
            "slug": rec.get("slug", ""),
            "title": p["title"] or rec.get("index_title", ""),
            "impact": impact,
            "content": md,
            "body": p["body"],
            "report_type": p["report_type"],
            "target": p["target"],
            "submitted_on": p["submitted_on"],
            "submitted_by": p["submitted_by"],
            "program": p["program"],
            "impacts": p["impacts"],
            "url": rec.get("url", "").removesuffix(".md"),
            "tags": p["report_type"],
            "firm_name": "Immunefi",
            "origin": "immunefi-gitbook",
        })

    with SRC.open("w", encoding="utf-8") as fh:
        for r in out:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    body_lens.sort()
    filled = lambda k: sum(1 for r in out if (r.get(k) or "").strip())
    print(f"re-parsed: {len(out):,}")
    print(f"titles recovered: {title_ok:,}")
    print("severity:", dict(sev))
    print("distinct report_id:", len({r['report_id'] for r in out}))
    print("fill rates:",
          {k: f"{filled(k):,}" for k in ("program", "report_type", "target", "submitted_on", "submitted_by")})
    print("body length  p5/p50/p95:",
          body_lens[int(len(body_lens)*.05)], body_lens[len(body_lens)//2], body_lens[int(len(body_lens)*.95)])
    print("\n--- sample ---")
    s = next(r for r in out if r["impact"] == "CRITICAL")
    for k in ("title", "impact", "program", "report_type", "submitted_on", "submitted_by", "target"):
        print(f"  {k}: {str(s[k])[:100]}")
    print("  body head:", s["body"][:160].replace("\n", " / "))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
