---
name: crit-theft
description: 'Use when auditing solidity vault code for direct theft of funds: a path moves tokens or shares to an address that did not pay for them. Triggers: "theft", "direct theft of funds", "transfer\(|transferFrom\(|withdraw\(". Carries 23 CRITICAL corpus rows.'
language: solidity
area: vault
status: critical-corpus
findings: 23
corpus_ids: 3-73465
---

# Direct theft of funds

## When this applies

23 CRITICAL corpus rows share this mechanism (solidity 8, unknown 5, typescript 5, javascript 3, rust 2). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- a path moves tokens or shares to an address that did not pay for them
- the amount is unbounded or derived from a value the attacker supplies
- the transfer is a single permissionless call, not a sequence requiring a privileged mistake

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `transfer\(|transferFrom\(|withdraw\(` |
| seed 2 | `msg\.sender|signer|sender` |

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
| 3 | Boost | ZeroLend | solidity | 29031 - [SC - Critical] VestedZeroNFT tokens can be directly stolen thr... |
| 4 | Boost | ZeroLend | solidity | 29062 - [SC - Critical] Attacker can steal locked balance of staked nft... |
| 7 | Boost | ZeroLend | solidity | 29204 - [SC - Critical] Direct theft of Users VestedZeroNFT by using sp... |
| 9 | Boost | ZeroLend | javascript | 29288 - [SC - Critical] all NFTs can be stolen by calling VestedZeroNFT... |
| 30 | Boost | Alchemix | solidity | 31071 - [SC - Critical] User can steal bribes and prevent other users f... |
| 56 | Boost | Alchemix | solidity | 31386 - [SC - Critical] Malicious user can steal FLUX token by abusing ... |
| 63 | Boost | Alchemix | solidity | 31453 - [SC - Critical] The balance of RevenueHandler can be drained |
| 68 | Boost | Alchemix | javascript | 31472 - [SC - Critical] Stealing all revenue from the Alchemix protocol |
| 100 | Boost | Shardeum: Core | javascript | 33750 - [BC - Critical] Abusing setCertTime Transactions to drain node ... |
| 147 | Attackathon | Stacks | rust | [BC-Critical] The coordinator can submit empty BTC transactions to drain BTC tokens in the mu |
| 239 | Attackathon | Movement Labs | unknown | [BC-Critical] Attackers can drain TIA from nodes in networks running in sequencer mode |
| 400 | Audit Competition | ENS | typescript | 89456 w a critical renewal route prices and displays the normalized name but signs the raw label so a crafted  |
| ... | | | 11 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
