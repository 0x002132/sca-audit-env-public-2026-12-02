---
name: quote-execution-slippage
description: "Use wherever a quote, rate or fee is computed at one time and paid at another: the drift between the quote and the execution lands on whoever did not set the bound. Triggers: quote, rate, deadline, slippage, fee change, price change, re-quote, stale."
language: any
area: any
status: proven
sources: ["HackenProof OPENEDCA-109 Redemption Slippage: No Protection Against Price/Fee Changes (paid, maketer)", "CH-03 (nado fee drift between request and settlement, executed receipt)", "OS-31/OS-33 (latency-relay fee rows)"]
---

# Quote-execution window on the price/fee axis — the venue's paid shape
## When this fires

A fee, price or amount is derived from live config or live market state at one step and settled at a
later step, with no bound tying the two. The venue paid for exactly this: OPENEDCA-109 "Redemption
Slippage: No Protection Against Price/Fee Changes" (maketer).

## Mechanism

The window between the quote and the execution is unpriced. Whoever moves the config or the market
inside the window shifts value onto the party who signed the earlier number: the payer pays a fee
that did not exist when they committed, or receives an asset repriced since they committed. The
actor is the config writer or the market; the victim is the committing counterparty - if the victim
is the only one who can move the value, the row is consent.

## Procedure

1. Find every pair (computed value, consumed value) where the two reads happen at different times.
2. Execute the window: value A at commit time, value B at settlement time; measure the delta in the
   smallest unit and name who moves A to B and who bears the delta.
3. The bound half: is there a signed bound (min-out, max-fee, deadline)? A signed bound that the
   user sets themselves refutes the row; a bound that is missing or defaulted is the finding.
4. Multi-request edges count: N queued requests at price P all reimbursed at the one rewritten
   price (the CH-03 shape) is the same window at scale.

## Detection in a new repo

grep deadline, minAmountOut, maxFee, quote, rate and pair every writer of those values with every
reader. A writer inside the commit-settlement window is the probe.

## Proof

Executed runners in this workspace:

- `forge test --match-contract LaneChConfigChange -vvvv` (audits/nado-20261117/trace-closer-config.txt,
  exit 0): one signature collected at fee 5e18 landed at 20e18 (15e18 moved) after a config rewrite
  in the window; the control with the bound present moved 0.
- The venue's own paid receipt: OPENEDCA-109 (Medium, maketer).

## Refusals

- A user-signed min-out/max-fee bound that actually bounds the payment refutes the row.
- The window's mover must not be the victim; if the only harmed party is the one who changed the
  config or signed the price, the row is consent.

## Sources

- HackenProof OPENEDCA-109 (Medium, maketer) - the paid row.
- audits/nado-20261117/report-ch03.json + CH-02 config rows (executed receipts) - the workspace rows.

## Invariants

See INVARIANTS.tsv.

## Directive

No menu, no permission loop, no deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
