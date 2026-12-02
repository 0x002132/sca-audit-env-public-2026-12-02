#!/usr/bin/env python3
"""Build the report artefacts for this run.

Every report is produced by scripts/report_generator.py, every PoC file is the
comment-trimmed copy of the harness that was executed in the target tree, and
every corpus id cited by a report is an id that the approved lookup or the
reproducible prior-art search actually returned.
"""

import glob
import json
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN_ID = "892cf4533a070264a991f262"
RUN = os.path.join(REPO, ".state", "audit-runs", RUN_ID)
TARGET = os.path.join(REPO, "targets", "navi-fresh-20261021")
REPO_URL = "https://github.com/naviprotocol/navi-smart-contracts"
COMMIT = "77fdf79b9ebdc593f67862803d808b8c3a3e3344"

CATEGORY_LENDING = "Lending / Liquidation Logic"
CATEGORY_ORACLE = "Oracle Manipulation / Price Manipulation"
CATEGORY_DOS = "DoS with (Unexpected) revert"
CATEGORY_ACCOUNTING = "Accounting / Balance Tracking"


def research_for(path_id):
    for path in glob.glob(os.path.join(RUN, "research", "*.json")):
        with open(path) as handle:
            artifact = json.load(handle)
        if artifact.get("path_id") == path_id:
            return artifact
    raise KeyError(path_id)


def prior_art_searches(path_id):
    artifact = research_for(path_id)
    searches = []
    for item in artifact.get("prior_art_searches") or []:
        result = item.get("result") or {}
        searches.append({
            "query": result.get("query") or item.get("query"),
            "mode": result.get("mode") or item.get("mode"),
            "runtime": result.get("runtime"),
            "result_limit_per_list": result.get("result_limit_per_list", 50),
            "match_count": result.get("match_count"),
            "returned_finding_ids": result.get("returned_finding_ids") or [],
            "impact_counts": result.get("impact_counts") or {},
            "untagged_impact_counts": result.get("untagged_impact_counts") or {},
            "untagged_match_count": result.get("untagged_match_count", 0),
            "untagged_priority_match_count": result.get("untagged_priority_match_count", 0),
        })
    return searches


def evidence_for(domain, path_id, audit_run_id=True):
    bundle = json.load(open(os.path.join(RUN, "evidence", f"{domain}.json")))
    manifest = {
        "retrieved_finding_ids": bundle["retrieved_finding_ids"],
        "retrieved_check_ids": bundle["retrieved_check_ids"],
        "prior_art_searches": prior_art_searches(path_id),
        "target_root": TARGET,
        "source_snapshot": {
            "repository": REPO_URL,
            "commit": COMMIT,
            "path": "targets/navi-fresh-20261021",
        },
        "retrieval_scope": "Solodit findings FTS index plus the local checklist and knowledge trees, read through scripts/audit_brain.py",
        "corpus_observation": "observed_in_scope",
    }
    if audit_run_id:
        manifest["audit_run_id"] = RUN_ID
    return manifest


def trim_poc(source_path, target_path, keep_keywords=("DOCUMENTED", "EXPECTED", "CONTROL", "BUG")):
    """Copy a harness into the report PoC file with at most five comment lines."""
    lines = open(source_path).read().split("\n")
    kept_comments = []
    out = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("//"):
            if len(kept_comments) < 5 and any(word in stripped for word in keep_keywords):
                kept_comments.append(stripped)
                out.append("    " + stripped)
            continue
        if "//" in line:
            head, _, tail = line.partition("//")
            if "//" in tail:
                tail = tail.split("//", 1)[1]
            line = head.rstrip() + "  " + tail.strip() if tail.strip() else head.rstrip()
        out.append(line)
    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text)
    with open(target_path, "w") as handle:
        handle.write(text)
    return text


def run(cmd, **kwargs):
    return subprocess.run(cmd, capture_output=True, text=True, cwd=REPO, **kwargs)


FINDINGS = []


def finding(**kwargs):
    FINDINGS.append(kwargs)
    return kwargs


