---
name: crit-flash-loan
description: 'Use when auditing solidity dex code for flash loan and same-transaction capital: the price, reserve or share value is read from a state an attacker can move with borrowed capital in one transaction. Triggers: "flash-loan", "flash loan and same-transaction capital", "flashLoan|flash_loan|flash\(". Carries 4 CRITICAL corpus rows.'
language: solidity
area: dex
status: critical-corpus
findings: 4
corpus_ids: 74-70953
---

# Flash loan and same-transaction capital

## When this applies

4 CRITICAL corpus rows share this mechanism (solidity 2, unknown 2). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the price, reserve or share value is read from a state an attacker can move with borrowed capital in one transaction
- no time weighting and no per-block restriction separates manipulation from a legitimate trade
- profit is realised in the same block the position is opened

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `flashLoan|flash_loan|flash\(` |
| seed 2 | `getReserves\(|balanceOf\(.*pool` |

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
| 74 | Boost | Alchemix | solidity | 31507 - [SC - Critical] Malicious user could flash-loan the veALCX to i... |
| 292 | Audit Comp | Alchemix V3 | solidity | 57101 sc critical same block earmark early exit leaves stale transmuter balance causing under earmarking |
| 54667 | coinbase verified pools | unknown | Coinbase Verified Pools Spearbit Security Review September 2024 |
| 70953 | Cyfrin Dexe | unknown | Attacker can combine flashloan with delegated voting to decide a proposal and withdraw their tokens while the  |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
