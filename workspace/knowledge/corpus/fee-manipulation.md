# Fee Manipulation (derived from solodit.db)

- tag_id: 19
- findings in corpus: 1386
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 269 (CRITICAL) sha256:6cd18cb60254a19f
`_resolveRepaymentFee` computes `fee = repaidAmountInYield * repaymentFee / BPS` and always returns the full value even when the account cannot cover it. The balance deduction is clamped (`account.collateralBalance -= min(fee, balance)`),

## finding 272 (CRITICAL) sha256:e1fa9df480a61058
The liquidation flow’s **repay-only** path pays a **repayment fee** to the liquidator **without clamping the actual token transfer** to what the victim

## finding 277 (CRITICAL) sha256:1f8c23c515148a39
The `_liquidate()` function contains an issue in its repayment fee logic that allows liquidators to receive more MYT tokens than the liquidated account actually possessed. When a position with fully earmarked debt is liquidated and the

## finding 278 (CRITICAL) sha256:b84369fcd38fa0ba
The function \_liquidate calls the function \_resolveRepaymentFee which is the reward fee sent to

## finding 286 (CRITICAL) sha256:c6317de324a097db
AlchemistV3::redeem() removes from debt/earmark any coverage added to the Transmuter since the last redeem, however this is already handled withing

## finding 288 (CRITICAL) sha256:a680ad6ad3788825
The `payToVenue()` function in BelongCheckIn v2 contains a critical accounting flaw in the LONG payment path where the platform's configured `processingFeePercentage` is never transferred to the platform. The contract calculates and

## finding 296 (CRITICAL) sha256:aecb7240a85215ab
The bug in `AlchemistV3._liquidate` involves an unreconciled repayment fee transfer that fails to update `_mytSharesDeposited`, causing MYT overpayment and inflating TVL during

## finding 305 (CRITICAL) sha256:a9b8973dff46fc9d
A logic bug in `_resolveRepaymentFee` causes the contract to return the full computed repayment fee, while only deducting the clamped fee from the user’s collateral. The caller (\_liquidate) then transfers the returned (uncapped) fee from

## finding 328 (CRITICAL) sha256:2dc28aa4975f33c8
there is a problem in the`_resolveRepaymentFee()` function, this function is calculates the full repayment fee and returns that amount, and when it's deducting from the user's account, it only takes what's actually available. and If the

## finding 332 (CRITICAL) sha256:db358ebb6332f48f
The \_resolveRepaymentFee () in AlchemistV3 computes the full repayment fee but only deducts the capped amount from the account's collateral balance while returning, emitting, and enabling transfer of the uncapped full fee, causing

## finding 335 (CRITICAL) sha256:01d7136760ba7154
The `_resolveRepaymentFee()` function in AlchemistV3 contains a **critical logic error** where it returns the **calculated repayment fee** instead of the **actual amount deducted** from the user's collateral. When a liquidated position has

## finding 336 (CRITICAL) sha256:f8ba88232bdf5296
CDP holders can reduce their debt through `Alchemist::burn`. Furthermore, they are required to remit a fee to the protocol, which is deducted from their collateral. However, CDP holders can evade paying fees to the protocol, resulting in

## finding 337 (CRITICAL) sha256:7f3b3928952c94ad
When liquidating an account with earmarked debt, the repayment fee may be larger than the account’s remaining collateral after the force repayment and protocol fee are deducted. The helper `_resolveRepaymentFee` caps the deduction from

## finding 338 (CRITICAL) sha256:8746916bb53425e9
The `badDebtRatio` calculation in `Transmuter.claimRedemption()` suffers from insufficient precision scaling, causing the contract to overpay redemptions during bad debt scenarios. This leads to a Denial of Service (DOS) where the last

## finding 349 (CRITICAL) sha256:ae5e6343c572c5a7
The `_liquidate()` function's repay-only liquidation path contains a critical vulnerability where the repayment fee transferred to the liquidator exceeds the fee actually debited from the borrower's collateral. Specifically,