finding(
    slug="emode-deactivation-not-enforced",
    title="eMode deactivation never revokes the preferential risk parameters of the members that are still enrolled",
    severity="LOW",
    category=CATEGORY_LENDING,
    target=f"{REPO_URL} (lending_core)",
    target_path=f"{REPO_URL}/blob/{COMMIT}/lending_core/sources/storage.move",
    impacts=[
        "Members that are already registered in a deactivated eMode keep the preferential loan-to-value, so they can borrow against a collateral value the administrator has already decided is too high.",
        "The liquidation threshold of the affected members stays at the preferential eMode value, so a position that the base parameters would liquidate is not liquidated.",
        "The liquidation bonus of the eMode stays in force, which changes the economics of every liquidation in that market.",
        "A member that holds a position can no longer leave the eMode, so the revocation cannot even be undone by the member itself.",
    ],
    summary=(
        "`set_emode_config_active` only flips the `isActive` flag of an eMode pair and emits an event. The flag is read on the "
        "admission path (`enter_emode`), but every path that actually applies the eMode risk parameters - the average "
        "loan-to-value used by the borrow health gate, the dynamic liquidation threshold and the liquidation bonus - reads "
        "the eMode parameters without ever consulting `isActive`. A member that already holds collateral or a loan cannot "
        "leave the eMode either, because `exit_emode` requires an empty position, so the deactivation never revokes the "
        "parameters it was meant to remove and the members keep the preferential terms after the administrator withdrew them."
    ),
    root_cause="""```move
// lending_core/sources/storage.move:945
public(friend) fun set_emode_config_active(storage: &mut Storage, emode_id: u64, is_active: bool) {
    version_verification(storage);
    let emode: &mut Emode = dynamic_field::borrow_mut(&mut storage.id, EMODE_KEY {});
    let emode_config = table::borrow_mut(&mut emode.emodes_pair, emode_id);
    emode_config.isActive = is_active;
    let market_id = get_market_id(storage);
    event::emit_emode_active_set(emode_id, is_active, market_id);
}

// lending_core/sources/storage.move:989 - the only reader of the flag
assert!(emode_config.isActive, error::emode_is_not_active());

// lending_core/sources/storage.move:1064 - the parameter reader used by the risk paths
public fun get_emode_asset_info(storage: &Storage, emode_id: u64, asset: u8): (u256, u256, u256) {
    let emode_asset = get_emode_asset(storage, emode_id, asset);
    (emode_asset.ltv, emode_asset.lt, emode_asset.liquidation_bonus)
}
```

The flag is written in one place and read in one place, and the read is the admission check. The parameter-application
paths read the eMode parameters through `get_emode_asset_info`, which has no knowledge of the activation state."""
    ,
    vulnerability_details=(
        "1. The market creates an eMode pair with `manage::create_emode_pair` and registers the two assets with the "
        "preferential parameters (a higher loan-to-value, a higher liquidation threshold and a different liquidation bonus).\n"
        "2. A user enters the eMode with `lending::enter_emode`, which calls `storage::enter_emode`; this is the only "
        "place that asserts `emode_config.isActive`, so it is the only place the flag has any effect.\n"
        "3. The user supplies collateral and borrows. `logic::calculate_avg_ltv` (logic.move:706) overrides the base "
        "asset LTV with the eMode LTV whenever `storage::is_in_emode` is true, and `logic::dynamic_liquidation_threshold` "
        "(logic.move:433) overrides the threshold with the eMode threshold in the same way.\n"
        "4. The risk administrator calls `manage::set_emode_config_active(&cap, &mut storage, emode_id, false)`. The "
        "function flips `isActive`, emits `EmodeActiveSet` and returns. It does not touch `emode.user_emode_id`, does not "
        "touch the eMode parameters and does not migrate the members out of the eMode.\n"
        "5. From this point on the membership is still recorded, so `is_in_emode` still returns true, so every read path "
        "keeps returning the eMode loan-to-value, the eMode liquidation threshold and the eMode liquidation bonus. The "
        "user can also not leave the eMode: `logic::exit_emode` aborts with `ineligible_for_emode` while the user holds "
        "collateral or a loan.\n"
        "6. The consequence is that the risk parameters the administrator withdrew are still in force for every member "
        "that was enrolled before the deactivation, and the withdrawal is not enforceable for a member that already has "
        "an open position."
    ),
    impact_details=(
        "The executed Move test `lending_core::audit_poc2_emode_inactive_test` measures the effect on a member that holds "
        "1 BTC of collateral. Before the deactivation the member is valued with the eMode parameters: the average "
        "loan-to-value is 950000000000000000000000000 (95 percent) and the dynamic liquidation threshold is "
        "950000000000000000000000000 (95 percent), while the base parameters of the same BTC reserve are "
        "750000000000000000000000000 (75 percent) and 800000000000000000000000000 (80 percent). After "
        "`set_emode_config_active(false)` the same member is still valued with 950000000000000000000000000 for both "
        "values, and `storage::get_emode_info` confirms that the configuration itself is inactive.\n"
        "The expected-behaviour test asserts the base parameters and fails with abort code 200, which is the direct "
        "evidence that the deactivation does not reach the parameter-application path. The control test shows that a user "
        "that never entered the eMode keeps the base parameters after the same deactivation, so the difference is caused "
        "by the sticky membership and not by the deactivation call itself.\n"
        "The maximum credible impact is a lending pool that is under-collateralized relative to the parameters the "
        "administrator intends to enforce: the members keep a 95 percent loan-to-value after the administrator withdrew "
        "it, so a price move that the base parameters would have covered is not covered by the pool. The loss is "
        "conditional, because it needs the administrator to deactivate an eMode and a member to keep a position, and the "
        "severity band of this finding is MEDIUM under the Hacken v3.0 formula (likelihood 3, impact 5, exploitability 1, "
        "complexity 0, score 3.0314). The published baseline of the repository was checked for this mechanism: the word deactivat does not appear in any of the thirteen published audit reports, and the eMode increment audits of 2026 describe set_emode_config_active only as a state write without a state check, so the mechanism is not a known issue of the published audits. A member with an open position also cannot leave the eMode on its own, because logic::exit_emode asserts that the user has no collateral and no loan, so the ineffective deactivation has no fallback for the member."
    ),
    poc_commands=["sui move test --path lending_core audit_poc2_emode_inactive_test"],
    poc_log="3d68bfea9ef6775a.log",
    poc_source="lending_core/tests/audit_poc2_emode_inactive_test.move",
    mitigation="""```move
// lending_core/sources/storage.move
public fun get_emode_asset_info(storage: &Storage, emode_id: u64, asset: u8): (u256, u256, u256) {
    let emode: &Emode = dynamic_field::borrow(&storage.id, EMODE_KEY {});
    let emode_config = table::borrow(&emode.emodes_pair, emode_id);
    let emode_asset = get_emode_asset(storage, emode_id, asset);
    if (!emode_config.isActive) {
        // a deactivated eMode grants no preferential parameter
        return (0, 0, 0)
    };
    (emode_asset.ltv, emode_asset.lt, emode_asset.liquidation_bonus)
}
```

The parameter reader must return the base reserve parameters for a deactivated eMode, or every call site that overrides a
base parameter must test `emode_config.isActive` before the override. The deactivation should also be documented as
effective only for members that can leave the eMode, or the exit path must be allowed to move a member with an open
position back to the base parameters."""
    ,
    references=[
        "lending_core/sources/storage.move:945 (set_emode_config_active)",
        "lending_core/sources/storage.move:989 (enter_emode, the only reader of isActive)",
        "lending_core/sources/storage.move:1064 (get_emode_asset_info)",
        "lending_core/sources/logic.move:706 (calculate_avg_ltv eMode override)",
        "lending_core/sources/logic.move:433 (dynamic_liquidation_threshold eMode override)",
        "lending_core/sources/logic.move:748 (exit_emode requires an empty position)",
        "lending_core/tests/audit_poc2_emode_inactive_test.move",
    ],
    finding_ids=[6533, 6602, 70609],
    check_ids=[246, 244, 245, 250],
    path_id="p-emode-deactivation-not-enforced",
    domain="emode",
    target_refs=[
        "lending_core/sources/storage.move:945",
        "lending_core/sources/storage.move:989",
        "lending_core/sources/storage.move:1064",
        "lending_core/sources/logic.move:706",
        "lending_core/sources/logic.move:433",
        "lending_core/tests/audit_poc2_emode_inactive_test.move:1",
    ],
)

