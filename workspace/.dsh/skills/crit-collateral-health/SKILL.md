---
name: crit-collateral-health
description: 'Use when auditing solidity lending code for collateral valuation and health factor: the health factor is computed from a price the borrower can move. Triggers: "collateral-health", "collateral valuation and health factor", "healthFactor|health_factor|ltv". Carries 21 CRITICAL corpus rows.'
language: solidity
area: lending
status: critical-corpus
findings: 21
corpus_ids: 12-663
---

# Collateral valuation and health factor

## When this applies

21 CRITICAL corpus rows share this mechanism (solidity 19, rust 1, javascript 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the health factor is computed from a price the borrower can move
- a deposit is counted as collateral before the transfer settles
- the same asset is counted twice through two markets

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `healthFactor|health_factor|ltv` |
| seed 2 | `collateral|deposit.*value` |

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
| 12 | Boost | Alchemix | solidity | 30651 - [SC - Critical] Insolvency in RevenueHandlersol because unclaim... |
| 135 | Audit Comp | Anvil | solidity | [SC-Critical] Time Based Collateral Pool Users can release more than their due share of the p |
| 137 | Audit Comp | Anvil: Letters of Credit | solidity | [SC-Critical] LoC: The creator can withdraw the entire collateral of a Dynamic LoC making it |
| 138 | Audit Comp | Anvil: Letters of Credit | solidity | [SC-Critical] critical creators can modifyloccollateral of dynamic loc to release .... |
| 141 | IOP | Fluid Protocol | solidity | [SC-Critical] Permanent dead Lock in internal_redeem_collateral_from_trove |
| 143 | IOP | Fluid Protocol | rust | [SC-Critical] `trove-manager-contract.redeem_collateral_from_trove` can be locked forever |
| 182 | Audit Comp | Yeet | solidity | [SC-Critical] StakeV2: Inconsistencies in totalSupply computation, can lead to protocol insolvency |
| 184 | Audit Comp | Yeet | solidity | [SC-Critical] StakeV2 Contract Insolvency Issue |
| 201 | Audit Comp | Yeet | solidity | [SC-Critical] Reducing `totalSupply` in `startUnstake` leads to protocol insolvency |
| 216 | Audit Comp | Yeet | solidity | [SC-Critical] Incorrect handling of total staked funds will lead to protocol insolvency |
| 218 | Audit Comp | Yeet | solidity | [SC-Critical] Miscalculated Balances Lead to Protocol Insolvency |
| 249 | IOP | Term Structure Institutional | solidity | [SC-Critical] addCollateral causes double economic loss through premature asset transfer and inflated settleme |
| ... | | | 9 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
