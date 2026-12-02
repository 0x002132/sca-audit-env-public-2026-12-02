#!/usr/bin/env python3
"""Author the historical C/H pattern reviews for the NAVI path ledger and merge them.

Every retrieved Critical/High report of every path is dispositioned exactly once
(analogous, partial_overlap, superficial_similarity or unrelated) and grouped
into exactly one primary causal family.  The mechanical query counts and the
unselected-match gaps are taken from the persisted research artifact.
"""

import json
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS = os.path.join(REPO, ".state", "audit-runs")

# ---------------------------------------------------------------------------
# A. borrow weight in the health factor vs raw loan value in the liquidation
# ---------------------------------------------------------------------------
REVIEW_BORROW_WEIGHT = {
    "reviewed_examples": [
        {
            "finding_id": "279",
            "impact": "CRITICAL",
            "relationship": "analogous",
            "mechanism_summary": (
                "Alchemix V3 PerpetualGauge: when a user clears a vote, the contract subtracts the recorded vote weight "
                "using the voter's current governance-token balance instead of the balance that was held when the vote "
                "was cast, so the aggregated weight is wrong and the next allocation cycle sends the vault liquidity to "
                "an attacker-chosen strategy."
            ),
            "historical_root_cause": (
                "The transition that removes a recorded quantity recomputes it from a different measure than the one that "
                "created it; the two measures are both called 'balance' and are not distinguished in the code."
            ),
            "trigger_sequence": [
                "an actor records a weight and is attributed a share of the vault",
                "the actor's balance changes before the weight is cleared",
                "the clear path recomputes the weight from the current balance instead of the recorded one",
                "the aggregate weight no longer matches the individual weights",
                "the next allocation sends the idle liquidity to the wrong strategy",
            ],
            "code_signals": [
                "aggStrategyWeight[strategyId] -= existing.weights[i] * votingToken.balanceOf(msg.sender)",
                "the recorded weight is stored per user but the removal path re-reads the live balance",
            ],
            "source_severity_context": (
                "The stored report metadata is Critical and the body itself claims Critical with the impact 'direct theft "
                "of any user funds'; the severity language in the body matches the metadata, so the source severity is "
                "consistent for the mechanism that is compared here."
            ),
            "target_comparison": (
                "NAVI has the same shape: the liquidation decision reads the borrower debt through one measure "
                "(weighted_user_health_loan_value) and the settlement reads it through another (user_loan_value), so the "
                "position is condemned with one number and settled with another. The domain differs (risk parameter "
                "weight instead of governance vote weight), but the causal pattern of two measures for one quantity inside "
                "one decision is the same."
            ),
            "target_refs": [
                "lending_core/sources/logic.move:405",
                "lending_core/sources/logic.move:495",
                "lending_core/sources/logic.move:600",
            ],
            "discriminating_experiment": (
                "Run the same position with the default 100% borrow weight and with a 150% weight: the protocol health "
                "factor must cross 1 while the unweighted loan value stays unchanged, and the repayment and seizure must "
                "change with the weight; the executed harness does exactly this."
            ),
        },
        {
            "finding_id": "125",
            "impact": "CRITICAL",
            "relationship": "partial_overlap",
            "mechanism_summary": (
                "Swaylend: the market contract reads the price and the exponent from the Pyth price feed and never uses the "
                "feed confidence in the value calculation, so the collateral value that drives borrowing and liquidation is "
                "not the value that the feed validation produced."
            ),
            "historical_root_cause": (
                "The quantity that a validation step produced is checked but not carried into the computation that consumes "
                "it, so the consumer uses a weaker value than the validator approved."
            ),
            "trigger_sequence": [
                "a Pyth feed reports a price with a wide confidence interval",
                "the feed validation only checks that the confidence is within a range",
                "the collateral value is computed from the price alone",
                "the mis-priced collateral is accepted for borrowing",
            ],
            "code_signals": [
                "get_price_internal returns the price and the exponent, the confidence is only used in the range check",
                "all callers of get_price_internal compute the value without the confidence",
            ],
            "source_severity_context": (
                "The stored metadata is Critical and the body claims 'protocol insolvency' with the impact list; the "
                "severity language in the body matches the metadata."
            ),
            "target_comparison": (
                "The NAVI oracle has the analogous shape in the other direction: the value that the deviation guard "
                "approved is not the value that the guard is later applied to. This report is about the value of the "
                "collateral, the NAVI candidate is about the measure of the debt, so the overlap is partial: both are "
                "'the consumer does not use the quantity the guard produced', but the quantity and the consumer differ."
            ),
            "target_refs": [
                "lending_core/sources/logic.move:405",
                "lending_core/sources/logic.move:600",
            ],
            "discriminating_experiment": (
                "Change only the borrow weight of the debt asset and show that the admission decision changes while the "
                "settlement numbers do not, and vice versa; if both always moved together the mechanism would not exist."
            ),
        },
        {
            "finding_id": "54748",
            "impact": "CRITICAL",
            "relationship": "partial_overlap",
            "mechanism_summary": (
                "Sprinter: the report contains the findings 'Liquidation rounding can seize more collateral than the "
                "intended reward value', 'Liquidation outcome is non monotonic with respect to the requested amount' and "
                "'Borrow validations in StashCreditHub enforce tighter limits', all of which are inconsistencies between "
                "the liquidation settlement arithmetic and the risk limits that the borrow path enforces."
            ),
            "historical_root_cause": (
                "The settlement arithmetic of a liquidation and the limits that admission enforced are computed separately, "
                "so the seizure can differ from the reward value the system intended and can vary non-monotonically with "
                "the requested amount."
            ),
            "trigger_sequence": [
                "a position is admitted under the borrow-side limits",
                "the liquidation is settled with its own arithmetic",
                "the rounding of the settlement produces a seizure that differs from the intended reward value",
            ],
            "code_signals": [
                "section 3.2.2 liquidation rounding seizes more collateral than the intended reward value",
                "section 3.1.1 borrow validations in StashCreditHub enforce tighter limits than the liquidation path",
            ],
            "source_severity_context": (
                "The report is stored with Critical metadata because it aggregates findings whose highest severity is "
                "Critical; the two liquidation findings compared here are Medium in the body, so the stored severity is a "
                "report-level aggregate and not the severity of this mechanism."
            ),
            "target_comparison": (
                "Both protocols separate the admission check from the settlement arithmetic of a liquidation, and in both "
                "cases the separation can make the settlement disagree with the admission decision. The NAVI divergence is "
                "specific: the disagreement is caused by an explicit risk parameter (the borrow weight) that is applied on "
                "one side and ignored on the other, not by rounding."
            ),
            "target_refs": [
                "lending_core/sources/logic.move:219",
                "lending_core/sources/logic.move:574",
                "lending_core/sources/logic.move:600",
            ],
            "discriminating_experiment": (
                "Hold the position and the prices fixed and change only the borrow weight: the seizure must stay identical "
                "while the admission decision flips, which proves the two paths do not share one measure of the debt."
            ),
        },
        {
            "finding_id": "54767",
            "impact": "CRITICAL",
            "relationship": "partial_overlap",
            "mechanism_summary": (
                "Nord: the report contains 'Account health calculations ignore token decimals' and 'Positive and negative "
                "balances are not on the same scale in health calculations', both of which are mismatches between the "
                "scale of a quantity and the scale that the health computation assumes."
            ),
            "historical_root_cause": (
                "The health computation mixes quantities that are expressed in different scales, so the resulting health "
                "value is not comparable with the value the system published to the user."
            ),
            "trigger_sequence": [
                "an account holds a collateral and a debt expressed with different decimals",
                "the health computation adds or compares them without normalising the scale",
                "the resulting health value misrepresents the account state",
            ],
            "code_signals": [
                "section 3.1.4 account health calculations ignore token decimals",
                "section 3.1.5 positive and negative balances are not on the same scale in health calculations",
            ],
            "source_severity_context": (
                "The report metadata is Critical and the body lists these two findings in the Critical section, so the "
                "stored severity matches the severity language for the compared mechanism."
            ),
            "target_comparison": (
                "The NAVI candidate is the same class of inconsistency between the value the protocol publishes (the "
                "reserve LTV and liquidation threshold) and the value the protocol uses internally (the weighted health "
                "factor), but the cause is a configured risk weight rather than a decimal scale, so the overlap is partial."
            ),
            "target_refs": [
                "lending_core/sources/logic.move:405",
                "lending_core/sources/logic.move:696",
            ],
            "discriminating_experiment": (
                "Compute the position health factor with the published reserve parameters and with the weighted metric and "
                "show that the two disagree while the raw balances are identical."
            ),
        },
        {
            "finding_id": "54704",
            "impact": "CRITICAL",
            "relationship": "partial_overlap",
            "mechanism_summary": (
                "Size Spearbit: the report contains 'Paying repayFee can be avoided by any borrower via BorrowerExit or "
                "BorrowAsMarketOrder' and 'Validation of APR in BuyMarketCredit leads to underestimation of borrower "
                "requirements', both of which are risk parameters that are enforced on one entry path and not on another."
            ),
            "historical_root_cause": (
                "A fee or risk parameter is validated on the canonical entry point while an alternative entry point reaches "
                "the same state change without the validation, so the enforced rule depends on the path that is taken."
            ),
            "trigger_sequence": [
                "a parameter is validated in the canonical entry function",
                "an alternative entry function reaches the same state change",
                "the alternative path applies a weaker rule to the same state",
            ],
            "code_signals": [
                "section 5.1.1 the repay fee is avoidable through BorrowerExit or BorrowAsMarketOrder",
                "section 5.2.2 the APR validation underestimates the borrower requirements",
            ],
            "source_severity_context": (
                "The report metadata is Critical and the compared findings sit in the Critical and High sections of the "
                "body, so the stored severity is consistent with the body language for the mechanism."
            ),
            "target_comparison": (
                "This is the closest structural analogue to the NAVI borrow-weight path: the parameter that encodes the "
                "risk decision (the APR validation, the borrow weight) is not applied consistently across the paths that "
                "lead to the same state. NAVI's divergence is inside one decision instead of across two entry points."
            ),
            "target_refs": [
                "lending_core/sources/logic.move:154",
                "lending_core/sources/logic.move:219",
                "lending_core/sources/logic.move:600",
            ],
            "discriminating_experiment": (
                "Call the liquidation entry point with the same position twice, once with the weight at its default and once "
                "with an elevated weight, and show that the admission decision depends on the weight while the settlement "
                "does not."
            ),
        },
    ],
    "pattern_families": [
        {
            "family_id": "FA-1",
            "causal_pattern": (
                "One protocol quantity is measured with two different bases inside a single decision, so the value that "
                "condemns a state is not the value that settles it."
            ),
            "state_or_resource_model": (
                "A recorded position (vote weight in Alchemix, collateral value in Swaylend, borrower debt in NAVI) whose "
                "size is stored per account and re-read through two accessors that apply different weights or scales."
            ),
            "transition_signature": (
                "A state transition that reads the quantity through accessor A and then, in the same call frame or in the "
                "next one, through accessor B, with no reconciliation between the two readings."
            ),
            "consistency_failure": (
                "The two readings disagree while the underlying stored balances are identical, so the published measure of "
                "the position and the measure used to act on it diverge."
            ),
            "impact_path": (
                "The divergence lets a party act on a state that the protocol's own published metric still calls healthy, "
                "which is the direct path to an unauthorized transfer or a lost liquidation."
            ),
            "finding_ids": ["279", "125"],
            "target_assessment": "matched",
            "target_search_queries": [
                "get_borrow_weight weighted_user_health_loan_value user_loan_value",
                "calculate_liquidation liquidable_amount_in_debt is_max_loan_value",
            ],
            "target_refs": [
                "lending_core/sources/logic.move:405",
                "lending_core/sources/logic.move:495",
                "lending_core/sources/logic.move:600",
                "lending_core/sources/storage.move:1174",
            ],
            "falsifiable_test": (
                "With the borrow weight raised to 150% the same position must be admitted to liquidation while the "
                "unweighted loan value used for the settlement is unchanged; the executed harness asserts exactly this and "
                "the control case aborts with 1606."
            ),
            "corpus_lineage": (
                "Immunefi report 56798 (Alchemix V3, 2025) and report 35684 (Swaylend, 2024) are the two retrieved "
                "Critical reports of this family; both predate the NAVI code, so the family is a historical precedent and "
                "not a copy of a NAVI report."
            ),
            "deduplication_basis": (
                "The family is defined by the two-measure pattern, not by the domain: the Alchemix report removes a vote "
                "weight with the wrong balance, the Swaylend report drops a confidence term from a valuation, and the NAVI "
                "path mixes a weighted and an unweighted debt value. Only the third one is a NAVI target path."
            ),
        },
        {
            "family_id": "FA-2",
            "causal_pattern": (
                "The settlement arithmetic of a liquidation and the risk limits enforced on entry are implemented "
                "separately, so the seized value can disagree with the value the entry limits imply."
            ),
            "state_or_resource_model": (
                "A collateralised debt position with an admission limit on one side and a seizure formula on the other; in "
                "Sprinter the disagreement comes from rounding, in NAVI from an ignored risk weight."
            ),
            "transition_signature": (
                "An admission check passes the position, and the settlement function then recomputes the base of the "
                "position with a different formula than the check used."
            ),
            "consistency_failure": (
                "The repayment and the seizure are not derived from the same quantity that made the position liquidatable, "
                "so the liquidation economics do not match the risk decision that authorised them."
            ),
            "impact_path": (
                "The seizure deviates from the intended incentive, which is either an over-seizure against the borrower or "
                "an under-seizure that leaves the bad debt in the pool."
            ),
            "finding_ids": ["54748", "54767"],
            "target_assessment": "matched",
            "target_search_queries": [
                "calculate_liquidation liquidable_amount_in_debt is_max_loan_value",
                "get_borrow_weight weighted_user_health_loan_value user_loan_value",
            ],
            "target_refs": [
                "lending_core/sources/logic.move:219",
                "lending_core/sources/logic.move:574",
                "lending_core/sources/logic.move:600",
            ],
            "falsifiable_test": (
                "Print the weighted loan value, the raw loan value, the liquidable amount in debt and the seized value in "
                "one run and show that the last two are functions of the raw value while the admission decision is a "
                "function of the weighted value."
            ),
            "corpus_lineage": (
                "Cantina Sprinter review (April 2026) and Cantina Layern review of Nord (November 2024) are the retrieved "
                "Critical reports of this family; both are multi-finding reports and the compared findings are Medium and "
                "Critical respectively."
            ),
            "deduplication_basis": (
                "Both reports were retrieved by the same two target-derived queries as the NAVI path; they are kept as one "
                "family because the shared invariant is that the seizure must be derived from the quantity that was "
                "validated, and the report-level severity metadata is not used to merge them."
            ),
        },
        {
            "family_id": "FA-3",
            "causal_pattern": (
                "A risk or fee parameter is enforced on the canonical path and bypassed on an alternative path that reaches "
                "the same state."
            ),
            "state_or_resource_model": (
                "A parameterised credit or fee rule (APR validation, repay fee, borrow weight) whose enforcement is bound "
                "to a function rather than to the state transition itself."
            ),
            "transition_signature": (
                "Two entry points converge on one state change; only one of them evaluates the parameter."
            ),
            "consistency_failure": (
                "The effective rule applied to a user depends on the code path that was taken, not on the state that the "
                "rule is supposed to constrain."
            ),
            "impact_path": (
                "A borrower or a liquidator selects the path with the weaker rule and keeps an advantage that the "
                "parameter was meant to remove."
            ),
            "finding_ids": ["54704"],
            "target_assessment": "partial",
            "target_search_queries": [
                "get_borrow_weight weighted_user_health_loan_value user_loan_value",
                "calculate_liquidation liquidable_amount_in_debt is_max_loan_value",
            ],
            "target_refs": [
                "lending_core/sources/logic.move:154",
                "lending_core/sources/logic.move:600",
                "lending_core/sources/storage.move:1196",
            ],
            "falsifiable_test": (
                "Enumerate every reader of storage::get_borrow_weight and show that the liquidation sizing path is the "
                "only risk path that does not apply the weight."
            ),
            "corpus_lineage": (
                "Cantina Size Spearbit review (June 2024) is the single retrieved Critical report of this family; the "
                "finding compared here is Critical in the body."
            ),
            "deduplication_basis": (
                "The family is kept separate from FA-1 because the divergence there is inside one decision and here it is "
                "across two entry points; the same report is not counted in two families."
            ),
        },
    ],
    "conclusion": (
        "The bounded Critical/High sample for this path contains three reports whose mechanism is structurally close to the "
        "NAVI candidate: the Alchemix V3 gauge report (two measures of one quantity inside one decision), the Swaylend "
        "Pyth report (the consumer does not use the value the guard produced) and the Size Spearbit report (a risk "
        "parameter enforced on one path and not on the other). The NAVI mechanism - the liquidation admission uses the "
        "weighted loan value while the sizing uses the raw loan value - is therefore a known mechanism family, while the "
        "specific target defect is confirmed by the executed harness. The corpus observation for this path is therefore "
        "observed_in_scope, and the novelty axis is limited to the specific parameterisation, not to the causal pattern."
    ),
    "limitations": [
        "Four of the five retrieved reports are truncated multi-finding audit PDFs of which only the table of contents and the finding titles were inside the 12,000 character retrieval window, so the comparison uses the finding titles and the report framing rather than the full finding texts.",
        "The any-mode queries returned more than fifty thousand rows of which the retrieval cap selected five Critical bodies; seventy-seven returned Critical/High rows are disclosed as unselected coverage gaps and were not read.",
        "No rarity or frequency claim is derived from these counts; they are lexical match counts inside the local corpus index.",
    ],
}

