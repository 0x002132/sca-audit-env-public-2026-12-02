---
name: crit-fee-accounting
description: 'Use when auditing solidity dex code for fee, royalty and transfer-tax accounting: the fee is deducted from the amount that is then booked as received. Triggers: "fee-accounting", "fee, royalty and transfer-tax accounting", "fee|royalty|basis_points". Carries 22 CRITICAL corpus rows.'
language: solidity
area: dex
status: critical-corpus
findings: 22
corpus_ids: 269-72804
---

# Fee, royalty and transfer-tax accounting

## When this applies

22 CRITICAL corpus rows share this mechanism (solidity 17, javascript 3, unknown 2). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the fee is deducted from the amount that is then booked as received
- a token that takes a transfer fee makes the booked balance exceed the real balance
- the fee recipient can be changed to a contract that reverts the payout path

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `fee|royalty|basis_points` |
| seed 2 | `balanceOf\(address\(this\)\)|amount.*-.*fee` |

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
| 269 | Audit Comp | Alchemix V3 | solidity | 56385 sc critical repayment fee can be paid from the pool even when the account has no collateral left |
| 288 | Audit Comp | Belong | solidity | 57039 sc critical processing fee logic flaw in paytovenue causes permanent loss of platform revenue |
| 293 | Audit Comp | Alchemix V3 | solidity | 57122 sc critical mismatch between capped fee and returned fee in resolverepaymentfee&#x20; |
| 295 | Audit Comp | Alchemix V3 | solidity | 57330 sc critical resolverepaymentfee returns initial fee when fee is greater collateral balance |
| 300 | Audit Comp | Alchemix V3 | solidity | 57441 sc critical repay only fee drain in alchemistv3 |
| 305 | Audit Comp | Alchemix V3 | solidity | 57617 sc critical protocol paid repayment fee transfer allows draining of protocol myt yield&#x20; |
| 321 | Audit Comp | Alchemix V3 | javascript | 58036 sc critical incorrect fee deduction may drain collateral pool when account balance is insufficient |
| 323 | Audit Comp | Alchemix V3 | solidity | 58125 sc critical repayment fee overpayment from pooled collateral |
| 328 | Audit Comp | Alchemix V3 | solidity | 58234 sc critical there is a problem related ot repayment fee overpayment can lead to protocol insolvency |
| 331 | Audit Comp | Alchemix V3 | solidity | 58280 sc critical repayment s fee is charged from other users causing the contract to fail when the myt total  |
| 332 | Audit Comp | Alchemix V3 | solidity | 58288 sc critical incorrect fee payment logic leads to underpayment&#x20; |
| 334 | Audit Comp | Alchemix V3 | solidity | 58306 sc critical repayment fee not adjusted for insufficient collateral |
| ... | | | 10 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
