#!/usr/bin/env python3
"""One audit skill per critical-finding mechanism family, generated from the corpus.

Reads the CRITICAL index through the sanctioned reader (`audit_brain.py critical`),
groups every row into exactly one mechanism family, and writes
`.dsh/skills/crit-<slug>/SKILL.md` plus `CORPUS.tsv` holding the rows that
produced it. Every critical row lands in exactly one skill; `--check` fails when
coverage is not the corpus critical set or a generated skill is stale.

A skill is a mechanism, not a finding: 1000+ finding-level skills cannot be listed,
triggered or maintained, and their descriptions collide. The family keeps the rows
as prior art evidence and the mechanism as the reusable part.
"""
import argparse
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / ".dsh" / "skills"
MANIFEST = ROOT / "docs" / "critical-skills-index.md"
GENERATED = "critical-corpus"

# slug, title, area (venue type), title regex, defect cues, grep seeds
MECHANISMS = [
    ("reentrancy", "Reentrancy", "vault", r"re-?entran|reentrant|callback.*state|state.*callback", [
        "an external call (native transfer, token hook, arbitrary call) runs before the balance, debt or share state it depends on is written",
        "a second entry point reads the stale state inside the same transaction (cross-function or read-only reentrancy)",
        "the guard, if any, sits on one function while the state is shared with another",
    ], [r"call{", r"\.call\(", r"transferFrom\(", r"&mut self"]),
    ("flash-loan", "Flash loan and same-transaction capital", "dex", r"flash.?loan|flashloan|same.?block|single.?transaction.*price", [
        "the price, reserve or share value is read from a state an attacker can move with borrowed capital in one transaction",
        "no time weighting and no per-block restriction separates manipulation from a legitimate trade",
        "profit is realised in the same block the position is opened",
    ], [r"flashLoan|flash_loan|flash\(", r"getReserves\(|balanceOf\(.*pool"]),
    ("oracle-price", "Oracle and price feed handling", "oracle", r"oracle|price feed|chainlink|pyth|stale price|twap|spot price", [
        "the feed's updatedAt, round id, confidence or decimals are not checked before the price is used",
        "a fallback path substitutes a manipulable spot price for an unavailable feed",
        "one source decides a value that another component assumes cannot move inside a transaction",
    ], [r"latestRoundData|getPrice|price_info|feed", r"decimals\(\)|expo|normalize"]),
    ("slippage", "Slippage and missing user bounds", "dex", r"slippage|min.?out|max.?in|front.?run|sandwich|deadline", [
        "the user-supplied minimum output or maximum input is accepted as the only bound, or defaults to zero",
        "the router or vault recomputes the amount after the price moved and never compares it to the bound",
        "no deadline, so a signed intent stays executable indefinitely",
    ], [r"minAmountOut|min_amount_out|amountOutMin", r"deadline|expiration|valid_until"]),
    ("rounding", "Rounding and precision loss", "vault", r"round(ing)?|precision|truncat|decimal|dust|floor|ceil", [
        "division happens before multiplication, or the share/asset conversion rounds in the direction that favours the caller",
        "the remainder is neither accrued nor reverted, so repeated small operations drain it",
        "two components round the same quantity in opposite directions",
    ], [r"/ \(|mulDiv|as u64|as u128", r"totalAssets\(|convertToShares|exchange_rate"]),
    ("overflow-cast", "Overflow, underflow and unsafe casts", "lending", r"overflow|underflow|cast|truncat|uint(8|16|32|64|128)|wraparound", [
        "an arithmetic result is narrowed into a smaller integer without a range check",
        "a subtraction assumes an invariant the caller can break",
        "the compiler version or the unchecked block removes the check the code relies on",
    ], [r"unchecked\s*\{", r"as u(8|16|32|64|128)|as i(8|16|32|64|128)", r"\.try_into\(\)|SafeCast"]),
    ("access-control", "Access control and missing authorization", "governance", r"access control|unauthori[sz]ed|missing.*(check|modifier|auth)|any(one|body) can|permission", [
        "a state writer has no caller check, or checks a different role than the one the docs promise",
        "a role can be granted by a path that skips the timelock or the multisig",
        "an internal helper is exposed as a public entry point because it is public for convenience",
    ], [r"onlyOwner|onlyRole|has_role|requires\(.*sender", r"public fun|pub fn.*self|external"]),
    ("signature-replay", "Signature, nonce and replay", "bridge", r"signature|replay|nonce|permit|ecrecover|malleab|domain separator", [
        "the signed payload omits chain id, verifying contract, nonce or an expiry",
        "the nonce is marked used after the effect, or not at all on one branch",
        "ecrecover accepts a malleable (v, r, s) or does not reject address(0)",
    ], [r"ecrecover|recover\(|verify_signature", r"nonce|domain_separator|chain_id"]),
    ("liquidation", "Liquidation and bad debt", "lending", r"liquidat|bad debt|seiz|incentive|penalty", [
        "the liquidation bonus or close factor lets a position end underwater while still reported healthy",
        "a liquidator can repay dust, reset the timer and keep the position from being closed",
        "the collateral is priced from the same oracle the liquidation assumes is fresh",
    ], [r"liquidate|seize|close_factor", r"health|ltv|collateral_value"]),
    ("share-inflation", "Share price and first-depositor inflation", "vault", r"inflation|donat|first depositor|share price|empty vault|dead shares", [
        "totalSupply == 0 lets the first depositor set the share price",
        "a direct token transfer changes the ratio without minting shares",
        "the conversion rounds down for the depositor and up for the withdrawer",
    ], [r"totalSupply\(\) == 0|total_supply.*0", r"deposit\(|mint\(|withdraw\("]),
    ("fee-accounting", "Fee, royalty and transfer-tax accounting", "dex", r"\bfee\b|royalt|tax|fee.?on.?transfer|protocol fee", [
        "the fee is deducted from the amount that is then booked as received",
        "a token that takes a transfer fee makes the booked balance exceed the real balance",
        "the fee recipient can be changed to a contract that reverts the payout path",
    ], [r"fee|royalty|basis_points", r"balanceOf\(address\(this\)\)|amount.*-.*fee"]),
    ("amm-invariant", "AMM invariant and reserve accounting", "dex", r"invariant|\bk\b.*(check|constant)|reserve|curve|swap.*math|price impact", [
        "the constant-product or concentrated-liquidity invariant is not re-checked after the state update",
        "the reserve is cached before the transfer and written back after a callback",
        "fees are added to the reserve in one path and not the other",
    ], [r"getReserves|reserves\(|sqrt_price", r"invariant|\bk\b.*=|liquidity"]),
    ("reward-accounting", "Reward accrual and distribution", "staking", r"reward|emission|accru|apr|distribut", [
        "the reward-per-share accumulator is not updated before a balance change",
        "the last-update timestamp is written after the payout, so the same interval pays twice",
        "a new staker in the same block captures rewards earned before the deposit",
    ], [r"reward_per_share|acc_reward|rewardPerToken", r"last_update|lastUpdateTime|timestamp"]),
    ("bridge-message", "Cross-chain message trust", "bridge", r"cross.?chain|bridge|message|relayer|l1|l2|remote chain", [
        "the handler trusts a caller that any relayer can be, without proving the source chain and sender",
        "a message id is consumable more than once, or the failed-message path re-executes it",
        "the local and remote decimals or token addresses are assumed equal",
    ], [r"onMessage|receive_message|lzReceive", r"source_chain|src_chain|remote"]),
    ("governance-vote", "Governance, voting and proposal power", "governance", r"vote|governance|proposal|quorum|delegat|snapshot|ballot", [
        "voting power is read at execution time instead of at the proposal snapshot",
        "a transfer, delegation or withdrawal between snapshot and execution changes the outcome",
        "the quorum or threshold is computed from a total that the proposer can move",
    ], [r"getVotes|voting_power|balance_at|snapshot", r"quorum|threshold|proposal"]),
    ("proxy-init", "Proxy, initializer and upgrade safety", "vault", r"proxy|initiali[sz]|upgrade|delegatecall|storage (slot|collision|gap)|implementation", [
        "the initializer can run twice, or on the implementation directly",
        "the upgrade path replaces the implementation without a timelock or a storage-layout check",
        "a new variable is inserted before existing state in an upgradeable contract",
    ], [r"initialize\(|initializer|reinitializer", r"delegatecall|upgradeTo|_authorizeUpgrade"]),
    ("token-nonstandard", "Non-standard token behaviour", "vault", r"erc20|token.*(return|false|revert)|rebasing|fee on transfer|usdt|non.?standard", [
        "a transfer that returns false is treated as success",
        "a rebasing or fee-on-transfer token breaks the internal accounting",
        "a token with more than 18 decimals overflows the conversion",
    ], [r"safeTransfer|transfer\(.*\).*;", r"balanceOf\(.*\).*=="]),
    ("dos-griefing", "Denial of service and griefing", "dex", r"denial|dos|grief|revert.*loop|unbounded|gas limit|block.*(forever|loop)", [
        "an attacker can make a shared path revert for everyone by adding one entry",
        "a loop over a caller-growable array is inside a state-changing entry point",
        "a single recipient's failure reverts the whole batch",
    ], [r"for \(|while |\.push\(", r"require\(|revert|assert"]),
    ("centralization", "Privileged role and centralization risk", "governance", r"centrali[sz]|owner|admin|privileg|rug|setter|rescuer|pause", [
        "a role can move user funds or change the accounting without a timelock or a bound",
        "the setter has no upper/lower bound and no event the monitoring relies on",
        "the pause or rescue path can be used to block withdrawals selectively",
    ], [r"onlyOwner|admin|DEFAULT_ADMIN", r"set[A-Z]|update[A-Z]|pause\("]),
    ("timestamp", "Time, deadline and period handling", "staking", r"timestamp|deadline|expir|duration|period|unlock|vesting", [
        "the comparison is inclusive/exclusive the other way than the documented window",
        "block timestamps are manipulable within the tolerance the logic assumes",
        "a period of zero or a deadline in the past is accepted",
    ], [r"block\.timestamp|now\b|clock::", r"deadline|expiry|duration"]),
    ("accounting-desync", "Internal accounting versus real balance", "lending", r"account(ing)?|balance.*(desync|mismatch|stale)|cached|totalAssets.*mismatch", [
        "a cached total is updated on one path and not on the other (transfer, sweep, liquidation)",
        "the contract's token balance is the source of truth in one function and a variable in another",
        "a donation or a direct transfer changes the real balance without a state update",
    ], [r"totalAssets|total_balance|cached", r"balanceOf\(address\(this\)\)|balance::value"]),
    ("borrow-interest", "Borrow, debt and interest accrual", "lending", r"borrow|debt|interest|accru|utilization|rate model", [
        "interest is accrued on the stale index before the balance changes",
        "the debt is repriced after the borrow inside the same transaction",
        "a repay path leaves the index untouched so the next borrower pays the old rate",
    ], [r"accrue|borrow_index|interest", r"borrow\(|repay\(|debt"]),
    ("collateral-health", "Collateral valuation and health factor", "lending", r"collateral|health factor|ltv|margin|solvency|underwater", [
        "the health factor is computed from a price the borrower can move",
        "a deposit is counted as collateral before the transfer settles",
        "the same asset is counted twice through two markets",
    ], [r"healthFactor|health_factor|ltv", r"collateral|deposit.*value"]),
    ("order-matching", "Order matching and settlement", "perps", r"order|match|fill|partial|self.?match|maker|taker", [
        "a partially filled order keeps its original nonce or signature validity",
        "maker and taker can be the same account, so the fill is free",
        "the price used for settlement is read after the fill instead of at match time",
    ], [r"fill|match|order_id|nonce", r"maker|taker|amount_filled"]),
    ("merkle-claim", "Merkle claim and airdrop", "payments", r"merkle|airdrop|claim|proof|root", [
        "the leaf does not bind the claimant address or the amount",
        "the claimed flag is written after the transfer",
        "the root can be replaced after claims started",
    ], [r"merkle|proof|root", r"claimed\[|has_claimed"]),
    ("randomness", "Randomness and unpredictable input", "perps", r"random|rand\b|seed|blockhash|prevrandao|lottery", [
        "the seed is block data the miner or the caller can influence",
        "the same seed is reused for a second draw",
        "the outcome is decided after the participant commits",
    ], [r"blockhash|prevrandao|block\.timestamp", r"random|seed|nonce"]),
    ("storage-collision", "Storage layout and delegatecall context", "vault", r"storage|slot|collision|layout|delegatecall|context", [
        "assembly writes to a slot the compiler also uses",
        "the implementation reads immutables or address(this) that mean something else under delegatecall",
        "an upgrade appends state to a struct another module also writes",
    ], [r"sstore|assembly|slot", r"delegatecall|address\(this\)"]),
    ("unchecked-return", "Ignored return value and silent failure", "payments", r"return value|ignored|unchecked|silent|low.?level call|success", [
        "a low-level call's success flag is never read",
        "a token transfer's boolean is dropped",
        "a try/catch swallows the failure and the accounting continues",
    ], [r"\.call\(|\.send\(|low_level", r"try |catch |require\(.*success"]),
    ("bounds-validation", "Input bounds and zero-value edge cases", "dex", r"zero address|zero amount|bound|min(imum)?|max(imum)?|validate|input", [
        "a zero amount or zero address passes and creates a permanent empty position",
        "the maximum is unbounded, so one call moves the whole balance",
        "the min/max pair is checked in the wrong order",
    ], [r"require\(.*> 0|assert.*!= 0", r"min_|max_|amount > 0"]),
]