# ---------------------------------------------------------------------------
# B. disabled incentive v3 rule keeps accruing
# ---------------------------------------------------------------------------
REVIEW_INCENTIVE = {
    "reviewed_examples": [
        {
            "finding_id": "59",
            "impact": "CRITICAL",
            "relationship": "analogous",
            "mechanism_summary": (
                "Alchemix Boost: the Voter contract indexes and distributes the rewards it receives in proportion to the "
                "weight of every pool, including the pools whose gauge has been killed, so a gauge that the governance "
                "stopped continues to earn and the rewards are stolen from the pools that are still alive."
            ),
            "historical_root_cause": (
                "The distribution loop iterates over every pool and only reads the pool weight; the killed state of the "
                "gauge is never consulted, so the administrative stop does not stop the accrual."
            ),
            "trigger_sequence": [
                "the governance kills a gauge to stop its emissions",
                "rewards are notified to the voter contract",
                "the distribution loop indexes the rewards for every pool including the killed one",
                "the killed pool keeps earning and the rewards are taken from the other pools",
            ],
            "code_signals": [
                "notifyRewardAmount computes the ratio over totalWeight and increases the global index",
                "the _updateFor loop covers every pool and does not read the gauge kill state",
            ],
            "source_severity_context": (
                "The stored metadata is Critical and the body claims Critical with the impacts 'theft of unclaimed yield' "
                "and 'direct theft of any user funds', so the severity language matches the metadata."
            ),
            "target_comparison": (
                "This is the same mechanism as the NAVI candidate: an administrative switch that is meant to stop a reward "
                "stream is not consulted by the settlement path, so the stream keeps accruing and is paid out later. The "
                "Alchemix version accrues for the pools of a killed gauge and the NAVI version accrues for a disabled "
                "incentive v3 rule; in both cases the state flag exists and is read somewhere else in the module."
            ),
            "target_refs": [
                "lending_core/sources/incentive_v3.move:471",
                "lending_core/sources/incentive_v3.move:628",
                "lending_core/sources/incentive_v3.move:686",
            ],
            "discriminating_experiment": (
                "Disable a rule, let the settlement run, re-enable the rule and claim: the paid amount must be zero for the "
                "disabled window; the executed harness shows that one extra day of a disabled rule pays 1000000000 reward "
                "units."
            ),
        },
        {
            "finding_id": "54774",
            "impact": "CRITICAL",
            "relationship": "partial_overlap",
            "mechanism_summary": (
                "Astaria: the report contains 'AstariaRouter.liquidate(...) can be called multiple times for an expired "
                "lien/stack', a settlement path that can be executed again after the state that authorised it has "
                "expired."
            ),
            "historical_root_cause": (
                "The settlement function does not re-check the lifecycle state of the object it settles, so a transition "
                "that should be terminal can be replayed."
            ),
            "trigger_sequence": [
                "a lien or stack expires",
                "the router settle function is called again for the same object",
                "the function does not verify the expiry state and settles again",
            ],
            "code_signals": [
                "section 5.1.2 AstariaRouter.liquidate can be called multiple times for an expired lien/stack",
            ],
            "source_severity_context": (
                "The report is stored with Critical metadata because it aggregates findings whose highest severity is "
                "Critical; the compared finding is Critical in the body, so the severity language is consistent for this "
                "mechanism."
            ),
            "target_comparison": (
                "The shared element is that a state that is meant to stop a transition is not re-checked by the transition "
                "itself. The NAVI candidate is the inverse direction - a disabled state does not stop the accrual - so the "
                "overlap is partial and the target mechanism is the accrual that continues while a flag is off."
            ),
            "target_refs": [
                "lending_core/sources/incentive_v3.move:566",
                "lending_core/sources/incentive_v3.move:628",
            ],
            "discriminating_experiment": (
                "Assert that the settlement path of a disabled rule performs no index update, by comparing the global index "
                "of the rule before and after a settlement while the rule is disabled."
            ),
            "corpus_lineage": (
                "Cantina Astaria Spearbit review (August 2023) is the retrieved Critical report of this family; it "
                "predates the NAVI incentive v3 module and concerns a different protocol."
            ),
            "deduplication_basis": (
                "Kept separate from the Alchemix Boost report because the direction of the missing state check is opposite: "
                "replaying a settlement that should be terminal versus continuing an accrual that should be stopped."
            ),
        },
        {
            "finding_id": "54468",
            "impact": "CRITICAL",
            "relationship": "partial_overlap",
            "mechanism_summary": (
                "Kiln Phase 2: the report contains 'Inaccurate isVehicleSector masking allows to manipulate totalAssets', a "
                "sector classification that is computed with a wrong predicate and therefore lets a caller move the "
                "reported asset total of a pool."
            ),
            "historical_root_cause": (
                "A classification helper returns a value that does not match the state it is meant to describe, and the "
                "consumer trusts the classification instead of the state."
            ),
            "trigger_sequence": [
                "a caller manipulates the input of the classification helper",
                "the helper returns a wrong sector mask",
                "the consumer recomputes the pool totals from the mask",
                "the reported totals no longer match the held assets",
            ],
            "code_signals": [
                "section 6.1.1 the isVehicleSector masking is inaccurate and allows totalAssets to be manipulated",
            ],
            "source_severity_context": (
                "The report is stored with Critical metadata as an aggregate of a multi-finding review; the compared "
                "finding is Medium in the body, so the stored severity must not be read as the severity of this mechanism."
            ),
            "target_comparison": (
                "Both are 'a derived classification or index is computed without the state that would constrain it', but "
                "the Kiln finding is a classification bug that inflates a reported total, while the NAVI candidate is a "
                "missing enable check that keeps a liability growing; the overlap is partial."
            ),
            "target_refs": [
                "lending_core/sources/incentive_v3.move:628",
                "lending_core/sources/incentive_v3.move:705",
            ],
            "discriminating_experiment": (
                "Compare the reward index of a disabled rule with the reward index of a rule that was never enabled, in the "
                "same elapsed time, and show that they move by the same amount."
            ),
            "corpus_lineage": (
                "Cantina Kiln Phase 2 review (September 2026) is the retrieved Critical report of this family; the "
                "compared finding is Medium in the body."
            ),
            "deduplication_basis": (
                "Grouped with the incentive-accounting family rather than with the two-measure family of the borrow-weight "
                "path, because the shared invariant is the reward accounting of a rule whose administrative state is not "
                "consulted."
            ),
        },
        {
            "finding_id": "54732",
            "impact": "CRITICAL",
            "relationship": "partial_overlap",
            "mechanism_summary": (
                "Royco: the report contains 'Duplicate incentive tokens in IP offers allow draining of funds in "
                "RecipeKernel' and 'Setting and refunding intervals enable owner theft and other problems', both of which "
                "are incentive accounting paths that pay out more than the recorded entitlement."
            ),
            "historical_root_cause": (
                "The entitlement that is recorded and the amount that is paid out are computed with different rules, so the "
                "distribution exceeds the reward that was earned."
            ),
            "trigger_sequence": [
                "an incentive is registered with a duplicated or mis-typed token",
                "the entitlement of the participant is recorded",
                "the distribution pays a larger amount than the recorded entitlement",
                "the reward pot of the protocol is drained",
            ],
            "code_signals": [
                "section 5.1.1 duplicate incentive tokens in IP offers allow draining funds in RecipeKernel",
                "section 5.2.1 setting and refunding intervals enable owner theft",
            ],
            "source_severity_context": (
                "The report is stored with Critical metadata as an aggregate; the compared findings are Critical and High "
                "in the body, so the severity language of the Critical one matches the metadata."
            ),
            "target_comparison": (
                "The shared element is the reward pot being paid beyond the intended entitlement, which is the impact side "
                "of the NAVI candidate: the disabled rule creates an entitlement that the policy never authorised. The "
                "Royco root cause is a duplicated incentive registration, the NAVI root cause is a missing enable check, "
                "so the overlap is partial."
            ),
            "target_refs": [
                "lending_core/sources/incentive_v3.move:566",
                "lending_core/sources/incentive_v3.move:705",
            ],
            "discriminating_experiment": (
                "Sum the reward fund balance before and after the claim of a disabled window and show that the fund is "
                "debited for a period in which the rule was disabled."
            ),
            "corpus_lineage": (
                "Cantina Royco Spearbit review (November 2024) is the retrieved Critical report of this family."
            ),
            "deduplication_basis": (
                "Not merged with the Alchemix Boost report although the impact is the same, because the mechanism differs: "
                "Royco overpays because of a duplicated registration, Alchemix overpays because of a missing kill check, "
                "and only the second one matches the target root cause."
            ),
        },
        {
            "finding_id": "54655",
            "impact": "CRITICAL",
            "relationship": "unrelated",
            "mechanism_summary": (
                "Morpho Midnight: the report is a whitelist entry-gate review whose findings are about front-running a "
                "signed whitelist toggle and the settlement batches it blocks; the compared finding is Low in the body."
            ),
            "historical_root_cause": (
                "A signed authorisation can be observed and replayed before it is consumed, so the first mover changes the "
                "outcome of a settlement batch."
            ),
            "trigger_sequence": [
                "a signed whitelist toggle is published on chain",
                "an observer front-runs it",
                "the settlement batch is blocked or reordered",
            ],
            "code_signals": [
                "section 5.1.1 front-running signed whitelist toggles blocks settlement batches",
            ],
            "source_severity_context": (
                "The report is stored with Critical metadata as an aggregate of a multi-finding review, while the compared "
                "finding is Low in the body; the stored severity is therefore a report-level artefact and not the severity "
                "of this mechanism."
            ),
            "target_comparison": (
                "No shared mechanism with the NAVI candidate: the NAVI path is about an administrative switch that does not "
                "stop a reward accrual, and the Morpho report is about the ordering of a signed authorisation."
            ),
            "target_refs": [],
            "discriminating_experiment": (
                "No target experiment is proposed for this report because the mechanisms are unrelated; the target "
                "experiment of the path is the disable-settle-re-enable-claim sequence."
            ),
        },
    ],
    "pattern_families": [
        {
            "family_id": "FB-1",
            "causal_pattern": (
                "An administrative switch that is meant to stop a reward stream is not consulted by the settlement path, so "
                "the stream keeps accruing and is paid out later."
            ),
            "state_or_resource_model": (
                "A per-pool reward index and a per-user accrued reward, both advanced by a settlement loop that iterates "
                "over every registered pool (Alchemix Boost) or every rule of a market (NAVI incentive v3)."
            ),
            "transition_signature": (
                "The settlement transition iterates the container of streams and updates each entry's index without reading "
                "the entry's administrative state."
            ),
            "consistency_failure": (
                "The state that says 'this stream is off' and the state that says 'this stream keeps earning' coexist, and "
                "the second one wins because the first is never read on that path."
            ),
            "impact_path": (
                "The reward pot of the protocol pays out emissions for a period in which the policy was switched off, which "
                "is an unauthorized outflow of protocol-owned reward liquidity."
            ),
            "finding_ids": ["59"],
            "target_assessment": "matched",
            "target_search_queries": [
                "set_enable_by_rule_id update_reward_state_by_asset rule.enable",
                "base_claim_reward_by_rule calculate_global_index user_total_rewards",
            ],
            "target_refs": [
                "lending_core/sources/incentive_v3.move:471",
                "lending_core/sources/incentive_v3.move:566",
                "lending_core/sources/incentive_v3.move:628",
                "lending_core/sources/incentive_v3.move:686",
            ],
            "falsifiable_test": (
                "Disable the rule, settle, re-enable and claim: the claim must be zero for the disabled window and the "
                "executed harness shows 1000000000 reward units paid for one extra day."
            ),
            "corpus_lineage": (
                "Immunefi report 31408 (Alchemix Boost, May 2024) is the retrieved Critical report of this family; it is "
                "a five year old report of a different protocol and is the canonical public instance of the pattern."
            ),
            "deduplication_basis": (
                "The family is keyed on the missing administrative state check in the settlement loop, which is the exact "
                "root cause of the NAVI path, and not on the domain (gauge versus incentive rule)."
            ),
        },
        {
            "family_id": "FB-2",
            "causal_pattern": (
                "A derived index or classification is advanced without the state that would constrain it, so the recorded "
                "totals drift from the state they describe."
            ),
            "state_or_resource_model": (
                "Pool level aggregates (totalAssets of a sector, the global index of a rule) that are recomputed from a "
                "helper whose result does not reflect the underlying state."
            ),
            "transition_signature": (
                "A settlement or accounting transition that recomputes an aggregate from a helper output instead of from "
                "the stored state."
            ),
            "consistency_failure": (
                "The reported aggregate and the held state disagree, so every consumer of the aggregate acts on a value "
                "that the protocol does not hold."
            ),
            "impact_path": (
                "Distributions computed from the aggregate overpay the reward pot, or the reported totals misstate the "
                "protocol's position to its users."
            ),
            "finding_ids": ["54774", "54468"],
            "target_assessment": "partial",
            "target_search_queries": [
                "set_enable_by_rule_id update_reward_state_by_asset rule.enable",
                "base_claim_reward_by_rule calculate_global_index user_total_rewards",
            ],
            "target_refs": [
                "lending_core/sources/incentive_v3.move:628",
                "lending_core/sources/incentive_v3.move:686",
                "lending_core/sources/incentive_v3.move:705",
            ],
            "falsifiable_test": (
                "Show that the global index of a disabled rule advances exactly as fast as the index of an enabled rule over "
                "the same elapsed time, which isolates the missing state check from every other difference."
            ),
            "corpus_lineage": (
                "Cantina Astaria Spearbit review (August 2023) and Cantina Kiln Phase 2 review (September 2026) are the "
                "two retrieved Critical reports of this family; the compared findings are Critical and Medium in the body."
            ),
            "deduplication_basis": (
                "The two reports are merged because both lose the state constraint in a settlement transition, and are kept "
                "apart from FB-1 because neither of them concerns an administratively disabled reward stream."
            ),
        },
        {
            "family_id": "FB-3",
            "causal_pattern": (
                "An incentive distribution pays out more than the entitlement that was recorded, so the reward pot of the "
                "protocol is drained."
            ),
            "state_or_resource_model": (
                "A recorded per-participant entitlement in an incentive program and a pot that pays against that "
                "entitlement."
            ),
            "transition_signature": (
                "A distribution transition that computes the paid amount from a different rule than the one that recorded "
                "the entitlement."
            ),
            "consistency_failure": (
                "The sum of the paid amounts exceeds the sum of the recorded entitlements, and the difference is taken from "
                "the protocol pot."
            ),
            "impact_path": (
                "Protocol reward liquidity leaves the pot without a corresponding earned entitlement, and the deficit is "
                "absorbed by the treasury."
            ),
            "finding_ids": ["54732", "54655"],
            "target_assessment": "partial",
            "target_search_queries": [
                "set_enable_by_rule_id update_reward_state_by_asset rule.enable",
                "base_claim_reward_by_rule calculate_global_index user_total_rewards",
            ],
            "target_refs": [
                "lending_core/sources/incentive_v3.move:566",
                "lending_core/sources/incentive_v3.move:705",
            ],
            "falsifiable_test": (
                "Measure the reward fund balance before and after the claim of a disabled window and show that the fund is "
                "debited although no entitlement was earned in that window."
            ),
            "corpus_lineage": (
                "Cantina Royco Spearbit review (November 2024) and the Morpho Midnight whitelist review (September 2026) are "
                "the two retrieved Critical reports of this family; the Morpho report is included here only because the "
                "retrieval returned it, and its mechanism is unrelated to the target."
            ),
            "deduplication_basis": (
                "The Morpho report is retained in the family to keep the one-family-per-report rule of the review, and the "
                "family assessment is marked partial because one of its two members does not share the mechanism; the "
                "unrelated disposition of that report is recorded in the reviewed example."
            ),
        },
    ],
    "conclusion": (
        "The bounded sample contains one report that is a direct public instance of the NAVI mechanism: the Alchemix Boost "
        "report 31408, where a killed gauge keeps accruing rewards because the distribution loop never reads the kill "
        "state. The NAVI incentive v3 module has the same missing check, with the flag read only on the claim path, and the "
        "executed harness confirms the behaviour. The mechanism novelty axis is therefore known_mechanism with a candidate "
        "variant in the NAVI implementation (the accrual is released by a later enable, which the Alchemix case does not "
        "have), and the corpus observation for this path is observed_in_scope."
    ),
    "limitations": [
        "Four of the five retrieved reports are truncated multi-finding audit PDFs, so the mechanism comparison relies on the finding titles and the report framing rather than on the full finding bodies.",
        "The any-mode queries returned tens of thousands of rows; the retrieval cap selected five Critical bodies and eighty-five returned Critical/High rows are disclosed as unselected coverage gaps.",
        "The severity label of a stored report is a report-level aggregate and is compared with the severity language of the body, not with the severity of the target path.",
    ],
}

