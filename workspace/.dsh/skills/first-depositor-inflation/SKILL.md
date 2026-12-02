---
name: first-depositor-inflation
description: "Use on any vault, share or accumulator that prices shares from totalSupply or balanceOf(this): the first depositor or a donor can set the share price and grief or steal from the next depositor. Triggers: totalSupply == 0, convertToShares, convertToAssets, share price, inflation, donation, ERC4626."
language: any
area: vault
status: proven
sources: ["HackenProof OPENEDCA-112 cUSDO ERC4626 First Depositor Inflation Attack: Griefing Vector (paid, maketer)", "S-28-01/S-28-02 (nado share inflation, executed traces)"]
---

# First-depositor / share-price inflation — the venue's paid HIGH shape
## When this fires

A surface prices shares or per-unit claims as assets / totalSupply (or a cached equivalent) and
the supply can be zero or the balance can be moved independently of the supply. The venue paid
HIGH for exactly this: OPENEDCA-112 "cUSDO ERC4626 First Depositor Inflation Attack: Griefing Vector".

## Mechanism

When totalSupply == 0 (or after a full exit) the first depositor sets the share price. By
donating to the vault before or after depositing, an attacker inflates assets/share so the next
depositor's shares floor to zero (or to a value the attacker can round against). The victim is the
next depositor; the trigger is a permissionless deposit plus a donation.

## Procedure

1. Find every share conversion (convertToShares, convertToAssets, mint/preview math).
2. Execute the pair: attacker donates X then victim deposits D; victim's shares vs the control
   (no donation). Measure the victim's loss in the smallest unit and the sign of the rounding.
3. Test the zero-supply edge (first deposit, full-exit-then-deposit) at 0/1/max amounts.
4. The recovery half: name every function that can restore the ratio (virtual shares, offset,
   dead shares) - if one exists and works, the row is refuted with recovery=.

## Detection in a new repo

grep totalSupply() == 0, totalSupply == 0, convertToShares, convertToAssets, pricePerShare, mulDiv
in share math. Every hit is a candidate; the first-depositor edge and the full-exit edge are the
two cells to execute.

## Proof

Executed runners in this workspace:

- `forge test --match-contract ShareInflationHarness -vvvv`
  (audits/nado-20261117/trace-shareinflation-donate.txt, exit 0): the donate-then-deposit pair
  executed at full wei, victim loss measured, controls passed).
- The venue's own paid receipt: OPENEDCA-112 (High, maketer).

## Refusals

- A vault with virtual-share offsets or a minimum-shares burn that makes the attack unprofitable
  is refuted with the recovery named - do not report it as the class.
- Griefing (the victim's deposit reverts or is worth zero) is the shape the venue still paid as
  High on OPENEDCA-112, but state the loss as the victim's principal delta, not as the revert.

## Sources

- HackenProof OPENEDCA-112 (High, maketer) - the paid row.
- audits/nado-20261117/COVERAGE.tsv S-28-01/S-28-02 (executed traces) - the workspace rows.

## Invariants

See INVARIANTS.tsv.

## Directive

No menu, no permission loop, no deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
