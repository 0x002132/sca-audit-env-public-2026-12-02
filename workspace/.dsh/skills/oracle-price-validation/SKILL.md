---
name: oracle-price-validation
description: "Use whenever a price, rate or fee value enters state from an oracle, signer or external feed: missing range, staleness, sign or decimals validation lets the protocol ingest a bad price and pay it out at par. Triggers: oracle, price feed, latestRoundData, signature price, rate, exchange rate, stale, decimals."
language: any
area: oracle
status: proven
sources: ["HackenProof OPENEDCA-93 Incorrect oracle price validation would result in protocol ingesting bad prices (paid, kodyvim)", "GRP2-31/GRP2-32 (1inch auction price-input cells, executed trace-grp2-auction.txt)", "DIAG-03 (the unmodeled price-input actor)"]
---

# Oracle and price-input validation — the venue's paid shape
## When this fires

A price, rate or fee value crosses a trust boundary (oracle call, signed price, external feed) and
is used in accounting without the full validation set: range, staleness/round id, sign, decimals,
and zero-answer. The venue paid for exactly this: OPENEDCA-93 "Incorrect oracle price validation
would result in protocol ingesting bad prices" (kodyvim).

## Mechanism

An unvalidated or partially validated price is a permissionless input to the math that pays users.
The actor is whoever moves the feed (or the block state the feed reads - block.basefee, slot
timing); the victim is every account repriced from the bad value.

## Procedure

1. Find every external value entering accounting (oracle calls, signed prices, block-derived
   rates) and list its validation set as a table: range? staleness? sign? decimals? zero-answer?
2. Execute each missing check as a cell: feed returns 0, negative, stale, huge, wrong-decimals;
   measure the payout delta vs the control and the sign of the rounding.
3. A gate that merely reverts on bad values is fail-closed and refutes the row (name the line);
   a gate that lets a bad value through to a payout is the finding.

## Detection in a new repo

grep latestRoundData, getPrice, price(, rate(, oracle, signedPrice, basefee and check each use
site against the validation table. A price used in two places with two different validation sets
is the two-components-one-state shape.

## Proof

Executed runners in this workspace:

- `forge test --match-contract FeePotInterleave -vvvv` (audits/1inch-20261117/trace-grp2-auction.txt,
  exit 0, 4/4): the basefee-derived gasBump path
  measured across basefee boundaries - fail-closed gate named, and the curve price input's 5e12 wei
  boundary discontinuity measured at full wei.
- The venue's own paid receipt: OPENEDCA-93 (Medium, kodyvim).

## Refusals

- A fully validated, fail-closed feed path is refuted with the guard named (this is the common case).
- A maker-signed price parameter is consent on the maker's own position; the finding needs a party
  who signs nothing (other depositors, the pool).
- TRIGGER CLASS MATTERS FOR THE BAND, NOT FOR LIFE: a price-gate bypass reachable only to a
  whitelisted oracle/relayer is a PRECONDITIONED loss = High band (skill `precondition-band-high`),
  not a refusal. Only an operator moving protocol-owned value dies (VR-18). Never let "the mover is
  authorized" erase a user-money finding - name whose money moves first.

## Sources

- HackenProof OPENEDCA-93 (Medium, kodyvim) - the paid row.
- audits/1inch-20261117/GRP2-31/32 rows (executed trace) + DIAG-03 - the workspace rows.

## Invariants

See INVARIANTS.tsv.

## Directive

No menu, no permission loop, no deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
