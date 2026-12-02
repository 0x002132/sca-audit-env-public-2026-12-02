#!/usr/bin/env python3
"""Extract the finding itself, not just its title, from the exported corpus pages.

For every CRITICAL/HIGH/MEDIUM row it writes one line with:
  id, impact, type, mechanisms, actors, assumption (the sentence the code is wrongly sure
  about), harm (the sentence that says who loses what), and a 200-char mechanism excerpt.

Output: corpus-index/findings.jsonl (one row per finding) and corpus-index/FINDINGS-BY-TYPE.md
(per project type: mechanisms, assumptions, actors, exemplars).
No SQLite: reads only the approved JSON export.
"""
import glob
import json
import os
import re
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = (
    sorted(glob.glob(os.path.join(ROOT, "audits/v4lend-evm-2026/round5-rr/rr-archetypes/corpus/page-*.json")))
    + sorted(glob.glob(os.path.join(ROOT, ".state/corpus-pages/page-*.json")))
)
BANDS = ("CRITICAL", "HIGH", "MEDIUM")

CATEGORY = [
    ("Lending", r"lend|borrow|loan|credit|debt|morpho|aave|compound|venus|euler|radiant|spark|fraxlend|ajna|silo|dolomite|inverse|notional|pendle|alchemix|astaria|maple|goldfinch|truefi|centrifuge|ribbon|arcadia|granary|paradex"),
    ("DEX", r"\bdex\b|swap|amm\b|uniswap|curve|balancer|sushi|pancake|velodrome|maverick|ambient|ramses|thena|quickswap|orca|raydium|liquidity|order ?book|clob|rubicon|1inch|paraswap|kyber|dodo|bancor|gmx"),
    ("Perp/Deriv", r"perp|futures|derivative|option|synthet|dydx|vertex|hyperliquid|drift|kwenta|gains|\bmux\b|aevo|tracer|derby|lyra|premia|hegic|opyn|rysk|dopex"),
    ("Bridge", r"bridge|cross.?chain|omnichain|layerzero|wormhole|axelar|hyperlane|synapse|stargate|across|connext|\bhop\b|interop|ccip|teleport|zetachain|nomad|multichain|debridge|mayan"),
    ("Governance", r"\bdao\b|governance|vot(e|er|ing)|proposal|council|timelock"),
    ("Stablecoin", r"stable|\bcdp\b|\bpeg\b|fiat|usd|dollar|reserve|\bmaker\b|\bsky\b|liquity|\bangle\b|crvusd|\bgho\b|frax|usual|ethena|ondo|beanstalk"),
    ("Staking", r"stak|restak|eigen|validator|delegat|\blsd\b|\blst\b|vault|yield|earn|farm|\bapy\b|\bapr\b|reward|incentive|convex|aura|yearn|beefy|lido|rocket ?pool|pooltogether|jito|marinade|sanctum|babylon|firelight"),
    ("NFT", r"\bnft\b|erc.?721|erc.?1155|collectible|gallery|ordinal|marketplace|soulbound|blur|opensea|fantium"),
    ("GameFi", r"game|gaming|guild|quest|metaverse|esport|fantasy|casino|lottery|\bbet\b|wager|axie|immutable"),
    ("Wallet", r"wallet|account abstraction|smart account|erc.?4337|multisig|passkey|session key|biconomy|zerodev|privy|\bsafe\b|gnosis"),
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

MECH = [
    ("reentrancy", r"re-?entran"),
    ("oracle", r"oracle|price feed|stale price|price manipulation|chainlink|twap|spot price"),
    ("liquidation", r"liquidat|bad debt|insolven"),
    ("access-control", r"access control|onlyowner|unauthori[sz]ed|anyone can|arbitrary (call|user)|missing.{0,25}(check|validation)"),
    ("signature", r"signature|\bpermit\b|ecrecover|nonce|replay"),
    ("slippage", r"slippage|deadline|min.?amount|amountoutmin"),
    ("rounding", r"round(ing|s)? (down|up|error)|precision|truncat|decimal"),
    ("share-accounting", r"share|first depositor|donat(e|ion)|exchange rate|converttoassets|totalassets"),
    ("fee-reward", r"\bfee\b|reward|incentive|commission|royalt"),
    ("automation", r"automat|auto.?exit|auto.?range|auto.?collect|keeper|stop.?loss|trigger"),
    ("hook", r"\bhook\b|callback|onerc721received|beforeswap|afterswap"),
    ("upgrade", r"upgrade|proxy|initiali[sz]e"),
    ("delegatecall", r"delegatecall|callcode"),
    ("dos", r"denial|\bdos\b|grief|brick|block.{0,15}(withdraw|liquidat|repay)"),
    ("overflow", r"overflow|underflow|truncat"),
    ("stale-state", r"stale|not updated|out of sync|inconsisten|cursor"),
    ("allowance", r"allowance|approve|approval"),
    ("mev", r"front.?run|sandwich|\bmev\b|backrun"),
    ("eth-transfer", r"native eth|address\(0\)|\.call\{value|send eth"),
    ("pause", r"pause|emergency|freeze|halt"),
    ("encoding", r"abi\.(encode|decode)|selector|calldata|encoding"),
]
MECH = [(n, re.compile(p, re.I)) for n, p in MECH]
ACTOR = re.compile(r"\b(attacker|borrower|lender|depositor|liquidator|keeper|owner|operator|user|admin|governance|vault|protocol|trader|maker|taker|relayer|validator|lessee|lessor|buyer|seller)\b", re.I)

ASSUME = re.compile(
    r"((?:does not|doesn't|fails to|only checks|assumes|relies on|is expected|never checks|without checking|missing|not validated|no check)[^.]{20,220}\.)", re.I)
HARM = re.compile(
    r"((?:allows|leads to|results in|can (?:steal|drain|lock|freeze)|permanently|lose|lost|drain|steal|locked|insolven|bad debt)[^.]{15,200}\.)", re.I)


def category(text):
    t = PREFIX.sub("", text.strip())
    for name, pat in CATEGORY:
        if pat.search(t):
            return name
    return "Unclassified"


def sent(body, rx):
    for m in rx.finditer(body):
        out = re.sub(r"\s+", " ", m.group(1)).strip()
        if re.search(r"submitted on|immunefi|https?://|report id|for \[", out, re.I):
            continue
        return out[:240]
    return ""


def main():
    rows = []
    seen = 0
    for path in PAGES:
        for r in json.load(open(path))["records"]:
            if r["impact"] not in BANDS:
                continue
            seen += 1
            body = r["content"] or ""
            rows.append({
                "id": int(r["finding_id"]),
                "impact": r["impact"],
                "protocol": r["protocol"],
                "title": r["title"],
                "type": category(f"{r['protocol']} {r['title']}"),
                "mechanisms": [n for n, p in MECH if p.search(body)],
                "actors": sorted({a.lower() for a in ACTOR.findall(body)}),
                "assumption": sent(body, ASSUME),
                "harm": sent(body, HARM),
                "excerpt": re.sub(r"\s+", " ", body.strip())[:200],
            })
    out_jsonl = os.path.join(ROOT, "corpus-index/findings.jsonl")
    with open(out_jsonl, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")

    by_type = defaultdict(list)
    for r in rows:
        by_type[r["type"]].append(r)
    lines = ["# Findings by project type, with the assumption each one breaks", "",
             f"{len(rows)} CRITICAL/HIGH/MEDIUM rows, body extracted from the corpus export.",
             "Per type: mechanisms, the assumption sentence the code gets wrong, who loses, exemplar ids.", ""]
    for typ in sorted(by_type, key=lambda t: -len(by_type[t])):
        sub = by_type[typ]
        mech = Counter(m for r in sub for m in r["mechanisms"])
        actors = Counter(a for r in sub for a in r["actors"])
        lines += [f"## {typ} ({len(sub)})", "",
                  "mechanisms: " + ", ".join(f"{k} {100*n//len(sub)}%" for k, n in mech.most_common(6)),
                  "actors: " + ", ".join(f"{k} {100*n//len(sub)}%" for k, n in actors.most_common(5)), ""]
        ex = [r for r in sub if r["assumption"] and r["harm"]][:6]
        for r in ex:
            lines.append(f"- `{r['id']}` ({r['impact'][:4]}) **{r['title'][:90]}**")
            lines.append(f"  - assumption: {r['assumption']}")
            lines.append(f"  - harm: {r['harm']}")
        lines.append("")
    lines += ["## How to use this", "",
              "1. Pick the type of the target. Read its six exemplars before writing a hypothesis.",
              "2. Each exemplar's `assumption` line is a candidate invariant to negate in the target.",
              "3. The `actors` line tells you which two roles the timeline needs.",
              "4. Ids are corpus finding ids: `python ./scripts/audit_brain.py finding --id <id>`.",
              "5. This is prior art, not proof. A pattern that appears here still needs a target-side PoC.",
              ""]
    md = os.path.join(ROOT, "corpus-index/FINDINGS-BY-TYPE.md")
    open(md, "w").write("\n".join(lines) + "\n")
    print(f"rows {len(rows)} -> {out_jsonl}")
    print(f"types {len(by_type)} -> {md}")
    print("with assumption:", sum(1 for r in rows if r["assumption"]),
          "with harm:", sum(1 for r in rows if r["harm"]))


if __name__ == "__main__":
    main()
