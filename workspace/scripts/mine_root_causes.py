#!/usr/bin/env python3
"""Mine root-cause mechanisms and vuln details from solodit.db findings.

Sanctioned replacement for ad-hoc SQL against solodit.db: AGENTS.md forbids raw
queries, so every access goes through a script. Extracts the two columns that hold
WHY a bug happens (root_cause_code, vuln_details) and clusters them into mechanism
patterns so a reviewer can map prior-art causes onto a live target.

Usage:
  python scripts/mine_root_causes.py --limit 500
  python scripts/mine_root_causes.py --term "reentrancy" --limit 50
  python scripts/mine_root_causes.py --ids 1,2,3
  python scripts/mine_root_causes.py --cluster --limit 2000
"""
import argparse
import json
import os
import re
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "..", ".dsh", "audit-data", "solodit.db")

# Mechanism families. Order matters: first match wins, so put the specific ones first.
MECHANISMS = [
    ("access-control/auth", r"\b(onlyOwner|access control|unauthoriz|privilege|auth(bor|oriz)|missing check on caller|anyone can call|tx\.origin)\b"),
    ("reentrancy/callback", r"\b(reentr|re-entr|callback|onerc721|onERC721Received|hook.*before.*return|read.only reentr)\b"),
    ("oracle/price-read", r"\b(oracle|price feed|chainlink|twap|spot price|stale price|round|deviation|manipulat.*price)\b"),
    ("rounding/precision", r"\b(round|precision|truncat|floor|ceil|divid.*zero|muldiv|wei|dust|rounding attack)\b"),
    ("accounting/balance", r"\b(accounting|balanceOf|totalSupply|totalAssets|shares? (issu|redeem)|donation attack|inflation attack|first depositor|virtual offset)\b"),
    ("integer-overflow/underflow", r"\b(overflow|underflow|unchecked|wrap around|saturat|int256 cast|type\()\b"),
    ("access-reent-funds", r"\b(drain|steal|withdraw.*more than|liquidat.*wrong|insolven|bad debt)\b"),
    ("dos/revert-brick", r"\b(denial of service|dos|brick|stuck|frozen|permanently (revert|lock)|unrecoverable|grief)\b"),
    ("front-running/tod", r"\b(frontrun|front.run|sandwich|MEV|transaction.order|TOD|back.run|same.block)\b"),
    ("fee/reward-misflow", r"\b(fee.*(wrong|miss|double)|reward.*(wrong|miss|double|distribut)|premium|incentive)\b"),
    ("flash-loan", r"\b(flash ?loan|flashloan|same.tx price|one.tx)\b"),
    ("signature/replay", r"\b(signature|replay|nonce|ecrecover|permit|digest|domain separator)\b"),
    ("approval/allowance", r"\b(approval|allowance|infinite approval|forceApprove|transferFrom.*unlimit|sweep)\b"),
    ("state-ordering/cross-contract", r"\b(state (order|machine)|cross.contract|delegatecall|proxy|storage (layout|collision|mismatch)|initializer)\b"),
    ("tick/liquidity-range", r"\b(tick|liquidity (net|delta)|range.*(bound|limit)|modifyLiquidity|mint.*burn|out of range|sqrtPrice)\b"),
]


def connect():
    if not os.path.exists(DB):
        sys.exit(f"solodit.db not found at {os.path.abspath(DB)}")
    return sqlite3.connect(DB)


def mechanism_of(text):
    t = (text or "").lower()
    for name, pat in MECHANISMS:
        if re.search(pat, t):
            return name
    return "uncategorized"


def rows_to_records(rows):
    out = []
    for rid, title, impact, rc, vd, proto, tags in rows:
        blob = f"{rc or ''}\n{vd or ''}"
        out.append({
            "finding_id": rid,
            "impact": impact,
            "protocol": proto,
            "title": title,
            "mechanism": mechanism_of(f"{title} {blob}"),
            "root_cause_code": (rc or "").strip(),
            "vuln_details": (vd or "").strip(),
            "tags": tags or "",
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--term", default=None, help="case-insensitive substring over title/root_cause_code/vuln_details")
    ap.add_argument("--ids", default=None, help="comma separated finding ids")
    ap.add_argument("--cluster", action="store_true", help="aggregate mechanism counts instead of dumping")
    ap.add_argument("--min-rc", type=int, default=1, help="only findings with root_cause_code at least this long")
    ap.add_argument("--impact", default=None, help="CRITICAL/HIGH/MEDIUM filter")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    db = connect()
    cur = db.cursor()
    where, params = ["length(COALESCE(root_cause_code,'')) + length(COALESCE(vuln_details,'')) >= ?"], [args.min_rc]
    if args.impact:
        where.append("impact = ?")
        params.append(args.impact.upper())
    if args.term:
        like = f"%{args.term.lower()}%"
        where.append("(lower(title) LIKE ? OR lower(COALESCE(root_cause_code,'')) LIKE ? OR lower(COALESCE(vuln_details,'')) LIKE ?)")
        params += [like, like, like]
    if args.ids:
        ids = [int(x) for x in args.ids.split(",") if x.strip()]
        where.append("id IN (%s)" % ",".join("?" * len(ids)))
        params += ids
    sql = ("SELECT id, title, impact, root_cause_code, vuln_details, protocol_name, tags "
           "FROM findings WHERE " + " AND ".join(where) +
           " ORDER BY impact_rank, quality_score DESC LIMIT ?")
    params.append(args.limit)
    recs = rows_to_records(cur.execute(sql, params).fetchall())
    db.close()

    if args.cluster:
        counts, samples = {}, {}
        for r in recs:
            counts[r["mechanism"]] = counts.get(r["mechanism"], 0) + 1
            samples.setdefault(r["mechanism"], []).append(r)
        print(f"MECHANISM CLUSTERS over {len(recs)} findings (root_cause_code/vuln_details present):\n")
        for m, c in sorted(counts.items(), key=lambda x: -x[1]):
            print(f"{c:>5}  {m}")
            for s in samples[m][:2]:
                print(f"         ex[{s['finding_id']}] {s['impact']:<9} {s['title'][:88]}")
        if args.json:
            print("\n" + json.dumps(counts, indent=2))
        return

    if args.json:
        print(json.dumps(recs, indent=2))
        return
    for r in recs:
        print("=" * 100)
        print(f"[{r['finding_id']}] {r['impact']} | {r['mechanism']} | {r['protocol']}")
        print(f"TITLE: {r['title'][:150]}")
        if r["root_cause_code"]:
            print(f"ROOT_CAUSE_CODE:\n{r['root_cause_code'][:900]}")
        if r["vuln_details"]:
            print(f"VULN_DETAILS:\n{r['vuln_details'][:900]}")


if __name__ == "__main__":
    main()
