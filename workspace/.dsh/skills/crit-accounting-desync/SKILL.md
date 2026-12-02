---
name: crit-accounting-desync
description: 'Use when auditing typescript lending code for internal accounting versus real balance: a cached total is updated on one path and not on the other (transfer, sweep, liquidation). Triggers: "accounting-desync", "internal accounting versus real balance", "totalAssets|total_balance|cached". Carries 28 CRITICAL corpus rows.'
language: typescript
area: lending
status: critical-corpus
findings: 28
corpus_ids: 76-73174
---

# Internal accounting versus real balance

## When this applies

28 CRITICAL corpus rows share this mechanism (unknown 12, typescript 8, solidity 4, javascript 2, rust 2). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- a cached total is updated on one path and not on the other (transfer, sweep, liquidation)
- the contract's token balance is the source of truth in one function and a variable in another
- a donation or a direct transfer changes the real balance without a state update

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `totalAssets|total_balance|cached` |
| seed 2 | `balanceOf\(address\(this\)\)|balance::value` |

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
| 76 | Boost | Alchemix | solidity | 31520 - [SC - Critical] Incorrect accounting of totalVoting leads to pe... |
| 78 | Boost | Alchemix | solidity | 31527 - [SC - Critical] No accounting for totalVoting in Bribesolwithdr... |
| 109 | Boost | Shardeum: Core | unknown | 34012 - [BC - Critical] Improper input validation in repair_oos_account... |
| 122 | Audit Comp | Shardeum: Core II | unknown | [BC-Critical] An attacker can change the account balance after the transaction has been proce |
| 129 | Audit Comp | Shardeum: Core II | unknown | [BC-Critical] Reusing old transaction receipt to rollback account balance |
| 134 | Audit Comp | Shardeum: Ancillaries II | unknown | [W\&A-Critical] A malicious validator can overwrite the account data of any archive server con |
| 172 | Audit Comp | Shardeum: Core III | unknown | [BC-Critical] accountDeserializer isn't type safe |
| 174 | Audit Comp | Shardeum: Core III | javascript | [BC-Critical] Total network shutdown via fixDeserializedWrappedEVMAccount call through binary_repair_oos_accou |
| 180 | Audit Comp | Shardeum: Core III | typescript | [BC-Critical] Drain node staking account due to improper validation of SetCertTime internal transaction |
| 217 | Audit Comp | Yeet | solidity | [SC-Critical] Critical Balance/Supply Desynchronization Leading to Protocol Insolvency and Loss of User Funds |
| 252 | IOP | Paradex | rust | [SC-Critical] `account_transfer_partial` should not be enabled when `transfer_registry_address` is not configu |
| 353 | Audit Comp | Alchemix V3 | solidity | 58724 sc critical partial redemption burns full position accounting desynchronization and potential underpayme |
| ... | | | 16 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
