---
name: crit-governance-vote
description: 'Use when auditing solidity governance code for governance, voting and proposal power: voting power is read at execution time instead of at the proposal snapshot. Triggers: "governance-vote", "governance, voting and proposal power", "getVotes|voting_power|balance_at|snapshot". Carries 64 CRITICAL corpus rows.'
language: solidity
area: governance
status: critical-corpus
findings: 64
corpus_ids: 2-54533
---

# Governance, voting and proposal power

## When this applies

64 CRITICAL corpus rows share this mechanism (solidity 32, typescript 15, unknown 12, javascript 3, go 1, rust 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- voting power is read at execution time instead of at the proposal snapshot
- a transfer, delegation or withdrawal between snapshot and execution changes the outcome
- the quorum or threshold is computed from a total that the proposer can move

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `getVotes|voting_power|balance_at|snapshot` |
| seed 2 | `quorum|threshold|proposal` |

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
| 2 | Boost | ZeroLend | solidity | 28912 - [SC - Critical] Attackers can control the vote result and ampli... |
| 6 | Boost | ZeroLend | solidity | 29135 - [SC - Critical] OmnichainStakingsolunstakeLP and OmnichainStaki... |
| 8 | Boost | ZeroLend | solidity | 29211 - [SC - Critical] Voting manipulation cause by the possibility to... |
| 11 | Boost | Alchemix | solidity | 30650 - [SC - Critical] Infinite minting of FLUX through voterpoke |
| 13 | Boost | Alchemix | solidity | 30655 - [SC - Critical] Binary search does not correctly handle duplica... |
| 19 | Boost | Alchemix | solidity | 30814 - [SC - Critical] Wrong calculation of boost amount in Voterpoke |
| 23 | Boost | Alchemix | solidity | 30906 - [SC - Critical] Voterpoke can be called at will leading to a us... |
| 25 | Boost | Alchemix | solidity | 30925 - [SC - Critical] Manipulation of governance voting result by unl... |
| 33 | Boost | Alchemix | solidity | 31079 - [SC - Critical] Claiming bribes for epochs you didnt vote for l... |
| 36 | Boost | Alchemix | solidity | 31112 - [SC - Critical] Bribesolwithdraw doesnt update the totalVotings... |
| 38 | Boost | Alchemix | solidity | 31149 - [SC - Critical] Manipulation of governance voting result by unl... |
| 40 | Boost | Alchemix | solidity | 31184 - [SC - Critical] Deflating the total amount of votes in a checkp... |
| ... | | | 52 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
