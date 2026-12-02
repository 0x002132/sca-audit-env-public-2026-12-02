---
name: crit-dos-griefing
description: 'Use when auditing rust dex code for denial of service and griefing: an attacker can make a shared path revert for everyone by adding one entry. Triggers: "dos-griefing", "denial of service and griefing", "for \(|while |\.push\(". Carries 49 CRITICAL corpus rows.'
language: rust
area: dex
status: critical-corpus
findings: 49
corpus_ids: 86-72488
---

# Denial of service and griefing

## When this applies

49 CRITICAL corpus rows share this mechanism (unknown 24, rust 9, solidity 8, javascript 7, typescript 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- an attacker can make a shared path revert for everyone by adding one entry
- a loop over a caller-growable array is inside a state-changing entry point
- a single recipient's failure reverts the whole batch

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `for \(|while |\.push\(` |
| seed 2 | `require\(|revert|assert` |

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
| 86 | Boost | Shardeum: Core | unknown | 33086 - [BC - Critical] Complete shutdown of the transaction processing... |
| 90 | Boost | Shardeum: Core | javascript | 33278 - [BC - Critical] Improper input validation leads to DOS and tota... |
| 97 | Boost | Shardeum: Core | unknown | 33655 - [BC - Critical] Complete shutdown of the transaction processing... |
| 112 | Boost | Shardeum: Core | unknown | 34053 - [BC - Critical] Malicious HTTP responses allow systemic applica... |
| 130 | Audit Comp | Shardeum: Ancillaries II | unknown | [W\&A-Critical] Potential DoS of archiver-server during network restoration via get_account_da |
| 151 | Audit Comp | Shardeum: Ancillaries III | unknown | [W\&A-Critical] Improper serialization can create an out-of-memory (OOM) issue on the archive |
| 160 | Audit Comp | Shardeum: Core III | javascript | [BC-Critical] inducing large memory allocation via join endpoint |
| 163 | Audit Comp | Shardeum: Ancillaries III | javascript | 39829 [W\&A-Critical] dos archiver via data subscription channel due to broken safestringfy |
| 177 | Audit Comp | Shardeum: Core III | javascript | [BC-Critical] Improper input validation in fixDeserializedWrappedEVMAccount leads to DOS and total network shu |
| 193 | Attackathon | Movement Labs | rust | [BC-Critical] Attackers can drain the sequencer’s wallet and DoS network by submitting transactions from unfun |
| 210 | Attackathon | Movement Labs | rust | 42233 [BC-Critical] critical dos vulnerability in movement network s da layer due to zstd bomb blob exploit&#x |
| 214 | Audit Comp | Yeet | solidity | [SC-Critical] Vested `$YEET` are susceptible of being impossible to unstake |
| ... | | | 37 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