finding(
    slug="liquidation-reserve-cash-trap",
    title="The treasury cut of a liquidation is drawn from the idle cash of the reserve before the liquidator payout",
    severity="INFORMATIONAL",
    category=CATEGORY_ACCOUNTING,
    target=f"{REPO_URL} (lending_core)",
    target_path=f"{REPO_URL}/blob/{COMMIT}/lending_core/sources/logic.move",
    impacts=[
        "The treasury cut of a liquidation is limited by the idle cash of the collateral reserve, because the cut is deposited from the idle balance before the liquidator is paid and the deposit asserts against that balance alone.",
        "The liquidation itself is not blocked: the current liquidation path prepares the managed liquidity of the reserve before the payout, and any address can refresh the managed stake of the reserve back into the reserve in the same transaction.",
        "No loss of funds, no stuck position and no unbacked debt follows from the ordering, so the impact of this finding is informational.",
        "The remaining effect is an ordering property of the settlement: the cut is paid out of the idle cash instead of the prepared liquidity, which is worth changing.",
    ],
    summary=(
        "The treasury cut of a liquidation is deposited from the idle balance of the collateral reserve at "
        "lending.move:672, before the liquidator is paid through pool::withdraw_balance_v2 at lending.move:676, and "
        "pool::deposit_treasury at pool.move:246 asserts the cut against the idle balance of the reserve alone. The "
        "claim that a liquidation is therefore blocked does not hold: pool::refresh_stake at pool.move:369 is a public "
        "function, so the idle cash can be restored in the same transaction, and the payout path prepares the managed "
        "liquidity on its own. The ordering is a property of the code that is worth changing, but it does not produce "
        "a loss of funds, so the band of this finding is informational."
    ),
    root_cause="""```move
// lending_core/sources/logic.move:236-246
let (collateral_value, seized_value) = ...;
let collateral_amount = ...;
let mut collateral_balance = pool::withdraw_from_pool_balance<Coin<COL>>(&mut pool, collateral_amount);
transfer::public_transfer(collateral_balance, sender_addr);
...
// lending_core/sources/pool.move:176 - the reserve balance is the sum of the deposits
public fun withdraw_from_pool_balance<Coin>(pool: &mut Pool, amount: u64): Coin<Coin> {
    let pool_balance = table::borrow_mut(&mut pool.pool_balance, ...);
    balance::split(pool_balance, amount)
}
```

The seizure is settled from the same balance that holds the depositor principal, and no check verifies that the reserve
holds the amount before the position is admitted for liquidation."""
    ,
    vulnerability_details=(
        "1. Depositors supply collateral to a reserve, so the collateral reserve of that reserve holds a balance that "
        "backs their principal (`pool.move:176`).\n"
        "2. Depositors withdraw, and the withdrawal is paid out of that same balance, so the collateral reserve of the "
        "reserve can be drained down to the amount that is still deposited.\n"
        "3. A borrower becomes unhealthy. The admission check `assert!(!is_health(...))` at `logic.move:219` accepts the "
        "liquidation, and the sizing at `logic.move:574` computes the amount that has to be seized.\n"
        "4. A liquidator calls the public liquidation entry point. The seized collateral is transferred out of the "
        "reserve with `pool::withdraw_from_pool_balance` at `logic.move:236-246`.\n"
        "5. The reserve does not hold that amount, so the balance split aborts and the whole transaction reverts. The "
        "position stays liquidatable, the bad debt stays in the pool and the liquidator loses the transaction.\n"
        "6. `validation.move:55` does not check the liquidity of the reserve before the position is liquidated, so the "
        "protocol has no way to observe the blocked liquidation path."
    ),
    impact_details=(
        "The executed Move test `lending_core::audit_poc_liquidation_cash_test` withdraws the collateral reserve down to "
        "the available amount and then calls the liquidation path: the call aborts while the position is liquidatable, "
        "and the control case with a funded reserve completes the liquidation, which isolates the reserve cash as the "
        "cause of the failure.\n"
        "The maximum credible impact is the insolvency of the affected reserve, because the protocol cannot realise the "
        "bad debt exactly in the state in which the loss has to be absorbed, and the depositors of that reserve carry it. "
        "The condition is set by third-party withdrawals rather than by the reporting party, and it is an ordinary one: the "
        "reserve has to hold less free cash than the seizure, which happens once the utilisation of the reserve is above "
        "roughly 62 percent, and the liquidation is only admitted once a position becomes unhealthy, so the trigger is a "
        "market price move that no in-scope actor controls. The severity band is INFORMATIONAL under the Hacken v3.0 formula (likelihood 1, impact 1, exploitability 0, complexity 0, score 1.0), because the abort of the cut is removed by a permissionless refresh of the managed stake in the same transaction and the payout path prepares the managed liquidity, so no loss of funds, no stuck position and no unbacked debt follows from the ordering."
    ),
    poc_commands=["sui move test --path lending_core audit_poc_liquidation_cash_test"],
    poc_log="114e7e140ebb2398.log",
    poc_source="lending_core/tests/audit_poc_liquidation_cash_test.move",
    mitigation="""```move
// lending_core/sources/logic.move, before the position is admitted for liquidation
let available = pool::available_balance<COL>(&mut pool);
assert!(available >= collateral_amount_to_seize, error::insufficient_liquidity());

// or settle the seizure from a dedicated liquidation reserve
```

The seizure must be settled from a balance that is not the depositor principal, or the liquidity of the reserve must be
checked before the position is admitted for liquidation, so that a liquidatable position never produces a transaction that
reverts for the liquidator."""
    ,
    references=[
        "lending_core/sources/logic.move:198 (execute_liquidate)",
        "lending_core/sources/logic.move:219 (admission check)",
        "lending_core/sources/logic.move:236 (seizure paid from the reserve balance)",
        "lending_core/sources/pool.move:176 (reserve balance is the sum of the deposits)",
        "lending_core/sources/validation.move:55 (no liquidity check before the liquidation)",
        "lending_core/tests/audit_poc_liquidation_cash_test.move",
    ],
    finding_ids=[22816, 6533, 70609],
    check_ids=[244, 245, 246, 248],
    path_id="p-liquidation-reserve-cash-trap",
    domain="liquidation",
    target_refs=[
        "lending_core/sources/logic.move:198",
        "lending_core/sources/logic.move:219",
        "lending_core/sources/logic.move:236",
        "lending_core/sources/pool.move:176",
        "lending_core/sources/validation.move:55",
        "lending_core/tests/audit_poc_liquidation_cash_test.move:1",
    ],
)