# Broad fallbacks last: they catch rows whose title states the harm instead of the mechanism.
MECHANISMS += [
    ("theft", "Direct theft of funds", "vault", r"steal|stolen|theft|drain|siphon|take.*funds.*attacker|attacker.*funds", [
        "a path moves tokens or shares to an address that did not pay for them",
        "the amount is unbounded or derived from a value the attacker supplies",
        "the transfer is a single permissionless call, not a sequence requiring a privileged mistake",
    ], [r"transfer\(|transferFrom\(|withdraw\(", r"msg\.sender|signer|sender"]),
    ("lock-funds", "Permanently locked or frozen funds", "vault", r"lock|locked|stuck|freeze|frozen|unable to withdraw|cannot withdraw", [
        "the state has no remover: name every function that can empty it and its exit code",
        "the lock is reachable through a permissionless path, not only by the owner's own configuration",
        "recovery is the documented next step, run once, with the trace showing it still fails",
    ], [r"withdraw\(|redeem\(|unstake\(", r"locked|is_locked|cooldown"]),
    ("mint", "Unbounded or arbitrary minting", "vault", r"mint|infinite|unlimited|arbitrary amount|print", [
        "the mint amount is not bounded by a deposit or a cap",
        "the supply the mint relies on is attacker-controlled at that moment",
        "the minted shares convert to assets someone else deposited",
    ], [r"mint\(|_mint\(|total_supply", r"amount|supply|cap"]),
    ("accounting-error", "Arithmetic or accounting error", "lending", r"incorrect|wrong|miscalculat|overestimat|underestimat|wrongly|error in", [
        "the formula mixes units (shares, assets, decimals) or uses the wrong side of the ratio",
        "the error compounds per call, so tiny amounts become a drain",
        "the corrected formula is the negative control: the harm disappears",
    ], [r"totalAssets|convertTo|exchange_rate", r"decimals|1e18|10\*\*"]),
    ("bypass", "Validation bypass", "governance", r"bypass|circumvent|skip|avoid.*(check|restriction)|evade", [
        "the check exists on one entry point and the state is reachable from another",
        "the validated value is not the value used later (check-then-change)",
        "the bypass needs no privilege the attacker does not already hold",
    ], [r"require\(|if .*revert|assert", r"else|continue|fallback"]),
    ("approval", "Allowance and approval handling", "vault", r"allowance|approv|permit2|spend", [
        "the allowance is not decreased before the external call, so it can be spent twice",
        "the spender is not the address that later pulls the funds",
        "infinite approval is granted to a contract the user cannot revoke cheaply",
    ], [r"allowance\(|approve\(|increaseAllowance", r"transferFrom\(|spender"]),
]

