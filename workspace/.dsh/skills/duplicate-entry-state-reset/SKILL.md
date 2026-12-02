---
name: duplicate-entry-state-reset
description: "Use where a reset, re-queue or re-enroll path can push an element into a collection twice: duplicate entries corrupt every iteration, count and sum over it. Triggers: reset, re-add, push, enqueue, array, list, duplicate, enumeration."
language: any
area: any
status: proven
sources: ["HackenProof OPENEDCA-118 Duplicate entries in users array due to quota reset leads to enumeration (paid, zcai)", "GRP2-15 (nado duplicate leftCancels map)", "S-28-03 (nado duplicate-index writer risk)"]
---

# Duplicate entries from state reset — the collection class the venue pays

## When this fires

A reset or re-enroll path adds an element to a collection without checking membership. The venue
paid for exactly this: OPENEDCA-118 "Duplicate entries in users array due to quota reset leads to
enumeration" (zcai).

## Mechanism

The same identity exists twice in one collection. Every loop over it now double-counts (rewards,
quotas, sums), every membership check is ambiguous, and iterators that expect uniqueness break.
The actor is anyone who can trigger the reset/re-add (often the entry owner); the victims are the
accounts whose share is diluted by the double count.

## Procedure

1. Find every push/add/enqueue and its membership guard (contains, require(!set[x])).
2. Find every reset/clear/re-enroll path that bypasses or clears the guard.
3. Execute: add, reset, add the same element; run the consuming loop and measure the double count
   against the control in the smallest unit.
4. The named sibling in this workspace: duplicated cancel-markers in one map (GRP2-15) and a
   duplicate-index writer risk (S-28-03) - same class, different surface.

## Detection in a new repo

grep push(, add(, enqueue and check each for a membership guard; then grep the guards' writers
(delete, clear, reset) for one that removes the guard state without removing the element.

## Proof

Executed runners in this workspace:

- `forge test --match-contract LaneChDuplicateCancel -vvvv`
  (audits/nado-20261117/trace-duplicate-leftcancels.txt, exit 0): GRP2-15 (duplicate leftCancels map key at a self-signed
  degenerate maker) and S-28-03 (duplicate-index writer risk) - source-probed rows.
- The venue's own paid receipt: OPENEDCA-118 (Low, zcai).

## Refusals

- A collection with an enforced membership guard on every add path is refuted with the guard named.
- If the only effect is an iterator inconvenience with no value or count delta, the row is parked
  as low/medium - this class earns its band from the double count, not from the duplicate itself.

## Sources

- HackenProof OPENEDCA-118 (Low, zcai) - the paid row.
- audits/nado-20261117 GRP2-15 + S-28-03 rows - the workspace rows.

## Invariants

See INVARIANTS.tsv.

## Directive

No menu, no permission loop, no deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
