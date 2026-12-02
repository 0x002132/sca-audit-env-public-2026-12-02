---
name: crit-mint
description: 'Use when auditing any language vault code for unbounded or arbitrary minting: the mint amount is not bounded by a deposit or a cap. Triggers: "mint", "unbounded or arbitrary minting", "mint\(|_mint\(|total_supply". Carries 6 CRITICAL corpus rows.'
language: any
area: vault
status: critical-corpus
findings: 6
corpus_ids: 20-662
---

# Unbounded or arbitrary minting

## When this applies

6 CRITICAL corpus rows share this mechanism (unknown 4, solidity 1, javascript 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the mint amount is not bounded by a deposit or a cap
- the supply the mint relies on is attacker-controlled at that moment
- the minted shares convert to assets someone else deposited

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `mint\(|_mint\(|total_supply` |
| seed 2 | `amount|supply|cap` |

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
| 20 | Boost | Alchemix | solidity | 30825 - [SC - Critical] Users can get unlimited amounts of Flux tokens |
| 62 | Boost | Alchemix | unknown | 31444 - [SC - Critical] Manipulation of ve voting mechanism unlimited b... |
| 102 | Boost | Shardeum: Core | unknown | 33872 - [BC - Critical] Infinite loop in shardeum |
| 150 | Audit Comp | Shardeum: Core III | unknown | [BC-Critical] Trusting heavily on "appData" enables infinite SHM duplication through double-spend exploit |
| 245 | IOP | CircuitDAO | unknown | [SC-Critical] attackers can exploit lack of validation in byc coin issuance process to issue arbitrary amount  |
| 662 | Boost | Folks Finance | javascript | Boost _ Folks Finance 33816 - [Smart Contract - Critical] Attacker can get unlimited loan for some m |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
