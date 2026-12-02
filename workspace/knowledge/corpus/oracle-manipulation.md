# Oracle Manipulation (derived from solodit.db)

- tag_id: 4
- findings in corpus: 4931
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 15 (CRITICAL) sha256:65ffcb510432f09d
Due to insufficient slippage control, an attacker can sandwich Alchemix revenue checkpoints with a flash loan, stealing a portion of the tokens that should be distributed to veALCX

## finding 125 (CRITICAL) sha256:096a80fbb976ac72
We enjoy sharing professional and detailed reports with runnable proof of concepts, but this bug can be undeniably confirmed by just reading a specific code snippet from the

## finding 269 (CRITICAL) sha256:6cd18cb60254a19f
`_resolveRepaymentFee` computes `fee = repaidAmountInYield * repaymentFee / BPS` and always returns the full value even when the account cannot cover it. The balance deduction is clamped (`account.collateralBalance -= min(fee, balance)`),

## finding 313 (CRITICAL) sha256:178ba0678bacf5a7
A critical cross-contract vulnerability exists between `BelongCheckIn.sol` and `Staking.sol` that enables malicious venues to execute devastating first-depositor inflation attacks. This vulnerability allows malicious venues to exploit

## finding 348 (CRITICAL) sha256:4b482aef93d4b23e
The `_resolveRepaymentFee` function in AlchemistV3 (lines 900-907) contains a critical accounting bug that enables cross-account theft during liquidations. When a position with earmarked debt is liquidated, `_forceRepay` first drains the

## finding 483 (CRITICAL) sha256:59a825a3f942258a
1. `getEnsOwner(name)` sends the **raw** DNS packet to UniversalResolverV2. For `/VICTIM.eth/ownership/transfer`, it authorizes against the actual raw uppercase `VICTIM` token. 2. The sidebar and transaction label retain and display raw

## finding 655 (CRITICAL) sha256:8b8c3b40b9d42c9c
Malicious users can call a deposit function with amount=0 to make `increaseCollateral` pushes the same `poolId` into `colPools`, causing `getLoanLiquidity` to double-count the total collateral effective value of the

## finding 742 (HIGH) sha256:3764ea8dcfd63187
The Swaylend market allows users to send price updates directly when interacting with several

## finding 860 (HIGH) sha256:cd923f99e09b6036
The removeCollateral function is designed to allow the borrower to reduce their collateral in a loan position, typically when the collateral value increases and exceeds the debt amount. For example, if the collateral is initially 100 ETH

## finding 873 (HIGH) sha256:f4b65e0d20eeacff
Any spin initiated before the start of `Week 12` is eligible for the jackpot. However, if a user spins `X` seconds before the `Week 12` cutoff but the Supra oracle callback arrives at—or after—the start of `Week 12`, the user does not

## finding 900 (HIGH) sha256:8ad1ad48b2216bd2
When a callback from the Supra Router is executed, the current week is calculated based on the current timestamp rather than when the spin was initiated. This creates a timing vulnerability where users can start a spin during an active

## finding 932 (HIGH) sha256:73347c9e178ff8ca
The Spin contract computes a user's updated streak count when they spin, but when checking if they're eligible for a jackpot reward, it uses their old streak count from storage instead of the newly calculated value. The `handleRandomness`

## finding 987 (HIGH) sha256:7541122d483ac060
`handleRandomness` doesn't properly account for the current streak which could result in the User spinning losing funds from the

## finding 996 (HIGH) sha256:3288af3eee6fde83
`_doLiquidation` transfers `amountLiquidated - feeInYield` to the transmuter (and potentially `feeInYield` to the liquidator) without ever decrementing `_mytSharesDeposited`, even though those MYT shares leave the

## finding 1003 (HIGH) sha256:2962db29e4e16dd6
In `calculateLiquidation` the gross seize amount already bundles the base fee (`grossCollateralToSeize = debtToBurn + fee`), so `amountLiquidated` later passed around includes the fee portion

