#!/usr/bin/env python3
"""Cluster CODE PATTERNS inside root_cause_code of High/Critical solodit findings.

root_cause_code holds the actual vulnerable Solidity snippet (not prose), and it is
populated only for HIGH (7011) and CRITICAL (731). Fingerprinting those snippets gives
actionable "here is what a High/Critical bug looks like in code" patterns to run
against a live target.

Usage: python scripts/cluster_code_patterns.py [--impact HIGH|CRITICAL] [--limit N] [--show PAT]
"""
import argparse
import re
import sqlite3
import os

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                  "..", ".dsh", "audit-data", "solodit.db")

# Code fingerprints. First match wins (specific -> general).
PATTERNS = [
    ("reentrancy: call{value}/call before state write",
     r"\.(call|delegatecall)\s*\{|\.call\{|sendValue|transfer\("),
    ("reentrancy: external token hook (ERC777/721/4626)",
     r"onERC721Received|onERC1155Received|tokensReceived|IERC777|supportsInterface"),
    ("msg.sender / tx.origin auth", r"\bmsg\.sender\b|\btx\.origin\b"),
    ("missing access modifier on state-changing fn",
     r"function\s+\w+\s*\([^)]*\)\s*(external|public)\s*(payable)?\s*\{"),
    ("unchecked block (overflow suppressed)", r"\bunchecked\s*\{"),
    ("raw arithmetic (mul/div, no FullMath)",
     r"\*\s*\w+|\bFullMath\b|\bmulDiv\b|/\s*10\s*\*\*|10\s*\*\*\s*\w+\.decimals"),
    ("block.timestamp / block.number dependence",
     r"block\.timestamp|block\.number|block\.difficulty|block\.prevrandao"),
    ("tx.origin", r"tx\.origin"),
    ("delegatecall / assembly", r"\bdelegatecall\b|\bassembly\b|\bassembly\s*\("),
    ("approve/allowance/transferFrom", r"\bapprove\b|\btransferFrom\b|\ballowance\b|safeTransferFrom"),
    ("totalSupply/balanceOf accounting", r"totalSupply|balanceOf|totalAssets|convertToAssets"),
    ("liquidation / collateral / health", r"liquidat|collateral|healthFactor|LTV|borrowRate|solvency"),
    ("oracle / price / chainlink / twap",
     r"getPrice|latestRound|chainlink|AggregatorV3|sqrtPrice|consult|twap|price0Cumulative"),
    ("tick / liquidity / range", r"\btick\b|liquidityNet|liquidityDelta|modifyLiquidity|sqrtPriceX96"),
    ("fee / reward distribution", r"\bfee\b|reward|distribute|accrued|claimable|premium"),
    ("flash loan / same-tx", r"flashLoan|flashloan|IFlashLoan"),
    ("signature / nonce / replay", r"ecrecover|ecdsa|nonce|permit|DOMAIN_SEPARATOR|signature"),
    ("revert/require only guard", r"\brequire\s*\(|\brevert\b|\bassert\s*\("),
    ("initializer / proxy", r"initializer|__init|upgradeTo|proxy"),
]


def fingerprint(text):
    t = text or ""
    hits = [name for name, pat in PATTERNS if re.search(pat, t, re.I)]
    return hits or ["(no fingerprint matched)"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--impact", default=None, help="HIGH or CRITICAL")
    ap.add_argument("--limit", type=int, default=3000)
    ap.add_argument("--show", default=None, help="substring filter on title")
    ap.add_argument("--top", type=int, default=25)
    args = ap.parse_args()

    db = sqlite3.connect(DB)
    cur = db.cursor()
    where = ["length(COALESCE(root_cause_code,'')) > 120"]
    params = []
    if args.impact:
        where.append("impact = ?")
        params.append(args.impact.upper())
    if args.show:
        where.append("lower(title) LIKE ?")
        params.append("%" + args.show.lower() + "%")
    params.append(args.limit)
    rows = cur.execute(
        "SELECT id, title, impact, root_cause_code, vuln_details FROM findings WHERE "
        + " AND ".join(where) + " ORDER BY impact_rank, quality_score DESC LIMIT ?",
        params,
    ).fetchall()
    db.close()

    counts = {}
    examples = {}
    for rid, title, imp, rc, vd in rows:
        for fp in fingerprint(rc):
            counts[fp] = counts.get(fp, 0) + 1
            examples.setdefault(fp, []).append((rid, imp, title))

    print("CODE-PATTERN FINGERPRINTS over %d High/Critical root_cause_code snippets\n"
          % len(rows))
    for fp, n in sorted(counts.items(), key=lambda x: -x[1])[: args.top]:
        print("%5d  %s" % (n, fp))
        for rid, imp, t in examples[fp][:2]:
            print("        ex[%s] %-9s %s" % (rid, imp, t[:82]))


if __name__ == "__main__":
    main()
