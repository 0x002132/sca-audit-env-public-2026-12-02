#!/usr/bin/env python3
"""Read the exported corpus pages and describe every C/H/M finding without printing bodies.

Input : page-*.json produced by `audit_brain.py corpus-batch` (100 rows each).
Output: .state/corpus-scan/features.jsonl (one row per finding) and aggregate tables.

No SQLite access: this only reads the approved export.
"""
import glob
import json
import os
import re
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = (
    sorted(glob.glob(os.path.join(ROOT, "audits/v4lend-evm-2026/round5-rr/rr-archetypes/corpus/page-*.json")))
    + sorted(glob.glob(os.path.join(ROOT, ".state/corpus-pages/page-*.json")))
)
OUT = os.path.join(ROOT, ".state/corpus-scan")
BANDS = ("CRITICAL", "HIGH", "MEDIUM")

CATEGORY = [
    ("Lending", r"lend|borrow|loan|credit|mortgage|debt|morpho|aave|compound|venus|euler|radiant|spark|fraxlend|ajna|silo|exactly|dolomite|gear ?box|inverse|notional|pendle|yield ?basis|alchemix|astaria|maple|goldfinch|truefi|centrifuge|ribbon|arcadia|zest|granary|iron bank|paradex"),
    ("DEX", r"\bdex\b|swap|amm\b|uniswap|curve|balancer|sushi|pancake|trader ?joe|velodrome|maverick|ambient|ramses|thena|quickswap|orca|raydium|liquidity|order ?book|clob|rubicon|1inch|0x\b|paraswap|kyber|dodo|bancor|gmx"),
    ("Perp/Deriv", r"perp|futures|derivative|option|synthet|gmx|dydx|vertex|hyperliquid|drift|kwenta|gains|level|mux|aevo|tracer|derby|lyra|premia|hegic|opyn|rysk|dopex|paradex|paraclear"),
    ("Bridge", r"bridge|cross.?chain|omnichain|layerzero|wormhole|axelar|hyperlane|synapse|stargate|across|connext|hop\b|portal|warp|interop|ccip|teleport|zetachain|nomad|multichain|debridge|mayan"),
    ("Governance", r"\bdao\b|governance|vot(e|er|ing)|proposal|council|timelock"),
    ("Stablecoin", r"stable|cdp\b|peg|fiat|eur|usd|dollar|reserve|maker|sky\b|liquity|angle|crvusd|gho|frax|usual|ethena|ondo|beanstalk"),
    ("Staking", r"stak|restak|eigen|validator|delegat|lsd\b|lst\b|vault|yield|earn|farm|apy|apr|reward|incentive|convex|aura|yearn|beefy|lido|rocket ?pool|pooltogether|jito|marinade|sanctum|babylon|firelight"),
    ("NFT", r"\bnft\b|erc.?721|erc.?1155|collectible|gallery|ordinal|marketplace|soulbound|blur|opensea|fantium"),
    ("GameFi", r"game|gaming|guild|quest|metaverse|play|esport|fantasy|casino|lottery|bet\b|wager|axie|immutable"),
    ("Wallet", r"wallet|account abstraction|smart account|erc.?4337|multisig|passkey|session key|biconomy|zerodev|privy|safe\b|gnosis|signer"),
    ("L1/L2", r"\bl1\b|\bl2\b|layer ?[12]|rollup|sequencer|\bevm\b|consensus|op ?stack|arbitrum|optimism|polygon|\bbase\b|linea|scroll|mantle|blast|fuel|solana|\bsui\b|aptos|cosmos|substrate|polkadot|\bnear\b|\bton\b|bitcoin|\bbtc\b|canto|taiko|zksync|starknet|celestia|eclipse|movement|plume"),
    ("Oracle/Infra", r"oracle|price feed|chainlink|pyth|api3|redstone|keeper|automat|indexer|subgraph|\brpc\b|relayer|infra|\bsdk\b|upgradeable|registry|\bens\b|name service|resolver"),
    ("Prediction", r"predict|forecast|betting|binary market"),
    ("RWA", r"\brwa\b|real.?world|tokeni[sz]|invoice|real estate|commodit|securitize"),
    ("Privacy", r"privacy|zk.?proof|zero.?knowledge|mixer|anonym|\bmpc\b|\bfhe\b|\btee\b"),
    ("Payments", r"payment|remittance|streaming|salary|subscription|checkout"),
    ("CEX", r"\bcex\b|centrali[sz]ed exchange"),
    ("Web2", r"web2|\bsaas\b|telegram|miniapp|social|email|discord"),
]
CATEGORY = [(n, re.compile(p, re.I)) for n, p in CATEGORY]
PREFIX = re.compile(r"^(audit comp|boost|cyfrin|attackathon|code4rena|c4|sherlock|immunefi|hackenproof|audit)\s*[|\-:]\s*", re.I)

