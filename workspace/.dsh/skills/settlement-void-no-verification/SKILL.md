---
name: settlement-void-no-verification
description: "Use on any settlement/finalize/close path that declares a state done on behalf of another component: if it never verifies the dependent step actually happened, it can finalize a void - the dependent side loses while the entry says success. Triggers: settle, finalize, close, markDone, commit, attest, verification-free settlement, cross-component."
language: any
area: bridge
status: proven
sources: ["T-15 (nado settlement void: the clearinghouse settles without verifying the dependent price step; executed receipt, recovery=none)", "corpus 17000 Lack of success check of the Timelock executeTransfer() return (the unchecked-settlement shape)"]
---

# T-15's mechanism — a settlement that finalizes without verifying its dependent step
## When this fires

Two components share a settlement: one declares the flow done (T-15: the clearinghouse settles a
quote without verifying the price step that the quote depends on). The settling side books success;
the dependent side's state never materializes. Measured: 35e6-scale void with recovery=none.

## Mechanism

The settle entry trusts the caller's declaration instead of reading the dependent component's
completed state. Cross-component trust without verification = a void settlement is indistinguishable
from a real one.

## Procedure

1. Map every finalize/settle/close entry and its dependent step (what must be true before it?).
2. For each, check the verification: does the entry read the dependent state, or trust calldata?
3. Execute: settle with the dependent step absent vs present; measure the dependent side's delta
   (T-15's pair: the void settles, the counterparty's leg is worth 0; the verified control refuses).

## Detection in a new repo

grep settle|finalize|commit|markDone - then for each, find what other component it claims happened
and whether the entry reads that component's state.

## Proof

Executed runner: `forge test --match-contract *Settle* -vvvv` (audits/nado-20261117/trace-settlement-void.txt
family, exit 0) - the void settles and the control refuses; recovery=none executed.

## Refusals

- A settle that reads and checks the dependent state is refuted with the read line named.
- A revert on the dependent side is fail-closed (precondition), not this class.

## Sources

- T-15 (executed receipt) + corpus 17000 (the unchecked-success sibling).

## Invariants

See INVARIANTS.tsv.

## Directive

No menu, no permission loop, no deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
