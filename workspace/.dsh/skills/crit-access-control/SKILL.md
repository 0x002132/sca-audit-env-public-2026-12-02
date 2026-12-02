---
name: crit-access-control
description: 'Use when auditing typescript governance code for access control and missing authorization: a state writer has no caller check, or checks a different role than the one the docs promise. Triggers: "access-control", "access control and missing authorization", "onlyOwner|onlyRole|has_role|requires\(.*sender". Carries 57 CRITICAL corpus rows.'
language: typescript
area: governance
status: critical-corpus
findings: 57
corpus_ids: 10-73176
---

# Access control and missing authorization

## When this applies

57 CRITICAL corpus rows share this mechanism (unknown 20, typescript 17, solidity 11, rust 5, javascript 3, go 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- a state writer has no caller check, or checks a different role than the one the docs promise
- a role can be granted by a path that skips the timelock or the multisig
- an internal helper is exposed as a public entry point because it is public for convenience

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `onlyOwner|onlyRole|has_role|requires\(.*sender` |
| seed 2 | `public fun|pub fn.*self|external` |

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
| 10 | Boost | Alchemix | javascript | 30634 - [SC - Critical] Unauthorized minting of unlimited FLUX in tran... |
| 53 | Boost | Alchemix | solidity | 31329 - [SC - Critical] Attacker can gain infinitive FLUX by repeating ... |
| 54 | Boost | Alchemix | solidity | 31375 - [SC - Critical] Lack of Access control in poke function allows ... |
| 105 | Boost | Shardeum: Core | unknown | 33941 - [BC - Critical] A missing check for the type of a variable allo... |
| 155 | Audit Comp | Shardeum: Ancillaries III | typescript | 39626 [W\&A-Critical] malicious validator can overwrite any cycle data |
| 185 | Attackathon | Movement Labs | rust | [BC-Critical] Attacker can publish a blob that cannot be deserialized and shut down the movement chain |
| 230 | Attackathon | Movement Labs | go | [BC-Critical] attackers can cause total shutdown network by exploiting missing of blob size check in da lightn |
| 234 | Attackathon | Movement Labs | unknown | [BC-Critical] Attacker can halt chains operating in sequencer mode |
| 241 | Attackathon | Movement Labs | rust | [BC-Critical] Anyone can send a write_batch to the DA node, enabling a DOS attack that shuts down the network |
| 244 | Attackathon | Movement Labs | unknown | [BC-Critical] Missing Depths Checks in Cached TypeLayout leads to Network Divergence |
| 251 | IOP | Paradex | rust | [SC-Critical] The operator can perform unauthorized fund transfers. |
| 358 | Audit Comp | Base Azul | rust | 74480 bc critical gossip snappy decompression missing max gossip size check lets any peer dos base consensus |
| ... | | | 45 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