LANG = {
    "solidity": "solidity", "sol": "solidity", "vyper": "vyper",
    "rust": "rust", "move": "move", "go": "go", "golang": "go",
    "cairo": "cairo", "func": "func", "typescript": "typescript", "javascript": "javascript",
}

# Corpus tags that name a mechanism already in MECHANISMS.
ALIASES = {
    "reentrancy": "reentrancy",
    "flash-loan": "flash-loan",
    "oracle-manipulation": "oracle-price",
    "front-running": "slippage",
    "slippage": "slippage",
    "precision-loss": "rounding",
    "integer-overflow": "overflow-cast",
    "signature-verification": "signature-replay",
    "replay-attack": "signature-replay",
    "liquidation": "liquidation",
    "first-depositor": "share-inflation",
    "fee-manipulation": "fee-accounting",
    "weird-erc20": "token-nonstandard",
    "proxy-upgrade": "proxy-init",
    "initialization": "proxy-init",
    "missing-check": "bounds-validation",
    "event-logging": "accounting-desync",
    "hardcoded-address": "centralization",
    "centralization": "centralization",
    "oracle": "oracle-price",
    "governance": "governance-vote",
    "denial-of-service": "dos-griefing",
    "access-control": "access-control",
}

AREA_BY_TAG = {
    "access control": "governance", "centralization": "governance", "cross chain": "bridge",
    "denial of service": "dex", "event / logging": "vault", "governance": "governance",
    "oracle": "oracle", "signature": "bridge", "staking": "staking", "token": "vault",
}