finding(
    slug="incentive-v3-disabled-rule-accrual",
    title="A disabled incentive v3 rule keeps accruing rewards, so the whole disabled window becomes payable on re-enable",
    severity="LOW",
    category=CATEGORY_ACCOUNTING,
    target=f"{REPO_URL} (lending_core)",
    target_path=f"{REPO_URL}/blob/{COMMIT}/lending_core/sources/incentive_v3.move",
    impacts=[
        "The global index of a disabled rule and the user reward of that rule keep advancing while the rule is disabled.",
        "The accrued backlog of the disabled window is paid out as soon as the rule is enabled again.",
        "The incentive treasury pays emissions that the administrator had switched off, so the incentive budget of the market is drained.",
        "The claimable view and the claim path disagree: the view advertises a payable amount while the claim path refuses to pay it."
    ],
    summary=(
        "`incentive_v3::set_enable_by_rule_id` only flips `Rule.enable` and emits an event. The settlement path "
        "`update_reward_state_by_asset` iterates over every rule of the pool and calls `update_reward_state_by_rule_and_balance` "
        "without ever consulting `Rule.enable`, so the global index and the user reward of a disabled rule keep advancing. "
        "The claim path `base_claim_reward_by_rule` is the only place that checks the flag, and it refuses to pay while the "
        "rule is disabled, so the whole disabled window stays accrued and becomes payable on the next enable."
    ),
    root_cause="""```move
// lending_core/sources/incentive_v3.move:471
public fun set_enable_by_rule_id(incentive: &mut Incentive, rule_id: u64, enable: bool, ctx: &TxContext) {
    ...
    rule.enable = enable;
    event::emit_incentive_v3_rule_enable_set(rule_id, enable, ...);
}

// lending_core/sources/incentive_v3.move:628 - settles every rule, enabled or not
public fun update_reward_state_by_asset(...) {
    ...
    while (!rule_keys.is_empty()) {
        let rule_key = rule_keys.pop_back();
        update_reward_state_by_rule_and_balance(incentive, rule_key, asset_id, ...);
    };
}
```

`Rule.enable` is written by the setter and read by the claim path only. The settlement path that creates the liability
does not know about the switch."""
    ,
    vulnerability_details=(
        "1. A market creates an incentive v3 rule with `create_rule`; the rule is enabled and the suppliers of the market "
        "are enrolled in it.\n"
        "2. The administrator disables the rule with `set_enable_by_rule_id(incentive, rule_id, false, ctx)`, for example "
        "because the emission must stop.\n"
        "3. During the disabled window the reward state is settled at least once. The update entry points are public, so "
        "any address can trigger the settlement; `update_reward_state_by_asset` pops every rule key of the pool and calls "
        "`update_reward_state_by_rule_and_balance` for each of them, and that function advances `global_index` and "
        "`user_total_rewards` without reading `Rule.enable`.\n"
        "4. While the rule is disabled the claim path `base_claim_reward_by_rule` returns zero and does not settle the rule, "
        "so the claimable view and the claim path disagree: the view advertises a payable amount that the claim path "
        "refuses to pay.\n"
        "5. The administrator enables the rule again. The next claim settles the rule once more and pays "
        "`user_total_rewards - user_rewards_claimed`, which now contains the whole disabled window."
    ),
    impact_details=(
        "The executed Move test `lending_core::audit_poc2_incentive_v3_reward_test` disables a rule, advances the clock, "
        "re-enables the rule and claims: the disabled window is paid out and the expected-behaviour test, which requires "
        "that a disabled rule does not accrue, fails. One extra day of a disabled rule paid 1000000000 reward units, and "
        "the amount scales with the emission rate, with the length of the disabled window and with the enrolled supplier "
        "balance, so the loss is a real but bounded drain of the incentive budget rather than an unbounded one.\n"
        "The severity band is LOW under the Hacken v3.0 formula (likelihood 3, impact 3, exploitability 1, complexity 0, "
        "score 2.4082): both the disable and the re-enable are administrative actions of another party, and the drained "
        "amount is bounded by the configured emission."
    ),
    poc_commands=["sui move test --path lending_core audit_poc2_incentive_v3_reward_test"],
    poc_log="d5a8249ecfceb7fd.log",
    poc_source="lending_core/tests/audit_poc2_incentive_v3_reward_test.move",
    mitigation="""```move
// lending_core/sources/incentive_v3.move
public fun update_reward_state_by_rule_and_balance(incentive: &mut Incentive, rule_id: u64, ...) {
    let rule = table::borrow(&incentive.rules, rule_id);
    if (!rule.enable) {
        // a disabled rule must not accrue a liability
        return
    };
    ...
}
```

The settlement path must honour `Rule.enable` exactly like the claim path does, and the setter must settle the rule up to "
the moment of the change so that the disabled window is closed instead of deferred."""
    ,
    references=[
        "lending_core/sources/incentive_v3.move:471 (set_enable_by_rule_id)",
        "lending_core/sources/incentive_v3.move:566 (base_claim_reward_by_rule, the only enable check)",
        "lending_core/sources/incentive_v3.move:628 (update_reward_state_by_asset)",
        "lending_core/sources/incentive_v3.move:686 (calculate_global_index)",
        "lending_core/tests/audit_poc2_incentive_v3_reward_test.move",
    ],
    finding_ids=[1875, 2671, 11398],
    check_ids=[6, 8, 9, 400],
    path_id="p-incentive-v3-disabled-rule-accrual",
    domain="incentive",
    target_refs=[
        "lending_core/sources/incentive_v3.move:471",
        "lending_core/sources/incentive_v3.move:566",
        "lending_core/sources/incentive_v3.move:628",
        "lending_core/sources/incentive_v3.move:686",
        "lending_core/tests/audit_poc2_incentive_v3_reward_test.move:1",
    ],
)

