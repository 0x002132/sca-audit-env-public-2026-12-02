---
name: crit-uncategorised
description: 'Use when auditing any language vault code for critical rows without a mechanism label: the corpus row has no tag and no mechanism word in its title; open the body with audit_brain.py finding. Triggers: "uncategorised", "critical rows without a mechanism label", "impact". Carries 61 CRITICAL corpus rows.'
language: any
area: vault
status: critical-corpus
findings: 61
corpus_ids: 1-73172
---

# Critical rows without a mechanism label

## When this applies

61 CRITICAL corpus rows share this mechanism (unknown 35, typescript 12, solidity 8, javascript 6). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the corpus row has no tag and no mechanism word in its title; open the body with audit_brain.py finding
- classify it by the state it corrupts, not by the protocol it was found in

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `impact` |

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
| 1 | Boost | Puffer Finance | unknown | 28788 - [SC - Critical] Slash during a withdrawal from EigenLayer will ... |
| 84 | Boost | Shardeum: Core | unknown | 32982 - [BC - Critical] Crashing all Validators Vulnerability in eth_g... |
| 85 | Boost | Shardeum: Core | unknown | 32993 - [BC - Critical] Crashing Validators by triggering an uncaught e... |
| 89 | Boost | Shardeum: Core | unknown | 33277 - [BC - Critical] Validators can be crashed via GET |
| 113 | Boost | Shardeum: Core | unknown | 34093 - [BC - Critical] lib-net can be used to force oom reap of shardu... |
| 114 | Boost | Shardeum: Core | javascript | 34201 - [BC - Critical] Prototype pollution vulnerability in remove_tim... |
| 120 | Boost | Shardeum: Core | unknown | 34484 - [BC - Critical] Tricking legit node to signed maliciously contr... |
| 121 | Boost | Shardeum: Core | javascript | 34500 - [BC - Critical] Prototype pollution vulnerability in get_tx_tim... |
| 133 | Audit Comp | Shardeum: Core II | unknown | [BC-Critical] Slash avoidance: Ineffective controls on unstaking allow unstaking before takin |
| 136 | Audit Comp | Anvil: Letters of Credit | solidity | [SC-Critical] attackers can create dynamic loc with any credited amount with very small co... |
| 187 | Audit Comp | Yeet | solidity | [SC-Critical] Vested tokens are counted as accumulated revenue |
| 199 | Audit Comp | Yeet | solidity | [SC-Critical] Unstake amount can be zapped before user withdrawal |
| ... | | | 49 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
