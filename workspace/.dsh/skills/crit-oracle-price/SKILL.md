---
name: crit-oracle-price
description: 'Use when auditing solidity oracle code for oracle and price feed handling: the feed''s updatedAt, round id, confidence or decimals are not checked before the price is used. Triggers: "oracle-price", "oracle and price feed handling", "latestRoundData|getPrice|price_info|feed". Carries 4 CRITICAL corpus rows.'
language: solidity
area: oracle
status: critical-corpus
findings: 4
corpus_ids: 125-54524
---

# Oracle and price feed handling

## When this applies

4 CRITICAL corpus rows share this mechanism (unknown 2, solidity 1, typescript 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the feed's updatedAt, round id, confidence or decimals are not checked before the price is used
- a fallback path substitutes a manipulable spot price for an unavailable feed
- one source decides a value that another component assumes cannot move inside a transaction

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `latestRoundData|getPrice|price_info|feed` |
| seed 2 | `decimals\(\)|expo|normalize` |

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
| 125 | IOP | Swaylend | solidity | [SC-Critical] Incorrect Pyth Oracle Price Feed Process Leads to Wrong Collateral Value Calcul |
| 483 | Audit Competition | ENS | typescript | 91150 w a critical explorer replaces the displayed ensv2 asset s erc 1155 tokenid before the connected wallet  |
| 54523 | avara aptos v3.0.2 core | unknown | Avara Aptos V3.0.2 Core Spearbit Security Review |
| 54524 | buck labs | unknown | Buck Labs Spearbit Security Review January 2026 |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
