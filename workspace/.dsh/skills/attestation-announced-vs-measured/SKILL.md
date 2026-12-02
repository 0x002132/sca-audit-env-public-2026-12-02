---
name: attestation-announced-vs-measured
description: 'Use when auditing any language oracle code for announced versus measured value at an attestation or settlement door: state the invariant, the actor who can break it, and the asset at risk. Triggers: "attestation-announced-vs-measured".'
language: any
area: oracle
status: proven
sources: [relay-R9-01, relay-R9-11, relay-20261115-MI-M06-01]
---

# Announced versus measured value at an attestation or settlement door

One sentence: a component signs or books the value an instruction CLAIMS, while the
ledger it credits is backed by the value actually RECEIVED, and no downstream step
re-measures the difference.

## When this fires

- A signer, attestor, relayer or settlement service builds a message from a
  decoded instruction field (`data.amount`, `params.amount`, an event's `amount`)
  and that message later mints, credits or releases value.
- The same file or the same module already measures a balance delta on a sibling
  path (`post - pre`, `balanceOf` before and after, `token.balanceOf(vault)` after
  the transfer). Two ways to learn one number is the tell.
- The consumer of the signed message credits it without reading the source of
  truth: a mint on an oracle action, a credit line in a ledger, a released escrow.
- Fee-on-transfer, Token-2022 transfer fee, rebasing or tax tokens are in scope for
  the chain, because those are the inputs where "announced" and "received" differ
  by a measurable amount.

## Mechanism

- Measurement exists in the codebase, so the defect is an omission, not a design
  choice. Relay: `src/services/attestation/vm/solana-vm/index.ts:361-382` clamps a
  direct Token-2022 transfer to `postTokenBalance - preTokenBalance`, and
  `:648-671` computes solver-paid amounts the same way, while `:226` signs
  `decodedInstruction.data.amount` for the borsh `deposit_token` path.
- The consumer trusts the signature alone. Relay: `smart-contracts/contracts/RelayOracleV2.sol:393-424`
  checks the ORACLE_ROLE (`:401`), the EIP-712 digest (`:430-467`) and
  `markExecuted` (`:413`), then mints the signed amount; it never reads the
  depository, a deposit event or the vault.
- The shortfall becomes a claim on shared backing. Because the hub is one ledger
  and redemptions are paid from the depository's balance for that currency,
  credit issued against value that never arrived dilutes every other holder of
  that token id, and the last redeemers are the ones unpaid.

## Procedure

1. Find every place a value crosses a trust boundary as a message: `sign`,
   `attest`, `attestation`, `digest`, `predict`, `quote`, `receipt`.
2. For each, list the fields the message carries and, for each amount field, the
   line that produced it: an instruction payload, a decoded event, an ABI decode,
   or a measured delta. Write that list in the row; a claim on a digest without a
   field list is a guess.
3. At the consumer, read the credit path and name what it consults before it
   credits. "It verifies the signature" is not the question; the question is
   whether it reads the value the signature is supposed to represent.
4. Pick the input class where announced and received can diverge on this chain:
   fee-on-transfer mints, Token-2022 fee mints, rebasing tokens, wrapped natives,
   tokens with a transfer hook.
5. Build the differential: one deposit through the announced path, one through
   the measuring sibling, same amount, then a control with the announced path
   removed. The number that matters is the divergence, not the revert.

## Detection in a new repo

- Grep for `data.amount`, `decodedInstruction`, `params.amount`, `event.amount`
  and pair each hit with the nearest `balanceOf`/`balance_before`/`post_balance`
  in the same module. A file that has both is a candidate family.
- Grep the consumer for `hasRole|onlyOracle|verify.*signature` and then read the
  body: if the body has no call into the depository, vault or an RPC read, the
  signature is the only evidence the credit rests on.
- Check the token allowlist for the chain: if a fee-bearing or non-standard mint
  is accepted, the divergence has an input.

## Proof

- Two honest depositors plus one over-credited deposit, then redemption in the
  over-credited party's favour; the assertion is the honest holders' redeemable
  balance, not a revert. Relay measured: attested 7,500,000 against a vault delta
  of 7,125,000 for a 5 percent fee mint, and two holders redeeming 18,625,000 of
  19,000,000, with the control paying 19,000,000 in full.
- Executed runner: `cd targets/relay-protocol-oracle && node_modules/.bin/jest --config audits/relay-oracle-20261123/_poc/dilution-unbacked-mint/jest.config.json --runInBand --forceExit`
  -> 4 passed; the log keeps `oracle_credit=7500000 vault_delta=7125000 shortfall=375000`,
  `honest_paid=18625000 honest_loss=375000` and the control `honest_loss=0`.
- Name the boundary of the harness: if the payout side is a double, the claim is
  the over-attestation plus the arithmetic of the shortfall, and the report says
  so instead of implying a measured production payout.

## Refusals

- Refuse "the signer is trusted, so the amount is fine": the signer signs what it
  was told, and the instruction field is attacker-supplied.
- Refuse a claim whose only harm is that the depositor's own credit is wrong; the
  band needs the shortfall to land on holders who signed nothing.
- Refuse a band above HIGH when the payout ordering is modelled rather than
  read; a double that pays first come first served is not evidence of the
  production payout rule.

## Sources

- `audits/relay-oracle-20261123/relay-9-findings.md` (R9-01, R9-11, sibling table)
- `audits/relay-oracle-20261123/_poc/dilution-unbacked-mint/output.txt` (measured
  divergence, control, honest loss)
- `.dsh/findings/relay/a-token-2022-fee-mint-is-credited-at-its-announced-amount-so-oracle-signed-credi/`
  (the filed HIGH, with the boundary stated)
- `config/novelty-prior-claims.tsv` row `relay-20261115-MI-M06-01` (the EVM sibling
  of the same family; the fix that closed it measures at the deposit door)

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause.
