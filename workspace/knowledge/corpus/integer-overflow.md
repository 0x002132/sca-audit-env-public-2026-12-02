# Integer Overflow (derived from solodit.db)

- tag_id: 7
- findings in corpus: 3461
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 92 (CRITICAL) sha256:4d46869201ca85de
An attacker can cause a rust panic via p2p, crashing arbitrary nodes on the network. Repeating this simple process takes down the

## finding 103 (CRITICAL) sha256:e0d61767ea73951e
1. Steal other nodes' rewards 2. Create many nodes without staking any actual stake, thus taking over the network 3. Probably other stuff as

## finding 208 (CRITICAL) sha256:fccdd624d3ecf70d
The `StakeV2::accumulatedDeptRewardsYeet` function does not account tokens that are currently getting vested, which could cause the manager to user those funds to mint vault shares. Causing insolvency in the redeeming of staking

## finding 267 (CRITICAL) sha256:8b850a9faea479df
Any delegation that is submitted in the same period before a validator exit will be permanently

## finding 331 (CRITICAL) sha256:f1a08b80c2e57923
There’s an accounting issue in the liquidation logic that occurs after a force repay. When a user’s account doesn’t have enough collateral left to cover the liquidator fee, the protocol still transfers the full fee to the liquidator using

## finding 333 (CRITICAL) sha256:ddf7071281c63237
There’s an accounting issue in the liquidation logic that occurs after a force repay. When a user’s account doesn’t have enough collateral left to cover the liquidator fee, the protocol still transfers the full fee to the liquidator using

## finding 338 (CRITICAL) sha256:8746916bb53425e9
The `badDebtRatio` calculation in `Transmuter.claimRedemption()` suffers from insufficient precision scaling, causing the contract to overpay redemptions during bad debt scenarios. This leads to a Denial of Service (DOS) where the last

## finding 339 (CRITICAL) sha256:65259ed21cf21fc0
Users who lock their debt tokens in the transmuter will have their debt repaid gradually based on the time taken to transmute. However, there is an issue with the query function in the transmuter, which incorrectly returns 0 when both the

## finding 345 (CRITICAL) sha256:0b2345f4cf6cf98a
Users lock up their debt tokens with the expectation of being repaid over time. However, there is a critical flaw that can bring this entire process to a

## finding 346 (CRITICAL) sha256:b1fb6ebe93d4410c
`account.rawLocked` is recalculated every time the `_sync` function invoked. it is crucial for the value to be updated because it is used to calculate how much collateral need to be removed every `_sync` . however there are no mechanism to

## finding 349 (CRITICAL) sha256:ae5e6343c572c5a7
The `_liquidate()` function's repay-only liquidation path contains a critical vulnerability where the repayment fee transferred to the liquidator exceeds the fee actually debited from the borrower's collateral. Specifically,

## finding 350 (CRITICAL) sha256:8eae751a41db4216
there is an issue in the repay function that is removes all earmarked debt when a user repays, regardless of the repayment amount. and this is creates an asymmetry where users lose their protection during redemptions, so their collateral

## finding 375 (CRITICAL) sha256:7e88fca49d93c2ff
`fungible::Mutate::transfer` evaluates its precondition on one quantity and credits a different one. When a sender's whole balance is near the existential deposit, `transfer_allow_death` **debits the sender, writes nothing to the

## finding 652 (CRITICAL) sha256:ca5c4b7432964249
Messages to the L1 bridge are included in the block even in case of reverts. This allows theft of all tokens from the

## finding 758 (HIGH) sha256:7fa606d722622a3d
There is a flow in the internal accounting for tracking the total active amount of staked Algo in the state variable `TOTAL_ACTIVE_STAKE`, this state variable is only incremented by the amount of algo deposited (increased in

## finding 761 (HIGH) sha256:08d535d815bd1c8c
The `burn()` function in `consensus_v2.py` contains a flaw in how it updates `the total_active_stake` which can accumulate discrepancies over time. This leads to situations where users cannot burn their entire xAlgo holdings, potentially

## finding 765 (HIGH) sha256:d2af6f3662e89977
A portion of minted xALGO cannot be burned, leading to users losing their funds. Currently, about 111,000 ALGO on Mainnet would not be able to be

## finding 766 (HIGH) sha256:ef17143ea8e22557
In `burn()`, the contract subtracts the amount of ALGO to send from the `total_active_stake_key`. The amount of ALGO can be bigger than `total_active_stake_key` causing an

## finding 767 (HIGH) sha256:11608ce8b160a883
In the current implementation of the `consensus_v2.py` the burn functionality does not explicitly check if the algo\_send is less than the total\_active\_stake before updating the

## finding 768 (HIGH) sha256:b3ff8ed7db3d27b7
This allows a malicious actor to cause the `burn` function to revert, locking user

## finding 808 (HIGH) sha256:3ecc9286538a4ab1
In the Zapper contract, the function `zapOutToToken0` calls `_yeetOut` to convert vault share tokens into `token0` and `token1`.\ However, after receiving tokens, it does not swap **all amount** of the received `token1` (`token1Debt`) into

## finding 827 (HIGH) sha256:ccaef6324015019a
The `KeylessSignature` implementation lacks proper input validation for certain fields. This allows an attacker to craft a malicious transaction that, when submitted to the Movement network, causes all full nodes to panic. The attack

## finding 1016 (HIGH) sha256:bff9a98f8d3da35e
The `_sync` function is central to the core functions of the AlchemistV3 contract. It is used to update a CDP (collateralized debt position) to correspond to the global

## finding 1024 (HIGH) sha256:1b38b29cde13b524
Strategy implementation of AAVE does not handle the growing/rebase amount of aToken (example: aUSDC). the `allocate` and `deallocate` is done in term of USDC and does not consider that the aToken in `AaveV3OPUSDCStrategy` and other AAVE

## finding 1025 (HIGH) sha256:4f3050e0b34ff161
The `_forceRepay` function in the `AlchemistV3.sol` contract fails to update the global `cumulativeEarmarked` variable when repaying earmarked debt during liquidations, causing an inflated value that disrupts debt accounting. This leads to

## finding 1033 (HIGH) sha256:43a3740cbfdfcc05
`RoyaltiesReceiverV2` recalculates payment distributions using current Factory referral rates instead of the rates active when funds were received. When referral tiers change, `releaseAll()` reverts with `TransferFailed()`, permanently

## finding 1035 (HIGH) sha256:b53a4420eec93315
The AlchemistV3 contract uses weights to keep track of earmarked debt, redeemed earmarked debt, and collateral reductions following redemption

## finding 1043 (HIGH) sha256:25dfa5bb6b492827
The redeem function in AlchemistV3.sol under-reduces the global \_totalLocked collateral by the net redeemed amount plus fee instead of the full debt reduction delta, causing overstated locked collateral, unauthorized over-minting, and

## finding 1047 (HIGH) sha256:96d258f4fb4ca360
The \_deallocate function in TokeAutoEth.sol contains a flawed rounding condition that withdraws all shares from the rewarder when the difference between actual shares held and shares needed is less than or equal to 1 share (1e18). This

## finding 1053 (HIGH) sha256:859fa25b8b2bc135
The function `deallocate` may revert due to an underflow when the `amountDeallocated` is greater than

