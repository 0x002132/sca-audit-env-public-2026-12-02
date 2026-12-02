---
name: fee-window-bad-debt-composition
description: "Use where two individually bounded fee leaks touch one position over time: each leak is dust per step, the composition over N steps and queued claims leaves bad debt the position can never repay. Triggers: fee drift, queued claims, withdrawal fee, last writer, absorption, bad debt, N requests one price."
language: any
area: lending
status: proven
sources: ["CH-03 (nado fee-window bad debt: two bounded leaks composing 35e6 per position under the N=3 law; executed scaling receipts)", "corpus 23584 Queued Deposits/Withdrawals Exposed to Unbounded Fee and Price Slippage (queued positions exposed to fee movement)"]
---

# CH-03's mechanism — two bounded fee leaks composing bad debt on queued positions
## When this fires

Fee leaks exist that are each bounded and dust-shaped: a rounding that favours one side by wei per
step, and a fee rewrite inside the request window. CH-03's shape: N requests signed at fee 5e18 all
reimbursed at a rewritten 20e18 (last-writer absorption), plus the per-window rounding - each
bounded alone, composed: 32925000000000006789 wei absorbed and 35e6 of bad debt per position under
the N=3 scaling law, measured twice independently.

## Mechanism

The position's collateral is finite; the leaks per step are each dust. Composition over the queue's
lifetime (N requests, M windows) crosses the collateral. The bad debt then socializes or freezes the
claimants.

## Procedure

1. Enumerate the fee/rounding leaks per step at full wei (sign included).
2. Compute the composition bound: leak_per_step x steps_until_expiry vs the position's collateral.
3. Execute the scaled pair (N requests in one window vs N windows): measure absorbed + bad debt
   (CH-03: the N=3 law, both orderings).

## Detection in a new repo

grep fee|rate|premium applied to queued or pending requests - any fee re-derived between signing
and settlement, plus any per-step rounding on the same path.

## Proof

Executed runner: `forge test --match-contract LaneChScale -vvvv`
(audits/nado-20261117/trace-closer-scale.txt, exit 0) - the composed delta and the control's 0.

## Refusals

- If the queue is bounded so N can never cross the collateral, refuted with the cap named.
- A single leak alone is dust - the finding is the composition bound, stated as a formula.

## Sources

- CH-03 (executed receipts, N=3 law) + corpus 23584 (queued exposure sibling).

## Invariants

See INVARIANTS.tsv.

## Directive

No menu, no permission loop, no deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
