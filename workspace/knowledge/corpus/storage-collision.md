# Storage Collision (derived from solodit.db)

- tag_id: 23
- findings in corpus: 285
- sampled for this knowledge file: 285
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 54496 (CRITICAL) sha256:4ac707bac0f270d2
Coinbase: Base Precompile Macros & Storage Security Review Cantina Managed review by: J4X, Lead Security Researcher Slowfi, Lead Security Researcher Cryptara, Security Researcher Jay, Security

## finding 71449 (CRITICAL) sha256:af2c70b3a72eec94
The `VaultControllerStrategy` used as base in the deployed contracts have its storage setup like this: ```solidity IStaking public stakeController; // 1 Fee[] internal fees; //

## finding 71680 (CRITICAL) sha256:0952540abc1d2ee5
Storage collision risk in UUPS upgradeable `StakingProxy` due to missing storage gap

## finding 73170 (CRITICAL) sha256:249ee5a1ca9fe979
// Spoofs the remoteSender check function sender() external view returns (address) { return targetRemoteSender;

## finding 1539 (HIGH) sha256:3127dcca702755b8
By default, ink! tries to store all storage struct fields under a single storage cell. This behavior causes an issue for upgradable contracts because both the proxy and the implementation write their Packed fields to the same storage key

## finding 1606 (HIGH) sha256:4986c07d92fcb251
Both [`RibbonThetaVault`](https://github.com/ribbon-finance/ribbon-v2/blob/3fa3bec15ad1e2b18ad87f979b87a68368497f13/contracts/vaults/RibbonThetaVault.sol) and

## finding 2000 (HIGH) sha256:5c8cab6ffbe616c9
This issue is addressed in [Bug/skale 3273 formula fix 435](https://github.com/skalenetwork/skale-manager/pull/435) and [SKALE-3273 Fix BountyV2 populating error

## finding 4467 (HIGH) sha256:f51b537f3e485279
The `TaikoL2` contract is intended to be initialized by a [script](https://github.com/taikoxyz/taiko-mono/blob/b47fc34cb0e7fe9b7ebd9416b3051a067483b860/packages/protocol/utils/generate_genesis/taikoL2.ts#L499-L516) setting the state

## finding 5324 (HIGH) sha256:73b7fd442b33ffb7
There is a miscalculation in the storage layout allocation for the `PriceAggregatorStorage` struct, which leads to a potential storage slot collision with

## finding 8593 (HIGH) sha256:b1ad77e1b2c4116c
1. After initialization, the DAO removes a plugin via `recv_external()`. 2. The first call to `set_data()` drops the initialization flag and DAO address. 3. Subsequent calls to methods like `is_plugin_installed()` or `get_subwallet_id()`

## finding 9211 (HIGH) sha256:41ace70ea811dfcf
The contract `Periphery`, which calls `wrapUnderlying()`, expects a return value. It also bases its following actions on this return

## finding 56481 (HIGH) sha256:a5885ecfbc7b8586
Storage collision because of lack of EIP1967 could cause conflicts and override sensible

## finding 10051 (MEDIUM) sha256:b24bfa35d62bc15c
Storage layout is a critical component of a smart contract language such as Sway. Unfortunately the language uses different schemes for defining storage slots for simple variables and storage containers, that can lead to different storage

## finding 10222 (MEDIUM) sha256:d9d9429ea5f3c50f
The contracts [`VestingWallet`](https://github.com/forta-protocol/forta-token/blob/92d7a7ddd6672a7530a4bfc532d0d697e7f12744/contracts/vesting/VestingWallet.sol) and

## finding 10384 (MEDIUM) sha256:6cc6e0e4a339097b
The Notional protocol uses the [OpenZeppelin/SDK](https://github.com/OpenZeppelin/openzeppelin-sdk/tree/v2.8.2) contracts to manage upgradeability in the system, which follows the [unstructured storage

## finding 10387 (MEDIUM) sha256:a3a001d9e8ce3ec6
The Notional protocol uses a copy of some of the [OpenZeppelin/SDK upgradeable contracts](https://github.com/OpenZeppelin/openzeppelin-sdk/tree/v2.8.2/packages/lib/src) to manage upgrades in the system, which follows [the unstructured

## finding 10665 (MEDIUM) sha256:d87662cb25c8be52
The state variable `originalSupply` is [declared](https://github.com/Storj/storj-contracts/blob/2bdeb27c0216d2f0889b6e7363d8a84b54cd7f39/contracts/UpgradeAgent.sol#L11) in the [UpgradeAgent

## finding 10859 (MEDIUM) sha256:c1b47054d6e3219b
The Forta Team worked on the storage layout to maintain a consistent storage buffer in the inheritance tree. The changes were made through multiple pull requests, also an easy-to-understand layout description has been added through a pull

## finding 12537 (MEDIUM) sha256:8786f37db8f0e702
1. `__gap` is used in base upgradable contracts to avoid storage clashes while using inheritance. 2. It was observed that both `ERC721ACollection.sol`and `ERC20Token.sol`were missing the `\_\_gap`variable which could lead to

## finding 12814 (MEDIUM) sha256:08d0ff33a6afe3a3
For upgradeable contracts, there must be storage gap to "allow developers to freely add new state variables in the future without compromising the storage compatibility with existing deployments" (quote OpenZeppelin). Otherwise it may be

## finding 12985 (MEDIUM) sha256:960ba1fc58cbe295
For upgradeable contracts, there must be storage gap to "allow developers to freely add new state variables in the future without compromising the storage compatibility with existing deployments". Otherwise it may be very difficult to

## finding 13399 (MEDIUM) sha256:f11c44f5b64bbb15
Partially fixed in [3bbafab926df0ea39f444ef0fd5d2a6197f99a5d](https://github.com/TidalFinance/tidal-contracts-v2/tree/3bbafab926df0ea39f444ef0fd5d2a6197f99a5d) as auditor’s recommendations were implemented except from introducing `__gap`

## finding 13451 (MEDIUM) sha256:5dde8de26484b4f6
The Contracts introduce some buffer space in the storage layout to cope with the scenarios where new storage variables can be added if a need exists to upgrade the contracts to a newer version. This helps in reducing the chances of

## finding 13778 (MEDIUM) sha256:34e270b3da956758
Variable shadowing

## finding 15481 (MEDIUM) sha256:77ca835d197439a0
If storage variables are added to these base contracts without accounting for a storage gap towards the child contracts, a storage collision may cause contracts to malfunction and compromise other

## finding 15487 (MEDIUM) sha256:138b59faf769efcd
The contract [`L2ERC20Gateway`](https://github.com/scroll-tech/scroll/blob/3bc8a3f5c6ac816ddffadca41024331dcf4d3064/contracts/src/L2/gateways/L2ERC20Gateway.sol) is being inherited by multiple upgradeable

## finding 15612 (MEDIUM) sha256:b1ccebfea48cba33
`CrossCurrencyfCashVault` cannot be upgraded as it is missing the authorize upgrade

## finding 15618 (MEDIUM) sha256:f53ec198cf5693a8
Storage of Boosted3TokenAuraVault and MetaStable2TokenAuraVault vaults might be corrupted during an

## finding 15660 (MEDIUM) sha256:65215ad4d5a5b828
Storage of DepositVault/RedemptionVault/mTBILL contracts might be corrupted during an

## finding 16195 (MEDIUM) sha256:1fcd42f806b8ad4d
For upgradeable contracts it’s recommended that storage gaps are introduced to allow for developers to freely add new state variables in the next iteration of contracts without disrupting the storage compatibility with existing deployed

