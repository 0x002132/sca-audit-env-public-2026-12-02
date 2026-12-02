---
name: integration-lock-bypass
description: "Use where a control (lock, limit, rate cap, allowlist) is enforced on one path but the same state is reachable through another path the control never sees: the integration surface is where the two paths meet. Triggers: lock bypass, rate limit, limit bypass, whitelist path, second entry, integration, adapter, wrapper."
language: any
area: any
status: proven
sources: ["solodit 3937 H-1: The transfer lock for leveraged position orders can be bypassed (HIGH)", "solodit 49804 A Zero Rate Limit with a Non-Zero Window Is Silently Unlimited (LOW)", "solodit 49802 (the same rate-limit root)"]
---

# Integration locks and limits that read one path and bind another — the bypassed control
## When this fires

A control exists (a transfer lock, a rate limit) but the integrated surface has a second path to
the same state. Corpus: 3937 "the transfer lock for leveraged position orders can be bypassed"
(HIGH) and 49804 "a zero rate limit with a non-zero window is silently unlimited" - the control's
SEMANTICS break at its boundary values.

## Mechanism

Integration composes two systems whose paths do not match one-to-one. The lock binds the main
path; the adapter/wrapper/alternate entry moves the same value unchecked. The zero/edge form: a
control parameter at its boundary value disables the control instead of maximizing it.

## Procedure

1. Enumerate the controls (lock/limit/cap) and for each enumerate EVERY path to the state it protects.
2. Execute the pair: move value through the protected path (blocked) vs the unprotected path
   (succeeds) at full wei; plus the boundary form: the control parameter at 0/1/max/max+1.
3. The fix-shaped bound: a single chokepoint all paths share, or a semantics fix at the boundary.

## Detection in a new repo

grep lock|limit|cap|rateLimit - then trace every writer of the state it guards; a writer that does
not pass the control is the row.

## Proof

Executed runner: the corpus receipts (3937 HIGH lock bypass; 49804 zero-limit semantics) plus this
workspace's boundary-census pairs (`forge test --match-contract Lane* -vvvv` family).

## Refusals

- A single chokepoint every path passes is refuted with the chokepoint named.
- A lock the protected user themselves controls is consent.

## Sources

- solodit 3937, 49804, 49802.

## Invariants

See INVARIANTS.tsv.

## Directive

No menu, no permission loop, no deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