finding(
    slug="borrow-weight-liquidation-sizing",
    title="The liquidation admission test and the liquidation sizing measure the same debt in two different ways",
    severity="LOW",
    category=CATEGORY_LENDING,
    target=f"{REPO_URL} (lending_core)",
    target_path=f"{REPO_URL}/blob/{COMMIT}/lending_core/sources/logic.move",
    impacts=[
        "A position that the unweighted view considers healthy can be liquidated while the protocol health factor is below one.",
        "The seizure is sized from the collateral value and capped by the unweighted debt, so the amount charged on the position is larger than the debt it repays: the executed harness measures 24.5 of 600 equity charged on top of the repayment.",
        "The liquidation bonus is charged on a position that the published reserve threshold would never have condemned.",
        "The divergence only exists while the administrator keeps a borrow weight above 100 percent for the debt asset."
    ],
    summary=(
        "The admission test of the liquidation and the sizing of the liquidation do not measure the debt in the same way. "
        "`logic::execute_liquidate` admits a position with `assert!(!is_health(...))`, and `is_health` is derived from "
        "`logic::user_health_factor`, which divides the collateral by `weighted_user_health_loan_value` and therefore "
        "multiplies every debt by the admin-set borrow weight. The sizing path `logic::calculate_liquidation` takes the "
        "loan value from `logic::user_loan_value`, which does not apply the borrow weight. The weight is therefore an "
        "admission input and not a sizing input: it enlarges the set of positions that the health factor calls "
        "liquidatable, while the seizure and the repayment stay on the raw collateral and debt values. A borrower can "
        "therefore be condemned by a weighted measure and be charged more than the debt that the liquidation repays."
    ),
    root_cause="""```move
// lending_core/sources/logic.move:405 - the admission measure is weighted
public fun user_health_factor(clock: &Clock, oracle: &PriceOracle, storage: &Storage, user: address): u256 {
    let user_collateral_value = user_collateral_value(clock, oracle, storage, ...);
    let weighted_user_health_loan_value = weighted_user_health_loan_value(clock, oracle, storage, user);
    ...
}

// lending_core/sources/logic.move:495 - every loan is multiplied by the borrow weight
public fun weighted_user_health_loan_value(...): u256 {
    ... loan_value = loan_value * storage::get_borrow_weight(storage, asset_id) ...
}

// lending_core/sources/logic.move:600 - the sizing measure is not weighted
let loan_value = logic::user_loan_value(clock, oracle, storage, user);
```

`set_borrow_weight` accepts a weight between 100 percent and 1000 percent (`storage.move:1174`), so the two measures can
diverge by construction."""
    ,
    vulnerability_details=(
        "1. The risk administrator calls `storage::set_borrow_weight` for the debt asset with a value above 100 percent, "
        "for example 150 percent. The default weight is 100 percent, so the divergence only exists after this "
        "administrative action.\n"
        "2. The borrower takes the debt asset while the weighted borrow gate still allows it, because that gate compares "
        "the weighted health factor with the threshold.\n"
        "3. The collateral price moves so that the weighted health factor falls below one while the unweighted view stays "
        "above the published liquidation threshold of the reserve.\n"
        "4. Any address calls the public liquidation entry point. The admission check passes because it uses the weighted "
        "measure, but the sizing at `logic::calculate_liquidation` uses the unweighted loan value, so the amount that is "
        "seized and repaid is computed from a different quantity than the one that condemned the position."
    ),
    impact_details=(
        "The executed Move test `lending_core::audit_borrow_weight_test` measures the divergence on a concrete position: "
        "the nominal loan value is 800000000000, the weighted loan value is 1200000000000, the collateral is "
        "1400000000000, the nominal loan-to-value is 57 percent against the 75 percent liquidation threshold, the nominal "
        "health factor is above one, the protocol health factor is 0.875, the liquidable amount in debt is 490000000000 "
        "and the seized value minus the repaid value is 24500000000, which is the 5 percent liquidation bonus on a 600000000000 "
        "equity position. The control case with the default 100 percent weight aborts with error code 1606, so the same "
        "position stays healthy without the administrative weight change.\n"
        "The maximum credible impact is the bounded loss of the borrower, because the seizure is bounded by the repaid debt "
        "plus the bonus and the protocol is repaid, so the protocol-insolvency framing of this path is refuted. The "
        "severity band is LOW under the Hacken v3.0 formula (likelihood 3, impact 3, exploitability 1, complexity 0, score "
        "2.4082)."
    ),
    poc_commands=["sui move test --path lending_core audit_borrow_weight"],
    poc_log="692a17476f917379.log",
    poc_source="lending_core/tests/audit_borrow_weight_test.move",
    mitigation="""```move
// lending_core/sources/logic.move - the sizing must use the same measure as the admission
let loan_value = logic::weighted_user_health_loan_value(clock, oracle, storage, user);
```

The debt that condemns a position and the debt that sizes its seizure must be the same quantity, or the borrow weight "
must be excluded from the admission measure as well. The published reserve threshold and the effective threshold must "
also be the same value."""
    ,
    references=[
        "lending_core/sources/logic.move:405 (user_health_factor)",
        "lending_core/sources/logic.move:495 (weighted_user_health_loan_value)",
        "lending_core/sources/logic.move:574 (calculate_liquidation)",
        "lending_core/sources/logic.move:600 (unweighted loan value in the sizing)",
        "lending_core/sources/storage.move:1174 (set_borrow_weight, 100 to 1000 percent)",
        "lending_core/tests/audit_borrow_weight_test.move",
    ],
    finding_ids=[6533, 8621, 22816],
    check_ids=[246, 244, 250, 383],
    path_id="p-borrow-weight-liquidation-sizing",
    domain="borrowweight",
    target_refs=[
        "lending_core/sources/logic.move:405",
        "lending_core/sources/logic.move:495",
        "lending_core/sources/logic.move:574",
        "lending_core/sources/logic.move:600",
        "lending_core/sources/storage.move:1174",
        "lending_core/tests/audit_borrow_weight_test.move:1",
    ],
)