# A Cantina PDF converted to text is one row per *report*, not one row per finding, and
# its impact='CRITICAL' means "the report contains critical severity words", not "this row
# is a critical finding": row 54496 carries low=34, medium=20, high=10 and no critical
# finding at all, yet it sits in the CRITICAL index. Fed straight into a mechanism family,
# one report row becomes a one-row skill (crit-storage-collision) built on no finding.
REPORT_ROW = re.compile(r"^(report cli|cantina )", re.I)
# docs/critical-to-skills.md: a gap becomes a skill only when three independent findings
# share one invariant. Two are a variant note, one is evidence.
MIN_ROWS = 3


def is_report_row(row: dict) -> bool:
    title = str(row.get("title") or "")
    protocol = str(row.get("protocol") or "").strip().lower()
    return bool(REPORT_ROW.search(title)) or protocol == "report cli"


def corpus() -> dict:
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "audit_brain.py"), "critical",
         "--impact", "CRITICAL", "--limit", "5000"],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        raise SystemExit(f"critical index failed: exit {proc.returncode}\n{proc.stderr[-400:]}")
    return json.loads(proc.stdout)


def normalise(row: dict) -> str:
    for token in re.split(r"[,/\s]+", str(row.get("languages") or "").strip().lower()):
        if token in LANG:
            return LANG[token]
    return "unknown"