MECHANISM = [
    ("reentrancy", r"re-?entran|callback.{0,30}(reenter|recursive)"),
    ("oracle-price", r"oracle|price feed|stale price|price manipulation|chainlink|twap|spot price"),
    ("liquidation", r"liquidat|bad debt|insolven"),
    ("access-control", r"access control|onlyowner|unauthori[sz]ed|missing.{0,20}(check|validation).{0,20}(caller|owner)|anyone can|arbitrary (call|user)"),
    ("signature-permit", r"signature|permit|ecrecover|nonce|replay"),
    ("slippage-deadline", r"slippage|deadline|min.?amount|amountoutmin"),
    ("rounding-precision", r"round(ing|s)? (down|up|error)|precision|truncat|decimal|wei dust"),
    ("share-accounting", r"share|first depositor|donat(e|ion)|exchange rate|converttoassets|totalassets"),
    ("fee-reward", r"\bfee\b|reward|incentive|commission|royalt"),
    ("automation", r"automat|auto.?exit|auto.?range|auto.?collect|keeper|stop.?loss|trigger"),
    ("hook-callback", r"hook|callback|onerc721received|beforeSwap|afterSwap|uniswap v4"),
    ("upgrade-proxy", r"upgrade|proxy|initiali[sz]e|implementation"),
    ("delegatecall", r"delegatecall|callcode"),
    ("dos-grief", r"denial|dos\b|grief|block.{0,15}(withdraw|liquidat|repay)"),
    ("overflow", r"overflow|underflow|cast.{0,15}(truncat|uint)"),
    ("state-desync", r"desync|stale|not updated|out of sync|inconsisten"),
    ("allowance-approval", r"allowance|approve|approval"),
    ("mev-frontrun", r"front.?run|sandwich|mev\b|backrun"),
    ("eth-transfer", r"native eth|address\(0\)|\.call\{value|send eth"),
    ("pause-emergency", r"pause|emergency|freeze|halt"),
    ("encoding", r"abi\.(encode|decode)|abiencode|selector|calldata|encoding"),
]
MECHANISM = [(n, re.compile(p, re.I)) for n, p in MECHANISM]

ACTOR = re.compile(r"\b(attacker|borrower|lender|depositor|liquidator|keeper|owner|operator|user|admin|governance|vault|protocol|trader|maker|taker|relayer|validator|lessee|lessor|buyer|seller)\b", re.I)
IMPACT_LINE = re.compile(r"\*\*Impact:?\*\*\s*:?\s*(Critical|High|Medium|Low)", re.I)
LIK_LINE = re.compile(r"\*\*Likelihood:?\*\*\s*:?\s*(Critical|High|Medium|Low)", re.I)
HARM = re.compile(r"lost|lose|locked|permanently|insolven|bad debt|drain|steal|stuck|stranded|freeze", re.I)
NUMERIC = re.compile(r"\b\d[\d,.]*\s*(ether|usd|usdc|dai|%|bps|wei)\b|loss of \$", re.I)
CODE_REF = re.compile(r"\.sol[^\s]{0,90}#L\d+|\.sol:\d+|src/[^\s]+\.sol|github\.com/[^\s)]+", re.I)


def category(text):
    t = PREFIX.sub("", text.strip())
    for name, pat in CATEGORY:
        if pat.search(t):
            return name
    return "Unclassified"


def main():
    os.makedirs(OUT, exist_ok=True)
    feats = []
    band = defaultdict(Counter)
    mech = defaultdict(Counter)
    actors = defaultdict(Counter)
    pairs = Counter()
    sections = Counter()
    seen = 0
    files = 0
    for path in PAGES:
        files += 1
        for r in json.load(open(path))["records"]:
            imp = r["impact"]
            if imp not in BANDS:
                continue
            seen += 1
            c = r["content"] or ""
            low = c.lower()
            cat = category(f"{r['protocol']} {r['title']}")
            ms = [n for n, p in MECHANISM if p.search(c)]
            band[imp][cat] += 1
            for m in ms:
                mech[imp][m] += 1
            actors[imp].update(m.lower() for m in ACTOR.findall(c))
            il, ll = IMPACT_LINE.search(c), LIK_LINE.search(c)
            if il and ll:
                pairs[(il.group(1).title(), ll.group(1).title(), imp)] += 1
            for h in ("## Impact", "## Likelihood", "## Recommendation", "## Proof of Concept",
                      "## Vulnerability Details", "## Finding Description", "## Summary"):
                if h.lower() in low:
                    sections[(h, imp)] += 1
            feats.append({
                "id": int(r["finding_id"]),
                "impact": imp,
                "protocol": r["protocol"],
                "title": r["title"],
                "category": cat,
                "mechanisms": ms,
                "actors": sorted(set(m.lower() for m in ACTOR.findall(c))),
                "has_impact_line": bool(il),
                "impact_word": il.group(1).title() if il else None,
                "likelihood_word": ll.group(1).title() if ll else None,
                "has_poc": bool(re.search(r"proof of concept|foundry test|forge test|```solidity", low)),
                "code_refs": len(set(CODE_REF.findall(c))),
                "harm_words": len(HARM.findall(c)),
                "numeric_harm": bool(NUMERIC.search(c)),
                "chars": len(c),
            })
        if files % 100 == 0:
            print(f"  read {files} pages, {seen} C/H/M rows", file=sys.stderr)
    with open(os.path.join(OUT, "features.jsonl"), "w") as fh:
        for f in feats:
            fh.write(json.dumps(f) + "\n")
    json.dump({
        "rows": seen,
        "category": {b: dict(band[b]) for b in BANDS},
        "mechanism": {b: dict(mech[b]) for b in BANDS},
        "actors": {b: dict(actors[b]) for b in BANDS},
        "pairs": {f"{i}|{l}|{f}": n for (i, l, f), n in pairs.items()},
        "sections": {f"{h}|{b}": n for (h, b), n in sections.items()},
    }, open(os.path.join(OUT, "aggregate.json"), "w"), indent=1)
    print(f"wrote {len(feats)} feature rows from {files} pages")


if __name__ == "__main__":
    main()
