---
name: crit-signature-replay
description: 'Use when auditing javascript bridge code for signature, nonce and replay: the signed payload omits chain id, verifying contract, nonce or an expiry. Triggers: "signature-replay", "signature, nonce and replay", "ecrecover|recover\(|verify_signature". Carries 28 CRITICAL corpus rows.'
language: javascript
area: bridge
status: critical-corpus
findings: 28
corpus_ids: 94-72520
---

# Signature, nonce and replay

## When this applies

28 CRITICAL corpus rows share this mechanism (javascript 11, unknown 10, typescript 4, solidity 2, rust 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the signed payload omits chain id, verifying contract, nonce or an expiry
- the nonce is marked used after the effect, or not at all on one branch
- ecrecover accepts a malleable (v, r, s) or does not reject address(0)

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `ecrecover|recover\(|verify_signature` |
| seed 2 | `nonce|domain_separator|chain_id` |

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
| 94 | Boost | Shardeum: Core | javascript | 33632 - [BC - Critical] Signature forgery on behalf of other nodes lead... |
| 123 | Audit Comp | Shardeum: Core II | unknown | [BC-Critical] Absence of signature deduplication for receipt in the binary_repair_oos_account |
| 146 | Attackathon | Stacks | unknown | [BC-Critical] SBTC Signer WSTS implementation allows nonce replays such that a malicious sign |
| 149 | Audit Comp | Shardeum: Core III | javascript | [BC-Critical] tricking legit node to sign their own apoptosis request payload |
| 157 | Audit Comp | Shardeum: Core III | javascript | [BC-Critical] Bypass certificate signing validation by double counting signatures due to capitalization |
| 158 | Audit Comp | Shardeum: Core III | javascript | [BC-Critical] bypass certificate signing validation by double counting signatures |
| 161 | Audit Comp | Shardeum: Core III | javascript | [BC-Critical] Bypass `SetCertTime` transaction signature check #1 |
| 162 | Audit Comp | Shardeum: Core III | javascript | [BC-Critical] Bypass `SetCertTime` transaction signature check #2 |
| 164 | Audit Comp | Shardeum: Core III | javascript | [BC-Critical] Bypass certificate signing validation by double counting signatures due to signature malleabilit |
| 170 | Audit Comp | Shardeum: Core III | javascript | [BC-Critical] Signature forgery on behalf of network nodes using binary_sign_app_data endpoint |
| 171 | Audit Comp | Shardeum: Ancillaries III | typescript | 39893 [W\&A-Critical] malicious validator can modify txid in global transactions |
| 176 | Audit Comp | Shardeum: Core III | javascript | [BC-Critical] Tricking nodes into signing nearly-arbitrary data |
| ... | | | 16 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
