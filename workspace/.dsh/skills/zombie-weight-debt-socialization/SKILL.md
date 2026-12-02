---
name: zombie-weight-debt-socialization
description: "Use where a config change can leave a position owed-but-weightless: the position's debt survives at zero weight while its claims freeze and the loss socializes to other users. Triggers: config change, weight update, zero weight, freeze claims, socialized loss, bad debt redistribution, zombie position."
language: any
area: lending
status: proven
sources: ["CH-02 (nado zero-weight zombie debt: a config change leaves a position owed at zero weight while claims freeze and the loss socializes; executed receipt with removers/recovery)", "HackenProof OPENEDCA-98 (the quota-deletion accounting sibling, paid High)"]
---

# CH-02's mechanism — a zero-weight position whose debt socializes while claims freeze
## When this fires

A config writer (owner/quorum) can change weights/rates that positions were booked at. CH-02's
shape: a weight change to zero leaves the position still owing 71e18; claims after the zero-weight
window freeze; the weighted-product control clears the debt to 0. The loss socializes through the
shared accounting. Removers/recovery executed (the freeze half carries removers= and recovery=).

## Mechanism

Debt and weight are updated by different writers at different times. The gap between them is a
position whose obligation outlives its contribution - a zombie. The pool's accounting then either
socializes the shortfall or freezes the exit paths.

## Procedure

1. Find every config write that changes a weight/rate/limit used by booked positions.
2. For each, execute: change-then-claim vs claim-then-change at full wei; measure the third-party
   claimant's delta (CH-02: claims freeze after the window; control clears to 0).
3. The freeze half: removers= (every function that can empty the frozen state) and recovery= (the
   documented next step, executed once with its exit code).

## Detection in a new repo

grep setWeight|updateRate|setFactor|reconfigure - pair each with the positions booked under the old
value and their claim/exit paths.

## Proof

Executed runner: `forge test --match-contract LaneChConfigChange -vvvv`
(audits/nado-20261117/trace-closer-config.txt, exit 0) - 71e18 extracted, claims frozen,
the control clears the debt; removers=/recovery= recorded.

## Refusals

- If the config write is atomic with a position-wide rebooking, refuted with the rebooking named.
- A privileged config writer alone is not the finding - the finding is the THIRD-PARTY claimant
  frozen or overcharged by the gap (skill `precondition-band-high` routes the band).

## Sources

- CH-02 (executed receipt with removers/recovery) + OPENEDCA-98 (the paid quota-deletion sibling).

## Invariants

See INVARIANTS.tsv.

## Directive

No menu, no permission loop, no deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