def classify(row: dict) -> dict:
    title = str(row.get("title", "")).lower()
    for slug, name, area, pattern, cues, seeds in MECHANISMS:
        if re.search(pattern, title):
            return {"slug": slug, "name": name, "area": area, "cues": cues, "seeds": seeds}
    index = {entry[0]: entry for entry in MECHANISMS}
    for tag in row.get("tags") or []:
        key = re.sub(r"[^a-z0-9]+", "-", tag.lower()).strip("-")
        target = ALIASES.get(key)
        if target and target in index:
            slug, name, area, _, cues, seeds = index[target]
            return {"slug": slug, "name": name, "area": area, "cues": cues, "seeds": seeds}
    tags = row.get("tags") or []
    if tags:
        tag = tags[0]
        return {
            "slug": "tag-" + re.sub(r"[^a-z0-9]+", "-", tag.lower()).strip("-"),
            "name": f"Corpus tag: {tag}",
            "area": AREA_BY_TAG.get(tag.lower(), "vault"),
            "cues": [
                f"the corpus labels this row {tag}; read the mechanism from the row itself before claiming it",
                "name the state that is wrong, the actor who owns it, and the permissioned step that reaches it",
                "a tag is metadata, not a root cause",
            ],
            "seeds": [tag.lower().split()[0]],
        }
    return {
        "slug": "uncategorised",
        "name": "Critical rows without a mechanism label",
        "area": "vault",
        "cues": [
            "the corpus row has no tag and no mechanism word in its title; open the body with audit_brain.py finding",
            "classify it by the state it corrupts, not by the protocol it was found in",
        ],
        "seeds": ["impact"],
    }


