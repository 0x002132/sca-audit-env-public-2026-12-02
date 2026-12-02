---
name: transit-custody-boundary
description: 'Use when value from one party sits in an intermediary contract across a lifecycle boundary (a deposit awaiting activation, an epoch, a settlement, a queue entry) and the code reads its ownership or size before/after that boundary: find the state that records whose the value is, the moment it is written, and what happens when the window closes without the step that would have moved it. Triggers: held at, in transit, pending, queued, awaiting activation, before start, after start, snapshot, epoch, settlement, custody, escrow, intermediary, deposit address.'
language: any
area: vault
status: draft
sources: [docs/CRITICAL-CORPUS-READ.md, docs/PROMPT-RESEARCH.md, https://www.decurity.io/research/typical-vulnerabilities-in-lsd-protocols, corpus:1418, corpus:3449, corpus:2053, corpus:46, corpus:80]
---

# Custody in Transit — value held by an intermediary across a boundary

One sentence: while the value sits in the intermediary, the program must know whose it is at every
instant; the finding is the instant where no state does.

## When this fires

- A contract holds another party's value for a window before a step moves it on: deposit awaits
  activation, a queue awaits settlement, a bid awaits finalization, funds wait for an oracle answer.
- The window has a boundary write (`start`, `activate`, `epoch`, `settle`, `finalize`, `snapshot`,
  `markDone`) and the entitlement is read on one side of it.
- The program reads `balanceOf(intermediary)`, a cached total, or a snapshot to decide what a party owns.

## Mechanism

The value has three descriptions and they can disagree: the token balance the intermediary really holds,
the per-party record the program keeps, and the entitlement the party believes it has. The boundary write
usually updates one of them. The defect is a window where two disagree and no function can reconcile them
without a later step that the same window may never reach.

Concrete corpus and vendor instances (phrasebook, not answer key):
- value accumulates in an intermediate minter until a threshold, and the activation call can be front-run
  with different ownership credentials, so the in-transit balance belongs to the front-runner
  (Decurity LSD paper: `DepositContract.deposit()` front-run with attacker withdrawal credentials).
- a penalty or a price move lowers the intermediary's real balance below the per-party records
  (`custody < sum(records)` across the boundary; Decurity LSD paper, slashing vs issued derivatives).
- an entitlement is paid from what the intermediary held at the start of a period while the party's
  position changed inside that period (corpus 1418).
- a new era/epoch starts while value is still held for the previous one, so that value is unreachable
  under the new record set (corpus 3449; corpus 46/80 for epoch-to-claim transitions).
- a state that can be entered but whose held value no exit returns (`LIQUIDATION_IN_PROGRESS`, corpus 2053).

## Procedure

1. Name A (intermediary), B (owner), the value token, and the boundary write with `file:line`. If there
   is no boundary write, this is not the shape — stop.
2. Write the identity that must hold at every instant: `custody(A) == sum(records[B]) + in_transit`,
   and say which term the boundary write updates.
3. Enumerate every way the window can end: the normal step, a revert of that step, a second entry that
   starts a new window, and a party who leaves. For each, name the state that says whose the value is.
4. Measure the disagreement: run the window with the normal step and with the step made to fail; compare
   the intermediary's balance, the record, and the party's own asset in the same block. A control without
   the attacker step is required, and the victim delta is the party's own balance in its own token.
5. Find the remover: `removers=` every function that can move the in-transit value, with the type
   arguments instantiated. A window with no remover is `unreachable-state`; one whose remover needs a
   party who cannot act is `insolvency`; one whose record is overwritten by the next window is
   `accounting-state-corruption`.

## Detection in a new repo

Grep the intermediary for `balanceOf(address(this))`, `totalAssets`, `pending`, `inTransit`, `queued`,
`awaiting`, `snapshot`, `checkpoint`, then find the boundary write (`start`, `activate`, `epoch`,
`settle`, `finalize`, `markDone`). A read of the cached total and a read of the live balance on different
sides of the boundary is the candidate. Then check whether the per-party record is written at the same
moment as the transfer, or later, or not at all.

## Proof

- Executed timeline at `-vvvv`, trace kept, `forge_exit=0`.
- Numbers: intermediary balance before/during/after, per-party record, victim's balance in the victim's
  asset, and the same three in the control where the boundary step succeeds.
- `problem_class=` is one of `unreachable-state`, `accounting-state-corruption`, `insolvency`, `ordering`;
  `value-capture` on its own is refused as a claim (docs/TARGET-LEVEL.md).
- A converted claim names `identity=`, `removers=`, and `no_recoverer=` when no exit exists.

## Refusals

- The intermediary's balance belongs to the caller (the caller signed the deposit) — consent, not the
  shape; the test must show the value is B's while A holds it.
- A revert of the boundary step that atomically returns the value to B is a precondition, not a finding.
- A spike that needs the intermediary to hold a balance at the start of the attack transaction is out of
  scope when the program's own threat model says so; the in-flight window created by the same funding is
  inside it.
- Bounded loss with an existing remover is a piece: name it, do not raise it as the claim.

## Sources

- docs/CRITICAL-CORPUS-READ.md — 775 finding-shaped criticals; accounting 30%, freeze 15%, access 14%.
- docs/PROMPT-RESEARCH.md P6 — the operator's "held at A during X" shape and the four questions.
- Decurity, Typical vulnerabilities in LSD protocols — in-transit minting and slashing solvency.
- corpus ids 1418, 3449, 2053, 46, 80 — period-start entitlement, era transition, unreachable state.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause.
