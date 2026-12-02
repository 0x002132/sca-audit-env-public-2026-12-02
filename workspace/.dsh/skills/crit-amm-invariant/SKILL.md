---
name: crit-amm-invariant
description: 'Use when auditing solidity dex code for amm invariant and reserve accounting: the constant-product or concentrated-liquidity invariant is not re-checked after the state update. Triggers: "amm-invariant", "amm invariant and reserve accounting", "getReserves|reserves\(|sqrt_price". Carries 5 CRITICAL corpus rows.'
language: solidity
area: dex
status: critical-corpus
findings: 5
corpus_ids: 26-530
---

# AMM invariant and reserve accounting

## When this applies

5 CRITICAL corpus rows share this mechanism (solidity 3, rust 1, javascript 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the constant-product or concentrated-liquidity invariant is not re-checked after the state update
- the reserve is cached before the transfer and written back after a callback
- fees are added to the reserve in one path and not the other

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `getReserves|reserves\(|sqrt_price` |
| seed 2 | `invariant|\bk\b.*=|liquidity` |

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
| 26 | Boost | Alchemix | solidity | 30939 - [SC - Critical] Misuse of curve pool calls results for precisio... |
| 379 | Audit Comp | Quantus | rust | 89136 bc critical missing deposit release calls in the high security whitelist permanently freeze reserved bal |
| 515 | Audit Competition | ENS | solidity | 91757 w a critical resolver role aggregation mis scopes removal and preserves global authority |
| 516 | Audit Competition | ENS | javascript | 91768 w a critical remove user from all roles preserves global resolver authority |
| 530 | Audit Competition | ENS | solidity | 92094 w a critical critical explorer role removal preserves global role set addr enabling post offboarding ens |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
