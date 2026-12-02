---
name: crit-borrow-interest
description: 'Use when auditing solidity lending code for borrow, debt and interest accrual: interest is accrued on the stale index before the balance changes. Triggers: "borrow-interest", "borrow, debt and interest accrual", "accrue|borrow_index|interest". Carries 11 CRITICAL corpus rows.'
language: solidity
area: lending
status: critical-corpus
findings: 11
corpus_ids: 131-71427
---

# Borrow, debt and interest accrual

## When this applies

11 CRITICAL corpus rows share this mechanism (solidity 7, unknown 4). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- interest is accrued on the stale index before the balance changes
- the debt is repriced after the borrow inside the same transaction
- a repay path leaves the index untouched so the next borrower pays the old rate

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `accrue|borrow_index|interest` |
| seed 2 | `borrow\(|repay\(|debt` |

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
| 131 | IOP | Swaylend | unknown | [SC-Critical] Loss of yield to the protocol due to incorrect interest rate applied |
| 248 | IOP | Term Structure Institutional | solidity | [SC-Critical] malicious borrower can take theft of other borrower collateral |
| 304 | Audit Comp | Alchemix V3 | solidity | 57590 sc critical double counted transmuter cover in redeem allows overstated redemptions and potential over w |
| 315 | Audit Comp | Alchemix V3 | solidity | 57852 sc critical old borrowers steal from new borrowers after redemptions are claimed |
| 316 | Audit Comp | Alchemix V3 | unknown | 57916 sc critical repay removes earmark meant to be reducing debt while collateral is still reduced |
| 324 | Audit Comp | Alchemix V3 | solidity | 58127 sc critical users can invoke the poke function whenever the lastearmarkdebtblock is exactly one block be |
| 350 | Audit Comp | Alchemix V3 | solidity | 58683 sc critical there is an issue in earmarked debt eeduction in the repay can causes a permanent fund freez |
| 656 | Boost | Folks Finance | unknown | Boost _ Folks Finance 33311 - [Smart Contract - Critical] Infinite Interest rate bug |
| 657 | Boost | Folks Finance | solidity | Boost _ Folks Finance 33533 - [Smart Contract - Critical] depositDatainterestRate is not correct |
| 660 | Boost | Folks Finance | solidity | Boost _ Folks Finance 33695 - [Smart Contract - Critical] Attacker can borrow more than the collater |
| 71427 | Cyfrin The Standard Smart Vault | unknown | USDs stability can be compromised as collateral can be stolen by removing Hypervisor tokens directly from a va |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
