---
name: crit-order-matching
description: 'Use when auditing solidity perps code for order matching and settlement: a partially filled order keeps its original nonce or signature validity. Triggers: "order-matching", "order matching and settlement", "fill|match|order_id|nonce". Carries 23 CRITICAL corpus rows.'
language: solidity
area: perps
status: critical-corpus
findings: 23
corpus_ids: 5-72737
---

# Order matching and settlement

## When this applies

23 CRITICAL corpus rows share this mechanism (unknown 9, solidity 6, rust 6, javascript 1, typescript 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- a partially filled order keeps its original nonce or signature validity
- maker and taker can be the same account, so the fill is free
- the price used for settlement is read after the fill instead of at match time

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `fill|match|order_id|nonce` |
| seed 2 | `maker|taker|amount_filled` |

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
| 5 | Boost | ZeroLend | solidity | 29103 - [SC - Critical] Omnichain Stakers can permanently lose access t... |
| 159 | Audit Comp | Shardeum: Core III | unknown | [BC-Critical] Filling the queue with "setCertTime" stop the network from processing new transactions |
| 211 | Attackathon | Movement Labs | unknown | [BC-Critical] Blocks from Celestia are not executed in order which breaks sequencer logic and application prio |
| 223 | Attackathon | Movement Labs | unknown | [BC-Critical] Attacker can send digests directly to Celestia to reorder block execution |
| 256 | Attackathon | Plume Network | solidity | 49854 sc critical dex aggregator partial fill token loss |
| 259 | Attackathon | Plume Network | solidity | 51352 sc critical user will lose the unspent amount when executing partial swaps via 1inch |
| 261 | Attackathon | Plume Network | solidity | 52178 sc critical user will lose the unspent amount when executing partial swaps via okxrouter |
| 262 | Attackathon | Plume Network | solidity | 52923 sc critical partial fill traps source token residual inside the wrapper and leaves unsafe residual allow |
| 263 | Attackathon | Plume Network | solidity | 52980 sc critical partial fills strand source tokens in the wrapper and leave dangerous residual allowances |
| 291 | Audit Comp | Alchemix V3 | javascript | 57093 sc critical potential locked funds due to partial redeem shortfall and miss calculation lead to user los |
| 398 | Audit Competition | ENS | typescript | 89433 w a critical transfer flow never resets the transaction manager so a stale step actor from an abandoned  |
| 667 | IOP | ThunderNFT | rust | IOP _ ThunderNFT 34534 - [Smart Contract - Critical] Maker will always only get token even if specif |
| ... | | | 11 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