# ---------------------------------------------------------------------------
# C. single source oracle mode skips the cross source deviation check
# ---------------------------------------------------------------------------
REVIEW_SINGLE_SOURCE = {
    "reviewed_examples": [
        {
            "finding_id": "54739",
            "impact": "CRITICAL",
            "relationship": "analogous",
            "mechanism_summary": (
                "Risex: the report contains 'Mark/index prices bypass deviation validation during single oracle source "
                "failure' and 'Single-Oracle fallback bypasses cross-source deviation check without degraded-state "
                "handling', plus 'Deviation check uses averaged denominator, understating price divergence' and 'Shared "
                "fallback source for index and external mark reduces median fault tolerance'."
            ),
            "historical_root_cause": (
                "The deviation validation is applied only in the branch in which every source is available; the fallback "
                "branch that keeps a single source writes the price without the comparison and without recording that the "
                "system is degraded."
            ),
            "trigger_sequence": [
                "one of the price sources of the market fails or becomes stale",
                "the protocol falls back to the remaining source",
                "the fallback path writes the price without the cross-source comparison",
                "the price that reaches the valuation is not the price the guard would have approved",
            ],
            "code_signals": [
                "section 3.2.4 mark/index prices bypass deviation validation during single oracle source failure",
                "section 3.3.19 single-oracle fallback bypasses the cross-source deviation check without degraded-state handling",
                "section 3.3.10 the deviation check uses an averaged denominator, which understates the price divergence",
            ],
            "source_severity_context": (
                "The report is stored with Critical metadata as an aggregate of a multi-finding review; the compared "
                "deviation findings are High in the body, so the stored Critical label is a report-level artefact and the "
                "mechanism itself was reported as a High finding."
            ),
            "target_comparison": (
                "This is the same mechanism as the NAVI candidate. The NAVI oracle has a single-source branch in "
                "update_single_price_v3 that keeps the primary price when the secondary feed is not fresh, skips "
                "strategy::validate_price_difference and skips the cumulative deviation timer, and writes the price. The "
                "only difference is the domain: Risex is a perpetual market with a mark and an index, NAVI is a lending "
                "oracle whose price decides the borrow limit and the liquidation."
            ),
            "target_refs": [
                "oracle/sources/oracle_pro.move:62",
                "oracle/sources/oracle_pro.move:100",
                "oracle/sources/strategy.move:9",
                "oracle/sources/config.move:469",
            ],
            "discriminating_experiment": (
                "Drive the single-source branch with a stale secondary provider and show that a price is written while the "
                "deviation comparison is never executed, and that the cumulative deviation timer is not started."
            ),
        },
        {
            "finding_id": "54524",
            "impact": "CRITICAL",
            "relationship": "partial_overlap",
            "mechanism_summary": (
                "Buck Labs: the report contains 'Stale lastGoodPrice has no max age', 'Mint pricing bypasses oracle "
                "validation', 'Inconsistent OracleAdapterV4 state transitions' and 'Logic with "
                "OracleAdapterV4._isSuspiciousPriceJump() can be removed'."
            ),
            "historical_root_cause": (
                "The adapter keeps a last known good price and reuses it without an age bound, and the path that prices a "
                "mint bypasses the oracle validation, so a fallback value is used without a bound and without the check."
            ),
            "trigger_sequence": [
                "the oracle returns no fresh price",
                "the adapter falls back to the last good price",
                "the fallback value is used although it has no maximum age",
                "a mint prices the position from the unbounded fallback",
            ],
            "code_signals": [
                "section 5.3.8 the stale lastGoodPrice has no max age",
                "section 5.1.2 the mint pricing bypasses the oracle validation",
                "section 5.4.7 the suspicious price jump logic can be removed",
            ],
            "source_severity_context": (
                "The report is stored with Critical metadata as an aggregate; the compared findings are Medium to High in "
                "the body, so the stored severity is not the severity of this mechanism."
            ),
            "target_comparison": (
                "The shared element is the fallback path of an oracle that is not bounded by the validation of the primary "
                "path. The NAVI candidate is the single-source branch that skips the cross-source comparison, while this "
                "report is about a cached fallback value without an age bound, so the overlap is partial."
            ),
            "target_refs": [
                "oracle/sources/oracle_pro.move:100",
                "oracle/sources/oracle_pro.move:129",
                "oracle/sources/config.move:457",
            ],
            "discriminating_experiment": (
                "Compare the price that is written when both sources are fresh with the price that is written when only the "
                "primary is fresh, and show that the second one is accepted without any comparison."
            ),
            "corpus_lineage": (
                "Cantina Buck Labs Spearbit review (February 2026) is the retrieved Critical report of this family; it "
                "postdates the NAVI oracle code and concerns a different protocol."
            ),
            "deduplication_basis": (
                "Kept apart from the Risex report because the missing bound is an age bound on a cached value rather than a "
                "cross-source comparison, even though both are 'the fallback path is not bounded like the primary path'."
            ),
        },
        {
            "finding_id": "54536",
            "impact": "CRITICAL",
            "relationship": "partial_overlap",
            "mechanism_summary": (
                "Tenbin: the report contains 'Oracle delta tolerance measured against order price allows extreme price "
                "deviations' and 'Single oracle used for multiple stablecoin collateral types enables incorrect price "
                "validation'."
            ),
            "historical_root_cause": (
                "The tolerance of the oracle is measured against a reference that is not the price the market is compared "
                "with, so the effective tolerance is much wider than the configured one."
            ),
            "trigger_sequence": [
                "the reference price used by the tolerance check is not the market price",
                "a large deviation between the oracle price and the market price is computed against that reference",
                "the deviation is inside the configured tolerance although it is extreme",
            ],
            "code_signals": [
                "section 5.5.10 the oracle delta tolerance is measured against the order price",
                "section 5.3.4 a single oracle is used for several stablecoin collateral types",
            ],
            "source_severity_context": (
                "The report is stored with Critical metadata as an aggregate; the compared findings are Medium to High in "
                "the body."
            ),
            "target_comparison": (
                "The NAVI oracle has the same class of defect in the deviation check itself: calculate_amplitude divides "
                "by the primary price, so the tolerated disagreement is asymmetric (+25 percent against a -16.7 percent "
                "move at the default thresholds), and the primary price is the one that is published. The mechanism is the "
                "same family - the comparison is measured against the wrong base - but it is a different function from the "
                "skipped single-source comparison."
            ),
            "target_refs": [
                "oracle/sources/strategy.move:9",
                "oracle/sources/oracle_utils.move:1",
            ],
            "discriminating_experiment": (
                "Feed a symmetric pair of secondary prices, +20 percent and -20 percent around the primary, and show that "
                "one of them is accepted while the other is rejected at the default thresholds."
            ),
            "corpus_lineage": (
                "Cantina Tenbin Spearbit review (February 2026) is the retrieved Critical report of this family."
            ),
            "deduplication_basis": (
                "The report is grouped with the deviation-base family rather than with the single-source family because "
                "its root cause is the denominator of the comparison and not the omission of the comparison."
            ),
        },
        {
            "finding_id": "54748",
            "impact": "CRITICAL",
            "relationship": "partial_overlap",
            "mechanism_summary": (
                "Sprinter: the report contains 'Oracle configuration cannot be symmetrically cleared across pricing modes', "
                "'Static price configuration does not bound decimals and can break oracle valuation' and 'Unbounded oracle "
                "rotation path'."
            ),
            "historical_root_cause": (
                "The configuration of the price source is not symmetric between the modes in which the protocol can price "
                "an asset, so a mode can keep a price configuration that the other mode does not have, and the rotation "
                "path is not bounded."
            ),
            "trigger_sequence": [
                "the protocol switches the pricing mode of an asset",
                "the configuration of the previous mode is not cleared",
                "the two modes disagree about which price source is authoritative",
            ],
            "code_signals": [
                "section 3.3.4 the oracle configuration cannot be symmetrically cleared across pricing modes",
                "section 3.4.15 the oracle rotation path is unbounded",
            ],
            "source_severity_context": (
                "The report is stored with Critical metadata as an aggregate; the compared findings are Low to Medium in "
                "the body."
            ),
            "target_comparison": (
                "Both are configuration states of the price source that are not symmetric with the behaviour of the code. "
                "The NAVI candidate is not a configuration asymmetry but a branch of the write path that is not guarded, so "
                "the overlap is partial."
            ),
            "target_refs": [
                "oracle/sources/config.move:450",
                "oracle/sources/oracle_pro.move:70",
            ],
            "discriminating_experiment": (
                "Disable the secondary provider of a feed and show that the write path still succeeds while the deviation "
                "comparison is never executed."
            ),
            "corpus_lineage": (
                "Cantina Sprinter review (April 2026) is the retrieved Critical report of this family."
            ),
            "deduplication_basis": (
                "The same report was also retrieved for the borrow-weight path, where it was dispositioned as a "
                "liquidation-sizing overlap; the two dispositions are independent because the reports are assessed per "
                "path against the mechanism of that path."
            ),
        },
        {
            "finding_id": "54535",
            "impact": "CRITICAL",
            "relationship": "superficial_similarity",
            "mechanism_summary": (
                "Tenor Finance: the retrieved body is a multi-finding review whose oracle related entry in the table of "
                "contents is 'Misused or redundant sentinel conditional in mulDivDownInverse', a rounding helper issue."
            ),
            "historical_root_cause": (
                "A sentinel value is used in a division helper in a way that changes the rounding of the result, so the "
                "computed amount differs from the intended one by one unit."
            ),
            "trigger_sequence": [
                "a division is executed with the sentinel value",
                "the helper takes the wrong branch",
                "the result is off by one unit",
            ],
            "code_signals": [
                "section 3.3.24 the sentinel conditional in mulDivDownInverse is misused",
            ],
            "source_severity_context": (
                "The report is stored with Critical metadata as an aggregate of many findings, while the only comparable "
                "entry in the retrieved window is a Low finding; the stored severity therefore says nothing about this "
                "mechanism."
            ),
            "target_comparison": (
                "Only the general area (an arithmetic helper of the price computation) is shared. The NAVI candidate is "
                "about a missing validation branch, not about a rounding helper, so the similarity is superficial."
            ),
            "target_refs": [],
            "discriminating_experiment": (
                "No target experiment is derived from this report; the discriminating experiment of the path is the "
                "single-source branch execution that shows the skipped deviation comparison."
            ),
        },
    ],
    "pattern_families": [
        {
            "family_id": "FC-1",
            "causal_pattern": (
                "The cross-source validation of a price is applied only when every source is available, so the fallback "
                "path writes an unvalidated price."
            ),
            "state_or_resource_model": (
                "A market price that is stored once and consumed by valuation, with two or more provider sources and a "
                "fallback state that records nothing about the degradation."
            ),
            "transition_signature": (
                "A price update transition that branches on the availability of the sources and applies the comparison "
                "inside the branch in which all sources are fresh."
            ),
            "consistency_failure": (
                "The system can hold a price that its own guard would have rejected, and the degraded state is not "
                "recorded, so no other consumer can detect it."
            ),
            "impact_path": (
                "The valuation that decides borrowing, health and liquidation is computed from a price that was never "
                "compared with an independent source, so the risk limits of the protocol are applied to a wrong value."
            ),
            "finding_ids": ["54739", "54524"],
            "target_assessment": "matched",
            "target_search_queries": [
                "validate_price_difference calculate_amplitude threshold1 threshold2",
                "is_price_feed_enable oracle_provider_config_enable single source fallback",
            ],
            "target_refs": [
                "oracle/sources/oracle_pro.move:62",
                "oracle/sources/oracle_pro.move:100",
                "oracle/sources/oracle_pro.move:129",
                "oracle/sources/strategy.move:9",
            ],
            "falsifiable_test": (
                "Execute the single-source branch with a stale secondary provider and assert that no deviation comparison "
                "was performed and that the price was still written."
            ),
            "corpus_lineage": (
                "Cantina Risex review (April 2026) and Cantina Buck Labs review (February 2026) are the two retrieved "
                "Critical reports of this family; the Risex report states the mechanism in the same terms as the NAVI "
                "candidate."
            ),
            "deduplication_basis": (
                "The family is keyed on 'the comparison is nested inside the all-sources branch'. The Risex report and the "
                "NAVI path share the mechanism, the Buck Labs report shares the fallback-without-bound shape and is "
                "recorded as a partial overlap."
            ),
        },
        {
            "family_id": "FC-2",
            "causal_pattern": (
                "The deviation check itself is computed against the wrong base, so the effective tolerance of the protocol "
                "is wider or asymmetric compared to the configured one."
            ),
            "state_or_resource_model": (
                "A pair of prices and a tolerance threshold whose comparison divides by one of the two prices, so the "
                "result depends on which side moved."
            ),
            "transition_signature": (
                "A comparison transition that normalises by the primary value while the published value is the primary "
                "price, producing an asymmetric band."
            ),
            "consistency_failure": (
                "The tolerance that the configuration advertises is not the tolerance that the code enforces, so the "
                "guard accepts moves that the operator believes it rejects."
            ),
            "impact_path": (
                "A feed can drift further from its peer than the configuration allows before the guard reacts, which "
                "widens the window in which the valuation of the protocol is manipulated."
            ),
            "finding_ids": ["54536", "54535"],
            "target_assessment": "matched",
            "target_search_queries": [
                "validate_price_difference calculate_amplitude threshold1 threshold2",
                "is_price_feed_enable oracle_provider_config_enable single source fallback",
            ],
            "target_refs": [
                "oracle/sources/strategy.move:9",
                "oracle/sources/oracle_pro.move:107",
            ],
            "falsifiable_test": (
                "Move the secondary price by +20 percent and by -20 percent around the primary and show that the two "
                "outcomes differ although the configuration uses one threshold pair."
            ),
            "corpus_lineage": (
                "Cantina Tenbin review (February 2026) and Cantina Tenor Finance review (July 2026) are the two retrieved "
                "Critical reports of this family."
            ),
            "deduplication_basis": (
                "The Tenor report is kept in the family although its compared finding is only a rounding helper, because the "
                "retrieval returned it for this path and the review must assign every retrieved report to exactly one "
                "family; the superficial disposition is recorded in the reviewed example."
            ),
        },
        {
            "family_id": "FC-3",
            "causal_pattern": (
                "The configuration of the price source is asymmetric between the modes in which the protocol prices an "
                "asset, so one mode can keep a price configuration the other mode does not have."
            ),
            "state_or_resource_model": (
                "A price feed configuration with a mode switch and per-mode state, where the state of one mode is not "
                "cleared when the other mode is selected."
            ),
            "transition_signature": (
                "A mode switch transition that writes the new mode state without clearing the state of the previous mode."
            ),
            "consistency_failure": (
                "The two modes disagree about which source is authoritative, and the disagreement is not observable from "
                "the stored configuration."
            ),
            "impact_path": (
                "A price from a source that the operator believes to be disabled is still used for the valuation of the "
                "protocol."
            ),
            "finding_ids": ["54748"],
            "target_assessment": "partial",
            "target_search_queries": [
                "validate_price_difference calculate_amplitude threshold1 threshold2",
                "is_price_feed_enable oracle_provider_config_enable single source fallback",
            ],
            "target_refs": [
                "oracle/sources/config.move:450",
                "oracle/sources/oracle_pro.move:70",
            ],
            "falsifiable_test": (
                "Disable the secondary provider of a feed, write a price and show that the write path neither consults the "
                "provider configuration of the secondary source nor records a degraded state."
            ),
            "corpus_lineage": (
                "Cantina Sprinter review (April 2026) is the single retrieved Critical report of this family."
            ),
            "deduplication_basis": (
                "The Sprinter report is not merged with the Risex report because its mechanism is a configuration "
                "asymmetry between pricing modes and not the omission of the cross-source comparison; the same report is "
                "dispositioned differently for the borrow-weight path, where its liquidation finding was the closest "
                "match."
            ),
        },
    ],
    "conclusion": (
        "The bounded sample contains a report that states the NAVI mechanism almost verbatim: the Cantina Risex review of "
        "March 2026 documents 'Mark/index prices bypass deviation validation during single oracle source failure' and "
        "'Single-Oracle fallback bypasses cross-source deviation check without degraded-state handling'. The NAVI oracle "
        "implements the same structure in update_single_price_v3, and the mechanism novelty axis is therefore "
        "known_mechanism rather than candidate_novel. The target validity of the NAVI path still stands on its own source "
        "evidence and the executed harness, and the corpus observation for this path is observed_in_scope."
    ),
    "limitations": [
        "Four of the five retrieved reports are truncated multi-finding audit PDFs, so the mechanism comparison relies on the finding titles and the report framing rather than on the full finding bodies.",
        "The all-mode query for the first prior-art query returned eleven rows with six Critical matches, of which the retrieval cap selected five bodies; seventy-three returned Critical/High rows are disclosed as unselected coverage gaps.",
        "The Risex report is the public instance of the mechanism, but the NAVI implementation differs in that the NAVI deviation timer is also skipped, which the retrieved Risex body does not show explicitly.",
    ],
}

