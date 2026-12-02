# Missing Check (derived from solodit.db)

- tag_id: 25
- findings in corpus: 1186
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 9 (CRITICAL) sha256:531fe6929cfe666b
Wrong implementation in `VestedZeroNFT::split()` causes users' NFT to be stolen by anyone. Specifically, the problem arises from the `ERC721Upgradeable.sol::_requireOwned` check in `VestedZeroNFT::split()` which fails to check the caller

## finding 88 (CRITICAL) sha256:e4a8b954d7787cd8
Sharduss' team shared via the Discord Channel of this Boost their interest in preventing malicious validators from manipulating which nodes join the active set, because by doing so they could take over a sufficient percentage of a shard's

## finding 105 (CRITICAL) sha256:c5c3faa98654d23e
In this report, we demonstrate how missing a check that ensures a user-controlled input is of type Array, allows for an attacker to send a maliciously crafted gossip message that unexpectedly disconnects active nodes from the

## finding 123 (CRITICAL) sha256:382348c2830d868a
The lack of signature deduplication for receipt in the binary\_repair\_oos\_accounts handler allows an attacker to craft any necessary receipt and update the balance of any account, as long as the attacker's node is part of the execution

## finding 153 (CRITICAL) sha256:bdb4c0b1ac6c40fd
1. A malicious validator can send a transaction that claims a massively inflated reward on behalf of their node - which must be an active validator - e.g. a reward of \~ 500 million SHM is obtainable 2. A non-staked unknown attacker can

## finding 156 (CRITICAL) sha256:7c50a35b8886ebeb
A vulnerability in the `initRewardTX` function allows malicious actors to claim rewards without running active validator nodes. The function fails to verify if nominee accounts are active network

## finding 250 (CRITICAL) sha256:b59bc11978d8d8f6
Critical settlement status validation is missing in multiple loan operations in the Settlement contract, allowing users to perform operations on unsettled loans. This vulnerability enables attackers to steal funds, manipulate loan states,

## finding 251 (CRITICAL) sha256:b821b9ae21d46e25
The root cause is that a single address can simultaneously act as the operator of one vault and the sub-operator of another. This allows the operator to bypass transfer restrictions in `detect_transfer_restriction` and move funds between

## finding 287 (CRITICAL) sha256:267eab9ba4cbffb1
When users transfer their sLONG shares to another address, the stake records remain in the original owner's account, creating orphaned entries. The `emergencyWithdraw()` function then succeeds even when called on an address with no stake

## finding 390 (CRITICAL) sha256:ce8d86f3943f23e7
89363 w a critical ens v1 v2 migration grants resolver authority over the migrated name to an unverified never displayed third party

## finding 456 (CRITICAL) sha256:eab65aa068047e45
`/$name` in the Manager builds one page out of two different ENS nodes. Records, which means text, avatar, and every coin address including ETH, are fetched with the route parameter exactly as it appears in the URL. Ownership, primary name

## finding 491 (CRITICAL) sha256:e79de82660740cf1
The ENS Portal's Registry roles page applies the Registry role vocabulary to any address its discovery and indexer pipeline labels as a registry, without ever verifying the underlying contract type. On a genuine ENSv2 Registry, role bit 0

## finding 554 (CRITICAL) sha256:39ce39bfbdf4fb6d
Spent the afternoon in the migration service and hit this while tracing what actually gets granted on-chain during a v1→v2 upgrade. Writing it up now. It's not a records bug, it's who ends up holding a role on the migrated

## finding 664 (CRITICAL) sha256:4713276d46e51dc8
The higher the borrow amount, the bigger the chance that the user funds will be stuck (**possibly forever**, if the liquidity in the spoketoken, never reaches

## finding 54500 (CRITICAL) sha256:7246f9d771e9f1f0
Bera Bex Security Review Auditors 0xIcingdeath, Lead Security Researcher Xiaoming90, Security Researcher J4X, Security Researcher Report prepared by: Lucas Goiriz November 7,

## finding 54555 (CRITICAL) sha256:bd0d7c86a2203de7
Optimism Security Review Auditors M4rio.eth, Lead Security Researcher MiloTruck, Lead Security Researcher LonelySloth, Lead Security Researcher 0xDeadbeef, Associate Security Researcher Report prepared by: Lucas Goiriz March 5,

## finding 54666 (CRITICAL) sha256:a2e0d90c4844f3c3
Collar Protocol Security Review Auditors MiloTruck, Lead Security Researcher R0bert, Lead Security Researcher Om Parikh, Security Researcher 0xDjango, Associate Security Researcher Report prepared by: Lucas Goiriz January 15,

## finding 54687 (CRITICAL) sha256:9fe522d2a8b4fee7
Ondo: RWA internal Security Review Cantina Solo review by: Desmond Ho, Lead Security Researcher July 18,

## finding 54717 (CRITICAL) sha256:1e010a020f34888e
Alto Money v1 Security Review Cantina Solo review by: Phaze, Lead Security Researcher August 18,

## finding 54740 (CRITICAL) sha256:7dacb23a693cfd3f
Revert Lending Protocol Security Review Cantina Managed review by: 0xWeiss, Security Researcher Víctor Martínez, Security Researcher November 3,

## finding 687 (HIGH) sha256:5bc7dfeae70cfb06
`PoolVoter` contract allows to vote for the Gauge for anyone who has voting power by staking in the

## finding 776 (HIGH) sha256:8ff672d13b088e50
Provide a very short and concise (one paragraph) statement on what the problem is, and what the consequences would be if the bug were exploited in

## finding 854 (HIGH) sha256:4102b09623c04e0f
The function account\_transfer\_partial() fails to validate signed integer parameter which represents an amount to

## finding 863 (HIGH) sha256:7122914de520a484
The selfCloseExitTo() function in CollateralPool.sol allows users to exit the pool and redeem FAssets for agent vault collateral, but fails to validate that the agent vault has sufficient collateral balance before proceeding. When the

## finding 1225 (HIGH) sha256:372596acbb14ad62
The checks in `_claimableDelegationPeriods()` are not sufficient to prevent a delegator from claiming rewards after their delegation has ended. Off-by-one and missing boundary checks allow claiming periods beyond the delegation

## finding 1248 (HIGH) sha256:ff1728446f6fc801
A critical accounting error in the `unstake()` function causes the validator's total effective stake to be decreased twice when a user requests delegation exit while their delegation is ACTIVE, waits for the delegation to become EXITED,

## finding 1273 (HIGH) sha256:af858e767219ffa7
```solidity function rescueWithdrawFromBlocklisted( address from, address to, uint256[] calldata periods ) external onlyRole(RESCUER_ROLE) onlyBlocklisted(from) notBlocklisted(to) { if (to == address(0)) revert

## finding 1376 (HIGH) sha256:cf4f33d744574bee
`rescueWithdrawFromBlocklisted` moves a blocklisted account's pending withdrawal claim to a destination, and writes `isWithdrawClaimed[period][from] = true` (`FirelightVault.sol:870`) against the account the claim was taken **from**.

## finding 1382 (HIGH) sha256:c3f78c0f75ccae87
Withdrawing from FirelightVault takes two steps: `withdraw()` burns your shares and books your payout into a period bucket, then `claimWithdraw()` pays you once that bucket

## finding 1467 (HIGH) sha256:f254f4a638e98fd8
```graphql resolvers(where: { domain: $id }, first: 100) { events(...) { resolverId ... on TextChanged { key value } } }

