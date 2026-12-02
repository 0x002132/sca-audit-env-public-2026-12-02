---
name: static-domain-separator-replay
description: "Use on any contract that verifies EIP-712 or typed-data signatures: a DOMAIN_SEPARATOR that is static, cached at deploy, or shared across contracts or chains lets one signature authorize more than the signer intended. Triggers: DOMAIN_SEPARATOR, eip712Domain, chainId, replay, cross-chain, cached separator."
language: any
area: any
status: proven
sources: ["corpus 48949 Potential replay attacks due to static DOMAIN_SEPARATOR", "corpus 57764 Vulnerable to cross-chain replay attacks due to static DOMAIN_SEPARATOR", "corpus 35932 L-07 cross-chain replay via static DOMAIN_SEPARATOR"]
---

# Static or cross-contract DOMAIN_SEPARATOR replay — the signature-binding class
## When this fires

A signature-verification surface computes or caches a domain separator. The corpus paid for its
absence repeatedly: 48949 "Potential replay attacks due to static DOMAIN_SEPARATOR", 57764 and
35932 "cross-chain replay attacks due to static DOMAIN_SEPARATOR" - one root, three findings.

## Mechanism

The domain separator is the signature's scope. A separator baked at deploy time (or shared by a
library across contracts) does not bind the current chain id or the current verifying contract, so
the same signature is valid in every deployment that shares it. The actor is anyone who observes one
signature; the victim is the signer whose signature authorizes a second state change they never
approved.

## Procedure

1. Find the separator construction; check each binding: chain id (live vs cached), verifying
   contract address, the type hash, and whether a fork or a second deployment shares it.
2. Execute the replay pair: sign once, verify on deployment A, replay the same payload on
   deployment B (or chain B); the second state change the signer never approved is the harm.
3. The nonce and expiry half: a bound separator without a nonce still replays within the valid
   window - check both.

## Detection in a new repo

grep DOMAIN_SEPARATOR, eip712Domain, chainId, _domainSeparator, keccak256(abi.encode( and check
every construction for a cached chain id or a constant contract address.

## Proof

Executed runners in this workspace:

- `forge test --match-contract FillCancelDecoder -vvvv` (audits/1inch-20261117 trace family):
  signature-payload binding checks across the LOP order family.
- The corpus receipts: 48949, 57764, 35932 (three programs, one root).

## Refusals

- A separator recomputed per call from block.chainid and address(this), with nonce and expiry
  bound into the payload, is refuted with the construction named.
- A replay that only works on a fork of the same chain is an accepted fork risk, not this class.

## Sources

- corpus 48949, 57764, 35932 (LOW-graded by those venues; the root is the same).

## Invariants

See INVARIANTS.tsv.

## Directive

No menu, no permission loop, no deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
