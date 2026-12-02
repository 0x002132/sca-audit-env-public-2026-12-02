# Precision Loss (derived from solodit.db)

- tag_id: 8
- findings in corpus: 4959
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 5 (CRITICAL) sha256:d1c5fbfdbc44f87e
The OmnichainStaking faciliates staking of Locker NFTs. When Locker NFT arrive to Staking, it credits the beneficiary with equivalent `lpPower` or `tokenPower` for the `power` of the sent NFT. Users can later redeem their NFTs by passing

## finding 6 (CRITICAL) sha256:bfc06614944729aa
The unstakeLP and the unstakeToken functions at the OmnichainStaking contracts allow a user to burn ZEROvp tokens in order to get back user-defined tokenIds. This enables malicious parties to unstake tokens they don't rightfully

## finding 51 (CRITICAL) sha256:b7e4d00fe3e45d72
A malicious user can mint unlimited flux by calling reset ( to receive claimable flux ) and merging it with another token and calling reset again to claim again and repeat this process and mint unlimited

## finding 99 (CRITICAL) sha256:b631527f1db28b57
In this report, we demonstrate how to abuse a Javascript quirk related to "loss of precision" when doing math with large numbers, to send an HTTP GET request that can take down a single victim node or the entire

## finding 260 (CRITICAL) sha256:73b27cbfe59a3a5f
Because 1inch supports partial fills, it may pull only 995 of 1,000 USDT and return 5 USDT to the wrapper. The allowance is decremented by only the 995 consumed, leaving 5 units of non-zero allowance behind, so the next `safeApprove(...,

## finding 272 (CRITICAL) sha256:e1fa9df480a61058
The liquidation flow’s **repay-only** path pays a **repayment fee** to the liquidator **without clamping the actual token transfer** to what the victim

## finding 275 (CRITICAL) sha256:4321461be2d146d4
`claimRedemption` function in the `Transmuter` is designed to handle cases where the system can't obtain enough yield tokens (MYT) to fulfill a user's entire claim. It correctly caps the amount of MYT sent to the user. but the function

## finding 280 (CRITICAL) sha256:1c5608aeac2ae1b5
The `Staking.sol` inherits ERC4626 from solady. This ERC4626 contract uses the ERC20 `balanceOf(address(this))` function to keep record of the total assets in the contract. The `totalAssets()` function of `Staking.sol` can be increased by

## finding 284 (CRITICAL) sha256:757b5e10a3bb6c6a
In a sandwich attack, the attacker mints just 1 wei share for 1 wei long token deposit then donate higher than the victim's deposit amount to the Staking.sol vault before the victim's deposit is

## finding 289 (CRITICAL) sha256:f01c3d48c2913879
A critical precision loss vulnerability exists in the AlchemistV3 contract's debt-to-underlying conversion logic. When a user or attacker repays a very small amount of debt (an amount less than the underlyingConversionFactor), the integer

## finding 290 (CRITICAL) sha256:094b76a72639b66e
By calling `poke()` on every block to trigger an `_earmark`, an attacker forces `queryGraph(n, n)` to return 0, preventing the three critical earmarking variables (`cumulativeEarmarked`, `_earmarkWeight`, `_survivalAccumulator`) from

## finding 291 (CRITICAL) sha256:dcdfa85b98506f35
The redeemption incorrect logic can permanently lock a portion of yield tokens (myt) inside the Transmuter contract when `totalYield < scaledTransmuted` due to redeem shortfalls, lead to permanent loss for

## finding 308 (CRITICAL) sha256:1399db4e9a29395d
The Transmuter contract allows users to stake their alAsset tokens for a fixed lock period (currently 3 months), After maturity, users can call `claimRedemption` to receive their share of MYT tokens, either partially or in full, this

## finding 310 (CRITICAL) sha256:86b30d97c2255b89
`Staking` contract inherits ERC4626, which by default has an inflation attack vulnerability for freshly deployed vaults with zero minted shares upon

## finding 311 (CRITICAL) sha256:ae2c3ec31230631f
The `Staking` contract is vulnerable to a first-deposit attack where an attacker can manipulate the share distribution mechanism to mint disproportionately large shares, effectively stealing user

## finding 313 (CRITICAL) sha256:178ba0678bacf5a7
A critical cross-contract vulnerability exists between `BelongCheckIn.sol` and `Staking.sol` that enables malicious venues to execute devastating first-depositor inflation attacks. This vulnerability allows malicious venues to exploit

## finding 317 (CRITICAL) sha256:3b4de6fb5dff530c
{% hint style="danger" %} Critical: direct theft of any user funds (other than unclaimed yield) is possible. {% endhint

## finding 324 (CRITICAL) sha256:c531bc0cb36910ef
58127 sc critical users can invoke the poke function whenever the lastearmarkdebtblock is exactly one block behind the current block number which lead to affecting users earmarked debt

## finding 325 (CRITICAL) sha256:c94e8519dce68ed2
BRIEF / INTRO A chained rounding error in the conversion path (debt → underlying → yield) causes very small, non-zero debt repayments to translate into zero collateral because successive integer divisions truncate to 0. An attacker can

## finding 327 (CRITICAL) sha256:a16fbe9b1042ecc2
when all earmarked debt is redeemed, cumulativeEarmarked = 0.The `_earmark` function in `AlchemistV3` cancels valid transmutation signals from the transmuter when `queryGraph` returns a value less than or equal to coverInDebt. This causes

## finding 329 (CRITICAL) sha256:513c138e8c1bf378
When users initiate a redemption claim by invoking the `claimRedemption` function, the contract first checks whether the Transmuter holds enough MYT tokens to fully pay the staker without requiring additional tokens from AlchemistV3. If

## finding 332 (CRITICAL) sha256:db358ebb6332f48f
The \_resolveRepaymentFee () in AlchemistV3 computes the full repayment fee but only deducts the capped amount from the account's collateral balance while returning, emitting, and enabling transfer of the uncapped full fee, causing

## finding 336 (CRITICAL) sha256:f8ba88232bdf5296
CDP holders can reduce their debt through `Alchemist::burn`. Furthermore, they are required to remit a fee to the protocol, which is deducted from their collateral. However, CDP holders can evade paying fees to the protocol, resulting in

## finding 338 (CRITICAL) sha256:8746916bb53425e9
The `badDebtRatio` calculation in `Transmuter.claimRedemption()` suffers from insufficient precision scaling, causing the contract to overpay redemptions during bad debt scenarios. This leads to a Denial of Service (DOS) where the last

## finding 339 (CRITICAL) sha256:65259ed21cf21fc0
Users who lock their debt tokens in the transmuter will have their debt repaid gradually based on the time taken to transmute. However, there is an issue with the query function in the transmuter, which incorrectly returns 0 when both the

## finding 348 (CRITICAL) sha256:4b482aef93d4b23e
The `_resolveRepaymentFee` function in AlchemistV3 (lines 900-907) contains a critical accounting bug that enables cross-account theft during liquidations. When a position with earmarked debt is liquidated, `_forceRepay` first drains the

## finding 498 (CRITICAL) sha256:bbd20b4fa48339de
The profile receiving-address helpers compare every cryptocurrency address after lowercasing, causing distinct case-sensitive Base58 records to be grouped as one address. A Solana-labelled copy control can return a different,

## finding 504 (CRITICAL) sha256:fccfa17782caff75
The Manager's profile page resolves a name's **ownership, expiry and registration date** from the ENSIP-15-**normalized** name, but resolves **every resolver record

## finding 593 (CRITICAL) sha256:ea4fbb8553ff3f05
I found that Portal accepts `[H]` as a genuine hash-only ENS label in action-bearing inputs, but does not bind resolver discovery to the node queried from that resolver. In a compatible public hybrid subnamespace, an attacker can register

## finding 644 (CRITICAL) sha256:40bc8eebf8e93a10
The Manager's renewal page derives two names from one URL segment. `parseRenewableName` lowercases the segment, and its label becomes the page heading, the price quote and the label inside the `renew` calldata. Every owner, protocol and

