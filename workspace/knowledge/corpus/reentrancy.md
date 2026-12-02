# Reentrancy (derived from solodit.db)

- tag_id: 1
- findings in corpus: 1913
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 5 (CRITICAL) sha256:d1c5fbfdbc44f87e
The OmnichainStaking faciliates staking of Locker NFTs. When Locker NFT arrive to Staking, it credits the beneficiary with equivalent `lpPower` or `tokenPower` for the `power` of the sent NFT. Users can later redeem their NFTs by passing

## finding 143 (CRITICAL) sha256:e11be7a8a166aa74
`trove-manager-contract.redeem_collateral_from_trove` is used to redeem USDF for other collaterals, in current implementation, there is an early return that doesn' set the `lock` variable to `false`, leading

## finding 144 (CRITICAL) sha256:edd9fa4bb33df848
There is a critical issue in the `redeem_collateral`, where the `lock_internal_redeem_collateral_from_trove` flag is permanently set to `true`. This effectively disables the `redeem_collateral` functionality, preventing users from

## finding 145 (CRITICAL) sha256:fe745638e0e49548
There is a path in "internal\_redeem\_collateral\_from\_trove" function that leads to an early return statement without resetting the reentrancy

## finding 279 (CRITICAL) sha256:9cd065a2b00fa6c4
The PerpetualGauge contract contains a critical accounting flaw in its vote weight management. When users clear or update their votes, the contract subtracts weight based on their current token balance rather than the balance they held

## finding 692 (HIGH) sha256:1142c3250248771e
Users can lock Zero tokens in locker contracts (LockerLP/LockerToken) to receive locker NFTs. They can merge those NFTs through `merge()`.