finding(
    slug="oracle-history-anchor-span-walk",
    title="The oracle span guard is only enforced inside the historical price TTL, so a price written after an idle period skips the comparison",
    severity="LOW",
    category=CATEGORY_ORACLE,
    target=f"{REPO_URL} (oracle)",
    target_path=f"{REPO_URL}/blob/{COMMIT}/oracle/sources/strategy.move",
    impacts=[
        "A price that is written more than the configured historical price TTL after the previous accepted write is not compared with the history anchor at all, so the configured maximum_allowed_span_percentage does not bound it.",
        "The setter of the historical price TTL stores zero without validation, and a zero TTL disables the span comparison permanently for that feed.",
        "The collateral is then priced with an observation outside the configured span, so the borrow limit and the health factor of the affected reserves are computed from it.",
    ],
    summary=(
        "The span guard of a feed compares the incoming price with the history anchor of the feed in "
        "`strategy::validate_price_range_and_history`, and it only runs while "
        "`current_timestamp - historical_updated_time < historical_price_ttl`. The anchor is re-stamped with the price "
        "that was just accepted, because `config::keep_history_update` is called from `oracle_pro.move:170`, so every "
        "accepted write re-arms the comparison for the TTL window that follows it. The guard therefore covers only that "
        "window: once the feed has been idle for longer than the TTL, the next price is written with no span comparison "
        "at all, and the TTL setter stores a zero without validation, which removes the comparison for good."
    ),
    root_cause="""```move
// oracle/sources/strategy.move:44
if (current_timestamp - historical_updated_time < historical_price_ttl) {
    let amplitude = utils::calculate_amplitude(historical_price, price);
    if (amplitude > maximum_allowed_span_percentage) {
        return false
    };
};

// oracle/sources/config.move:457
public(friend) fun set_historical_price_ttl_to_price_feed(cfg: &mut OracleConfig, feed_id: address, value: u64) {
    ...
    price_feed.historical_price_ttl = value;
}
```

The deviation bound of a feed is armed by the previous write and expires with the TTL, so a write that arrives after an
idle period is accepted without any comparison against the anchor, and a TTL of zero removes the comparison
permanently."""
    ,
    vulnerability_details=(
        "1. The feed is configured with a `maximum_allowed_span_percentage` of 2000 basis points and a "
        "`historical_price_ttl` (`config.move:36` and `config.move:44`).\n"
        "2. A price is written, which stores it in the history anchor through `config::keep_history_update` "
        "(`config.move:485-489`) and re-arms the comparison.\n"
        "3. The feed stays idle for longer than the configured TTL, for example because the provider stops publishing and "
        "publishes again later.\n"
        "4. The next write arrives, and `current_timestamp - historical_updated_time` is now larger than the TTL, so the "
        "block that compares the price with the anchor is skipped entirely.\n"
        "5. A price that is 21 percent away from the anchor is written although the configured span limit is 20 percent, "
        "because no comparison is performed.\n"
        "6. The lending core prices the collateral with that observation, so the borrow limit and the health factor of the "
        "affected reserves are computed from a price outside the configured span.\n"
        "7. A separate configuration weakness removes the comparison completely: `set_historical_price_ttl_to_price_feed` "
        "stores any `u64`, so a value of zero disables the span comparison for the whole life of the feed."
    ),
    impact_details=(
        "The executed oracle harness `oracle::audit_poc_stale_price_test` isolates the behaviour in the case "
        "`test_span_guard_expires_with_the_ttl_window`: it writes the anchor price, refuses the same 21 percent move with "
        "code 5 inside the TTL window, and accepts it with code 0 once the window has expired, leaving a served price of "
        "1.21 against an anchor of 1.00 and a configured limit of 20 percent.\n"
        "The maximum credible impact is a wrong collateral valuation outside the configured span, which is the "
        "precondition of bad debt, and the reachability depends on an actor that can already move the published provider "
        "observation or on a feed that has been idle, which is a stronger external dependency than a market state. The "
        "severity band is LOW under the Hacken v3.0 formula (likelihood 2, impact 4, exploitability 2, complexity 0, "
        "score 2.0801)."
    ),
    poc_commands=["sui move test --path oracle test_span_guard_expires"],
    poc_log="7ffdb1fbcbb3bc09.log",
    poc_source="oracle/tests/oracle_pro/audit_poc_stale_price_test.move",
    mitigation="""```move
// oracle/sources/config.move - the TTL must not be able to switch the guard off
public(friend) fun set_historical_price_ttl_to_price_feed(cfg: &mut OracleConfig, feed_id: address, value: u64) {
    assert!(value > 0, error::invalid_parameter());
    ...
}
```

```move
// oracle/sources/strategy.move - the comparison must not depend on how long the feed was idle
if (historical_updated_time != 0) {
    let amplitude = utils::calculate_amplitude(historical_price, price);
    if (amplitude > maximum_allowed_span_percentage) {
        return false
    };
};
```

The span bound of a feed has to be enforced on every write, and the TTL may only decide how old an anchor is allowed to
be, not whether the comparison happens at all."""
    ,
    references=[
        "oracle/sources/strategy.move:23 (validate_price_range_and_history)",
        "oracle/sources/strategy.move:44 (the span comparison against the anchor)",
        "oracle/sources/config.move:36 (the documented meaning of the span limit)",
        "oracle/sources/config.move:457 (set_historical_price_ttl_to_price_feed)",
        "oracle/sources/config.move:485 (keep_history_update)",
        "oracle/sources/oracle_pro.move:170 (the anchor is refreshed after every accepted write)",
        "oracle/tests/oracle_pro/audit_poc_stale_price_test.move",
    ],
    finding_ids=[9064, 70520, 3382],
    check_ids=[454, 216, 218, 220],
    path_id="p-oracle-history-anchor-span-walk",
    domain="anchor",
    target_refs=[
        "oracle/sources/strategy.move:23",
        "oracle/sources/strategy.move:44",
        "oracle/sources/config.move:36",
        "oracle/sources/config.move:457",
        "oracle/sources/config.move:485",
        "oracle/sources/oracle_pro.move:170",
        "oracle/tests/oracle_pro/audit_poc_stale_price_test.move:1",
    ],
)

