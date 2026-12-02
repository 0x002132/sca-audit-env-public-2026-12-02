#!/usr/bin/env python3
"""Backfill protocol_category onto findings using a protocol->category map.

Solodit only exposes protocol categories inside each finding payload
(protocols_protocol.protocols_protocolcategoryscore), which the upstream xlsx
export dropped. The top-up crawl harvests them, so we can build a map from
observed data and apply it to every finding that shares a protocol name.

Categories discovered but not matching Solodit's official 33 are kept as-is and
reported, rather than silently discarded.
"""
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

DB = Path("solodit.db")
TOPUP = Path("_raw/topup.jsonl")

OFFICIAL = {
    "Algo-Stables", "Bridge", "CDP", "Cross Chain", "Decentralized Stablecoin",
    "Derivatives", "Dexes", "Farm", "Gaming", "Indexes", "Insurance", "Launchpad",
    "Lending", "Leveraged Farming", "Liquid Staking", "Liquidity manager",
    "NFT Lending", "NFT Marketplace", "Options", "Options Vault", "Oracle",
    "Payments", "Prediction Market", "Privacy", "RWA", "RWA Lending",
    "Reserve Currency", "Services", "SoFi", "Staking Pool", "Synthetics",
    "Uncollateralized Lending", "Yield", "Yield Aggregator",
}


def norm(name):
    return " ".join((name or "").lower().split())


def main():
    conn = sqlite3.connect(DB)
    cur = conn.cursor()

    # protocol -> category votes (list of categories so we can pick the mode)
    votes = defaultdict(Counter)
    rows_seen = 0
    if TOPUP.exists():
        with TOPUP.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                rows_seen += 1
                proto = (r.get("protocol_name") or "").strip()
                cat = (r.get("protocol_category") or "").strip()
                if proto and cat:
                    votes[norm(proto)][cat] += 1
    print(f"top-up records scanned: {rows_seen:,}")
    print(f"distinct protocols with a category: {len(votes):,}")

    mapping = {p: c.most_common(1)[0][0] for p, c in votes.items()}
    observed = Counter(mapping.values())
    unknown = {c: n for c, n in observed.items() if c not in OFFICIAL}
    print(f"distinct categories observed: {len(observed):,} "
          f"({len(unknown)} of them outside Solodit's official 33)")

    # Apply: only where empty, only where the protocol is known.
    cur.execute("SELECT COUNT(*) FROM findings WHERE protocol_category=''").fetchone()
    to_fill = cur.execute(
        "SELECT id, protocol_name FROM findings WHERE protocol_category=''").fetchall()
    filled = 0
    by_proto = Counter()
    for fid, proto in to_fill:
        cat = mapping.get(norm(proto))
        if cat:
            cur.execute("UPDATE findings SET protocol_category=? WHERE id=?", (cat, fid))
            filled += 1
            by_proto[cat] += 1
    conn.commit()

    total = cur.execute("SELECT COUNT(*) FROM findings").fetchone()[0]
    with_cat = cur.execute(
        "SELECT COUNT(*) FROM findings WHERE protocol_category<>''").fetchone()[0]
    print(f"\nbackfilled: {filled:,} findings")
    print(f"protocol_category coverage: {with_cat:,}/{total:,} ({with_cat*100//total}%)")

    print("\n=== PER SOURCE ===")
    for src in ("solodit", "immunefi"):
        n, c = cur.execute(
            "SELECT COUNT(*), SUM(protocol_category<>'') FROM findings WHERE source=?",
            (src,)).fetchone()
        print(f"  {src:10s} {c or 0:,}/{n:,}")

    print("\n=== TOP CATEGORIES (after backfill) ===")
    for name, n in cur.execute(
            "SELECT protocol_category, COUNT(*) c FROM findings WHERE protocol_category<>'' "
            "GROUP BY 1 ORDER BY c DESC LIMIT 10"):
        print(f"  {n:>6,}  {name}")

    print("\n=== PROTOCOL TANPA KATEGORI (terbanyak) ===")
    for proto, n in cur.execute(
            "SELECT COALESCE(NULLIF(protocol_name,''),'(unknown)'), COUNT(*) c FROM findings "
            "WHERE protocol_category='' GROUP BY 1 ORDER BY c DESC LIMIT 5"):
        print(f"  {n:>6,}  {proto}")

    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
