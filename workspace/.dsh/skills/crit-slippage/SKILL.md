---
name: crit-slippage
description: 'Use when auditing any language dex code for slippage and missing user bounds: the user-supplied minimum output or maximum input is accepted as the only bound, or defaults to zero. Triggers: "slippage", "slippage and missing user bounds", "minAmountOut|min_amount_out|amountOutMin". Carries 24 CRITICAL corpus rows.'
language: any
area: dex
status: critical-corpus
findings: 24
corpus_ids: 15-72373
---

# Slippage and missing user bounds

## When this applies

24 CRITICAL corpus rows share this mechanism (unknown 15, solidity 6, javascript 1, rust 1, typescript 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the user-supplied minimum output or maximum input is accepted as the only bound, or defaults to zero
- the router or vault recomputes the amount after the price moved and never compares it to the bound
- no deadline, so a signed intent stays executable indefinitely

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `minAmountOut|min_amount_out|amountOutMin` |
| seed 2 | `deadline|expiration|valid_until` |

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
| 15 | Boost | Alchemix | javascript | 30682 - [SC - Critical] Insufficient slippage control in RevenueHandler... |
| 24 | Boost | Alchemix | solidity | 30919 - [SC - Critical] Front running of pokeTokens could lead to loss ... |
| 31 | Boost | Alchemix | solidity | 31076 - [SC - Critical] checkpointTotalSupply can checkpoint before a t... |
| 35 | Boost | Alchemix | solidity | 31085 - [SC - Critical] Malicious users can front-run the distribution ... |
| 52 | Boost | Alchemix | solidity | 31309 - [SC - Critical] slippage protection is inaccurate |
| 67 | Boost | Alchemix | solidity | 31470 - [SC - Critical] Bribing protocols pay bribes but dont get emiss... |
| 87 | Boost | Shardeum: Core | unknown | 33151 - [BC - Critical] Front running initial account data distribution |
| 224 | Attackathon | Movement Labs | unknown | [BC-Critical] total network shutdown |
| 228 | Attackathon | Movement Labs | rust | [BC-Critical] attackers can front run transactions in celestia mempool to cause transactions of many users rev |
| 301 | Audit Comp | Belong | solidity | 57482 sc critical front running a donation can inflate the share causing users to lose funds |
| 597 | Audit Competition | ENS | typescript | 92782 w a critical registration and renewal write an on chain node that no compliant client resolves |
| 54473 | monad | unknown | Monad Spearbit Security Review September 2025 |
| ... | | | 12 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
