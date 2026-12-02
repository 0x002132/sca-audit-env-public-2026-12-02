---
name: crit-proxy-init
description: 'Use when auditing any language vault code for proxy, initializer and upgrade safety: the initializer can run twice, or on the implementation directly. Triggers: "proxy-init", "proxy, initializer and upgrade safety", "initialize\(|initializer|reinitializer". Carries 27 CRITICAL corpus rows.'
language: any
area: vault
status: critical-corpus
findings: 27
corpus_ids: 111-73695
---

# Proxy, initializer and upgrade safety

## When this applies

27 CRITICAL corpus rows share this mechanism (unknown 15, solidity 5, rust 3, typescript 3, javascript 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the initializer can run twice, or on the implementation directly
- the upgrade path replaces the implementation without a timelock or a storage-layout check
- a new variable is inserted before existing state in an upgradeable contract

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `initialize\(|initializer|reinitializer` |
| seed 2 | `delegatecall|upgradeTo|_authorizeUpgrade` |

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
| 111 | Boost | Shardeum: Core | unknown | 34020 - [BC - Critical] An alternative entry point with a separated but... |
| 227 | Attackathon | Movement Labs | rust | [BC-Critical] finite Deadlock of Transactions (No Automatic Timeout + Sequential Execution) on multisig implem |
| 240 | Attackathon | Movement Labs | rust | [BC-Critical] Attackers could force Nodes to process TraAttackers could force Nodes to process Transactions in |
| 258 | Attackathon | Plume Network | solidity | 51283 sc critical permanent freeze of user token due to unhandled partial fill refunds for swap via 1inch in d |
| 265 | plume-or-attackathon | solidity | 53022 sc critical funds are not properly refunded to user which calls for swap on the dex aggregator |
| 411 | Audit Competition | ENS | solidity | 89593 w a critical incorrect scope inference in the resolver roles editor leaves a removed user s resolver wid |
| 413 | Audit Competition | ENS | typescript | 89611 w a critical resolver remove user revokes only one name and leaves global address upgrade authority acti |
| 453 | Audit Competition | ENS | solidity | 90678 w a critical explorer remove user revokes one resolver scope leaving removed accounts with sibling name  |
| 459 | Audit Competition | ENS | unknown | 90770 w a critical remove user from all roles revokes one resolver scope and leaves address control authority  |
| 532 | Audit Competition | ENS | javascript | 92112 w a critical a direct registry url applies registry bit 0 to a resolver and grants address control |
| 540 | Audit Competition | ENS | typescript | 92257 w a critical resolver role editor upgrades a name scoped grant to resolver root submitting a broader tra |
| 559 | Audit Competition | ENS | solidity | 92545 w a critical removing a resolver user leaves root upgrade authority intact |
| ... | | | 15 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
