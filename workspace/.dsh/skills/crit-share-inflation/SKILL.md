---
name: crit-share-inflation
description: 'Use when auditing solidity vault code for share price and first-depositor inflation: totalSupply == 0 lets the first depositor set the share price. Triggers: "share-inflation", "share price and first-depositor inflation", "totalSupply\(\) == 0|total_supply.*0". Carries 14 CRITICAL corpus rows.'
language: solidity
area: vault
status: critical-corpus
findings: 14
corpus_ids: 44-71379
---

# Share price and first-depositor inflation

## When this applies

14 CRITICAL corpus rows share this mechanism (solidity 9, unknown 3, typescript 1, javascript 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- totalSupply == 0 lets the first depositor set the share price
- a direct token transfer changes the ratio without minting shares
- the conversion rounds down for the depositor and up for the withdrawer

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `totalSupply\(\) == 0|total_supply.*0` |
| seed 2 | `deposit\(|mint\(|withdraw\(` |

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
| 44 | Boost | Alchemix | solidity | 31211 - [SC - Critical] Inflation Of Total Votes and Potential Freeze o... |
| 280 | Audit Comp | Belong | solidity | 56850 sc critical donation attack posible on staking sol because its totalasset uses asset balanceof&#x20; |
| 281 | Audit Comp | Belong | solidity | 56863 sc critical first depositor advantage |
| 283 | Audit Comp | Belong | solidity | 56896 sc critical staking contract is vulnerable to inflation attack making malicious 1st staker grief the fol |
| 284 | Audit Comp | Belong | solidity | 56907 sc critical attacker can steal first depositor s asset with inflation attack |
| 285 | Audit Comp | Belong | solidity | 56941 sc critical staking vault vulnerable to first depositor donation attack |
| 296 | Audit Comp | Alchemix V3 | solidity | 57360 sc critical unreconciled repayment fee transfer enables myt overpayment and tvl inflation |
| 299 | Audit Comp | Belong | unknown | 57401 sc critical erc4626 inflation attack vulnerability |
| 310 | Audit Comp | Belong | unknown | 57716 sc critical erc4626 inflation bug in staking contract |
| 311 | Audit Comp | Belong | typescript | 57736 sc critical first depositor attack is possible |
| 313 | Audit Comp | Belong | solidity | 57809 sc critical inflation of shares in staking contract |
| 317 | Audit Comp | Belong | solidity | 57924 sc critical the staking contract is suceptible to the classic first depositor exploit |
| ... | | | 2 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
