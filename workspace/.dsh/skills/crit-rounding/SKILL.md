---
name: crit-rounding
description: 'Use when auditing any language vault code for rounding and precision loss: division happens before multiplication, or the share/asset conversion rounds in the direction that favours the caller. Triggers: "rounding", "rounding and precision loss", "/ \(|mulDiv|as u64|as u128". Carries 22 CRITICAL corpus rows.'
language: any
area: vault
status: critical-corpus
findings: 22
corpus_ids: 99-73170
---

# Rounding and precision loss

## When this applies

22 CRITICAL corpus rows share this mechanism (unknown 14, solidity 6, typescript 2). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- division happens before multiplication, or the share/asset conversion rounds in the direction that favours the caller
- the remainder is neither accrued nor reverted, so repeated small operations drain it
- two components round the same quantity in opposite directions

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `/ \(|mulDiv|as u64|as u128` |
| seed 2 | `totalAssets\(|convertToShares|exchange_rate` |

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
| 99 | Boost | Shardeum: Core | unknown | 33745 - [BC - Critical] A math quirk in Javascript allows anyone to tak... |
| 260 | Attackathon | Plume Network | solidity | 51847 sc critical dos via dust leftover in erc 20 approvals |
| 289 | Audit Comp | Alchemix V3 | solidity | 57053 sc critical integer division precision loss in normalizedebttokenstounderlying leads to permanent collat |
| 308 | Audit Comp | Alchemix V3 | solidity | 57662 sc critical portion of users alasset amount that staked in transmuter can be lost forever when amount cu |
| 325 | Audit Comp | Alchemix V3 | solidity | 58131 sc critical rounding errors in debt to collateral conversions allow attackers to drain protocol assets |
| 336 | Audit Comp | Alchemix V3 | solidity | 58323 sc critical the alchemist burn function experiences precision loss resulting in the avoidance of protoco |
| 338 | Audit Comp | Alchemix V3 | solidity | 58399 sc critical precision loss in baddebtratio calculation causes overpayment and dos |
| 498 | Audit Competition | ENS | typescript | 91524 w a critical base58 case folding substitutes the solana copy target |
| 593 | Audit Competition | ENS | unknown | 92764 w a critical encoded label recipient names select an attacker owned literal label but query the honest h |
| 644 | Audit Competition | ENS | typescript | 93115 w a critical manager renew route the victim pays to renew an attacker s name and their own lapses |
| 54696 | pendle | unknown | Pendle Spearbit Security Review August 2025 |
| 54707 | pendle | unknown | Pendle Spearbit Security Review July 2024 |
| ... | | | 10 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