def build() -> tuple[dict[Path, str], dict]:
    data = corpus()
    groups: dict[str, list[dict]] = defaultdict(list)
    meta: dict[str, dict] = {}
    report_rows = 0
    for row in data.get("rows", []):
        if is_report_row(row):
            report_rows += 1
            continue
        mech = classify(row)
        groups[mech["slug"]].append(row)
        meta[mech["slug"]] = mech

    below_floor = {slug: len(rows) for slug, rows in groups.items() if len(rows) < MIN_ROWS}
    for slug in below_floor:
        del groups[slug]

    files: dict[Path, str] = {}
    stats = {
        "rows": sum(len(rows) for rows in groups.values()),
        "total": data.get("total", 0),
        "skills": 0,
        "manifest": [],
        "report_rows_excluded": report_rows,
        "below_floor": below_floor,
    }

    for slug, rows in sorted(groups.items(), key=lambda item: -len(item[1])):
        mech = meta[slug]
        langs = Counter(normalise(row) for row in rows)
        known = {lang: count for lang, count in langs.items() if lang != "unknown"}
        language = max(known, key=known.get) if known and sum(known.values()) * 2 >= len(rows) else "any"
        ids = [int(row["finding_id"]) for row in rows]
        name = f"crit-{slug}"
        description = (
            f"Use when auditing {language if language != 'any' else 'any language'} {mech['area']} code "
            f"for {mech['name'].lower()}: {mech['cues'][0]}. "
            f'Triggers: "{slug}", "{mech["name"].lower()}", "{mech["seeds"][0]}". '
            f"Carries {len(rows)} CRITICAL corpus rows."
        )
        description = re.sub(r"\s+", " ", description)[:900]
        # YAML: a bare scalar that contains ": " is invalid ("mapping values are not
        # allowed here"), and every description contains 'Triggers: "..."'. Single-quote
        # it and double any inner quote, which is what the skills on disk already use.
        description_yaml = "'" + description.replace("'", "''") + "'"

        blocks = [
            "---",
            f"name: {name}",
            f"description: {description_yaml}",
            f"language: {language}",
            f"area: {mech['area']}",
            f"status: {GENERATED}",
            f"findings: {len(rows)}",
            f"corpus_ids: {min(ids)}-{max(ids)}",
            "---",
            "",
            f"# {mech['name']}",
            "",
            "## When this applies",
            "",
            f"{len(rows)} CRITICAL corpus rows share this mechanism "
            f"({', '.join(f'{lang} {count}' for lang, count in langs.most_common())}). "
            f"They are prior art, not target evidence: the target still has to show the state.",
            "",
            "## The shape of the defect",
            "",
        ]
        blocks += [f"- {cue}" for cue in mech["cues"]]
        blocks += [
            "",
            "## Grep seeds",
            "",
            "| what | pattern |",
            "|---|---|",
        ]
        blocks += [f"| seed {index + 1} | `{seed}` |" for index, seed in enumerate(mech["seeds"])]
        blocks += [
            "",
            "## Evidence required",
            "",
            "- a public entry point that reaches the site, or `scripts/reach.py <map> <fn>` printing the public path",
            "- the state written before and after the external interaction, with `file:line`",
            "- the value or authority delta owned by another actor, in a numeraire",
            "- the negative control: with the defect removed the harm disappears, same test, same harness",
            "",
            "## Refutation tests",
            "",
            "- `attempt=` names the state you actually built; `defeat=<file:line>` names the guard that stops it",
            "- the guard on the line after the write is not an attempt",
            "- if the only victim signed the parameter that creates the state, the row is a configuration requirement",
            "",
            "## Corpus rows",
            "",
            "Full list: `CORPUS.tsv` beside this file.",
            "",
            "| id | protocol | language | title |",
            "|---|---|---|---|",
        ]
        for row in rows[:12]:
            title = str(row.get("title", "")).replace("|", "/")[:110]
            blocks.append(
                f"| {row['finding_id']} | {str(row.get('protocol') or '')[:40]} | {normalise(row)} | {title} |"
            )
        if len(rows) > 12:
            blocks.append(f"| ... | | | {len(rows) - 12} more rows in `CORPUS.tsv` |")
        blocks += [
            "",
            "## Gate",
            "",
            "A claim from this skill is reportable only after `eval.py --rows` accepts the row "
            "(`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the "
            "reportability gate for exposure, consent and novelty passes.",
            "",
        ]
        files[SKILLS / name / "SKILL.md"] = "\n".join(blocks)

        tsv = ["finding_id\tlanguage\tprotocol\ttags\ttitle"]
        for row in sorted(rows, key=lambda item: int(item["finding_id"])):
            tsv.append("\t".join([
                str(row["finding_id"]),
                normalise(row),
                str(row.get("protocol") or "").replace("\t", " "),
                ",".join(row.get("tags") or []),
                str(row.get("title") or "").replace("\t", " "),
            ]))
        files[SKILLS / name / "CORPUS.tsv"] = "\n".join(tsv) + "\n"
        stats["skills"] += 1
        stats["manifest"].append({
            "skill": name, "mechanism": mech["name"], "area": mech["area"],
            "language": language, "findings": len(rows), "ids": f"{min(ids)}-{max(ids)}",
        })

    lines = [
        "# Critical corpus skills",
        "",
        "Generated by `scripts/critical_skills.py` from `audit_brain.py critical`.",
        f"Rows: **{stats['rows']}** of {stats['total']} CRITICAL findings. Skills: **{stats['skills']}**.",
        f"Excluded as whole-report rows (not findings): **{stats['report_rows_excluded']}**.",
        "",
        "Every row lands in exactly one skill; the union of the `CORPUS.tsv` files is the corpus critical set.",
        "",
        "| skill | mechanism | area | language | findings | ids |",
        "|---|---|---|---|---|---|",
    ]
    for row in sorted(stats["manifest"], key=lambda item: -item["findings"]):
        lines.append(
            f"| `{row['skill']}` | {row['mechanism']} | {row['area']} | {row['language']} | "
            f"{row['findings']} | {row['ids']} |"
        )
    lines.append("")
    if stats["below_floor"]:
        lines.append(f"## Below the {MIN_ROWS}-finding floor (gap, not a skill)")
        lines.append("")
        for slug, count in sorted(stats["below_floor"].items(), key=lambda item: -item[1]):
            lines.append(f"- `{slug}`: {count} finding(s) after report rows were excluded")
        lines.append("")
    files[MANIFEST] = "\n".join(lines)
    return files, stats