## finding 1047 (HIGH) sha256:96d258f4fb4ca360
The \_deallocate function in TokeAutoEth.sol contains a flawed rounding condition that withdraws all shares from the rewarder when the difference between actual shares held and shares needed is less than or equal to 1 share (1e18). This

## finding 1048 (HIGH) sha256:8be0f75ba7753f6b
The `_swapExact()` function in `BelongCheckIn.sol` uses a protocol-controlled global `slippageBps` parameter to calculate minimum output amounts for all token swaps, preventing users from specifying their own slippage tolerance. This

## finding 1056 (HIGH) sha256:526855c9d9aea6a2
{% hint style="danger" %} Severity: High — The contract derives min-out from an on-chain Uniswap V3 Quoter at execution time, which is spot-based and manipulable by MEV/sandwich attacks, enabling direct economic loss on protocol-initiated

## finding 1070 (HIGH) sha256:3ab61381447f0f9a
Calculating slippage onchain does not prevent slippage loss because at the time the victim's transaction is calling the `quoteExactInput(...)` function to calculate `amountMinOut`, the pool has already been manipulated and price has

## finding 1079 (HIGH) sha256:4213d7e9611e2159
liquidator incentive failure: The `_doLiquidation` function checks whether to pay the liquidator fee against the victim's **remaining** collateral balance after seizure, rather than validating against the seized amount. When a liquidation

## finding 1101 (HIGH) sha256:579dff509f8e6ce7
The `_swapExact` function in `BelongCheckIn.sol` calculates the minimum output amount (`amountOutMinimum`) on-chain during the same transaction, making it vulnerable to sandwich attacks via MEV bots. Attackers can manipulate the pool price

## finding 1126 (HIGH) sha256:ef4b97ffbda98c0a
The `TokeAutoUSDStrategy` contract fails to implement slippage protection when depositing assets into the Tokemak AutoUSD vault via the `depositMax` function is called with `minSharesOut` parameter set to 0 . This vulnerability enables MEV

## finding 1151 (HIGH) sha256:0680179911da467f
The function `allocate` deposits WETH into the `autoEth` vault using the router `depositMax` function. However, the function is missing a slippage protection as it sets `minSharesOut` parameter to

## finding 1161 (HIGH) sha256:15ee2c2afcf9779a
```solidity function calculateLiquidation( uint256 collateral, uint256 debt, uint256 targetCollateralization, uint256 alchemistCurrentCollateralization, uint256 alchemistMinimumCollateralization, uint256 feeBps ) public pure returns

## finding 1169 (HIGH) sha256:07394a3ca02271a0
The `_allocate()` function accepts zero shares from the AutoUSD vault by setting `minSharesOut = 0` in the `router.depositMax()` call. This allows the strategy to lose up to 100% of deposited funds through price manipulation, sandwich

## finding 1279 (HIGH) sha256:710d7a46ef590f40
That historical value is not reduced when a claim from the previous period is paid during the current period. Firelight explicitly permits a claim to be paid in its capture period or the following period. Consequently, a legitimate period

## finding 1314 (HIGH) sha256:9fac29918b4607ed
The value is treated as the vault collateral backing the period's committed

## finding 1349 (HIGH) sha256:f4e6820eee55189b
Every capacity check in `CoverOrderAllocator` values the vault's collateral at `vault.totalAssetsAt(vault.currentPeriodStart())` — total assets at the instant the current period began (`CoverOrderAllocator.sol:704-724`).

## finding 1351 (HIGH) sha256:ec38eb17b0c40aa7
A critical accounting desynchronization in `CoverOrderAllocator._computeAvailableCapacity` allows the protocol to underwrite and settle cover obligations far exceeding actual vault collateral, breaking the intended risk invariant

## finding 1425 (HIGH) sha256:f94b790fbf66a940
`FirelightVault.payout()` caps an incident payout at `totalAssetsAt(capturePeriodStart)`, which is meant to be the vault's fixed exposure at the start of the covered period. That value is not immutable: a staker who withdraws in the block

