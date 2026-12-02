---
name: crit-reward-accounting
description: 'Use when auditing solidity staking code for reward accrual and distribution: the reward-per-share accumulator is not updated before a balance change. Triggers: "reward-accounting", "reward accrual and distribution", "reward_per_share|acc_reward|rewardPerToken". Carries 53 CRITICAL corpus rows.'
language: solidity
area: staking
status: critical-corpus
findings: 53
corpus_ids: 14-72802
---

# Reward accrual and distribution

## When this applies

53 CRITICAL corpus rows share this mechanism (solidity 37, unknown 9, javascript 7). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the reward-per-share accumulator is not updated before a balance change
- the last-update timestamp is written after the payout, so the same interval pays twice
- a new staker in the same block captures rewards earned before the deposit

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `reward_per_share|acc_reward|rewardPerToken` |
| seed 2 | `last_update|lastUpdateTime|timestamp` |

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
| 14 | Boost | Alchemix | solidity | 30671 - [SC - Critical] Reward token permanent freeze due to bulk call ... |
| 22 | Boost | Alchemix | solidity | 30898 - [SC - Critical] Call the deposit function before the distribute... |
| 28 | Boost | Alchemix | solidity | 30990 - [SC - Critical] Users can use Voterpoke to accrue Flux tokens i... |
| 34 | Boost | Alchemix | solidity | 31082 - [SC - Critical] Expired locks can be used to claim rewards |
| 37 | Boost | Alchemix | solidity | 31141 - [SC - Critical] Permanent freezing of unclaimed yield of reward... |
| 39 | Boost | Alchemix | solidity | 31163 - [SC - Critical] Malicious actor can acquire bribe rewards by bl... |
| 46 | Boost | Alchemix | solidity | 31223 - [SC - Critical] Disproportionate Rewards Manipulation in Bribesol |
| 48 | Boost | Alchemix | solidity | 31249 - [SC - Critical] malicious user can back-run Voterdistribute to ... |
| 59 | Boost | Alchemix | solidity | 31408 - [SC - Critical] Killed Gauge continue to accrue and steal rewar... |
| 60 | Boost | Alchemix | solidity | 31409 - [SC - Critical] Users can grief Bribe rewards forcing them to b... |
| 66 | Boost | Alchemix | solidity | 31466 - [SC - Critical] Wrong reward calculation leads to rewards being... |
| 69 | Boost | Alchemix | solidity | 31481 - [SC - Critical] Undound FLUX accrual through reset and merge |
| ... | | | 41 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
