#!/usr/bin/env python3
"""Break the thin-content findings down by severity.

"Which severity is broken?" is the question that decides whether the damage
matters: 3,790 stubs spread evenly would be noise, but the same number
concentrated in CRITICAL would gut the corpus's primary filter. This reports
severity against content width, and shows the worst offenders per severity so
the answer is inspectable rather than just a count.
"""
import sqlite3
from pathlib import Path

DB = Path("solodit.db")
BUCKETS = [(0, 0, "0B"), (1, 99, "1-99B"), (100, 399, "100-399B"),
           (400, 1999, "400B-1.999B"), (2000, 10**9, ">=2.000B")]
ORDER = ["CRITICAL", "HIGH", "MEDIUM", "LOW", "GAS", "INSIGHT", "UNKNOWN"]


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row

    rows = conn.execute(
        "SELECT impact, LENGTH(content) L FROM findings WHERE source='solodit'").fetchall()

    grid = {b[2]: {} for b in BUCKETS}
    for r in rows:
        L = r["L"] or 0
        for lo, hi, name in BUCKETS:
            if lo <= L <= hi:
                grid[name][r["impact"]] = grid[name].get(r["impact"], 0) + 1
                break

    names = [b[2] for b in BUCKETS]
    print("=== severity x lebar isi  (source=solodit) ===")
    print(f"{'severity':10s}" + "".join(f"{n:>13}" for n in names) + f"{'TOTAL':>9}")
    tot = {n: 0 for n in names}
    for sev in ORDER:
        line = f"{sev:10s}"
        row_tot = 0
        for n in names:
            v = grid[n].get(sev, 0)
            line += f"{v:>13,}"
            tot[n] += v
            row_tot += v
        print(line + f"{row_tot:>9,}")
    line = f"{'TOTAL':10s}"
    grand = 0
    for n in names:
        line += f"{tot[n]:>13,}"
        grand += tot[n]
    print(line + f"{grand:>9,}")

    thin = tot["0B"] + tot["1-99B"] + tot["100-399B"]
    print(f"\nbaris <400B: {thin:,}")

    print("\n=== proporsi tipis terhadap total tiap severity ===")
    for sev in ORDER:
        row_tot = sum(grid[n].get(sev, 0) for n in names)
        t = grid["0B"].get(sev, 0) + grid["1-99B"].get(sev, 0) + grid["100-399B"].get(sev, 0)
        if row_tot:
            print(f"  {sev:10s} tipis {t:>6,} / {row_tot:>6,}  = {t*100/row_tot:5.2f}%")

    print("\n=== contoh baris 0B per severity ===")
    seen = set()
    for r in conn.execute(
            "SELECT impact, title, md_path FROM findings "
            "WHERE source='solodit' AND LENGTH(content)=0"):
        if r["impact"] in seen:
            continue
        seen.add(r["impact"])
        print(f"  {r['impact']:9s} {str(r['title'])[:64]}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