def coverage(files: dict[Path, str], skills: int) -> int:
    expected: set[int] = set()
    for path, content in files.items():
        if path.name != "CORPUS.tsv":
            continue
        for line in content.splitlines()[1:]:
            found = line.split("\t")[0]
            if found.isdigit():
                expected.add(int(found))

    seen: dict[int, str] = {}
    duplicates = 0
    for directory in sorted({path.parent for path in files}):
        path = directory / "CORPUS.tsv"
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines()[1:]:
            found = line.split("\t")[0]
            if not found.isdigit():
                continue
            if int(found) in seen:
                duplicates += 1
            seen[int(found)] = path.parent.name
    missing = sorted(expected - set(seen))
    extra = sorted(set(seen) - expected)
    if missing:
        print(f"fail: {len(missing)} critical rows have no skill row (first: {missing[:5]})")
    if extra:
        print(f"fail: {len(extra)} skill rows are not in the critical set (first: {extra[:5]})")
    if duplicates:
        print(f"fail: {duplicates} rows appear twice")
    if missing or extra or duplicates:
        return 1
    print(f"coverage ok: {len(seen)} rows across {skills} skills")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    files, stats = build()
    generated_dirs = {path.parent for path in files}
    if args.write:
        for path, content in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        # A family that fell below the floor (or that was only ever report rows) must stop
        # being a skill; otherwise it stays in the catalog with no findings behind it.
        for stale_dir in sorted(SKILLS.glob("crit-*")):
            if stale_dir in generated_dirs:
                continue
            skill = stale_dir / "SKILL.md"
            if not (skill.is_file() and f"status: {GENERATED}" in skill.read_text(encoding="utf-8")):
                continue
            for child in sorted(stale_dir.iterdir()):
                child.unlink()
            stale_dir.rmdir()
            print(f"removed: {stale_dir.relative_to(ROOT)} (below floor or report-only rows)")
        print(f"wrote {stats['skills']} skills covering {stats['rows']} rows "
              f"({stats['report_rows_excluded']} report rows excluded) -> {MANIFEST.relative_to(ROOT)}")
        return coverage(files, stats["skills"])
    if args.check:
        problems = 0
        for path, content in files.items():
            if not path.is_file():
                print(f"missing: {path.relative_to(ROOT)}")
                problems += 1
            elif path.read_text(encoding="utf-8") != content:
                print(f"stale: {path.relative_to(ROOT)}")
                problems += 1
        generated_dirs = {path.parent for path in files}
        expected = generated_dirs
        for directory in SKILLS.glob("crit-*"):
            if directory in expected:
                continue
            skill = directory / "SKILL.md"
            if skill.is_file() and f"status: {GENERATED}" in skill.read_text(encoding="utf-8"):
                print(f"stale: {directory.relative_to(ROOT)} (no longer generated)")
                problems += 1
        if problems:
            print(f"fail: {problems} generated skill file(s) out of date")
            return 1
        result = coverage(files, stats["skills"])
        if result:
            return result
        print(f"ok: {stats['skills']} skills match the corpus")
        return 0
    for row in stats["manifest"]:
        print(f"{row['findings']:5d}  {row['skill']:34s} {row['area']:11s} {row['language']}")
    print(f"rows={stats['rows']} skills={stats['skills']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
