---
name: crit-bounds-validation
description: 'Use when auditing solidity dex code for input bounds and zero-value edge cases: a zero amount or zero address passes and creates a permanent empty position. Triggers: "bounds-validation", "input bounds and zero-value edge cases", "require\(.*> 0|assert.*!= 0". Carries 29 CRITICAL corpus rows.'
language: solidity
area: dex
status: critical-corpus
findings: 29
corpus_ids: 29-73466
---

# Input bounds and zero-value edge cases

## When this applies

29 CRITICAL corpus rows share this mechanism (unknown 12, solidity 9, javascript 3, typescript 3, rust 2). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- a zero amount or zero address passes and creates a permanent empty position
- the maximum is unbounded, so one call moves the whole balance
- the min/max pair is checked in the wrong order

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `require\(.*> 0|assert.*!= 0` |
| seed 2 | `min_|max_|amount > 0` |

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
| 29 | Boost | Alchemix | solidity | 30999 - [SC - Critical] An edge-case mints times more FLUX than it should |
| 45 | Boost | Alchemix | solidity | 31222 - [SC - Critical] Unlimited Flux minting |
| 51 | Boost | Alchemix | solidity | 31280 - [SC - Critical] Malicious user can mint unlimited flux tokens |
| 65 | Boost | Alchemix | solidity | 31461 - [SC - Critical] veALCX holder can mint Unlimited FLUX tokens |
| 75 | Boost | Alchemix | unknown | 31512 - [SC - Critical] Infinite minting of FLUX through Merge |
| 79 | Boost | Alchemix | solidity | 31541 - [SC - Critical] FluxTokens unlimited mint and Exploitation of g... |
| 82 | Boost | Alchemix | solidity | 31579 - [SC - Critical] Infinite mint of FLUX using poke |
| 88 | Boost | Shardeum: Core | unknown | 33222 - [BC - Critical] An attacker can control which nodes can and can... |
| 91 | Boost | Shardeum: Core | javascript | 33424 - [BC - Critical] Improper input validation in safeJsonParse lead... |
| 101 | Boost | Shardeum: Core | unknown | 33766 - [BC - Critical] Improper input validation in TransactionConsenu... |
| 104 | Boost | Shardeum: Core | javascript | 33925 - [BC - Critical] Improper input validation in fixDeserializedWra... |
| 127 | Audit Comp | Shardeum: Core II | unknown | [BC-Critical] validateTxnFields check for internal transactions can be bypassed |
| ... | | | 17 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
