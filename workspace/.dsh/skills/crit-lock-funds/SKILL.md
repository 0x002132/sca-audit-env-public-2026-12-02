---
name: crit-lock-funds
description: 'Use when auditing solidity vault code for permanently locked or frozen funds: the state has no remover: name every function that can empty it and its exit code. Triggers: "lock-funds", "permanently locked or frozen funds", "withdraw\(|redeem\(|unstake\(". Carries 17 CRITICAL corpus rows.'
language: solidity
area: vault
status: critical-corpus
findings: 17
corpus_ids: 144-72487
---

# Permanently locked or frozen funds

## When this applies

17 CRITICAL corpus rows share this mechanism (solidity 8, rust 4, unknown 3, javascript 1, typescript 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the state has no remover: name every function that can empty it and its exit code
- the lock is reachable through a permissionless path, not only by the owner's own configuration
- recovery is the documented next step, run once, with the trace showing it still fails

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `withdraw\(|redeem\(|unstake\(` |
| seed 2 | `locked|is_locked|cooldown` |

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
| 144 | IOP | Fluid Protocol | rust | [SC-Critical] lock issue bricks the redeem functionality |
| 145 | IOP | Fluid Protocol | solidity | [SC-Critical] CRITICAL-02 / The contract could be permanently locked due to not reseting the |
| 203 | Attackathon | Movement Labs | rust | 41987 bc critical oversized blocks split the chain |
| 205 | Attackathon | Movement Labs | unknown | [BC-Critical] Using `blob.GetAll` instead of `blob.Get` for Celestia DA opens full nodes to fraudulent block a |
| 225 | Attackathon | Movement Labs | rust | [BC-Critical] Potential Deadlock or Panic Due to Concurrent Lock Acquisition in `TransactionPipe` |
| 232 | Attackathon | Movement Labs | rust | [BC-Critical] Deadlock in `submit_transaction()` |
| 302 | Audit Comp | Alchemix V3 | solidity | 57582 sc critical calling earmark one block apart skips the block s earmark value |
| 306 | Audit Comp | Belong | javascript | 57628 sc critical improper transfer can lead to funds been frozen |
| 307 | Audit Comp | Belong | solidity | 57635 sc critical erc4626 share transfers desynchronize time lock ledger blocking standard withdrawals for rec |
| 312 | Audit Comp | Alchemix V3 | solidity | 57774 sc critical redemption earmark mechanism can be permanently blocked via single block earmark calls |
| 318 | Audit Comp | Belong | solidity | 57932 sc critical attacker can bypass stake lock |
| 345 | Audit Comp | Alchemix V3 | solidity | 58531 sc critical querygraph function zero return bug causing tracking earmarking failure over progressive blo |
| ... | | | 5 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
