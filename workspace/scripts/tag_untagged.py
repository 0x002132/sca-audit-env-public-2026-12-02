#!/usr/bin/env python3
"""
tag_untagged.py — auto-tag findings that have no vuln_tag links.
Uses keyword matching against vuln_tags names.
Targets: code4rena(15833), cyfrin(3231), cantina(248), hackenproof(86) = ~19398 findings.
"""
import sqlite3, os, re, json

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
DSH_ROOT = os.path.join(PROJECT, ".dsh")
DB = os.path.join(DSH_ROOT, "audit-data", "solodit.db")

# Keyword → vuln_tag mapping (bidirectional: tag name ↔ common keywords)
TAG_KEYWORDS = {
    'Reentrancy': ['reentranc', 're-entranc', 'read-only reentrancy', 'cross-function reentrancy', 'recursive call'],
    'Access Control': ['access control', 'unprotected', 'onlyowner', 'privilege', 'permission', 'unauthorized', 'missing modifier', 'missing access', 'anyone can', 'arbitrary caller', 'missing check.*owner', 'tx.origin'],
    'Oracle Manipulation': ['oracle', 'price feed', 'price manipulat', 'spot price', 'twap', 'chainlink', 'pyth', 'stale price', 'price discrepancy', 'wrong price'],
    'Flash Loan': ['flashloan', 'flash loan', 'flash-loan', 'atomic loan', 'same-block.*borrow'],
    'Front-Running': ['front-run', 'frontrun', 'front run', 'sandwich', 'mempool', 'transaction ordering', 'mev', 'back-run'],
    'Integer Overflow': ['overflow', 'underflow', 'integer overflow', 'arithmetic overflow', 'wrapping', 'unchecked arithmetic'],
    'Precision Loss': ['precision', 'rounding', 'round down', 'round up', 'division before multiplication', 'loss of precision', 'truncation', 'decimal'],
    'Denial of Service': ['denial of service', 'dos', 'griefing', 'unbounded loop', 'gas limit', 'doS', 'stuck', 'permanent lock', 'unresponsive'],
    'Liquidation': ['liquidat', 'close factor', 'collateral ratio', 'health factor', 'undercollateralized', 'bad debt'],
    'Signature Verification': ['signature', 'ecrecover', 'malleab', 'replay', 'nonce', 'domain separator', 'eip-712', 'eip712', 'signed message'],
    'Proxy / Upgrade': ['proxy', 'delegatecall', 'upgrade', 'implementation', 'uups', 'transparent', 'storage collision', 'initializ', 'initializer'],
    'Governance': ['governance', 'voting', 'proposal', 'quorum', 'dao', 'timelock', 'multisig'],
    'Centralization': ['centraliz', 'admin key', 'owner.*rug', 'single point', 'trust assumption', 'privilege escalation'],
    'Weird ERC20': ['fee-on-transfer', 'rebasing', 'non-standard', 'weird erc20', 'missing return', 'false return', 'blacklist', 'erc777', 'hooks'],
    'Selfdestruct': ['selfdestruct', 'suicide', 'destroy.*contract'],
    'Race Condition': ['race condition', 'check.*effect.*interaction', 'state.*inconsisten', 'toctou'],
    'Slippage': ['slippage', 'minamountout', 'min.*amount', 'price impact', 'minimum output'],
    'First Depositor': ['first depositor', 'inflation attack', 'share.*price', 'donation.*attack', 'vault.*inflation'],
    'Storage Collision': ['storage collision', 'storage layout', 'variable.*shadow', 'inheritance.*storage'],
    'Wrong Math': ['wrong math', 'incorrect calculation', 'math error', 'formula.*wrong', 'incorrect formula'],
    'Type Casting': ['type cast', 'truncat.*cast', 'narrowing', 'unsafe.*cast'],
    'Missing Check': ['missing check', 'missing validation', 'missing require', 'missing assertion', 'unchecked.*return'],
    'Unchecked Return Value': ['unchecked return', 'ignore.*return', 'missing.*return.*value'],
    'Fee Manipulation': ['fee.*manipulat', 'wrong fee', 'fee.*calculat'],
    'Cross Chain': ['cross-chain', 'crosschain', 'bridge', 'replay.*chain', 'chain.*id', 'message.*passing', 'layerzero', 'wormhole', 'ccip', 'axelar'],
    'Replay Attack': ['replay', 'replay.*attack', 'same.*message.*different.*chain'],
    'Initialization': ['initializ', 'uninitialized', 'front.*run.*deploy', 'constructor.*missing'],
    'Hardcoded Address': ['hardcoded', 'hard-coded', 'hardcoded.*address'],
    'Event / Logging': ['missing event', 'emit.*event', 'event.*missing', 'logging'],
}

def main():
    db = sqlite3.connect(DB)
    cur = db.cursor()

    # Get all vuln_tags
    tags = {row[1].lower(): row[0] for row in cur.execute("SELECT id, name FROM vuln_tags")}
    print(f"Vuln tags: {len(tags)}")

    # Get untagged findings
    untagged = cur.execute("""
        SELECT f.id, f.title, f.content, f.source
        FROM findings f
        WHERE NOT EXISTS (SELECT 1 FROM finding_vuln_tags v WHERE v.finding_id = f.id)
        AND f.title IS NOT NULL AND f.title != ''
    """).fetchall()
    print(f"Untagged findings: {len(untagged)}")

    tagged_count = 0
    for fid, title, content, source in untagged:
        text = (title + ' ' + (content or '')[:2000]).lower()
        matched_tags = []

        for tag_name, keywords in TAG_KEYWORDS.items():
            for kw in keywords:
                if re.search(kw, text):
                    tag_id = tags.get(tag_name.lower())
                    if tag_id and tag_id not in matched_tags:
                        matched_tags.append(tag_id)
                    break

        for tag_id in matched_tags:
            try:
                cur.execute("INSERT OR IGNORE INTO finding_vuln_tags (finding_id, vuln_tag_id) VALUES (?, ?)", (fid, tag_id))
                tagged_count += 1
            except:
                pass

    db.commit()

    # Summary
    total_tagged = cur.execute("SELECT COUNT(DISTINCT finding_id) FROM finding_vuln_tags").fetchone()[0]
    total_findings = cur.execute("SELECT COUNT(*) FROM findings").fetchone()[0]
    print(f"\n=== DONE ===")
    print(f"New tag links created: {tagged_count}")
    print(f"Total findings with tags: {total_tagged}/{total_findings} ({total_tagged*100//total_findings}%)")

    # Per-source breakdown
    by_source = cur.execute("""
        SELECT f.source, COUNT(*) as total,
               SUM(EXISTS(SELECT 1 FROM finding_vuln_tags v WHERE v.finding_id=f.id)) as tagged
        FROM findings f GROUP BY f.source
    """).fetchall()
    print("\nPer-source tagged:")
    for src, total, tagged in by_source:
        pct = tagged*100//total if total else 0
        print(f"  {src}: {tagged}/{total} ({pct}%)")

    db.close()

if __name__ == '__main__':
    main()
