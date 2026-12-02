# Type Casting (derived from solodit.db)

- tag_id: 27
- findings in corpus: 414
- sampled for this knowledge file: 414
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 325 (CRITICAL) sha256:c94e8519dce68ed2
BRIEF / INTRO A chained rounding error in the conversion path (debt → underlying → yield) causes very small, non-zero debt repayments to translate into zero collateral because successive integer divisions truncate to 0. An attacker can

## finding 392 (CRITICAL) sha256:fde11ffdc3c1322e
A user who transfers an ENS name in the Explorer app, and types the recipient's ENS name instead of pasting a raw address, can irreversibly send that name to an address they never chose. In the cases this report covers, that address

## finding 477 (CRITICAL) sha256:8a9a8600f47eaaa9
Portal resolves an ENS name to an address through one shared hook. When forward resolution yields no address, Portal does not report that absence. Instead it substitutes the name's current owner, and renders that address the same way it

## finding 495 (CRITICAL) sha256:e301dbc50d11da08
The PermissionedResolver intentionally supports record-part authority. A name owner can authorize another account to update one exact address coin type without authorizing other coins. This is a useful least-privilege boundary: an IOST

## finding 557 (CRITICAL) sha256:af58d00b0095a888
92527 w a critical the explorer s resolver roles editor writes a scope the administrator never chose narrow grants are signed as resolver wide root and remove from all roles leaves root sta&#x20;

## finding 576 (CRITICAL) sha256:ff3c122bbdfa2e15
Every "ENS name or address" field in the Explorer resolves what the user typed through one shared helper. When the universal resolver returns no address for the name, that helper does not report the name as unresolvable. It reads the

## finding 644 (CRITICAL) sha256:40bc8eebf8e93a10
The Manager's renewal page derives two names from one URL segment. `parseRenewableName` lowercases the segment, and its label becomes the page heading, the price quote and the label inside the `renew` calldata. Every owner, protocol and

## finding 54751 (CRITICAL) sha256:86b95efc8ec985af
Silo Finance Dynamic Kink Model Security Review Cantina Managed review by: Rikard Hjort, Lead Security Researcher Kankodu, Security Researcher October 3,

## finding 54759 (CRITICAL) sha256:5e4db88b6df62634
Atlas v1.6 Security Review Cantina Managed review by: Riley Holterhus, Lead Security Researcher Blockdev, Security Researcher May 9,

## finding 71710 (CRITICAL) sha256:18848d4decf5b50b
```solidity function _newRewardPerToken(IncentivizedPoolId id, address token) internal view override returns (uint256) { uint256 _totalSupply = poolStates[id].totalLiquidity; RewardData memory _state = poolRewardData[id][token]; if

## finding 940 (HIGH) sha256:705e76226a3ca440
`distributeYieldWithLimit` pays yield in batches but never reconciles integer-division remainders (“dust”) across the entire round. Because the function pulls the full `totalAmount` on the first batch and truncates per-holder payouts in

## finding 1097 (HIGH) sha256:80d04f73c0cd6ae0
A user can create an AccessToken collection with the help of the `Factory.sol::produce()` function. Other users can mint these NFTs with their preferred metadata using the `mintStaticPrice()` or the `mintDynamicPrice()` functions for the

## finding 1347 (HIGH) sha256:08cbf2357b61c3ce
`pallet-mining-rewards::on_finalize` pays the block author at a **keyless** wormhole address. That account has no private key by construction, so its **only** spend path is a ZK wormhole exit against a zk-tree leaf. The leaf, however, does

## finding 1348 (HIGH) sha256:5ec88625abd76141
At the production fee rate of 4 bps, a one-quantum exit therefore requires a two-quantum input. The leaf consumes one full fee quantum (0.01

## finding 1370 (HIGH) sha256:3a875aeb1ce80b96
The transfer-proof recorder accepts every nonzero credit, including amounts that are not multiples of the `0.01 QUAN` leaf quantum. The full balance reaches the recipient, but the leaf hash commits only the truncated

## finding 1402 (HIGH) sha256:1c535b45708fb642
Minting the miner share in full Planck units and then hashing the leaf with integer division by `10^10` will cause permanent freezing of unclaimed yield for every QPoW miner as honest block production credits a Poseidon (non-ML-DSA) author

## finding 1467 (HIGH) sha256:f254f4a638e98fd8
```graphql resolvers(where: { domain: $id }, first: 100) { events(...) { resolverId ... on TextChanged { key value } } }

## finding 1483 (HIGH) sha256:47270806845863c6
Every Ethereum address has a public history page in the Explorer (`/addr/<address>/history`). It needs no wallet and no relationship to the address. The page shows the history of every ENS domain that the registry says the address

## finding 1580 (HIGH) sha256:34c9f2db3ca8112b
Orders from the [`OrderMixin`](https://github.com/1inch/limit-order-protocol/blob/4d94eea25e4dac6271bfd703096a5c4a4d899b4a/contracts/OrderMixin.sol) contract have the ability to be partially filled. To support partial fills, the protocol

## finding 1776 (HIGH) sha256:573937299df85807
The [`CToken` contract](https://github.com/compound-finance/compound-protocol/blob/f385d71983ae5c5799faae9b2dfea43e5cf75262/contracts/CToken.sol) calculates the borrow balance of an account in the function

## finding 1858 (HIGH) sha256:98c316ca13b51ac1
When the current price of a locked token is lower than the last price, the Vault.storePriceAndRewards will revert because of the wrong integer

## finding 2142 (HIGH) sha256:35d9365d4e8bae30
Adversary can maliciously disable cToken collateral to cause loss to rToken during

## finding 2274 (HIGH) sha256:c9de8d5c262d214f
The function is designed to ensure the memory layout of an upgraded variable

## finding 2312 (HIGH) sha256:67d0799bcece3a23
```solidity function prepareMigration(uint256 minAmountThreeCRV) external onlyOwner { if (!IsGTrancheSet) { revert Errors.TrancheNotSet(); } // read senior tranche value before migration seniorTrancheDollarAmount =

## finding 2517 (HIGH) sha256:513eb8dcaf9fb33f
Classic issue with vaults. First depositor can deposit a single wei then donate to the vault to greatly inflate share ratio. Due to truncation when converting to shares this can be used to steal funds from later

## finding 2721 (HIGH) sha256:69372fab338d03ca
Description In the functions permissionedTakeOrder() and matchOrders() , the order price is cast to a uint256 to calculate the base change, as seen in the following line. int256 baseChange = ( fillAmount . mul ( uint256 ( order . price

## finding 3160 (HIGH) sha256:42dfcc45a05e25cc
The `ConcentratedLiquidityPool.burn` function performs an unsafe cast of a `uint128` type to a *signed*

## finding 3204 (HIGH) sha256:5118d8a8737282d3
NFTFloorOracle's `_addAsset()` and `_addFeeder()` truncate the `assets` and `feeders` arrays indices to 255, both using `uint8 index` field in the corresponding structures and performing `uint8(assets.length - 1)` truncation on the new

## finding 3279 (HIGH) sha256:0a4a930b030ff08e
1. Consider user Alice, who has 100 ERC1155 tokens, who approved all of their tokens to the `marketplaceContract`. 2. Alice places a `PARTIAL_OPEN` order with 10 ERC1155 tokens and consideration of ETH. 3. Malory tries to fill the order in

## finding 3517 (HIGH) sha256:37574a69e594bf93
Withdrawals will revert whenever there is not sufficient wrapped native tokens to cover loss from integer

