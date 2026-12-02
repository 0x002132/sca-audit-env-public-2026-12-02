---
name: transfer-hook-callback-reentrancy
description: "Use on any token surface where a transfer can invoke code (ERC777 hooks, ERC1363, transfer-hook tokens, ERC20Plugins callbacks, SPL transfer-hook): the callback lands while the accounting is mid-update and the reentered path reads the half-written state. Triggers: transfer hook, tokensReceived, onTransferReceived, callback, reentrancy, ERC777, ERC1363, plugin notification."
language: any
area: any
status: proven
sources: ["solodit 70526 Token Callback Reentrancy (HIGH)", "solodit 9070 [H-10] Token Callback Reentrancy (HIGH)", "solodit 55413 prevent reentrancy (LOW, the same family)"]
---

# Transfer-hook and token-callback reentrancy — the callback the accounting has not finished yet
## When this fires

A token transfer invokes code (the corpus's "Token Callback Reentrancy", 70526/9070). The hook
callback lands between the caller's state write and its completion; the reentered path reads the
half-written state. This workspace already measured the shape twice: the ERC20Plugins notification
chain (the write of the plugin balance precedes the callback — DP-143's executed ordering) and the
LOP invalidator write before every taker-supplied callback (OrderMixin.sol:339-345 before :363).

## Mechanism

The transfer is not atomic with respect to code execution: the hook runs BEFORE the transfer's
accounting settles. A reentrant call sees the old balance (double-spend shape) or the new one
before the sum updates (drain shape).

## Procedure

1. Find every transfer/withdraw path on hook-capable tokens and order its writes vs external calls.
2. Execute the pair: reenter at the callback vs the control (a non-hook token) at full wei.
3. The bound that closes it: write-before-call ordering, a reentrancy guard, or hook rejection -
   name the line.

## Detection in a new repo

grep tokensReceived|onTransferReceived|transferHook|_updateBalances|_afterTokenTransfer and check
each callback site for the write ordering.

## Proof

Executed runner: `forge test --match-contract CollectionResetTest -vvvv`
(audits/1inch-20261117/trace-deps-collections.txt family, exit 0) — the plugin notification
ordering executed; and LOP's `OrderMixin.sol:339-345` write-before-callback (DP-143).

## Refusals

- Write-before-call ordering with an executed reentry probe that lands in a bounded remainder is
  refuted with the ordering cited.
- A hook that only runs after the accounting settles is not this class.

## Sources

- solodit 70526, 9070, 55413.

## Invariants

See INVARIANTS.tsv.

## Directive

No menu, no permission loop, no deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
