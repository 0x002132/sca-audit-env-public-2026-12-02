# Flash Loan (derived from solodit.db)

- tag_id: 5
- findings in corpus: 797
- sampled for this knowledge file: 797
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 15 (CRITICAL) sha256:65ffcb510432f09d
Due to insufficient slippage control, an attacker can sandwich Alchemix revenue checkpoints with a flash loan, stealing a portion of the tokens that should be distributed to veALCX

## finding 74 (CRITICAL) sha256:49b9dab788f6300a
```solidity function balanceOfToken(uint256 _tokenId) external view returns (uint256) { if (ownershipChange[_tokenId] == block.number) return 0; return _balanceOfTokenAt(_tokenId, block.timestamp); }

## finding 279 (CRITICAL) sha256:9cd065a2b00fa6c4
The PerpetualGauge contract contains a critical accounting flaw in its vote weight management. When users clear or update their votes, the contract subtracts weight based on their current token balance rather than the balance they held

## finding 292 (CRITICAL) sha256:83cf58d56fd4ec3f
Same-block `earmark()` early-exit leaves a stale transmuter balance, inflating “cover” next block and under‑earmarking debt, letting borrowers overborrow, delaying redemptions, and raising bad‑debt/insolvency

## finding 359 (CRITICAL) sha256:ecac7b62da29606f
In-scope asset: `https://github.com/base/base/releases/tag/v0.8.0-rc.15` (Base Azul Offchain Components). The vulnerable code is under `crates/consensus/gossip`, i.e. Base-native offchain consensus networking, and is not under the Base

## finding 534 (CRITICAL) sha256:76833ea91ae036fd
The Manager profile route (`/$name`, and `/p/$name` which forwards to it) resolves the **owner, primary name, registration and expiry** from the **ENSIP-15-normalized** name, but resolves the **address records** from the **raw,

## finding 54667 (CRITICAL) sha256:655f553444866405
Coinbase Verified Pools Security Review Auditors Christoph Michel, Lead Security Researcher Noah Marconi, Lead Security Researcher Phaze, Security Researcher 0xDjango, Associate Security Researcher Report prepared by: Lucas Goiriz October

