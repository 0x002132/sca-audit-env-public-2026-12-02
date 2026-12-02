---
name: crit-merkle-claim
description: 'Use when auditing typescript payments code for merkle claim and airdrop: the leaf does not bind the claimant address or the amount. Triggers: "merkle-claim", "merkle claim and airdrop", "merkle|proof|root". Carries 83 CRITICAL corpus rows.'
language: typescript
area: payments
status: critical-corpus
findings: 83
corpus_ids: 16-72738
---

# Merkle claim and airdrop

## When this applies

83 CRITICAL corpus rows share this mechanism (unknown 41, typescript 25, solidity 12, javascript 5). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the leaf does not bind the claimant address or the amount
- the claimed flag is written after the transfer
- the root can be replaced after claims started

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `merkle|proof|root` |
| seed 2 | `claimed\[|has_claimed` |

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
| 16 | Boost | Alchemix | solidity | 30683 - [SC - Critical] User can increase their unclaimed Flux token wi... |
| 17 | Boost | Alchemix | solidity | 30788 - [SC - Critical] User can increase their unclaimed Flux token wi... |
| 18 | Boost | Alchemix | unknown | 30800 - [SC - Critical] Stealing FLUX by claiming then merging position... |
| 27 | Boost | Alchemix | solidity | 30972 - [SC - Critical] Theft of unclaimed yield of the revenue in the ... |
| 32 | Boost | Alchemix | solidity | 31077 - [SC - Critical] RevenueHandler counts unclaimed tokens as new r... |
| 47 | Boost | Alchemix | solidity | 31242 - [SC - Critical] RevenueHandlercheckpoint allows users to claim ... |
| 50 | Boost | Alchemix | solidity | 31263 - [SC - Critical] RevenueHandlercheckpoint counts unclaimed rewar... |
| 61 | Boost | Alchemix | solidity | 31418 - [SC - Critical] the killed gauge collect claim amount |
| 77 | Boost | Alchemix | solidity | 31526 - [SC - Critical] A user is able to claim more bribes than they h... |
| 275 | Audit Comp | Alchemix V3 | solidity | 56702 sc critical claimredemption would not return all alasset that is not get converted to myt in some case |
| 327 | Audit Comp | Alchemix V3 | solidity | 58163 sc critical total loss of user funds in claim redemption&#x20; |
| 385 | Audit Competition | ENS | typescript | 89293 w a critical explorer resolver remove user confirms a full revocation and signs a single resource one le |
| ... | | | 71 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
