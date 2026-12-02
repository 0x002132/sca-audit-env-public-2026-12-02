---
name: concurrent-fulfillment-overwrite
description: "Use where two fulfillments, deposits, withdrawals or oracle answers can land in one slot keyed by an identifier one of them chose or overwrote: the second writer silently takes the first writer's accounting. Triggers: fulfillment, slot, key, request id, overwrite, concurrent, queue deposit, withdrawal queue."
language: any
area: oracle
status: proven
sources: ["corpus 20967 Concurrent Oracle Fulfillments Overwrite House IDs leading to incorrect accounting", "corpus 23584 [M-02] Queued Deposits/Withdrawals Exposed to Unbounded Fee and Price Slippage"]
---

# Concurrent fulfillment overwrites — two writers, one identifier
## When this fires

A settlement or fulfillment path stores its result in a slot keyed by an id. The corpus paid for
exactly this: 20967 "Concurrent Oracle Fulfillments Overwrite House IDs, which leads to incorrect
accounting" and 23584 "Queued Deposits/Withdrawals Exposed to Unbounded Fee and Price Slippage".

## Mechanism

The slot key does not bind the fulfiller's own request identity (or the counter allows two live
requests to map to one key). The second writer overwrites the first, and the accounting downstream
charges or pays the wrong party. The actor is any concurrent caller; the victim is the first
fulfiller whose entry is replaced.

## Procedure

1. Find every storage slot keyed by an id produced by a counter or named by the caller.
2. Execute the pair: two concurrent requests mapping to one key (the overwrite) vs the control
   (distinct keys); measure who ends up owning the slot's accounting.
3. The binding half: does the key include the caller identity and the request hash, or only a
   shared counter?

## Detection in a new repo

grep mappings keyed by requestId/houseId/nonce/idx and check each for a uniqueness enforcement
and a caller binding at write time.

## Proof

Executed runners in this workspace:

- `forge test --match-contract LaneChDuplicateCancel -vvvv` (audits/nado-20261117 lane-grp2 family):
  the duplicate-key shape executed with the reversed control.
- The corpus receipts: 20967, 23584.

## Refusals

- A slot whose key binds (caller, request hash) with an enforced uniqueness check is refuted with
  the write site named.
- An overwrite that only affects the caller's own entry is self-harm, not this class.

## Sources

- corpus 20967 (MEDIUM), 23584 (MEDIUM) - two programs, one mechanism.

## Invariants

See INVARIANTS.tsv.

## Directive

No menu, no permission loop, no deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