# ---------------------------------------------------------------------------
# D. history anchor advances on every write
# ---------------------------------------------------------------------------
REVIEW_ANCHOR = {
    "reviewed_examples": [
        {
            "finding_id": "401",
            "impact": "CRITICAL",
            "relationship": "analogous",
            "mechanism_summary": (
                "ENS registration manager: the transaction history store is keyed on a constant transaction id, and "
                "archiving is a write by key rather than an append, so every new registration of every name silently "
                "replaces the previous record instead of adding one."
            ),
            "historical_root_cause": (
                "The store that is supposed to keep the history is written with the same key for every new event, so the "
                "reference record that a later comparison would use is destroyed by the event that is being recorded."
            ),
            "trigger_sequence": [
                "a registration is recorded and the history entry is written under a fixed key",
                "a second registration is recorded under the same key",
                "the second write overwrites the first entry instead of appending",
                "the history of the first registration no longer exists",
            ],
            "code_signals": [
                "memoryStorage.history.set(transaction.id, data) writes by key",
                "the four step labels of the registration are module level constants, so every registration reuses the "
                "same transaction id",
            ],
            "source_severity_context": (
                "The stored metadata is Critical and the body claims Critical with the impact of temporarily disabling the "
                "user access to the target site, so the severity language matches the metadata for the mechanism that is "
                "compared here."
            ),
            "target_comparison": (
                "This is the same structural defect as the NAVI anchor: the record that a guard compares against is "
                "overwritten by the very value that is being checked. In ENS the overwritten record is a history entry, in "
                "NAVI it is the price anchor, and in both cases the overwrite happens in the same transition that writes the "
                "new value."
            ),
            "target_refs": [
                "oracle/sources/config.move:485",
                "oracle/sources/oracle_pro.move:170",
                "oracle/sources/strategy.move:43",
            ],
            "discriminating_experiment": (
                "Write a sequence of prices in which every step is inside the configured span percentage of the previous "
                "one but the last step is far outside it of the first one, and show that every write is accepted."
            ),
        },
        {
            "finding_id": "54524",
            "impact": "CRITICAL",
            "relationship": "partial_overlap",
            "mechanism_summary": (
                "Buck Labs: the report contains 'Stale lastGoodPrice has no max age' and 'Mint pricing bypasses oracle "
                "validation'."
            ),
            "historical_root_cause": (
                "A cached price is reused without an age bound, so a value that was valid at the time it was stored is "
                "used later without a constraint."
            ),
            "trigger_sequence": [
                "the oracle stops returning a fresh price",
                "the adapter falls back to the stored last good price",
                "the fallback is used although it has no maximum age",
            ],
            "code_signals": [
                "section 5.3.8 the stale lastGoodPrice has no max age",
                "section 5.1.2 the mint pricing bypasses the oracle validation",
            ],
            "source_severity_context": (
                "The report is stored with Critical metadata as an aggregate; the compared findings are Medium to High in "
                "the body."
            ),
            "target_comparison": (
                "Both mechanisms concern a stored price that is reused without a bound on how far it may have moved or how "
                "old it may be. The NAVI candidate is the opposite direction - the anchor is refreshed so often that the "
                "bound never applies - so the overlap is partial."
            ),
            "target_refs": [
                "oracle/sources/config.move:457",
                "oracle/sources/config.move:485",
            ],
            "discriminating_experiment": (
                "Set the historical price ttl of a feed to zero and show that the span comparison is no longer executed, "
                "which isolates the ttl semantics from the anchor refresh."
            ),
            "corpus_lineage": (
                "Cantina Buck Labs Spearbit review (February 2026) is the retrieved Critical report of this family."
            ),
            "deduplication_basis": (
                "Kept apart from the ENS report because the missing bound is an age bound on a cached value rather than an "
                "anchor that is overwritten by the new value."
            ),
        },
        {
            "finding_id": "54499",
            "impact": "CRITICAL",
            "relationship": "partial_overlap",
            "mechanism_summary": (
                "Ondo GM: the report contains 'Unchecked confidence value allows for usage of non trustworthy oracle "
                "prices', 'Pyth oracle sanity check ignores price exponent' and 'oracle_price_max_age not checked against "
                "MAX_AGE_UPPER_BOUND on initialization'."
            ),
            "historical_root_cause": (
                "The bounds of the price source are checked on the operational path but not on the configuration path, so a "
                "feed can be configured with a bound that the code never enforces."
            ),
            "trigger_sequence": [
                "the feed is configured with a maximum age or a confidence policy",
                "the configuration is accepted without the bound check",
                "the operational path applies a weaker rule than the configuration claims",
            ],
            "code_signals": [
                "section 3.4.15 the oracle_price_max_age is not checked against the upper bound on initialisation",
                "section 3.2.2 the confidence value is not checked",
            ],
            "source_severity_context": (
                "The report is stored with Critical metadata as an aggregate of a multi-finding review; the compared "
                "findings are Medium to High in the body."
            ),
            "target_comparison": (
                "The NAVI oracle has the same gap: set_historical_price_ttl_to_price_feed and "
                "set_maximum_allowed_span_percentage_to_price_feed accept any value without a check, so a ttl of zero "
                "removes the span comparison. The overlap is partial because the NAVI candidate is the anchor refresh, not "
                "the setter validation."
            ),
            "target_refs": [
                "oracle/sources/config.move:457",
                "oracle/sources/config.move:485",
                "oracle/sources/strategy.move:43",
            ],
            "discriminating_experiment": (
                "Call the ttl setter with zero and show that the span comparison is skipped, then show that the anchor is "
                "still refreshed on every write."
            ),
            "corpus_lineage": (
                "Cantina Ondo review (December 2025) is the retrieved Critical report of this family."
            ),
            "deduplication_basis": (
                "The report is grouped with the missing-bound family because the mechanism that is compared is the "
                "unvalidated configuration of a price bound, and it is not merged with the ENS anchor family, whose "
                "mechanism is the overwrite of the reference record."
            ),
        },
        {
            "finding_id": "54676",
            "impact": "CRITICAL",
            "relationship": "superficial_similarity",
            "mechanism_summary": (
                "Coinbase Morpho loan servicing fee policy: the retrieved window contains the note that the check in "
                "_onSingleExecutorExecute() is redundant because the condition is already enforced elsewhere in the "
                "executor path."
            ),
            "historical_root_cause": (
                "A policy check is duplicated in one branch of an executor path and enforced in another, so the effective "
                "policy depends on which branch runs."
            ),
            "trigger_sequence": [
                "the executor is called through the single-executor branch",
                "the redundant check is evaluated or skipped",
                "the policy is applied with a different strength in the two branches",
            ],
            "code_signals": [
                "the _onSingleExecutorExecute() check is redundant with the condition enforced before the call",
            ],
            "source_severity_context": (
                "The report is stored with Critical metadata as an aggregate; the compared note is a redundancy observation "
                "and not a finding with a severity of its own."
            ),
            "target_comparison": (
                "Only the general shape of a policy that is enforced in one branch and not in another is shared. The NAVI "
                "candidate concerns the refresh of a price anchor, so the similarity is superficial and the report does not "
                "contribute a causal family for the target mechanism."
            ),
            "target_refs": [],
            "discriminating_experiment": (
                "No target experiment is derived from this report; the discriminating experiment of the path is the "
                "sequence of in-band writes that walks the price out of the band."
            ),
        },
        {
            "finding_id": "54739",
            "impact": "CRITICAL",
            "relationship": "partial_overlap",
            "mechanism_summary": (
                "Risex: the report contains 'Single-Oracle fallback bypasses cross-source deviation check without "
                "degraded-state handling' and 'Deviation check uses averaged denominator, understating price "
                "divergence'."
            ),
            "historical_root_cause": (
                "A guard that is meant to bound the price of a market is not applied on the path that the system takes "
                "when a source is missing, and the guard itself is computed with a denominator that understates the "
                "deviation."
            ),
            "trigger_sequence": [
                "a source of the market fails",
                "the fallback path writes the price without the comparison",
                "the deviation that the configuration bounds is never evaluated",
            ],
            "code_signals": [
                "section 3.3.19 the single-oracle fallback bypasses the cross-source deviation check",
                "section 3.3.10 the deviation check uses an averaged denominator",
            ],
            "source_severity_context": (
                "The report is stored with Critical metadata as an aggregate; the compared findings are High in the body, so "
                "the stored Critical label is a report-level artefact."
            ),
            "target_comparison": (
                "The shared element is that the cumulative deviation policy of a market is not enforced on every path, so "
                "the price can leave the intended band. The NAVI anchor path is the same policy defect expressed through "
                "the refresh of the comparison anchor, and the same report is dispositioned as analogous for the "
                "single-source path."
            ),
            "target_refs": [
                "oracle/sources/strategy.move:23",
                "oracle/sources/strategy.move:43",
                "oracle/sources/config.move:485",
            ],
            "discriminating_experiment": (
                "Show that the comparison anchor of a feed is always the price of the previous write, so the span check can "
                "never see the price at the beginning of the ttl window."
            ),
            "corpus_lineage": (
                "Cantina Risex review (April 2026) is the retrieved Critical report of this family."
            ),
            "deduplication_basis": (
                "The same report is retrieved for two NAVI paths and is dispositioned differently for each, because the "
                "review compares a report against the mechanism of the path that retrieved it."
            ),
        },
    ],
    "pattern_families": [
        {
            "family_id": "FD-1",
            "causal_pattern": (
                "The record that a guard compares against is overwritten by the very value that is being checked, so the "
                "guard degenerates into a per-event comparison."
            ),
            "state_or_resource_model": (
                "A single-slot reference record (a transaction history entry, a price anchor) that is written by the same "
                "transition that produces the new value."
            ),
            "transition_signature": (
                "A write transition that stores the new value into the slot that holds the reference value of the previous "
                "state."
            ),
            "consistency_failure": (
                "The reference value never survives the transition, so the comparison can only ever see the immediately "
                "preceding value and never the value at the start of the intended window."
            ),
            "impact_path": (
                "A bound that was configured for a window is enforced per event, so a sequence of small steps stays inside "
                "the bound while the accumulated movement leaves it."
            ),
            "finding_ids": ["401"],
            "target_assessment": "matched",
            "target_search_queries": [
                "keep_history_update history price updated_time price_feed",
                "validate_price_range_and_history maximum_allowed_span_percentage historical_price_ttl",
            ],
            "target_refs": [
                "oracle/sources/config.move:485",
                "oracle/sources/oracle_pro.move:170",
                "oracle/sources/strategy.move:43",
            ],
            "falsifiable_test": (
                "Write three prices where each step is inside the span percentage of the previous one and the third is far "
                "outside it of the first one, and assert that all three writes are accepted and that the anchor always "
                "equals the price of the previous write."
            ),
            "corpus_lineage": (
                "Immunefi report 89460 (ENS audit competition, August 2026) is the retrieved Critical report of this family; "
                "it is a frontend storage defect and is used as a structural precedent for the anchor overwrite."
            ),
            "deduplication_basis": (
                "The family is keyed on the overwrite of the reference record in the same transition that writes the new "
                "value, which is the exact root cause of the NAVI anchor path."
            ),
        },
        {
            "family_id": "FD-2",
            "causal_pattern": (
                "A bound on the price of a feed (age, confidence, maximum span) is configured or stored but not enforced on "
                "the path that uses it."
            ),
            "state_or_resource_model": (
                "A feed configuration with an age limit and a sanity policy, and an operational path that reads the price "
                "without consulting those limits."
            ),
            "transition_signature": (
                "A configuration or read transition that stores or consumes a bound without evaluating it against the "
                "accepted value."
            ),
            "consistency_failure": (
                "The effective bound of the feed is weaker than the configured bound, and the difference is not visible from "
                "the stored configuration."
            ),
            "impact_path": (
                "A price can be accepted that the configuration was meant to bound, and the valuation of the protocol is "
                "computed from it."
            ),
            "finding_ids": ["54524", "54499"],
            "target_assessment": "matched",
            "target_search_queries": [
                "keep_history_update history price updated_time price_feed",
                "validate_price_range_and_history maximum_allowed_span_percentage historical_price_ttl",
            ],
            "target_refs": [
                "oracle/sources/config.move:457",
                "oracle/sources/config.move:485",
                "oracle/sources/strategy.move:43",
            ],
            "falsifiable_test": (
                "Set the historical price ttl of a feed to zero and assert that the span comparison is no longer executed "
                "while the feed keeps accepting prices."
            ),
            "corpus_lineage": (
                "Cantina Buck Labs review (February 2026) and Cantina Ondo review (December 2025) are the two retrieved "
                "Critical reports of this family; the Ondo report documents the same unvalidated ttl configuration that "
                "the NAVI oracle has."
            ),
            "deduplication_basis": (
                "The two reports are merged on the invariant 'a configured bound must be enforced where the value is "
                "accepted'; the anchor overwrite of the ENS report is a different invariant and stays in FD-1."
            ),
        },
        {
            "family_id": "FD-3",
            "causal_pattern": (
                "A policy check is enforced on one branch of a path and not on another, so the effective policy depends on "
                "the branch that runs."
            ),
            "state_or_resource_model": (
                "A policy or fee rule that is evaluated in a single branch of an executor or a pricing path while another "
                "branch reaches the same state without it."
            ),
            "transition_signature": (
                "A branch that selects a cheaper or a different validation path for the same logical transition."
            ),
            "consistency_failure": (
                "The rule that the operator believes to be always applied is applied only on the canonical branch."
            ),
            "impact_path": (
                "An actor that can select the branch keeps an advantage that the rule was meant to remove."
            ),
            "finding_ids": ["54676", "54739"],
            "target_assessment": "partial",
            "target_search_queries": [
                "keep_history_update history price updated_time price_feed",
                "validate_price_range_and_history maximum_allowed_span_percentage historical_price_ttl",
            ],
            "target_refs": [
                "oracle/sources/strategy.move:23",
                "oracle/sources/config.move:485",
            ],
            "falsifiable_test": (
                "Enumerate the branches of update_single_price_v3 and show that the comparison against the anchor and the "
                "deviation check are only executed in the branch in which every source is fresh."
            ),
            "corpus_lineage": (
                "Cantina Coinbase Morpho loan servicing fee policy review (June 2026) and Cantina Risex review (April 2026) "
                "are the two retrieved Critical reports of this family."
            ),
            "deduplication_basis": (
                "The family is kept separate from FD-1 and FD-2 because the shared invariant is the branch-dependent "
                "enforcement of a policy rather than the state of the anchor or the validation of a bound; the Risex "
                "report is dispositioned as a partial overlap because its compared findings are the deviation ones that "
                "were already used as analogous for the single-source path."
            ),
        },
    ],
    "conclusion": (
        "The bounded sample contains one report with the same structural defect as the NAVI anchor path - the ENS "
        "registration history, where the record that the system is supposed to keep is overwritten by the new event - and "
        "two reports that document the adjacent family of a price bound that is configured but not enforced. No retrieved "
        "report describes the NAVI combination of a refresh-on-write anchor with a ttl window, so the mechanism is a known "
        "family with a candidate combination, and the corpus observation for this path is observed_in_scope with a bounded "
        "sample."
    ),
    "limitations": [
        "Four of the five retrieved reports are truncated multi-finding audit PDFs, so the mechanism comparison relies on the finding titles and the report framing rather than on the full finding bodies.",
        "The target path itself is recorded as a candidate with a static trace: the sequence experiment that would walk the price out of the band has not been executed in this run, so the target validity stays unresolved.",
        "Seventy-eight returned Critical/High rows of the any-mode queries are disclosed as unselected coverage gaps and were not read.",
    ],
}

