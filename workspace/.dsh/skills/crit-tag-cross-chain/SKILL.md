---
name: crit-tag-cross-chain
description: 'Use when auditing typescript bridge code for corpus tag: cross chain: the corpus labels this row Cross Chain; read the mechanism from the row itself before claiming it. Triggers: "tag-cross-chain", "corpus tag: cross chain", "cross". Carries 23 CRITICAL corpus rows.'
language: typescript
area: bridge
status: critical-corpus
findings: 23
corpus_ids: 181-70998
---

# Corpus tag: Cross Chain

## When this applies

23 CRITICAL corpus rows share this mechanism (typescript 9, solidity 6, javascript 5, unknown 2, rust 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the corpus labels this row Cross Chain; read the mechanism from the row itself before claiming it
- name the state that is wrong, the actor who owns it, and the permissioned step that reaches it
- a tag is metadata, not a root cause

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `cross` |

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
| 181 | Attackathon | Movement Labs | rust | [BC-Critical] Unintended Chain Split in Movement Full Node |
| 401 | Audit Competition | ENS | solidity | 89460 w a critical every ens registration overwrites the previous one s transaction history |
| 434 | Audit Competition | ENS | unknown | 90163 w a critical manager renewal route proves renewability from the normalized name but renews the raw label |
| 447 | Audit Competition | ENS | typescript | 90544 w a critical post confirmation unicode normalization substitutes an attacker owned primary name causing  |
| 451 | Audit Competition | ENS | solidity | 90639 w a critical transfer authorises the raw label moves the normalized label s token |
| 458 | Audit Competition | ENS | typescript | 90725 w a critical encoded labelhash confusion in portal deletion unregisters a different victim owned subname |
| 465 | Audit Competition | ENS | solidity | 90874 w a critical portal authorizes a literal bracket label decoy but changes the resolver of the embedded ha |
| 509 | Audit Competition | ENS | solidity | 91688 w a critical manager authorizes a canonical name victim to write to an attacker owned raw name resolver |
| 526 | Audit Competition | ENS | typescript | 92028 w a critical manager renew signs a transaction for a look alike name while the ui shows the victim s rea |
| 564 | Audit Competition | ENS | typescript | 92565 w a critical the explorer s extend flow renders the raw indexer name on every surface but signs the ensi |
| 565 | Audit Competition | ENS | typescript | 92568 w a critical profile editing authorizes the normalized name but encodes the raw route param so a crafted |
| 566 | Audit Competition | ENS | typescript | 92570 w a critical set primary name writes its forward legs against the raw name and signs the reverse leg aga |
| ... | | | 11 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
