---
name: crit-timestamp
description: 'Use when auditing solidity staking code for time, deadline and period handling: the comparison is inclusive/exclusive the other way than the documented window. Triggers: "timestamp", "time, deadline and period handling", "block\.timestamp|now\b|clock::". Carries 14 CRITICAL corpus rows.'
language: solidity
area: staking
status: critical-corpus
findings: 14
corpus_ids: 21-616
---

# Time, deadline and period handling

## When this applies

14 CRITICAL corpus rows share this mechanism (unknown 6, solidity 4, typescript 2, rust 1, javascript 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the comparison is inclusive/exclusive the other way than the documented window
- block timestamps are manipulable within the tolerance the logic assumes
- a period of zero or a deadline in the past is accepted

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `block\.timestamp|now\b|clock::` |
| seed 2 | `deadline|expiry|duration` |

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
| 21 | Boost | Alchemix | solidity | 30860 - [SC - Critical] Wrong timestamp for totalVoting |
| 95 | Boost | Shardeum: Core | unknown | 33637 - [BC - Critical] In get_tx_timestamp a prototype pollution bri... |
| 96 | Boost | Shardeum: Core | unknown | 33638 - [BC - Critical] In remove_timestamp_cache a prototype polluti... |
| 107 | Boost | Shardeum: Core | unknown | 33963 - [BC - Critical] Crashing the network by filling timestamp cache... |
| 116 | Boost | Shardeum: Core | unknown | 34353 - [BC - Critical] Killing nodes by polluting tx timestamp cache o... |
| 118 | Boost | Shardeum: Core | unknown | 34476 - [BC - Critical] remove_timestamp_cache prototype pollution lead... |
| 202 | Audit Comp | Yeet | solidity | [SC-Critical] Loss of user funds during unstaking, while under the lockup period |
| 399 | Audit Comp | Quantus | rust | 89438 bc critical miner controlled future timestamps bypass reversible transfer cancellation windows and cause |
| 508 | Audit Competition | ENS | unknown | 91681 w a critical manager displays the victim s nfc expiry but renews an attacker owned raw nfd ens token |
| 510 | Audit Competition | ENS | typescript | 91698 w a critical crafted renew url renews an attacker s look alike name while the page displays the victim s |
| 514 | Audit Competition | ENS | javascript | 91731 w a critical renewal screen displays an expiry date computed from a different ens name than the one the  |
| 517 | Audit Competition | ENS | solidity | 91830 w a critical explorer renews a different ens name than it displays the victim pays to extend an attacker |
| ... | | | 2 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
