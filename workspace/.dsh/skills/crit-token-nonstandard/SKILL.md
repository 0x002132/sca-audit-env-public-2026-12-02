---
name: crit-token-nonstandard
description: 'Use when auditing any language vault code for non-standard token behaviour: a transfer that returns false is treated as success. Triggers: "token-nonstandard", "non-standard token behaviour", "safeTransfer|transfer\(.*\).*;". Carries 6 CRITICAL corpus rows.'
language: any
area: vault
status: critical-corpus
findings: 6
corpus_ids: 257-72202
---

# Non-standard token behaviour

## When this applies

6 CRITICAL corpus rows share this mechanism (unknown 4, solidity 1, typescript 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- a transfer that returns false is treated as success
- a rebasing or fee-on-transfer token breaks the internal accounting
- a token with more than 18 decimals overflows the conversion

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `safeTransfer|transfer\(.*\).*;` |
| seed 2 | `balanceOf\(.*\).*==` |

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
| 257 | Attackathon | Plume Network | solidity | 49863 sc critical dex aggregator erc20 token theft |
| 573 | Audit Competition | ENS | typescript | 92593 w a critical explorer s extend flow charges the user to renew a stranger s ens name instead of the one s |
| 70999 | Cyfrin Mode Earnm | unknown | Transferring mystery boxes bricks token redemption |
| 71293 | Cyfrin Zaros | unknown | Attacker can burn `USDToken` from any user |
| 71375 | Cyfrin Securitize Vault V1 | unknown | Unsafe ERC20 Operations should not be used |
| 72202 | Cyfrin Atum Tron Contracts | unknown | `USDT` tokens on TRON used as deposits will be permanently stuck in `Escrow` contract as `Escrow::release, ref |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
