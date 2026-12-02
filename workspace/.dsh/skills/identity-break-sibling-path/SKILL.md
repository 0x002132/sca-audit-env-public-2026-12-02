---
name: identity-break-sibling-path
description: 'Use when auditing any code where one path maintains an accounting identity and a sibling path changes one side of it without the other — the most common CRITICAL shape in the corpus (accounting 30% of finding-shaped criticals, theft 13%). Triggers: balance, totalSupply, rate, index, accrual, reward, shares, cap, capacity, budget, fee, debt, solvency, checkpoint, removal, refund, re-attribution.'
language: any
area: any
status: draft
sources: [docs/CRITICAL-CORPUS-READ.md, docs/TARGET-LEVEL.md, docs/LOOP-ROWS.md]
---

# Identity break by a sibling path

One sentence: an identity the program's own arithmetic relies on (`sum(balances)==balanceOf(pool)`,
`cap==consumed`, `rate*time==refill`, `totalVoting==sum(votes)`, `reward_per_unit*balance==accrued`)
holds on the path that was designed first and stops holding on a sibling path that changes one side
of it without the other — so every later actor settles against a number that no longer describes the
system.

## When this fires

- A money table (`balances[account][token]`, `supply`, `totalAssets`, `cap`, `budget`, `rewardDebt`)
  is written by more than one function, and one writer also moves the token it describes.
- A removal, refund, re-attribution, migration, pause or config write touches one side of the sum
  and leaves the other side describing a state that no longer exists.
- A consumer reads `canConsume`/`isHealthy`/`getPrice`/`balanceOf` as the authoritative decision while
  the authoritative call (`consume`, `settle`, `update`) computes its own number.
- An outstanding claim survives a path that was supposed to settle or cancel it, or a settled claim
  keeps its budget/allowance/nonce.

## Mechanism

The identity is the invariant; the defect is one write that does not pair. Corpus receipts, all
measured with bodies read (`docs/CRITICAL-CORPUS-READ.md`): `Voter.poke` missing `onlyNewEpoch` breaks
`totalVoting==sum(votes)`; `VestedZeroNFT.split()` writes the new NFT's fraction without reducing the
old one; unstaking decreases `totalSupply` while the tokens stay in the contract, so rewards accrue
against a supply that does not match custody; the same authorization admitted 100e18 of token A and
100e18 of token B because the digest bound only `(account, orderAddress)` while the check was per
token (`RelayFundingPool.sol:681`); a pool gated payout on `balances[account][token]` and never on
`balanceOf(pool)`, so a rebase broke solvency while the ledger said healthy
(`RelayFundingPool.sol:558`).

A second-entrypoint break is the same shape seen from the caller side: the first path's validation
is copied into the second path minus one clause. The 32 corpus bodies read show three shared shapes —
a sibling path that breaks an identity, a value read before the write that makes it final, and a
validation bypassable through another route.

## Procedure

1. Name the identity in the program's units before reading more code: write it as `identity=` with
   both sides (`sum(balances)==balanceOf(pool)`, `cap==consumed`, `rate*time==refill`,
   `totalVoting==sum(votes)`, `reward_per_unit*balance==accrued`).
2. List every writer of each side (`role_map`, `slice_packet`, the function table), and mark the
   writers that move tokens, mint/burn, re-attribute, refund, remove, migrate or pause.
3. For each unpaired writer, state the sibling that pairs and the clause it omits — the missing
   `onlyNewEpoch`, the missing `_requireOwned`, the missing token in the digest, the missing
   `balanceOf` read.
4. Execute both sides: measure the identity before and after the sibling path, and run the same
   timeline without the attacker step as the control. The victim's balance, in the victim's asset, is
   the delta; the attacker's gain may be 0.
5. Name the next actor who settles against the broken number (last withdrawer, next depositor,
   liquidator, referee) — an identity break with no later reader is a piece, not a band.

## Detection in a new repo

- `identity:` line in `TARGET-TYPE.md` (the folder's own invariant) and `MECHANISMS.tsv` rows for
  accrual, removal, re-attribution, cap, and checkpoint mechanisms.
- `grep` candidates: `balances[`, `totalSupply`, `cap`, `budget`, `_debit`, `_credit`, `_payOut`,
  `_receive`, `refund`, `remove`, `reset`, `migrate`, `setConfig`, `canConsume`, `isHealthy`.
- A writer whose guard is a role the unprivileged actor does not have is still a candidate when an
  unprivileged actor can *induce* the role-holder's call or choose the arguments it consumes.

## Proof

Execute the identity, not the narrative: a Foundry timeline that prints both sides before and after,
the failing assertion being the identity, the control timeline without the attacker step, and a
`trace=` under the arm's `poc/` with `forge_exit=0`. `severity_guard` refuses an accounting-shaped
claim with no `identity=`; `claim_judge` refuses a band that rests on a delta with no ratio
(`magnitude_gate` needs `asset_amount`), so state the pool/asset size the delta is measured against.

## Refusals

- A guard readable in source is not a refutation: execute the sibling path before writing `refuted`.
- A rebase, fee-on-transfer or oracle root is a third-party precondition — record it as
  `band=piece` with the precondition named, not as a converted claim.
- A caller-signed actor is not a third-party victim (consent is the signature, not the call path).
- Do not park a measured divergence because the attacker gained 0: the victim's standing is the band.
- Do not re-raise a shape whose marker is `prior-art:`/`dup:` — it pays zero; state the root difference.

## Sources

- `docs/CRITICAL-CORPUS-READ.md` — 1,043 criticals measured (268 report containers; 775 finding-shaped:
  accounting 30%, freeze 15%, access 14%, theft 13%; 96% of near-duplicate titles disagree on root).
- `docs/TARGET-LEVEL.md` — the three paying shapes, accounting/insolvency included.
- `docs/LOOP-ROWS.md` — the `identity=` field and the claim-row contract.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause.
