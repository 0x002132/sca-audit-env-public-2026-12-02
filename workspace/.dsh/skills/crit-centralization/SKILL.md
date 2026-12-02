---
name: crit-centralization
description: 'Use when auditing typescript governance code for privileged role and centralization risk: a role can move user funds or change the accounting without a timelock or a bound. Triggers: "centralization", "privileged role and centralization risk", "onlyOwner|admin|DEFAULT_ADMIN". Carries 79 CRITICAL corpus rows.'
language: typescript
area: governance
status: critical-corpus
findings: 79
corpus_ids: 98-73171
---

# Privileged role and centralization risk

## When this applies

79 CRITICAL corpus rows share this mechanism (typescript 37, javascript 20, unknown 16, solidity 6). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- a role can move user funds or change the accounting without a timelock or a bound
- the setter has no upper/lower bound and no event the monitoring relies on
- the pause or rescue path can be used to block withdrawals selectively

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `onlyOwner|admin|DEFAULT_ADMIN` |
| seed 2 | `set[A-Z]|update[A-Z]|pause\(` |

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
| 98 | Boost | Shardeum: Core | unknown | 33696 - [BC - Critical] Failure to validate golden ticket admin cert |
| 207 | Attackathon | Movement Labs | unknown | [BC-Critical] Decompressing a maliciously crafted blob leads to shutting down all Movement DA Light Nodes in a |
| 381 | Audit Competition | ENS | solidity | 89264 w a critical persistent root resolver authorization survives ens name transfer allowing former owners to |
| 382 | Audit Competition | ENS | typescript | 89270 w a critical manager profile page resolves records from the raw url name but owner expiry from the norma |
| 384 | Audit Competition | ENS | solidity | 89279 w a critical previous owner permanently controls what a transferred ens name resolves to |
| 387 | Audit Competition | ENS | typescript | 89336 w a critical v1 to v2 migration grants stale owners resolver control |
| 389 | Audit Competition | ENS | typescript | 89360 w a critical the name profile route resolves one url parameter as two ens names rendering an attacker s  |
| 392 | Audit Competition | ENS | typescript | 89395 w a critical unsafe owner fallback in the shared address resolver leads to irreversible transfer of ens  |
| 394 | Audit Competition | ENS | typescript | 89408 w a critical the manager profile page asks the attacker s resolver for the victim s node and renders the |
| 406 | Audit Competition | ENS | javascript | 89516 w a critical v1 v2 migration assigns the migrated name s resolver to a third party and grants them the r |
| 407 | Audit Competition | ENS | javascript | 89535 w a critical manager profile page renders an attacker chosen eth address next to a name s genuine owner |
| 410 | Audit Competition | ENS | typescript | 89585 w a critical critical name transfer resolves its recipient to the v1 registry controller not the erc 721 |
| ... | | | 67 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
