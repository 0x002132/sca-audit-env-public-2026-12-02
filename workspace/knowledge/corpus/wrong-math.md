# Wrong Math (derived from solodit.db)

- tag_id: 26
- findings in corpus: 472
- sampled for this knowledge file: 472
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 19 (CRITICAL) sha256:8a86428ddde2b646
The Voter.poke function votes again with the same weights, effectively renewing the previous vote. However, the boost value reflected in the previous weights will not be taken into account when the poke function is called. The boost is

## finding 76 (CRITICAL) sha256:6a0411a6f47ef60b
Incorrect accounting of `totalVoting` leads to permanent freeze of funds in Bribe contract and incorrect bribe

## finding 194 (CRITICAL) sha256:37bf4f3b10edbecd
when users invokes the startUnstake function they request unstake, invoking this function decrease the balance of user and the totalSupply by the unstake amount, then after 10 days of invoking this function, users are able to transfer

## finding 195 (CRITICAL) sha256:8db38edd4e8b2956
The accumulatedDeptRewardsYeet function incorrectly calculates the accumulated rewards by not accounting for unstaked tokens that are still in the contract. This discrepancy arises because totalSupply is reduced when users initiate

## finding 198 (CRITICAL) sha256:d181402ca49e1b0f
[SC-Critical] Incorrect calculation of deposited rewards yeet leads to Staker's not being able to get their staked amount back

## finding 219 (CRITICAL) sha256:837653c6b6e27d4e
The `accumulatedDeptRewardsYeet` function in the `StakeV2` contract incorrectly calculates excess rewards by subtracting `totalSupply` from the contract's `stakingToken` balance. This calculation does not account for tokens locked during

## finding 291 (CRITICAL) sha256:dcdfa85b98506f35
The redeemption incorrect logic can permanently lock a portion of yield tokens (myt) inside the Transmuter contract when `totalYield < scaledTransmuted` due to redeem shortfalls, lead to permanent loss for

## finding 71257 (CRITICAL) sha256:b2c3c170f2fd9a51
The advertisers create offers starting from a maximum offer amount $maxOfferAmount$ and the total amount including all posssible fees are calculated as $maxOfferAmount * (1 + advertiserFee)+flatFee$. This amount is stored in the

## finding 691 (HIGH) sha256:b98b39dfe637931e
Theft of unclaimed yield due to the wrong calculation of claimable amout for a gauge that allow hackers to get the double reward from the Poolvoter

## finding 729 (HIGH) sha256:707c1140044c0d67
When NFT holders claim FLUX, the base `claimableFlux` amount is calculated based on `veALCX` values, but the formula is implemented incorrectly which leads to the wrong

## finding 1044 (HIGH) sha256:326e7ea69b62e424
The `redeem` function in AlchemistV3.sol contains an error when reducing the global `_totalLocked` variable during transmuter redemptions. The function uses an incorrect multiplier (approximately 1.05 for a 5% fee) instead of the correct

## finding 1103 (HIGH) sha256:4db163e984bb037d
A critical accounting mismatch exists in the AlchemistV3 protocol’s handling of the `totalLocked` collateral variable. When the system’s `minimumCollateralization` ratio is updated after users have already minted debt, the protocol’s

## finding 1495 (HIGH) sha256:c1eb7184f0293c54
During my audit of the IFP (signed fixed-point number) implementations in the sway-libs , this vulnerability were identified. This could lead to incorrect calculations in smart contracts relying on this implementation and cause massive

## finding 1497 (HIGH) sha256:0a50b4faa91033a3
The current implementation of the subtraction function in the `sway-libs` for signed integers is incorrect. This can lead to erroneous calculations, potentially causing critical vulnerabilities in projects built on the Fuel

## finding 1499 (HIGH) sha256:e794cc6a5d5a6155
The current implementation of the multiply and divide functions in `sway-libs` for the signed Fixed Point numbers is flawed. Specifically, the implementation always returns a positive number, even when a negative result is