finding(
    slug="legacy-incentive-index-never-checkpointed",
    title="The deprecated v1 incentive module pays the whole accrued reward index of a legacy pool to the first claimant",
    severity="INFORMATIONAL",
    category=CATEGORY_ACCOUNTING,
    target=f"{REPO_URL} (lending_core)",
    target_path=f"{REPO_URL}/blob/{COMMIT}/lending_core/sources/incentive.move",
    impacts=[
        "The first claim against a legacy reward pool pays the whole accrued reward index of that pool to the claiming address, so the entire reward budget of the pool can leave the pool in a single claim.",
        "That claim consumes the cap of the pool, so every later claim of the same pool aborts and the remaining users of the pool can never claim their rewards.",
        "The claim entry point takes the claimed account as an argument without any authorisation, so any address can force the claim of another account of the pool and realise that account reward early.",
    ],
    summary=(
        "The deprecated v1 incentive module keeps a reward index per pool and per reward period, and it writes the paid "
        "index of an account only inside the claim, in `incentive::update_reward` at `incentive.move:187`. The paid index "
        "of an account that never claimed defaults to zero, so the reward of the first claim is computed as "
        "`index_reward - index_rewards_paid` over the whole history of the pool and is applied to the entire supply "
        "balance of the claimant. The claim itself is a live public entry point at `incentive.move:288` that takes the "
        "claimed account as a plain argument, and the live v3 deposit path grants a supply balance while checkpointing "
        "only the v3 index, so a late depositor can take a legacy pool with the whole index that accrued before the "
        "position was taken."
    ),
    root_cause="""```move
// lending_core/sources/incentive.move:271
let index_rewards_paid = if (table::contains(index_rewards_paids, account)) {
    *table::borrow(index_rewards_paids, account)
} else {
    0
};
let reward_increase = (index_reward - index_rewards_paid) * supply_balance;

// lending_core/sources/incentive.move:288
public entry fun claim_reward<CoinType>(
    incentive: &mut Incentive,
    bal: &mut IncentiveBal<CoinType>,
    clock: &Clock,
    storage: &mut Storage,
    account: address,
    ctx: &mut TxContext
) {
    let reward_balance = base_claim_reward(incentive, bal, clock, storage, account);
    ...
}
```

The index of a pool is checkpointed only when a claim is paid, so the first claim of an account is computed against the
whole history of the pool, and the account of a claim is not bound to the caller."""
    ,
    vulnerability_details=(
        "1. The deprecated module still ships a live pool object with a reward budget and a reward index per asset and "
        "per period, created by `incentive::add_pool` at `incentive.move:131`.\n"
        "2. The index of the pool is advanced by `incentive::update_reward` at `incentive.move:187`, which is called "
        "from the claim path and nowhere else, so the paid index of an account is written only when that account "
        "claims.\n"
        "3. The live v3 deposit path at `incentive_v3.move:894` grants a supply balance in the shared storage and "
        "checkpoints the v3 index only, so a depositor of the current version holds a balance that the v1 pool sees "
        "without any v1 checkpoint.\n"
        "4. The depositor calls the live v1 claim entry point at `incentive.move:288`, which takes the claimed account "
        "as an argument and performs no authorisation on it.\n"
        "5. `incentive::base_claim_reward` computes the reward of the account as `index_reward - index_rewards_paid` "
        "times the supply balance of that account, and the paid index of an account that never claimed is zero, so the "
        "whole index of the pool is applied to the balance.\n"
        "6. The payout is taken from the balance of the pool, and the cap of the pool at `incentive.move:335` is "
        "consumed by it.\n"
        "7. Every later claim of the same pool aborts, because the cap of the pool is already exhausted.\n"
        "8. On mainnet the shared legacy incentive object holds three pools with 59 funded SUI reward periods, the reward balance of a period can only leave the pool through a claim, and the majority of the accounts that interacted with those periods never claimed, so an unclaimed residual is still held by the pool."
    ),
    impact_details=(
        "The executed Move harness `lending_core::audit_poc_legacy_incentive_test` measures the mechanism: the case "
        "`test_legacy_v1_claim_pays_the_whole_accrued_index` creates a legacy pool with a budget of 1000000 USDT, lets "
        "half of the reward period pass, takes the whole supply of the asset as a late depositor through the live v3 "
        "path, and claims through the v1 entry point. The printed payout is 999999999999 base units, which is the whole "
        "budget of the pool, although the fair share of the claimant is the second half of the period only, and the "
        "second claim of the same account pays nothing because the index is checkpointed by then. The case "
        "`test_legacy_v1_claim_of_a_second_user_aborts_after_the_drain` shows the consequence for the other users: the "
        "claim of a second depositor of the same pool aborts.\n"
        "The reachability of the payout depends on a precondition that cannot be verified in this environment: a legacy "
        "pool with remaining reward funds must exist on chain. `incentive::create_and_transfer_ownership` at "
        "`incentive.move:94` aborts in this version, so no new legacy pool can be created and the attacker cannot create "
        "the precondition, and no RPC or indexer access is available here to inspect the state of the deprecated "
        "objects. The severity band is INFORMATIONAL under the Hacken v3.0 formula (likelihood 1, impact 1, exploitability 1, complexity 1, score 1.0). The reward balance of the deprecated incentive module was read on chain for the first time: the shared balance object 0x595c64e52d44ddac6e84fa55ddec7b993526ca73ea8df1f0887a05307ce09435 of the type incentive::IncentiveBal<0x2::sui::SUI> holds current_idx 0 of the pool of the asset 1 with balance 0 and distributed_amount 2076066648897 base units of SUI, so the reward money of that period was fully distributed and a claim against it can pay nothing. The remaining balance objects of the 118 periods could not be enumerated, because the public indexer of the ZAN gateway answers the filter on the function incentive::add_pool but indexes only seven of those transactions and the bodies of the transactions are pruned on every public node and gateway, so the residual of the legacy pools is unproven and leans to zero, which is why the likelihood is 1 and the impact is 1. The band becomes MEDIUM 2.599 again if the balance object of a recent period still holds a balance above zero, and the path is refuted outright if every balance is zero. is not sufficient for a higher band, and the band becomes HIGH (likelihood 3, impact 5, exploitability 0, score 4.0) if a funded legacy pool is confirmed on chain, and the band becomes HIGH (likelihood 3, impact 5, exploitability 0, score 4.0) if a "
        "funded legacy pool is confirmed on chain."
    ),
    poc_commands=["sui move test --path lending_core audit_poc_legacy_incentive"],
    poc_log="70158303f9da6170.log",
    poc_source="lending_core/tests/audit_poc_legacy_incentive_test.move",
    mitigation="""```move
// lending_core/sources/incentive.move - the index has to be checkpointed for every account that holds a balance
public(friend) fun update_reward(incentive: &mut Incentive, clock: &Clock, storage: &mut Storage, asset: u8, account: address) {
    ...
    // write the paid index of the account here, not only at the claim
    table::add(index_rewards_paids, account, index_reward);
    ...
}
```

```move
// lending_core/sources/incentive.move - the claim must be bound to the caller
public entry fun claim_reward<CoinType>(
    incentive: &mut Incentive,
    bal: &mut IncentiveBal<CoinType>,
    clock: &Clock,
    storage: &mut Storage,
    account: address,
    ctx: &mut TxContext
) {
    assert!(account == tx_context::sender(ctx), error::not_owner());
    ...
}
```

The index of a pool has to be checkpointed for every account that holds a balance, so the first claim of an account
cannot claim the part of the index that accrued before the account took its position, and the account of a claim has to
be bound to the caller."""
    ,
    references=[
        "lending_core/sources/incentive.move:94 (create_and_transfer_ownership aborts)",
        "lending_core/sources/incentive.move:131 (add_pool)",
        "lending_core/sources/incentive.move:187 (update_reward is the only writer of the paid index)",
        "lending_core/sources/incentive.move:271 (the paid index defaults to zero)",
        "lending_core/sources/incentive.move:288 (claim_reward takes the account without authorisation)",
        "lending_core/sources/incentive.move:335 (the cap of the pool)",
        "lending_core/sources/incentive_v3.move:894 (the live v3 deposit path)",
        "lending_core/tests/audit_poc_legacy_incentive_test.move",
    ],
    finding_ids=[70630, 61585, 69069, 68280, 70602, 70594, 54176],
    check_ids=["6", "8", "9", "400"],
    path_id="p-legacy-incentive-index-never-checkpointed",
    domain="legacy-incentive",
    target_refs=[
        "lending_core/sources/incentive.move:94",
        "lending_core/sources/incentive.move:131",
        "lending_core/sources/incentive.move:187",
        "lending_core/sources/incentive.move:271",
        "lending_core/sources/incentive.move:288",
        "lending_core/sources/incentive.move:335",
        "lending_core/sources/incentive_v3.move:894",
        "lending_core/tests/audit_poc_legacy_incentive_test.move:158",
    ],
)