## finding 350 (CRITICAL) sha256:8eae751a41db4216
there is an issue in the repay function that is removes all earmarked debt when a user repays, regardless of the repayment amount. and this is creates an asymmetry where users lose their protection during redemptions, so their collateral

## finding 351 (CRITICAL) sha256:49e2c86448b029d3
58688 sc critical alchemistv3 liquidate can steal other users collateral

## finding 352 (CRITICAL) sha256:189c832e27d57cf7
The `AlchemistV3::redeem()` function contains a logic flaw in how redemption fees are deducted and synchronized. Specifically, `feeCollateral` is subtracted directly from `_mytSharesDeposited` during redemption, expect to perform deduction

## finding 682 (CRITICAL) sha256:af2ddfa99b9a0b45
The current implementation of fee retention and withdrawal in the lending pool system has a critical accounting issue that can lead to insolvency and permanent loss of

## finding 831 (HIGH) sha256:0d3bd032c0160d85
When `governed_gas_pool_enabled()` is active, `epilogue_gas_payer` fails to refund excess storage fees (`storage_fee_refunded - amount_to_burn`), resulting in **silent, unavoidable loss of user

## finding 997 (HIGH) sha256:acfe07436e29d86d
The AlchemistV3 contract maintains an internal tracker \_mytSharesDeposited to enforce the deposit cap, but fails to decrement it during MYT share outflows in liquidation functions (\_forceRepay and \_doLiquidation). This creates a desync

## finding 1002 (HIGH) sha256:7ba8440c582b69b7
AlchemistV3’s liquidation path withholds the base liquidation fee from the amount sent to the Transmuter but then conditionally fails to pay that fee to the liquidator. When the condition fails, the fee remains stranded in the Alchemist

## finding 1003 (HIGH) sha256:2962db29e4e16dd6
In `calculateLiquidation` the gross seize amount already bundles the base fee (`grossCollateralToSeize = debtToBurn + fee`), so `amountLiquidated` later passed around includes the fee portion

## finding 1006 (HIGH) sha256:7774b0e6001fa7ef
at `_liquidate` the MYT would get sent into `transmuter`, `protocolFeeReceiver` and the `caller` depending on the case. however the transfer into `protocolFeeReceiver` and `caller` does not update `_mytSharesDeposited` making each time

## finding 1008 (HIGH) sha256:e920f28f07408150
Any external caller can repeatedly trigger forced earmarked debt repayment on accounts with positive earmarked debt and receive repayment fees directly from victim collateral, even when providing zero capital. This enables continuous fee

## finding 1009 (HIGH) sha256:e49c8ead89530b47
The AlchemistV3.sol contract maintains an internal accounting variable `_mytSharesDeposited` to track total MYT shares deposited as collateral and enforce deposit caps. During liquidations, MYT tokens are transferred out of the contract to

## finding 1010 (HIGH) sha256:47173d9947e88bc8
The \_forceRepay function in AlchemistV3 fails to update the global cumulativeEarmarked counter when repaying a user's earmarked debt during liquidation. This breaks a critical accounting invariant that the protocol depends on for all debt

## finding 1012 (HIGH) sha256:9af2e38daf51b5d1
In `AlchemistV3::_liquidate`, undercollateralized accounts forcibly pay their debts before being liquidated. However, both the protocol fees and the liquidated amount transferred to the Transmuter are not deducted from `mySharesDeposited`,

## finding 1014 (HIGH) sha256:0ed8a79382776eaf
Liquidations transfer MYT tokens out of AlchemistV3 without decrementing the `_mytSharesDeposited` accounting variable, causing `getTotalUnderlyingValue()` to overstate TVL. This inflated TVL reduces the `badDebtRatio` in Transmuter

## finding 1015 (HIGH) sha256:9d2c427a7abd3b06
The `_mytSharesDeposited` state variable is not decremented when MYT tokens are transferred out of the AlchemistV3 contract during liquidations and force repayments. This causes the Total Value Locked (TVL) to be artificially inflated,

