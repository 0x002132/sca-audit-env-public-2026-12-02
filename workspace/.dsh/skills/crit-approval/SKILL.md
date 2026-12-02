---
name: crit-approval
description: 'Use when auditing typescript vault code for allowance and approval handling: the allowance is not decreased before the external call, so it can be spent twice. Triggers: "approval", "allowance and approval handling", "allowance\(|approve\(|increaseAllowance". Carries 4 CRITICAL corpus rows.'
language: typescript
area: vault
status: critical-corpus
findings: 4
corpus_ids: 450-72204
---

# Allowance and approval handling

## When this applies

4 CRITICAL corpus rows share this mechanism (typescript 2, solidity 1, unknown 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the allowance is not decreased before the external call, so it can be spent twice
- the spender is not the address that later pulls the funds
- infinite approval is granted to a contract the user cannot revoke cheaply

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `allowance\(|approve\(|increaseAllowance` |
| seed 2 | `transferFrom\(|spender` |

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
| 450 | Audit Competition | ENS | solidity | 90638 w a critical renew gate reads one name renew calldata spends on another |
| 468 | Audit Competition | ENS | typescript | 90896 w a critical apps portal remove user confirms removal from all roles the approved transaction revokes on |
| 591 | Audit Competition | ENS | typescript | 92761 w a critical inconsistent ens normalization makes manager submit an attacker owned label in a victim app |
| 72204 | Cyfrin Atum Tron Contracts | unknown | Smart contract wallets using Approved Hashes are limited to one active deposit at a time |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
