---
name: crit-liquidation
description: 'Use when auditing solidity lending code for liquidation and bad debt: the liquidation bonus or close factor lets a position end underwater while still reported healthy. Triggers: "liquidation", "liquidation and bad debt", "liquidate|seize|close_factor". Carries 29 CRITICAL corpus rows.'
language: solidity
area: lending
status: critical-corpus
findings: 29
corpus_ids: 128-72223
---

# Liquidation and bad debt

## When this applies

29 CRITICAL corpus rows share this mechanism (solidity 17, unknown 11, javascript 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the liquidation bonus or close factor lets a position end underwater while still reported healthy
- a liquidator can repay dust, reset the timer and keep the position from being closed
- the collateral is priced from the same oracle the liquidation assumes is fresh

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `liquidate|seize|close_factor` |
| seed 2 | `health|ltv|collateral_value` |

## Evidence required

- a public entry point that reaches the site, or `scripts/reach.py <map> <fn>` printing the public path
- the state written before and after the external interaction, with `file:line`
- the value or authority delta owned by another actor, in a numeraire
- the negative control: with the defect removed the harm disappears, same test, same harness

## Refutation tests

- `attempt=` names the state you actually built; `defeat=<file:line>` names the guard that stops it
- the guard on the line after the write is not an attempt
- if the only victim signed the parameter that creates the state, the row is a configuration requirement

## Corpus rows

Full list: `CORPUS.tsv` beside this file.

| id | protocol | language | title |
|---|---|---|---|
| 128 | Audit Comp | Shardeum: Core II | unknown | [BC-Critical] Specifically crafted penalty TX may cause total network shutdown. |
| 132 | IOP | Swaylend | unknown | [SC-Critical] constanct value is used to check `price.confidence` |
| 246 | IOP | Term Structure Institutional | solidity | [SC-Critical] direct theft of users funds when expired loan get liquidated |
| 250 | IOP | Term Structure Institutional | solidity | [SC-Critical] Missing Settlement Status Validation in Loan Operations |
| 268 | Audit Comp | Alchemix V3 | solidity | 56365 sc critical liquidation fee overdraft drains pooled collateral |
| 270 | Audit Comp | Alchemix V3 | solidity | 56435 sc critical alchemistv3 repayment only liquidation pays liquidator from pool fee leak theft of unclaimed |
| 272 | Audit Comp | Alchemix V3 | solidity | 56519 sc critical unchecked repayment fee transfer in liquidate pays liquidators from other users collateral |
| 273 | Audit Comp | Alchemix V3 | solidity | 56555 sc critical user can avoid bad debt ratio scaling when claiming redeem leading to protocol insolvency |
| 274 | Audit Comp | Alchemix V3 | solidity | 56622 sc critical repayment fee overpays liquidators using pooled collateral after forcerepay |
| 277 | Audit Comp | Alchemix V3 | solidity | 56740 sc critical unbounded liquidation fee allows theft of shared collateral |
| 278 | Audit Comp | Alchemix V3 | solidity | 56794 sc critical liquidators can be overpaid due to accounting error&#x20; |
| 322 | Audit Comp | Alchemix V3 | solidity | 58101 sc critical repayment only liquidation overpays fee from pooled collateral |
| ... | | | 17 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