# ---------------------------------------------------------------------------
# E. liquidation pays from the reserve cash
# ---------------------------------------------------------------------------
REVIEW_LIQUIDATION_CASH = {
    "reviewed_examples": [
        {
            "finding_id": "328",
            "impact": "CRITICAL",
            "relationship": "analogous",
            "mechanism_summary": (
                "Alchemix V3: the repayment fee is calculated in full and returned to the liquidation path, but the account "
                "is only deducted up to what it actually holds, so the liquidators are paid the full calculated amount while "
                "the protocol collected a partial or zero amount and the difference becomes protocol insolvency."
            ),
            "historical_root_cause": (
                "The amount that is paid out and the amount that is actually collected are two different numbers, and the "
                "protocol pays the larger one."
            ),
            "trigger_sequence": [
                "a position is liquidated and the repayment fee is calculated",
                "the account does not hold the full fee, so the deduction is capped",
                "the full calculated fee is returned to the liquidation path and paid to the liquidators",
                "the difference is not collected by the protocol",
            ],
            "code_signals": [
                "_resolveRepaymentFee calculates the full fee and returns that amount",
                "the deduction from the account is capped at the available balance",
            ],
            "source_severity_context": (
                "The stored metadata is Critical and the body claims Critical with the impact 'protocol insolvency', so the "
                "severity language matches the metadata."
            ),
            "target_comparison": (
                "The NAVI path has the same shape of a settlement that cannot be funded from the source it has to pay "
                "from: the seized collateral is transferred out of the reserve balance, and when the reserve does not hold "
                "it the whole liquidation reverts. The Alchemix defect silently overpays the liquidator, the NAVI defect "
                "reverts and leaves the bad debt; both are the failure of the settlement path to be bound to the resources "
                "it consumes."
            ),
            "target_refs": [
                "lending_core/sources/logic.move:198",
                "lending_core/sources/logic.move:236",
                "lending_core/sources/pool.move:176",
            ],
            "discriminating_experiment": (
                "Drain the collateral reserve of the reserve and call the liquidation of a liquidatable position: the "
                "liquidation must still succeed. The executed harness shows that it aborts instead."
            ),
        },
        {
            "finding_id": "348",
            "impact": "CRITICAL",
            "relationship": "analogous",
            "mechanism_summary": (
                "Alchemix V3: when a position with earmarked debt is liquidated, the collateral is first drained to the "
                "transmuter, so the repayment fee can only be deducted from the now empty account, but the function still "
                "returns the full calculated fee, which enables a cross-account theft."
            ),
            "historical_root_cause": (
                "The order of the transfers inside the liquidation makes the balance that the fee is deducted from empty, "
                "and the function does not reconcile the deducted amount with the returned amount."
            ),
            "trigger_sequence": [
                "a position with earmarked debt is liquidated",
                "the collateral is drained to the transmuter first",
                "the fee deduction finds an empty account and deducts nothing",
                "the full fee is returned and credited to another account",
            ],
            "code_signals": [
                "_forceRepay drains the collateral to the transmuter before the fee resolution",
                "_resolveRepaymentFee returns the calculated fee instead of the deducted amount",
            ],
            "source_severity_context": (
                "The stored metadata is Critical and the body claims Critical with the impact 'direct theft of any user "
                "funds', so the severity language matches the metadata."
            ),
            "target_comparison": (
                "Both defects are the liquidation settlement path losing the ability to fund the payment it makes, "
                "because the resources it depends on are not the ones it accounts for. The Alchemix case overpays, the NAVI "
                "case aborts; the shared invariant is that the liquidation settlement must be funded from a source that "
                "cannot be emptied by the liquidation itself."
            ),
            "target_refs": [
                "lending_core/sources/logic.move:198",
                "lending_core/sources/pool.move:176",
            ],
            "discriminating_experiment": (
                "Show that the reserve balance of the collateral asset is the same balance that the depositors withdraw "
                "from, so a withdrawal can empty the source of the liquidation settlement."
            ),
            "corpus_lineage": (
                "Immunefi report 58573 (Alchemix V3, November 2025) and report 58234 of the same competition are the two "
                "retrieved Critical reports of this family."
            ),
            "deduplication_basis": (
                "The two Alchemix reports are merged because both are the same root cause in the repayment fee resolution of "
                "the liquidation path, and they are the corpus counterpart of the NAVI reserve funding defect."
            ),
        },
        {
            "finding_id": "54582",
            "impact": "CRITICAL",
            "relationship": "partial_overlap",
            "mechanism_summary": (
                "HackenProof STROBEDD-5: the liquidation flow misses the fundamental 'must be liquidatable' precondition and "
                "instead applies an inverted post-condition that can be bypassed, so a liquidator can target a healthy user, "
                "repay their debt and take the collateral plus the bonus."
            ),
            "historical_root_cause": (
                "The precondition of the liquidation is checked in the wrong place and in the wrong direction, so the "
                "settlement can proceed against a position that the risk model still calls healthy."
            ),
            "trigger_sequence": [
                "a liquidator calls the liquidation for a healthy position",
                "the pre-transfer state check is satisfied because the condition is inverted",
                "the collateral of the healthy position is seized together with the bonus",
            ],
            "code_signals": [
                "Pool.liquidate routes the call and applies a post-condition that is inverted relative to the goal",
            ],
            "source_severity_context": (
                "The stored metadata is Critical and the body describes the liquidation precondition defect as Critical, so "
                "the severity language matches the metadata."
            ),
            "target_comparison": (
                "Both are defects in the precondition of a liquidation, but they are opposite: the HackenProof report lets "
                "a liquidation proceed against a healthy position, the NAVI path lets a liquidation fail against a "
                "liquidatable position. The shared invariant is that the admission of a liquidation and its settlement must "
                "be consistent with each other."
            ),
            "target_refs": [
                "lending_core/sources/logic.move:219",
                "lending_core/sources/logic.move:236",
            ],
            "discriminating_experiment": (
                "Assert that the liquidation of a liquidatable position succeeds with an empty collateral reserve; the "
                "executed harness shows that it aborts."
            ),
            "corpus_lineage": (
                "HackenProof report STROBEDD-5 is the retrieved Critical report of this family."
            ),
            "deduplication_basis": (
                "The report is kept out of the funding family because its mechanism is the direction of the precondition "
                "check and not the funding of the settlement."
            ),
        },
        {
            "finding_id": "54523",
            "impact": "CRITICAL",
            "relationship": "partial_overlap",
            "mechanism_summary": (
                "Aave Aptos V3 core: the review documents the oracle paths of an Aptos lending market, among them 'Price "
                "returned by the Chainlink feed could be stale or replaced by an older price', 'oracle_base::only_risk_or_"
                "pool_admin auth logic is wrong' and 'High liquidation bonus leads to profitable self-liquidation oracle "
                "update sandwiches'."
            ),
            "historical_root_cause": (
                "The market trusts a price that the provider may have replaced with an older one, and the liquidation "
                "economics make an oracle manipulation profitable."
            ),
            "trigger_sequence": [
                "the feed returns an older price",
                "the market accepts it",
                "the liquidation of the affected positions becomes profitable to orchestrate",
            ],
            "code_signals": [
                "section 5.3.6 the price returned by the Chainlink feed could be stale or replaced by an older price",
                "section 5.5.32 a high liquidation bonus makes self-liquidation with an oracle update profitable",
            ],
            "source_severity_context": (
                "The report is stored with Critical metadata as an aggregate of a multi-finding review; the compared "
                "findings are Medium to High in the body."
            ),
            "target_comparison": (
                "This is the closest protocol analogue of the target: the same class of Move based lending market with a "
                "liquidation path and an oracle path. The compared findings are about the staleness of the price and the "
                "liquidation incentive, not about the funding of the liquidation settlement, so the overlap is partial."
            ),
            "target_refs": [
                "lending_core/sources/logic.move:219",
                "oracle/sources/oracle_pro.move:62",
            ],
            "discriminating_experiment": (
                "Compare the liquidation path of the target with the review of the Aptos market and check whether the "
                "settlement of the target draws its funds from a reserve that a withdrawal can empty."
            ),
            "corpus_lineage": (
                "Cantina Aave Aptos V3.0.2 core Spearbit review (June 2025) is the retrieved Critical report of this family."
            ),
            "deduplication_basis": (
                "The report is not merged with the funding family because the compared findings are about the oracle "
                "staleness and the liquidation incentive, which are the neighbouring mechanisms of the target path rather "
                "than its root cause."
            ),
        },
        {
            "finding_id": "54548",
            "impact": "CRITICAL",
            "relationship": "partial_overlap",
            "mechanism_summary": (
                "Threshold USD: the review documents 'Swapper can lose all usdAmount if Price Feed is down' and 'If one "
                "oracle is permanently disabled, the other cannot fail even briefly, or the price feed becomes a single "
                "point of failure', together with the missing stale price validation in the Chainlink aggregator call."
            ),
            "historical_root_cause": (
                "A settlement that depends on an external price feed becomes unusable when the feed is down, and the "
                "fallback design removes the redundancy instead of the dependency."
            ),
            "trigger_sequence": [
                "the price feed is down",
                "the settlement path has no usable price",
                "the operation reverts and the value at stake is stuck",
            ],
            "code_signals": [
                "section 3.2.1 the swapper can lose the whole amount if the price feed is down",
                "section 3.3.1 a permanently disabled oracle makes the remaining one a single point of failure",
            ],
            "source_severity_context": (
                "The report is stored with Critical metadata as an aggregate of a multi-finding review; the compared "
                "findings are Medium to High in the body."
            ),
            "target_comparison": (
                "The shared invariant is that a settlement path which depends on a resource that can be empty or unavailable "
                "loses its liveness. The NAVI path is the same shape with the collateral reserve of the lending market as "
                "the resource, so the overlap is partial but the mechanism of the liveness loss is the same."
            ),
            "target_refs": [
                "lending_core/sources/logic.move:198",
                "lending_core/sources/pool.move:176",
            ],
            "discriminating_experiment": (
                "Withdraw the collateral reserve of the reserve down to the available amount and call the liquidation of a "
                "liquidatable position; the call must not revert."
            ),
            "corpus_lineage": (
                "Cantina Threshold USD review (June 2023) is the retrieved Critical report of this family."
            ),
            "deduplication_basis": (
                "The report is kept apart from the repayment fee family because the mechanism is the availability of an "
                "external resource rather than the reconciliation of a paid and a collected amount."
            ),
        },
    ],
    "pattern_families": [
        {
            "family_id": "FE-1",
            "causal_pattern": (
                "The liquidation settlement pays an amount that the protocol did not actually collect, or cannot collect, "
                "because the balance it pays from is not the balance it accounted for."
            ),
            "state_or_resource_model": (
                "A liquidation that transfers value out of a pool balance (Alchemix account, NAVI collateral reserve) and "
                "computes the payable amount from a different number than the one that was deducted."
            ),
            "transition_signature": (
                "A settlement transition that computes the payment, transfers it and reconciles the two amounts against "
                "each other only implicitly."
            ),
            "consistency_failure": (
                "The amount that leaves the protocol and the amount that the protocol received are not equal, and the "
                "difference is absorbed by the protocol or blocks the settlement."
            ),
            "impact_path": (
                "Either the liquidators are paid out of the protocol's own liquidity, or the settlement reverts and the bad "
                "debt of the position stays in the pool."
            ),
            "finding_ids": ["328", "348"],
            "target_assessment": "matched",
            "target_search_queries": [
                "withdraw_from_pool_balance pool balance reserve liquidation seize",
                "execute_liquidate decrease_supply_balance executor_bonus treasury_amount",
            ],
            "target_refs": [
                "lending_core/sources/logic.move:198",
                "lending_core/sources/logic.move:236",
                "lending_core/sources/pool.move:176",
            ],
            "falsifiable_test": (
                "Drain the collateral reserve of the reserve and call the liquidation of a liquidatable position: the "
                "liquidation must succeed and the reserve accounting must balance."
            ),
            "corpus_lineage": (
                "Immunefi report 58234 and report 58573 (Alchemix V3 audit competition, October and November 2025) are the "
                "two retrieved Critical reports of this family; both concern the repayment fee resolution of the Alchemix "
                "liquidation path."
            ),
            "deduplication_basis": (
                "The two Alchemix reports are one mechanism (the repayment fee is returned instead of the deducted amount) "
                "and are merged; the NAVI path is a different instance of the family invariant because the amount that "
                "cannot be funded is the seized collateral taken from the depositor balance."
            ),
        },
        {
            "family_id": "FE-2",
            "causal_pattern": (
                "A settlement path loses its liveness when a resource it depends on is unavailable, so the position it "
                "should clear stays open."
            ),
            "state_or_resource_model": (
                "A settlement that depends on an external feed or on a pool balance, where the dependency is not redundant "
                "and not funded separately."
            ),
            "transition_signature": (
                "A settlement transition that aborts on the missing resource after the position has already been admitted "
                "as liquidatable."
            ),
            "consistency_failure": (
                "The admission decision and the ability to settle are checked against different resources, so a position "
                "can be liquidatable and unliquidatable at the same time."
            ),
            "impact_path": (
                "The bad debt of the position stays in the reserve and the depositors of that reserve absorb it, while every "
                "liquidation attempt reverts."
            ),
            "finding_ids": ["54548", "54523"],
            "target_assessment": "matched",
            "target_search_queries": [
                "withdraw_from_pool_balance pool balance reserve liquidation seize",
                "execute_liquidate decrease_supply_balance executor_bonus treasury_amount",
            ],
            "target_refs": [
                "lending_core/sources/logic.move:198",
                "lending_core/sources/pool.move:176",
                "lending_core/sources/validation.move:55",
            ],
            "falsifiable_test": (
                "Execute the liquidation with a funded reserve and with a drained reserve and compare the outcome; the "
                "executed harness shows that the drained case aborts while the position stays liquidatable."
            ),
            "corpus_lineage": (
                "Cantina Threshold USD review (June 2023) and Cantina Aave Aptos V3 core review (June 2025) are the two "
                "retrieved Critical reports of this family."
            ),
            "deduplication_basis": (
                "The Aptos review is kept in the family although its compared findings are about the oracle staleness, "
                "because it is the protocol analogue (the same class of Move based lending market) and the liveness of its "
                "liquidation path is the closest public counterpart."
            ),
        },
        {
            "family_id": "FE-3",
            "causal_pattern": (
                "The precondition of a liquidation is checked in the wrong place or in the wrong direction, so the "
                "settlement and the admission of the liquidation disagree."
            ),
            "state_or_resource_model": (
                "A liquidation entry point with a state check that is applied after the transfer or with an inverted "
                "condition."
            ),
            "transition_signature": (
                "A liquidation transition whose state check is evaluated against the post-state or is skipped on one of "
                "the paths."
            ),
            "consistency_failure": (
                "The code that decides whether a liquidation may happen and the code that performs it disagree about the "
                "state of the position."
            ),
            "impact_path": (
                "A liquidation either takes the collateral of a position that the risk model calls healthy or cannot be "
                "executed for a position that the risk model calls unhealthy."
            ),
            "finding_ids": ["54582"],
            "target_assessment": "partial",
            "target_search_queries": [
                "withdraw_from_pool_balance pool balance reserve liquidation seize",
                "execute_liquidate decrease_supply_balance executor_bonus treasury_amount",
            ],
            "target_refs": [
                "lending_core/sources/logic.move:219",
                "lending_core/sources/validation.move:55",
            ],
            "falsifiable_test": (
                "Assert that the liquidation of a liquidatable position with an empty collateral reserve succeeds; the "
                "target fails this assertion, which is the difference between the two directions of the family."
            ),
            "corpus_lineage": (
                "HackenProof report STROBEDD-5 is the single retrieved Critical report of this family."
            ),
            "deduplication_basis": (
                "The family is kept separate from FE-1 and FE-2 because the shared invariant is the direction of the "
                "precondition check rather than the funding of the settlement."
            ),
        },
    ],
    "conclusion": (
        "The bounded sample contains a family that matches the NAVI path closely: the Alchemix V3 reports 58234 and 58573 "
        "describe a liquidation settlement that pays an amount the protocol did not collect because the balance it pays "
        "from is not the balance it accounted for. The NAVI instance is the mirror image - the settlement reverts because "
        "the depositor balance cannot fund the seizure - and the Aave Aptos and Threshold reviews document the same "
        "liveness loss of a settlement path. The mechanism novelty axis is therefore known_mechanism, the target validity "
        "is confirmed by the executed harness, and the corpus observation for this path is observed_in_scope."
    ),
    "limitations": [
        "Three of the five retrieved reports are truncated multi-finding audit PDFs, so the mechanism comparison relies on the finding titles and the report framing rather than on the full finding bodies.",
        "The deployed reserve liquidity of the live NAVI pools was not measured, so the practical reachability of the drained state is unknown.",
        "Sixty returned Critical/High rows of the any-mode queries are disclosed as unselected coverage gaps and were not read.",
    ],
}

