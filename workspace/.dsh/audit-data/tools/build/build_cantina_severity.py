#!/usr/bin/env python3
"""Re-count severity per Cantina report across ALL reports.

The earlier pass stored only the single most frequent severity word, which is
useless for filtering: a report with 12 Criticals and 40 Lows was labelled
"low". Here every report is scored on each severity separately, so a report can
be selected for containing Critical regardless of what dominates it.

Heuristic, not ground truth: severity words are counted in the extracted text.
"""
import re
import sqlite3
from collections import Counter
from pathlib import Path

DB = Path("solodit.db")
ROOT = Path("knowledge/cantina/reports")

# anchored so "high" inside words like "highlight" is less likely to count
PATTERNS = {
    "critical": re.compile(r"\bCritical\b"),
    "high": re.compile(r"\bHigh\b"),
    "medium": re.compile(r"\bMedium\b"),
    "low": re.compile(r"\bLow\b"),
    "insight": re.compile(r"\bInsight\b|\bInformational\b"),
}
RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3, "insight": 4, "unknown": 5}


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    existing = {r[1] for r in conn.execute("PRAGMA table_info(cantina_reports)")}
    ddl = []
    for col in ("critical_count", "high_count", "medium_count", "low_count", "insight_count"):
        if col not in existing:
            ddl.append(f"ALTER TABLE cantina_reports ADD COLUMN {col} INTEGER DEFAULT 0;")
    if ddl:
        conn.executescript("\n".join(ddl))

    rows = conn.execute("SELECT pdf_url, rel_path FROM cantina_reports").fetchall()
    updated = missing = 0
    tier = Counter()
    per_report = []
    for r in rows:
        p = Path("knowledge") / r["rel_path"]
        if not p.exists():
            missing += 1
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        # ignore the provenance header; score the report body only
        body = t.split("\n---\n", 1)[-1]
        counts = {k: len(rx.findall(body)) for k, rx in PATTERNS.items()}
        best = min(counts, key=lambda k: (RANK[k], -counts[k])) if any(counts.values()) else "unknown"
        conn.execute(
            "UPDATE cantina_reports SET critical_count=?, high_count=?, medium_count=?, low_count=?, "
            "insight_count=?, severity=? WHERE pdf_url=?",
            (counts["critical"], counts["high"], counts["medium"], counts["low"],
             counts["insight"], best, r["pdf_url"]))
        updated += 1
        tier["has_critical" if counts["critical"] else
             "has_high" if counts["high"] else
             "has_medium" if counts["medium"] else "lower_only"] += 1
        per_report.append((counts["critical"], counts["high"], counts["medium"],
                           p.name, r["pdf_url"]))
    conn.commit()

    print(f"laporan diproses : {updated}   hilang di disk: {missing}")
    print("\n=== SEBARAN TIER (berdasarkan keberadaan, bukan frekuensi) ===")
    for k in ("has_critical", "has_high", "has_medium", "lower_only"):
        print(f"  {tier.get(k,0):>4}  {k}")

    tot = {k: conn.execute(f"SELECT SUM({k}_count) FROM cantina_reports").fetchone()[0] or 0
           for k in ("critical", "high", "medium", "low", "insight")}
    print("\n=== TOTAL SEVERITY SEISI KORPUS ===")
    for k, v in tot.items():
        print(f"  {v:>6}  {k}")

    print("\n=== LAPORAN MENGANDUNG CRITICAL ===")
    crit = [x for x in per_report if x[0] > 0]
    crit.sort(key=lambda x: (-x[0], -x[1]))
    print(f"  jumlah: {len(crit)}")
    for c, h, m, name, url in crit[:12]:
        print(f"    C={c:<3} H={h:<3} M={m:<3}  {name[:62]}")
    if not crit:
        print("    (tidak ada satu pun)")

    print("\n=== LAPORAN MENGANDUNG HIGH ===")
    hi = sorted([x for x in per_report if x[1] > 0], key=lambda x: (-x[1], -x[2]))
    print(f"  jumlah: {len(hi)}")
    for c, h, m, name, url in hi[:10]:
        print(f"    C={c:<3} H={h:<3} M={m:<3}  {name[:62]}")

    print("\n=== LAPORAN MENGANDUNG MEDIUM ===")
    md = sorted([x for x in per_report if x[2] > 0], key=lambda x: (-x[2], -x[1]))
    print(f"  jumlah: {len(md)}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
