---
name: crit-unchecked-return
description: 'Use when auditing typescript payments code for ignored return value and silent failure: a low-level call''s success flag is never read. Triggers: "unchecked-return", "ignored return value and silent failure", "\.call\(|\.send\(|low_level". Carries 10 CRITICAL corpus rows.'
language: typescript
area: payments
status: critical-corpus
findings: 10
corpus_ids: 190-651
---

# Ignored return value and silent failure

## When this applies

10 CRITICAL corpus rows share this mechanism (typescript 6, javascript 2, rust 1, solidity 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- a low-level call's success flag is never read
- a token transfer's boolean is dropped
- a try/catch swallows the failure and the accounting continues

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `\.call\(|\.send\(|low_level` |
| seed 2 | `try |catch |require\(.*success` |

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
| 190 | Attackathon | Movement Labs | javascript | [BC-Critical] Blob sizes remain unchecked leading to chain halt |
| 375 | Audit Comp | Quantus | rust | 88628 bc critical balances transfer allow death debits the sender credits the recipient nothing and reports su |
| 386 | Audit Competition | ENS | typescript | 89314 w a critical manager v1 to v2 migration silently keeps an attacker s resolver and grants the attacker ro |
| 397 | Audit Competition | ENS | typescript | 89431 w a critical stale transaction success falsely completes later role revocations leaving resolver authori |
| 452 | Audit Competition | ENS | typescript | 90647 w a critical v1 v2 migration silently grants a third party address permanent in practice role set resolv |
| 457 | Audit Competition | ENS | typescript | 90702 w a critical v1 v2 migration silently grants a stale v1 controller role set resolver on the migrated nam |
| 470 | Audit Competition | ENS | typescript | 90907 w a critical the migration flow silently grants a third party permanent role set resolver over the user  |
| 492 | Audit Competition | ENS | solidity | 91337 w a critical v1 to v2 migration silently grants the v1 registry controller resolver authority over the b |
| 599 | Audit Competition | ENS | typescript | 92806 w a critical resolver role removal silently leaves role set data authority on chain |
| 651 | Audit Competition | ENS | javascript | 93135 w a critical unresolved record part role rows silently grant global resolver authority |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