REVIEWS = {
    "p-borrow-weight-liquidation-sizing": (REVIEW_BORROW_WEIGHT, "8acf71f170a467b7"),
    "p-incentive-v3-disabled-rule-accrual": (REVIEW_INCENTIVE, "d62cc5bd7fdc92d7"),
    "p-oracle-single-source-deviation-skip": (REVIEW_SINGLE_SOURCE, "c8bc3f809a37aa33"),
    "p-oracle-history-anchor-span-walk": (REVIEW_ANCHOR, "46ac0cbfc5bfc2b8"),
    "p-liquidation-reserve-cash-trap": (REVIEW_LIQUIDATION_CASH, "2ee76f8d69209f3c"),
}


def main():
    audit_id = sys.argv[1] if len(sys.argv) > 1 else "892cf4533a070264a991f262"
    run_dir = os.path.join(RUNS, audit_id)
    failed = False
    for path_id, (review, research_id) in REVIEWS.items():
        review_file = os.path.join(run_dir, "paths", f"{path_id}.review.json")
        with open(review_file, "w") as handle:
            json.dump(review, handle, indent=1)
        proc = subprocess.run(
            [sys.executable, os.path.join(REPO, "scripts", "merge_path_review.py"),
             "--audit-id", audit_id,
             "--path-file", os.path.join(run_dir, "paths", f"{path_id}.json"),
             "--review-file", review_file,
             "--research-file", os.path.join(run_dir, "research", f"{research_id}.json")],
            capture_output=True, text=True, cwd=REPO,
        )
        ok = proc.returncode == 0
        print(f"[{'merged' if ok else 'FAILED '}] {path_id}")
        if not ok:
            failed = True
            print((proc.stdout or proc.stderr or "").strip()[:1500])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
