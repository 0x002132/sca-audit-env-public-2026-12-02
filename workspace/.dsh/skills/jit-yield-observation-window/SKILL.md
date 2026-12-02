---
name: jit-yield-observation-window
description: "Use on any vault/staking surface where yield or a rate accrues against a clock that refreshes periodically and settles from its own observation: the refresh-to-settle window lets a third party place value inside the observation and take the accrual. Triggers: rate clock, yield accrual, observation, lastUpdated, checkpoint, harvest, sync, refresh, reward per share."
language: any
area: vault
status: proven
sources: ["T-18 (ember JIT yield window: the rate clock's refresh lag exploited by a donation harvest; executed receipt, honest-manager controls H-01/H-02)", "corpus M-10 Drained oracle fees from market by depositing and withdrawing immediately (the same window shape on a fee pot)"]
---

# T-18's mechanism — the yield-accrual observation window between refresh and settle
## When this fires

A vault accrues yield or a rate against a periodic clock (rateUpdateInterval-style). The observation
is refreshed at tick T and settles over a window. T-18's shape: a third party donates inside the
observation window, the harvest prices the donation into the rate, and the value that entered for
one block leaves as yield - measured G = X*Y/(A+X) at honest-manager settings, with the two
honest-manager controls (H-01/H-02) executed.

## Mechanism

The rate at settle time is computed from an observation that a caller can still influence. The
accrual function has no memory of WHEN value entered - only how much is present at the observation
instant. A one-block placement inside the window is indistinguishable from long-term capital.

## Procedure

1. Find the clock (interval, lastUpdated) and the observation read.
2. Execute the pair: donate/deposit at the observation instant vs before/after it; measure the
   harvest delta at full wei (T-18: 3000 wei in the holder's favour at the control).
3. The manager-intent half: run the same pair with an honest manager (H-01/H-02) - if the delta
   survives honest management, the window is real, not operator behaviour.

## Detection in a new repo

grep lastUpdated|checkpoint|rateUpdate|harvest|accrued - every periodic read of a state that
callers can move between ticks.

## Proof

Executed runner: `forge test --match-contract JIT* -vvvv` (audits/ember-20261117 trace family, exit 0)
- the T-18 harm cell + H-01/H-02 honest-manager controls, all at full wei.

## Refusals

- If the accrual reads a time-weighted average the caller cannot beat, refuted with the read named.
- A manager-only trigger without the third-party placement is consent (the manager class).

## Sources

- T-18 (executed receipt) + corpus M-10 (the fee-pot sibling shape).

## Invariants

See INVARIANTS.tsv.

## Directive

No menu, no permission loop, no deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
