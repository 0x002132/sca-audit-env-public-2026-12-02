---
name: signature-replay
description: Use on any contract that verifies an off-chain signature — check domain, chain id, nonce, target address and malleability, then replay the same signature twice or on a sibling contract; prove it by a second state change the signer never authorised.
area: auth
language: solidity
status: draft
sources: ["2105", "7110", "1535", "docs/mechanism-coverage.md"]
---

# signature-replay

A signature authorises one message. Every field the message does not bind is a field
an attacker chooses.

## When this fires

- `ecrecover(`, `ECDSA.recover`, `isValidSignature`, `permit(`, meta-transactions,
  order books, relayers, batch approvals.
- The hash is built from `keccak256(abi.encodePacked(...))` or from a struct with a
  `nonce` the contract never increments.
- Two deployments of the same implementation exist (mainnet + L2, or two pools).

## Mechanism

The signed payload and the executed action must describe the same thing. Five fields
are commonly missing:

| missing binding | replay surface |
|---|---|
| chain id | same signature valid on a fork or another chain |
| verifying contract | same signature valid on a sibling contract |
| verifying contract taken from order data | two deployments that share the substituted value produce the same digest; the signature verifies on both |
| nonce / deadline | same signature used twice, or used after expiry |
| action parameters (amount, recipient) | signature for 1 unit executes 1000 |
| signer set / threshold | one signer satisfies an `m of n` check |

Malleability is separate: `ecrecover` accepts both `(v, s)` and `(v', s')` for the
same key unless `s` is constrained, which breaks any dedup keyed on the signature
bytes.

## Procedure

1. Reconstruct the digest exactly as the contract does; print it.
2. Sign with account A for the smallest allowed action.
3. Submit it; then submit the same bytes again (replay), on a sibling contract
   (cross-contract), and with the recipient changed (binding).
4. Read the state the signer never authorised — balance, allowance, role.
5. Read the domain fields one at a time and ask which value the contract computed
   instead of `address(this)`: a verifying contract taken from a product id, a market
   id, a pool id or a caller-supplied parameter is the address of no contract at all,
   so two deployments that share that id share one signature. Instantiate the second
   deployment in the harness and submit the first deployment's bytes to it; the
   second state change the signer never authorised is the proof.
6. Control: add the missing field to the digest — or substitute the real
   `address(this)` for the order-derived value — and show the second submission
   reverting.

## Detection in a new repo

`rg -n "ecrecover|recover\(|toEthSignedMessageHash|DOMAIN_SEPARATOR|nonce|deadline"`

Then inspect every struct passed to `abi.encode` for a field the contract later
ignores. `code_map.py` `PATHS.tsv` shows which functions are `vis=public` and take a
`bytes signature` parameter.

## Proof

- The digest, the signature, the first transaction hash and the second.
- The state delta after the second submission, with the signer's address in the
  trace.
- Control: the same signature rejected once the digest binds the missing field.

## Refusals

- A signature verified but never used to authorise state is not a finding.
- A frontend that omits `chainId` while the contract enforces it is a UI bug.
- `permit` replay blocked by a nonce increment is the expected behaviour; show the
  increment.

## Sources

- Finding 2105 — signature verification defect with state impact.
- Finding 7110 — signature/authorisation path.
- Finding 1535 — replayable authorisation.
- `docs/mechanism-coverage.md` — signed material families, §6 signed-URL generator.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause. Deleting that sentence is a defect.