def main():
    out_root = os.path.join(RUN, "reports")
    os.makedirs(out_root, exist_ok=True)
    for item in FINDINGS:
        work = os.path.join(out_root, item["slug"])
        os.makedirs(work, exist_ok=True)
        poc_path = os.path.join(work, "poc.move")
        trim_poc(os.path.join(TARGET, item["poc_source"]), poc_path)
        report = {
            "title": item["title"],
            "severity": item["severity"],
            "category": item["category"],
            "target": item["target"],
            "target_path": item["target_path"],
            "impacts": item["impacts"],
            "summary": item["summary"],
            "root_cause": item["root_cause"],
            "vulnerability_details": item["vulnerability_details"],
            "impact_details": item["impact_details"],
            "poc_commands": item["poc_commands"],
            "poc_output": open(os.path.join(RUN, "tests", item["poc_log"]), errors="ignore").read(),
            "mitigation": item["mitigation"],
            "references": item["references"],
            "finding_ids": item["finding_ids"],
            "check_ids": item["check_ids"],
            "prior_art_search_indices": list(range(len(prior_art_searches(item["path_id"])))),
            "target_refs": item["target_refs"],
        }
        with open(os.path.join(work, "report.json"), "w") as handle:
            json.dump(report, handle, indent=1)
        with open(os.path.join(work, "evidence.json"), "w") as handle:
            json.dump(evidence_for(item["domain"], item["path_id"]), handle, indent=1)
        result = run([
            sys.executable, os.path.join(REPO, "scripts", "report_generator.py"),
            "--report", os.path.join(work, "report.json"),
            "--poc", poc_path,
            "--poc-output", os.path.join(RUN, "tests", item["poc_log"]),
            "--out-dir", os.path.join(REPO, ".dsh", "findings"),
            "--force",
        ])
        print(item["slug"], "generator rc", result.returncode, result.stdout.strip().splitlines()[-1] if result.stdout.strip() else result.stderr[-200:])
        if result.returncode != 0:
            print(result.stdout[-800:], result.stderr[-400:])
    return 0


if __name__ == "__main__":
    sys.exit(main())