## finding 70953 (CRITICAL) sha256:c17df63e5de6105d
contract FlashDelegationVoteAttack { // // how the attack contract works: // // 1) use flashloan to acquire large amount of voting tokens // (caller transfer tokens to contract before calling to simplify PoC) // 2) deposit voting tokens

## finding 1122 (HIGH) sha256:f89b300304da3c4e
The Transmuter, calculates the `badDebtRatio` as `totalSyntheticsIssued (debt) /totalValue (collateral in alchemist and transmuter` which is then used to scale down the redeemed amount in case of bad debt to retain the health of the

## finding 1126 (HIGH) sha256:ef4b97ffbda98c0a
The `TokeAutoUSDStrategy` contract fails to implement slippage protection when depositing assets into the Tokemak AutoUSD vault via the `depositMax` function is called with `minSharesOut` parameter set to 0 . This vulnerability enables MEV

## finding 1174 (HIGH) sha256:671f4c0992afc4f6
there is an issuse in this contract in the opeation of how it distributes the redemption losses among the CDP holders, because When a redemption occurs, the protocol uses a weight-based formula to fairly split the collateral loss across

## finding 1285 (HIGH) sha256:bdce8264ec270681
Two decisions depend on one number: how much cover a period may sell (`CoverOrderAllocator._computeAvailableCapacity`) and the ceiling on what that period may pay out (`FirelightVault.payout`). Both read `totalAssetsAt(periodStart)`. That

## finding 1291 (HIGH) sha256:02c984fd70364fcf
`FirelightVault.payout()` bounds an incident claim by `totalAssetsAt(capturePeriodStart)`. Vault flows checkpoint `_traceTotalAssets` at key `block.timestamp` and the checkpoint lookup is inclusive of that key, so a `withdraw`/`redeem`

## finding 1349 (HIGH) sha256:f4e6820eee55189b
Every capacity check in `CoverOrderAllocator` values the vault's collateral at `vault.totalAssetsAt(vault.currentPeriodStart())` — total assets at the instant the current period began (`CoverOrderAllocator.sol:704-724`).

## finding 1393 (HIGH) sha256:2b3f93929e95536f
`payout()` checks two things. First, how much the vault can actually pay now: the assets left in the vault, plus the assets waiting to be withdrawn. Second, a cap: how much was in the vault at the start of the period. It pays the smaller

## finding 1472 (HIGH) sha256:e45a747c447c0d85
The in-scope Warp send never pins `settlementLayers` and never checks that the returned route's `preClaimOps`, settlement layer, or destOps match the reveal calls the Manager built. On the session-signed reveal path there is no wallet

## finding 1599 (HIGH) sha256:fab09d860b9856b5
In both cases, the protocol uses the [`swapExactTokensForTokens` function](https://github.com/Uniswap/uniswap-v2-periphery/blob/dda62473e2da448bc9cb8f4514dadda4aeede5f4/contracts/UniswapV2Router02.sol#L224-L237) on Uniswap’s

## finding 1605 (HIGH) sha256:cbd57187fce48312
When users deposit some amount of asset into a vault, their newly deposited asset are considered *pending* until the beginning of the vault’s next round. While pending, deposits are not being actively managed by the vault, and they are,

## finding 1611 (HIGH) sha256:093cc1163bc06c4f
The [`BondingCurve` contract](https://github.com/fei-protocol/fei-protocol-core-internal/blob/f54d7bb07c55adb78e2e142e7044f60090bb7602/contracts/bondingcurve/BondingCurve.sol) enables use of generic bonding curves for any ERC20 token, in

## finding 1632 (HIGH) sha256:8bd3c025fa2ed1c8
The [`GenesisGroup` contract](https://github.com/fei-protocol/fei-protocol-core/blob/29aeefddd97f31c7f2a598fb3dca3ef24dc0beb4/contracts/genesis/GenesisGroup.sol) allows users to deposit ETH through the [`purchase`

## finding 1660 (HIGH) sha256:fd61de3cb3fcc79e
The [`Controller` contract](https://github.com/opynfinance/GammaProtocol/blob/d151621b33134789b29dc78eb89dad2b557b25b9/contracts/Controller.sol#L27) allows users to send arbitrary actions such as possible [flash

## finding 1698 (HIGH) sha256:9f56af6a7a12202a
The [`Trader` contract](https://github.com/primitivefinance/primitive-protocol/blob/78a8e64b7618e9199203ab84042876c580ae1e90/packages/primitive-contracts/contracts/option/extensions/Trader.sol) implements a set of functions that allow

## finding 1710 (HIGH) sha256:c083effb78370bff
Aave uses **rebasing** tokens which means the token balance `aToken.balanceOf(this)` increases over time with the accrued

## finding 1745 (HIGH) sha256:a0320226e89b780f
The Aave protocol allows borrowers to take out a special type of loan that must be repaid (along with a fee) in the same transaction. This functionality is implemented in the [`flashLoan`

## finding 1797 (HIGH) sha256:75aa772cf3e4ec81
If for whatever reason the Chainlink oracle returns a malformed price due to oracle manipulation or a malfunctioned price, the result will be passed onto users, causing unintended consequences as a

## finding 1872 (HIGH) sha256:8b774dd24fe910a7
As the pool's reserves can be manipulated through flashloans similar to on UniswapV2 (the slip mechanism can be mitigated by splitting the manipulation over a number of trades), an attacker may set the exchange rate between `nativeAsset`

## finding 1878 (HIGH) sha256:081430f4bbfa2ae6
_Submitted by camden, also found by cccz, cmichel, danb, defsec, harleythedog, hyh, kenzo, leastwood, palina, pauliax, pmerkleplant, Ruhum, WatchPug, and

## finding 1899 (HIGH) sha256:560f93eb7485116c
A Curve pool has a function that returns a “virtual price” of the LP token; this price is resistant to flash-loan attacks and any manipulations in the Curve pool. While this price formula works well in some cases, there may be a

## finding 1906 (HIGH) sha256:124a7a921bbeec0f
``` if (twapCheck || positions[pos].twapOverride) { // check twap checkPriceChange( pos, (positions[pos].twapOverride ? positions[pos].twapInterval : twapInterval), (positions[pos].twapOverride ? positions[pos].priceThreshold :

## finding 1927 (HIGH) sha256:14bf67de50657806
The client communicated this issue was addressed in commit

