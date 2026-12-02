---
name: crit-accounting-error
description: 'Use when auditing solidity lending code for arithmetic or accounting error: the formula mixes units (shares, assets, decimals) or uses the wrong side of the ratio. Triggers: "accounting-error", "arithmetic or accounting error", "totalAssets|convertTo|exchange_rate". Carries 11 CRITICAL corpus rows.'
language: solidity
area: lending
status: critical-corpus
findings: 11
corpus_ids: 297-72207
---

# Arithmetic or accounting error

## When this applies

11 CRITICAL corpus rows share this mechanism (solidity 4, javascript 2, rust 2, unknown 2, typescript 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the formula mixes units (shares, assets, decimals) or uses the wrong side of the ratio
- the error compounds per call, so tiny amounts become a drain
- the corrected formula is the negative control: the harm disappears

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `totalAssets|convertTo|exchange_rate` |
| seed 2 | `decimals|1e18|10\*\*` |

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
| 297 | Audit Comp | Belong | solidity | 57398 sc critical incorrect platform subsidy processing in long payments causing venue payout failures |
| 393 | Audit Competition | ENS | javascript | 89398 w a critical missing address record validation in resolveaddressorname causes irreversible ens name tran |
| 481 | Audit Competition | ENS | solidity | 91098 w a critical renew page shows the correct name but signs a different one invisible unicode causes wrong  |
| 529 | Audit Competition | ENS | solidity | 92064 w a critical incorrect eac resource scoping in the resolver role editor leads to an unintended global se |
| 546 | Audit Competition | ENS | javascript | 92411 w a critical incorrect labelhash resolution in portal leads to deletion of other unintended ens subnames |
| 612 | Audit Competition | ENS | typescript | 92902 w a critical portal treats an empty eth record as a v1 controller resolution and transfers to the wrong  |
| 626 | Audit Competition | ENS | solidity | 93016 w a critical manager and explorer transact the normalized twin of the displayed ens name so a renewal pa |
| 671 | IOP | ThunderNFT | rust | IOP _ ThunderNFT 34630 - [Smart Contract - Critical] Incorrect Token Sale Amount |
| 680 | IOP | ThunderNFT | rust | IOP _ ThunderNFT 34958 - [Smart Contract - Critical] Incorrect Setting of Amount in ExecutionResult |
| 71257 | Cyfrin Tunnl | unknown | Math error in creator payment calculation |
| 72207 | Cyfrin Atum Tron Contracts | unknown | Incorrect description of `depositId` generation in `IEscrow` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
