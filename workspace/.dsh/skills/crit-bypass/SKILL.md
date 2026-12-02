---
name: crit-bypass
description: 'Use when auditing rust governance code for validation bypass: the check exists on one entry point and the state is reachable from another. Triggers: "bypass", "validation bypass", "require\(|if .*revert|assert". Carries 8 CRITICAL corpus rows.'
language: rust
area: governance
status: critical-corpus
findings: 8
corpus_ids: 93-73315
---

# Validation bypass

## When this applies

8 CRITICAL corpus rows share this mechanism (unknown 4, rust 2, javascript 1, typescript 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the check exists on one entry point and the state is reachable from another
- the validated value is not the value used later (check-then-change)
- the bypass needs no privilege the attacker does not already hold

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `require\(|if .*revert|assert` |
| seed 2 | `else|continue|fallback` |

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
| 93 | Boost | Shardeum: Core | unknown | 33483 - [BC - Critical] shardeum validator bypass loop breaking increme... |
| 115 | Boost | Shardeum: Core | javascript | 34252 - [BC - Critical] Bypass Certificate Signing Validation |
| 119 | Boost | Shardeum: Core | unknown | 34481 - [BC - Critical] Bypassing sender verification in gossip-final-s... |
| 126 | Audit Comp | Shardeum: Core II | unknown | [BC-Critical] Consensus can be bypassed by single validator node from transaction execution g |
| 166 | Audit Comp | Shardeum: Ancillaries III | typescript | 39872 [W\&A-Critical] bypass receipt signing validation |
| 247 | IOP | Paradex | rust | [SC-Critical] Bypass of Restrictions When Paraclear_transfer_registry Is Unregistered |
| 374 | Audit Comp | Quantus | rust | 88609 bc critical high security whitelist is incomplete the transaction tip bypasses the guardian delay entire |
| 73315 | Cyfrin Molecule Onchainlab | unknown | `OnChainLab::executeFromExecutor` pre-listing module backdoor bypasses marketplace anti-fraud surfaces |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
