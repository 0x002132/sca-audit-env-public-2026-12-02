# Liquidation (derived from solodit.db)

- tag_id: 17
- findings in corpus: 3904
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 125 (CRITICAL) sha256:096a80fbb976ac72
We enjoy sharing professional and detailed reports with runnable proof of concepts, but this bug can be undeniably confirmed by just reading a specific code snippet from the

## finding 131 (CRITICAL) sha256:89231950f483385f
When a liquidator wants to liquidate a position he calls the \`absorb()\` method. In that method, the position of a given user is checked if it is liquidatable. This check is done however erroneously with Supply Rate rather than Borrow

## finding 132 (CRITICAL) sha256:73529d90ec828db2
In \[Market.get\_price\_internal] (<https://github.com/Swaylend/swaylend-monorepo/blob/34ada63c18efd163ef80694c404d0573d49d46b4/contracts/market/src/main.sw#L1017-L1050>), while validating the Pyth's price, the function checks the

## finding 137 (CRITICAL) sha256:84c2f660057b26fd
Due to an unsafe check inside the modifyLOCCollateral function, the creator can withdraw the entirety of the collateral (minus some wei of approximation), making the LoC completly insolvent, defrauding the beneficiary (as it will no longer

## finding 144 (CRITICAL) sha256:edd9fa4bb33df848
There is a critical issue in the `redeem_collateral`, where the `lock_internal_redeem_collateral_from_trove` flag is permanently set to `true`. This effectively disables the `redeem_collateral` functionality, preventing users from

## finding 245 (CRITICAL) sha256:f8460f83d5235c66
The BYC coin issuance process in the Circuit DAO protocol allows users to borrow BYC coins while providing collateral. However, there is a critical vulnerability in the validation process that could allow attackers to exploit Lack of

## finding 246 (CRITICAL) sha256:ed0f91516f558bb7
Currently, the `Settlement.sol` contract allows either the lender or the borrower to create a settlement by invoking the `createSettlement` function. This function is designed to work as intended only if the operator properly validates all

## finding 248 (CRITICAL) sha256:44b359b58863ade6
The createSettlement function allows a single lender to create loan positions for multiple borrowers, each with different debt, borrowing amounts, and collateral amounts. Additionally, there are functions that enable either the borrower or

## finding 250 (CRITICAL) sha256:b59bc11978d8d8f6
Critical settlement status validation is missing in multiple loan operations in the Settlement contract, allowing users to perform operations on unsettled loans. This vulnerability enables attackers to steal funds, manipulate loan states,

## finding 268 (CRITICAL) sha256:099ad7f5848981ea
The `_liquidate` function pays liquidators a repayment fee that exceeds what was deducted from the liquidated account, stealing the shortfall from the protocol's pooled MYT collateral shared by all

## finding 269 (CRITICAL) sha256:6cd18cb60254a19f
`_resolveRepaymentFee` computes `fee = repaidAmountInYield * repaymentFee / BPS` and always returns the full value even when the account cannot cover it. The balance deduction is clamped (`account.collateralBalance -= min(fee, balance)`),

## finding 270 (CRITICAL) sha256:7a2391d3c37fdcef
In AlchemistV3’s liquidation pipeline, the “repayment‑only” branch (i.e., when earmarked debt fully clears a borrower’s debt or restores their ratio above the lower bound) pays a “repayment fee” to the liquidator. Due to a subtle

## finding 271 (CRITICAL) sha256:22280d801bc7d8ef
In `AlchemistV3`, an admin can update `minimumCollateralization` via `setMinimumCollateralization` as part of their normal operations.\ If a user deposits and borrows before this update and leaves their position open, normal protocol

## finding 272 (CRITICAL) sha256:e1fa9df480a61058
The liquidation flow’s **repay-only** path pays a **repayment fee** to the liquidator **without clamping the actual token transfer** to what the victim

## finding 274 (CRITICAL) sha256:1e4c8d917eb8da97
During liquidation, \_resolveRepaymentFee returns a fee based on the earmarked debt repaid. If the borrower has no collateral left—common after \_forceRepay—the function still returns the full fee even though nothing was deducted from the

## finding 276 (CRITICAL) sha256:401c4bfaba7162ff
The Alchemix V3 protocol implements a transmuter system where users can deposit synthetic tokens (alAssets) to eventually receive yield-bearing tokens. The transmuter tracks position maturation through a staking graph data structure that

## finding 277 (CRITICAL) sha256:1f8c23c515148a39
The `_liquidate()` function contains an issue in its repayment fee logic that allows liquidators to receive more MYT tokens than the liquidated account actually possessed. When a position with fully earmarked debt is liquidated and the

## finding 278 (CRITICAL) sha256:b84369fcd38fa0ba
The function \_liquidate calls the function \_resolveRepaymentFee which is the reward fee sent to

## finding 293 (CRITICAL) sha256:3e5c17af59a92f60
the fee handling when earmark repayment happening in liquidation is incorrectly sent the uncapped fee amount when it should be capped, making the fee sent that exceed `account.collateralBalance` comes from other’s collateral

## finding 295 (CRITICAL) sha256:89a72d87fe9b8c80
The \_resolveRepaymentFee function in the AlchemistV3 contract calculates and returns a repayment fee based on the repaid yield amount, but it always returns and emits the full calculated fee even when it exceeds the account's remaining

## finding 296 (CRITICAL) sha256:aecb7240a85215ab
The bug in `AlchemistV3._liquidate` involves an unreconciled repayment fee transfer that fails to update `_mytSharesDeposited`, causing MYT overpayment and inflating TVL during

## finding 300 (CRITICAL) sha256:0efcdf00ea572f22
A vulnerability in the AlchemistV3 contract enables an external liquidator to exploit the payment-only path during a liquidation, causing a depletion of the protocol's funds. If exploited on the mainnet, the liquidator could receive more

## finding 302 (CRITICAL) sha256:e566cbfade8a5dec
The `Transmuter` uses `StakingGraph` to maintain a record of the value to be earmarked for each block. This mechanism is used to set aside debt and collateral for 1:1 redemption

## finding 305 (CRITICAL) sha256:a9b8973dff46fc9d
A logic bug in `_resolveRepaymentFee` causes the contract to return the full computed repayment fee, while only deducting the clamped fee from the user’s collateral. The caller (\_liquidate) then transfers the returned (uncapped) fee from

## finding 315 (CRITICAL) sha256:a49b7d507bcf58a8
After a redemption is claimed in `Transmuter.sol`, debt is cleared. It is cleared from the people that have had debt while the redemption was passing. The debt to clear is calculated proportionally from two thing -> the amount the user

## finding 320 (CRITICAL) sha256:f2b71c54690b77b1
A core invariant of the system could be defined as `transmutted debt might either be included in earmark or there must be subsequent collateral backing it already in the transmutter contract` any break in this invariant would constitute an

## finding 321 (CRITICAL) sha256:c7d5799e911a0d90
During liquidation or repayment, the contract calls `_resolveRepaymentFee()` to deduct a fee from the user’s collateral balance and transfer it to the liquidator. However, when the account’s collateral balance is insufficient, the function

## finding 322 (CRITICAL) sha256:6854786dc4b41ef0
When liquidation enters the “repayment-only” path (earmarks fully repay the borrower’s debt), the protocol pays the liquidator the full theoretical repayment fee even if the borrower’s collateral couldn’t fund it. The shortfall is taken

## finding 323 (CRITICAL) sha256:82483e8371d87428
When a liquidation involves only earmarked debt repayment (without further liquidation), the protocol pays the liquidator a repayment fee calculated as `fee = repaidAmount * repaymentFee / BPS`. However, **the fee is transferred

## finding 326 (CRITICAL) sha256:ca0e204a974ce07f
When calling liquidate(), fees paid to the liquidator could surpass the user's remaining collateral, causing the protocol to pay the excess myt "out of pocket", which could cause protocol

