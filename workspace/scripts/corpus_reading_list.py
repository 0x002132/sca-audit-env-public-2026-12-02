#!/usr/bin/env python3
"""Build a bounded reading list out of .state/corpus-scan/features.jsonl.

Ranking: mechanism overlap with the workspace target family (lending, DEX, automation,
liquidation, oracle, share accounting), then evidence quality (code refs, PoC, harm words).
Writes corpus-index/READING-LIST.md. Prints only counts.
"""
import json
import os
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEAT = os.path.join(ROOT, ".state/corpus-scan/features.jsonl")
OUT = os.path.join(ROOT, "corpus-index/READING-LIST.md")

WANT = {"lending": 3, "dex": 3, "automation": 3, "liquidation": 2, "oracle-price": 2,
        "share-accounting": 2, "hook-callback": 2, "fee-reward": 1, "access-control": 1}
CATS = {"Lending", "DEX", "Perp/Deriv"}
PER_BAND = 60


def score(f):
    s = sum(w for m, w in WANT.items() if m in f["mechanisms"])
    if f["category"] in CATS:
        s += 2
    if f["code_refs"]:
        s += 1
    if f["has_poc"]:
        s += 1
    if f["numeric_harm"]:
        s += 1
    if f["harm_words"] >= 3:
        s += 1
    return s


def main():
    rows = [json.loads(l) for l in open(FEAT)]
    picked = {}
    for band in ("HIGH", "MEDIUM", "CRITICAL"):
        cand = [f for f in rows if f["impact"] == band and (set(f["mechanisms"]) & set(WANT) or f["category"] in CATS)]
        cand.sort(key=lambda f: (-score(f), -f["code_refs"], f["id"]))
        picked[band] = cand[:PER_BAND]
    lines = ["# Reading list — corpus findings worth reading for this target family", "",
             "Ranked by mechanism overlap with lending / DEX / automation, then by evidence quality",
             "(code references, PoC, quantified harm). Regenerate with `python ./scripts/corpus_reading_list.py`.", ""]
    for band in ("HIGH", "MEDIUM", "CRITICAL"):
        lines += [f"## {band} ({len(picked[band])} of {sum(1 for f in rows if f['impact']==band)} rows)", "",
                  "| id | protocol | category | mechanisms | refs | PoC | title |",
                  "|---|---|---|---|---:|---|---|"]
        for f in picked[band]:
            ms = ", ".join(f["mechanisms"][:3]) or "-"
            lines.append(f"| {f['id']} | {f['protocol'][:26]} | {f['category']} | {ms} | {f['code_refs']} | "
                         f"{'yes' if f['has_poc'] else 'no'} | {f['title'][:70].replace('|', '/')} |")
        lines.append("")
    lines += ["## Why this order", "",
              "1. `REVERT-LEND.tsv` (129 rows) is still the nearest family; read it first.",
              "2. In this list, prefer a row whose harm is quantified and whose actor differs from the owner:",
              "   that is the shape graded HIGH in the measured matrix.",
              "3. Skip rows whose only mechanism is `overflow` or `encoding` with no code reference: in this",
              "   corpus they are mostly low-value or already-fixed duplicates.", ""]
    open(OUT, "w").write("\n".join(lines) + "\n")
    print("wrote", OUT, {b: len(v) for b, v in picked.items()})
    print("mechanism counts in scan:", Counter(m for f in rows for m in f["mechanisms"]).most_common(8))


if __name__ == "__main__":
    main()