## finding 1500 (HIGH) sha256:052e47e519d7d464
The current implementation of the floor and ceil functions in `sway-libs` for the signed Fixed Point numbers is flawed. The implementation returns the wrong number for every negative

## finding 1502 (HIGH) sha256:bc8092d6672eb9c5
Since any non-64-bit value is compiled to a `u64` value under-the-hood, the ALU fails to detect overflows. Specifically, the `pow` function does not manually check for overflows, allowing overflows and undefined behavior in `u32`, `u16`,

## finding 1503 (HIGH) sha256:aebaf51a02194c6e
``` /// @dev Calculates the borrow balance of a loan at time T. /// @param borrowBalanceAtTn_1 The borrow balance of a loan at time Tn-1. /// @param borrowInterestIndexAtT 18dp - The borrow interest index of a pool at time T-1. /// @param

## finding 1504 (HIGH) sha256:397d579ba143b2aa
Effective stable borrow value is calculated incorrectly with stable borrow balance to be decreasing instead of increasing, leading to protocol insolvency due to under-collateralized loan acceptance and wrong

## finding 1507 (HIGH) sha256:4ad137b0ec86cd08
Boost _ Folks Finance 34179 - [Smart Contract - High] Incorrect Updates to pooldepositDatatotalAmoun

## finding 1549 (HIGH) sha256:19f8f0aba787a473
When processing queued deposits, the amount of assets that have been processed are [accounted for](https://github.com/pods-finance/yield-contracts/blob/9389ab46e9ecdd1ea1fd7228c9d9c6821c00f057/contracts/vaults/BaseVault.sol#L376) in the

## finding 1563 (HIGH) sha256:1a91580d1d8d18e8
In the [`OgvStaking`](https://github.com/OriginProtocol/ousd-governance/blob/2b9761606d4ac4062b69367ebbad88220cea45ce/contracts/OgvStaking.sol) contract, updating a user’s rewards is a two step process: First, the internal function

## finding 1656 (HIGH) sha256:03cdd7eb1e7cbfd2
In [`FutureCash.tradeLiquidityToken`, lines 786-788](https://github.com/swapnet-protocol/swapnet-lite/blob/66ce8f3e529410a5272b7a57c8391fcb80a375fd/packages/contracts/contracts/FutureCash.sol#L786-L788) calculate a number of

## finding 1666 (HIGH) sha256:874cdb33bda93cb5
```solidity=654 uint256 excess = ERC20(token).balanceOf(address(this)) - (depositTokenAmount - redeemedDepositTokens);

## finding 1767 (HIGH) sha256:f997e4437dfdb1c5
The `BigNumber` library has an [`innerAdd`](https://github.com/BeamNetwork/currency/blob/de81d9bad4195e03f07aedd2a6817f0cb04a8c8d/contracts/VDF/BigNumber.sol#L252)

## finding 1912 (HIGH) sha256:531403700f372259
[H-01] In the case of Single Asset Entry, new liquidity providers will suffer fund loss due to wrong formula of ΔRo

## finding 2202 (HIGH) sha256:c0a5e0b4889648aa
```solidity // Sets a new yield strategy manager contract /// @notice Update yield strategy /// @param _yieldStrategy News address of the strategy /// @dev try a yieldStrategyWithdrawAll() on old, ignore failure function

## finding 2331 (HIGH) sha256:3aca4d3a1ff78555
Incorrect fee calculation in the `withdraw` function of the LoanLender contract can lead to inflated fees if the asset used does not have 18 decimals of precision. This will prevent any lender from withdrawing their deposit and earnings,

## finding 2404 (HIGH) sha256:f9da48e3330f0c1b
The `redeemFrax` function of the `FraxPoolV3` contract multiplies a FRAX amount with the collateral price to calculate the equivalent collateral amount (see the highlights in figure 5.1). This is incorrect. The FRAX amount should be

## finding 2408 (HIGH) sha256:4b8db0ee76010444
`getAmount0ForLiquidity` (`getAmount1ForLiquidity`) returns the amount, not the value, of token0 (token1) in that price range; the price of FRAX should not be assumed to be $1, for the same reasons outlined in

