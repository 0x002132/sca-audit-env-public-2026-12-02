---
name: lending-erc4626-share-inflation
description: Use on any vault or staking contract that prices shares from balanceOf(this) — test the first-depositor donation and the zero-share rounding before trusting the share price; prove it by the victim's loss, not by a revert.
area: lending
language: solidity
status: proven
sources: ["281", "4424", "283"]
---

# lending-erc4626-share-inflation

## When this fires

- The contract mints shares with `assets * totalSupply / totalAssets()` and
  `totalAssets()` is `asset.balanceOf(address(this))` (ERC4626, sERC20, or a
  hand-rolled staking clone).
- Any path raises the asset balance without minting shares: `donate`,
  `distributeRewards`, a fee sweep, a rebasing token, or a direct `transfer`.
- Rounding is unchecked: `shares == 0` is allowed, or `convertToShares` uses
  floor division with no virtual offset.

## Mechanism

`share price = assets / supply`. The first depositor sets `supply = 1` with a
1-wei deposit, then raises `assets` by transfer or reward distribution. The next
depositor's `assets * 1 / (1 + donation)` floors to **0 shares**, and the
donation is owned by the single share. The missing check is either a minimum
liquidity lock, virtual shares/offset, or a `require(shares > 0)` on deposit —
the code assumes the price cannot move between quote and mint.

## Procedure

1. Find the mint path and quote the exact line used for pricing:
   `rg -n "convertToShares|totalAssets|balanceOf\(address\(this\)\)" src/`.
2. List every way `assets` can rise without `_mint`: `donate`, reward
   distribution, fee-on-transfer inflow, rebase, forced ETH via `selfdestruct`.
3. Write the test in this order: attacker deposits 1 wei → attacker transfers
   `D` assets directly → victim deposits `V` → assert `victimShares == 0` and
   attacker redeems more than `1 + D`.
4. Negative control: set `D = 0`; the victim must receive non-zero shares and
   lose nothing. A test that only shows a revert is not this bug.
5. Repeat with `V` at the protocol minimum and with a 6-decimal asset, because
   the floor boundary moves with decimals.

## Detection in a new repo

- `rg -n "balanceOf\(address\(this\)\)" src/ | rg -i "totalassets|reserve|underlying"`
- `rg -n "function (deposit|stake|mint)\(" -A 25 | rg -n "shares|supply"` then
  check the line that computes shares for a division by a live balance.
- AST query (ast-grep): a binary `/` whose right side resolves to `totalSupply`
  inside a function that also calls `_mint`.

## Proof

```
forge test --match-test test_first_depositor_inflation -vvvv
  [PASS] victimShares == 0
  [PASS] attackerAssetsAfter > attackerAssetsBefore
forge test --match-test test_control_no_donation -vvvv
  [PASS] victimShares > 0
```

A finding needs both outputs: the donation case and the zero-donation control.
`status: proven` refers to the mechanism (three reports, two protocols); the
next target still needs its own failing test.

## Refusals

- A vault that seeds dead shares at deploy, or uses virtual shares/offset
  (`_decimalsOffset > 0`), is not this bug — check the constructor first.
- A deposit that reverts on `shares == 0` closes the griefing variant; look for
  the donation variant that still rounds the *next* depositor to zero.
- "Price can be manipulated" without a victim loss is `analysed`, not
  `converted`; the oracle-manipulation family needs its own row.

## Sources

- `281` — ERC4626 staking clone: 1 wei stake + 10,000 donated → later deposits
  minted zero shares (Critical).
- `4424` — `pricePerShare` manipulated before later deposits (High).
- `283` — first-staker inflation griefs subsequent stakers (Critical).

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause. Deleting that sentence is a defect.