## finding 693 (HIGH) sha256:f40969fffd8ae5a5
``` // if the user wants to stake the NFT then we mint to the contract and // stake on behalf of the user if (_stakeNFT) { _mint(address(this), _tokenId); bytes memory data = abi.encode(_to); safeTransferFrom(address(this),

## finding 748 (HIGH) sha256:e0410722e93e81cf
Anyone can update the price of an assets using \`update\_price\_feeds\_if\_necessary\`

## finding 939 (HIGH) sha256:e9d4d859211df2bb
In the library, if a validator commission is updated at time T without any earlier commission checkpoint, the historical reward calculation can apply the new commission to the past time. This happens because the commission lookup falls

## finding 973 (HIGH) sha256:b0005f31c3b958e1
The `ArcToken.distributeYieldWithLimit` function resets `startIndex` to `0` when `startIndex >= totalHolders`. Because the function also pulls the full `totalAmount` from the distributor whenever `startIndex == 0`, a malicious

## finding 1277 (HIGH) sha256:46cdbf075c045ba6
`FirelightVault` uses a single boolean, `isWithdrawClaimed[period][account]`, both to mark a withdrawal bucket as claimed by `claimWithdraw` and to mark a rescued balance as "consumed" by `rescueWithdrawFromBlocklisted`. The flag is never

## finding 1308 (HIGH) sha256:e7ec872fbae63ebe
88555 sc high a depositor withdrawing in the exact period boundary block underpays an approved incident claim by their own withdrawal while the vault still holds the money and counts it as payable

## finding 1349 (HIGH) sha256:f4e6820eee55189b
Every capacity check in `CoverOrderAllocator` values the vault's collateral at `vault.totalAssetsAt(vault.currentPeriodStart())` — total assets at the instant the current period began (`CoverOrderAllocator.sol:704-724`).

## finding 1426 (HIGH) sha256:ad404d974b1befec
When `withdraw()` executes at the exact timestamp of a new period, it records post-withdrawal active assets under the same timestamp that `payout()` later queries as the period-start exposure baseline. Because that historical lookup is

## finding 1532 (HIGH) sha256:7991bafcc855de3b
The `checkAfterExecution()` function has checks to ensure that new modules cannot be added by signers. This is a crucial check, because adding a new module could give them unlimited power to make any changes (with no guards in place) in

## finding 1552 (HIGH) sha256:3817b75a617b8f84
The internal [`_deposit`](https://github.com/pods-finance/yield-contracts/blob/9389ab46e9ecdd1ea1fd7228c9d9c6821c00f057/contracts/vaults/BaseVault.sol#L407) function handles user deposits, transferring a specified amount of `stETH` from

## finding 1672 (HIGH) sha256:8f89f1b9f4f69637
The [`finalizeGrant`](https://github.com/endaoment/endaoment-contracts/blob/f60aa253d3d869ad6460877f23e6092acb313add/contracts/Fund.sol#L119) function of the `Fund` contract is setting the `grant.complete` storage variable [after a token

## finding 1708 (HIGH) sha256:15eb6441fa697e22
The [`executeProposal` function](https://github.com/UMAprotocol/protocol/blob/9d403ddb5f2f07194daefe7da51e0e0a6306f2c4/core/contracts/oracle/implementation/Governor.sol#L120) of the `Governor` contract can execute a transaction listed in

## finding 1728 (HIGH) sha256:9189350eef9ad6e7
In the [`Market`](https://github.com/AugurProject/augur/blob/9a33c3269e812d0cb66d49b61a72db58e32e4749/packages/augur-core/source/contracts/reporting/Market.sol)

## finding 1729 (HIGH) sha256:595d693a6830b67d
[Solidity recommends the usage of the Check-Effects-Interactions Pattern](https://solidity.readthedocs.io/en/v0.5.4/security-considerations.html#use-the-checks-effects-interactions-pattern) to avoid potential vulnerabilities, such as

## finding 1849 (HIGH) sha256:526dd55ff3d92df7
`purchase()` in GroupBuy faciilitates the purchasing of an NFT after enough contributions were gathered. Another report titled *"Attacker can steal the amount collected so far in the GroupBuy for NFT purchase*" describes a high impact bug

## finding 1876 (HIGH) sha256:44de490c03444320
_Submitted by cccz, also found by cmichel, Fitraldys, kenzo, onewayfunction, and

## finding 1877 (HIGH) sha256:8dffdb7f9970b82c
The impact of this is that users can get significantly more UST withdrawn than they would be alotted if they had done non-reentrant withdraw

## finding 1879 (HIGH) sha256:88aa39febb1c34d9
_Submitted by jayjonah8, also found by bugwriter001, camden, cccz, cmichel, danb, defsec, Fitraldys, harleythedog, hickuphh3, jayjonah8, kenzo, leastwood, onewayfunction, pedroais, and

## finding 1880 (HIGH) sha256:bd99d82a91a6a7bf
In `Vault.sol` the `sponsor()` function does not have a reentrancy guard allowing an attacker to reenter the function because the `depositors.mint()` function has as callback to the msg.sender. Since there are state updates after the call

## finding 1889 (HIGH) sha256:0b652bda6af14a26
The `distribute()` function distributes the contract’s balance between the node operator and the user. The node operator is returned their initial collateral, including a fee. The rest is returned to the RETH token contract as user

## finding 1890 (HIGH) sha256:cbfc9572c5375812
In a later revision, the development team fixed the issue in the following commit:

## finding 1893 (HIGH) sha256:a75c54a44c961e63
This finding highlights our concerns about a dangerous pattern used throughout the codebase that may eventually lead to exploitable scenarios if continued to be followed, especially on codebases that do not employ protective measures

## finding 1906 (HIGH) sha256:124a7a921bbeec0f
``` if (twapCheck || positions[pos].twapOverride) { // check twap checkPriceChange( pos, (positions[pos].twapOverride ? positions[pos].twapInterval : twapInterval), (positions[pos].twapOverride ? positions[pos].priceThreshold :

## finding 1911 (HIGH) sha256:4047cfd26e53db8a
`Hypervisor.withdraw` can be used by a liquidity provider to withdraw its deposit from the `Hypervisor` contract. A user can get his deposited liquidity back in exchange for the burn of his `shares`. The function is transferring `token0,1`

