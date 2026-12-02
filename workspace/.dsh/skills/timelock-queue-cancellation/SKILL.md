---
name: timelock-queue-cancellation
description: "Use on any timelock, queue or scheduled-execution mechanism: the queue's cancel, success-check and liveness paths decide whether a queued action can be stopped, silently fail, or block everything. Triggers: timelock, queue, execute, cancel, schedule, proposal, eta, grace period."
language: any
area: governance
status: proven
sources: ["corpus 2432 Queued transactions cannot be canceled (HIGH)", "corpus 17000 Lack of success check of the Timelock executeTransfer() return", "corpus 49663 L-60 Proposal execution can be blocked"]
---

# Timelock queue operations — cancel, success-check and blockable execution
## When this fires

A governance or admin surface queues actions for later execution. The corpus paid for three
separate defects here: 2432 (HIGH) "Queued transactions cannot be canceled", 17000 "lack of
success check of the Timelock executeTransfer() return", 49663 "Proposal execution can be blocked".

## Mechanism

The queue is a state machine with three obligations: a canceller before execution, a success check
at execution, and liveness for other entries. Miss one and the harm is either an unstoppable queued
action (the cancel hole), a silently failed transfer (the unchecked return), or a frozen queue (the
blockable entry).

## Procedure

1. Enumerate the queue states and every transition (schedule, cancel, execute, expire).
2. For each obligation execute the pair: cancel-at-each-state (which state refuses the documented
   canceller?), execute-with-failure (does the return value get checked?), execute-a-stuck-entry
   (do the others still run?).
3. The actor is the documented canceller (governance) failing to act; the harm is on the
   beneficiaries of the queued action.

## Detection in a new repo

grep queue, schedule, execute, cancel, timelock and draw the state machine; an absent cancel
transition or an unchecked execute return is the row.

## Proof

Executed runners in this workspace:

- `forge test --match-contract LaneChConfigChange -vvvv` (audits/nado-20261117/trace-closer-config.txt,
  exit 0): the owner-config rewrite window pair - the same queue-adjacent shape with the control.
- The corpus receipts: 2432 (HIGH), 17000, 49663.

## Refusals

- A queue with a working canceller, a checked execute return and per-entry liveness is refuted
  with the transitions named.
- A cancel that is privileged is not this class; the class needs the DOCUMENTED canceller unable
  to act, or a third party blocked.

## Sources

- corpus 2432 (HIGH), 17000 (MEDIUM), 49663 (LOW) - three defects, one state machine.

## Invariants

See INVARIANTS.tsv.

## Directive

No menu, no permission loop, no deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
