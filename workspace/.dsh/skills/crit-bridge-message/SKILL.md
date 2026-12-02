---
name: crit-bridge-message
description: 'Use when auditing rust bridge code for cross-chain message trust: the handler trusts a caller that any relayer can be, without proving the source chain and sender. Triggers: "bridge-message", "cross-chain message trust", "onMessage|receive_message|lzReceive". Carries 17 CRITICAL corpus rows.'
language: rust
area: bridge
status: critical-corpus
findings: 17
corpus_ids: 359-73775
---

# Cross-chain message trust

## When this applies

17 CRITICAL corpus rows share this mechanism (rust 12, unknown 4, go 1). They are prior art, not target evidence: the target still has to show the state.

## The shape of the defect

- the handler trusts a caller that any relayer can be, without proving the source chain and sender
- a message id is consumable more than once, or the failed-message path re-executes it
- the local and remote decimals or token addresses are assumed equal

## Grep seeds

| what | pattern |
|---|---|
| seed 1 | `onMessage|receive_message|lzReceive` |
| seed 2 | `source_chain|src_chain|remote` |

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
| 359 | Audit Comp | Base Azul | rust | 74513 bc critical unbounded snappy decompression in gossipsub message id fn causes pre validation cpu and memo |
| 360 | Audit Comp | Base Azul | rust | 74531 bc critical gossipsub message id computation snappy decompresses untrusted payloads without a decompress |
| 361 | Audit Comp | Base Azul | rust | 74556 bc critical base azul cl unbounded snappy decompression in gossipsub message id fn allows a single unaut |
| 362 | Audit Comp | Base Azul | rust | 74620 bc critical unbounded snappy decompression in base gossip message id computation increases node resource |
| 363 | Audit Comp | Base Azul | rust | 74656 bc critical gossip message id fn performs uncapped snappy decompression before deduplication enabling p2 |
| 364 | Audit Comp | Base Azul | rust | 74657 bc critical remote node dos via unbounded snappy decompression in gossip message processing |
| 365 | Audit Comp | Base Azul | rust | 75101 bc critical zk proof executor uses wrong azul precompile semantics allowing proofs for invalid l2 state  |
| 366 | Audit Comp | Base Azul | rust | 75246 bc critical remote snappy compressed p2p block gossip message can force excessive memory and cpu usage i |
| 367 | Audit Comp | Base Azul | rust | 75301 bc critical attacker can dos consensus gossip via unbounded snappy decompression in message id computati |
| 368 | Audit Comp | Base Azul | rust | 75305 bc critical unbounded memory allocation in gossip message processing allows unauthenticated attacker to  |
| 370 | Audit Comp | Base Azul | rust | 75485 bc critical unbounded snappy decompression in gossipsub message id fn causes per message memory spike of |
| 371 | Audit Comp | Base Azul | go | 75504 bc critical snappy decompression bomb in gossipsub message handler crashes base nodes |
| ... | | | 5 more rows in `CORPUS.tsv` |

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row (`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the reportability gate for exposure, consent and novelty passes.
