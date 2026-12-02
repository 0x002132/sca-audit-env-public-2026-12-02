---
name: crit-overflow-cast
description: 'Use when auditing any language lending code for overflow, underflow and unsafe casts: an arithmetic result is narrowed into a smaller integer without a range check. Triggers: "overflow-cast", "overflow, underflow and unsafe casts", "unchecked\s*\{". Carries 8 CRITICAL corpus rows.'
language: any
area: lending
status: critical-corpus
findings: 8
corpus_ids: 92-72206
---

# Overflow, underflow and unsafe casts

## When this applies

8 CRITICAL corpus rows share this mechanism (unknown 6, rust 1, solidity 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- an arithmetic result is narrowed into a smaller integer without a range check
- a subtraction assumes an invariant the caller can break
- the compiler version or the unchecked block removes the check the code relies on

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `unchecked\s*\{` |
| seed 2 | `as u(8|16|32|64|128)|as i(8|16|32|64|128)` |
| seed 3 | `\.try_into\(\)|SafeCast` |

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
| 92 | Boost | Shardeum: Core | rust | 33428 - [BC - Critical] Validators can be crashed via pp |
| 346 | Audit Comp | Alchemix V3 | solidity | 58544 sc critical it is possible to underflow on sync making positions bricked forever |
| 654 | Attackathon | Fuel Network | unknown | Attackathon _ Fuel Network 33519 - [Smart Contract - Critical] Silent Stack overflow on variables be |
| 54487 | report | unknown | report cantinacode sky 250825 spark vaults |
| 54700 | omni solidity | unknown | Omni Solidity Spearbit Security Review September 2024 |
| 71710 | Cyfrin Paladin Valkyrie | unknown | Reward tokens can become inaccessible due to revert when `rewardPerTokenStored` is downcast and overflows |
| 71949 | Cyfrin Remora Pledge | unknown | `PledgeManager::pledge`, `refundTokens` will revert due to overflow when `pricePerToken * numTokens > type(uin |
| 72206 | Cyfrin Atum Tron Contracts | unknown | requires addresses to be cast to `uint160` but `address` in TRON Solidity doesn't store the prefix so casting  |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
