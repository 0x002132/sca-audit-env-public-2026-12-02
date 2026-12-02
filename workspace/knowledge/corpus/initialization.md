# Initialization (derived from solodit.db)

- tag_id: 12
- findings in corpus: 4615
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 12 (CRITICAL) sha256:95360695311ce224
The `RevenueHandler.sol` contract accepts the repayments from the Alchemix protocol and splits it to users based on their locked VE positions. However, this contract will eventually reach a state of insolvency because unclaimed revenue is

## finding 47 (CRITICAL) sha256:5f01b9fc6505af3e
The `RevenueHandler` contract receives the revenue from Alchemix protocol. One part of the revenue is sent to the treasury. The rest is distributed to users that have $veToken. Each $veToken can claim rewards once per epoch. Anyone can

## finding 49 (CRITICAL) sha256:1b2aa07f0b46e1db
`RevenueHandler.checkpoint` isn't correctly when `tokenConfig.poolAdapter` is **0**, which cause `epochRevenues` record wrong number, so some users will claim more token than expected, and other user can't claim the

## finding 151 (CRITICAL) sha256:007eec9e88bb3abc
The Archiver server is utilizing the vulnerable safeStringify function from the shardus/types library for JSON serialization. This vulnerability allows attackers to supply malicious data that can cause the function to allocate a

## finding 399 (CRITICAL) sha256:ed48b677d522396e
Quantus allows a reversible transfer to use a timestamp delay as short as 12 seconds, but its timestamp inherent accepts a block timestamp almost 30 seconds ahead of the importing node's clock. The timestamp-aware Scheduler processes

## finding 728 (HIGH) sha256:40e5c471bc72beb7
RewardsDistributor distributes ALCX rewards to veALCX holders, rewards are distributed based on the balance of users at the end of an epoch, for the first time that the minter distributes rewards, some part of it is being allocated to the

## finding 865 (HIGH) sha256:785fb8b515f7d644
It appears that on a fresh stake, `$.userValidatorRewardPerTokenPaidTimestamp` is only updated for active reward tokens and not for historical (previously removed) reward tokens. This creates a window where a user can receive unauthorized

## finding 868 (HIGH) sha256:c420c0258da9f048
When a reward token is removed and later re-added, `_initializeRewardStateForNewStake` (plume/src/facets/StakingFacet.sol) only initializes per-user tracking for the tokens that are currently active. If user stake and then remove, their

## finding 871 (HIGH) sha256:c7f4f28ff1573da9
```solidity address[] storage historicalTokens = $.historicalRewardTokens; for (…) { updateRewardsForValidatorAndToken($, user, validatorId, historicalTokens[i]); }

## finding 888 (HIGH) sha256:55c7f29d0860ccf4
{% hint style="danger" %} High severity: attackers with the described capability can permanently compromise user funds and token behavior. {% endhint

## finding 926 (HIGH) sha256:0980db63ac788f87
In the Plume staking system, if a user fully unstakes from a validator before a reward token is removed and later restakes after the token has been removed, user reward pointers are not correctly reinitialized for that historical token. If

## finding 944 (HIGH) sha256:a9e441c90771b92b
Validators can retroactively apply higher commission rates to historical rewards due to a missing initial commission checkpoint in `addValidator()`. When users claim rewards that accrued during periods with lower commission rates, the

## finding 971 (HIGH) sha256:204059bb4782ac62
When adding a new validator via the `addValidator` function in `ValidatorFacet`, reward rate checkpoints are created for each reward token but no commission rate checkpoint is created even when a nonzero commission is set on the validator.

## finding 1201 (HIGH) sha256:10790d585c5ce1a2
the delegator permanently loses rewards for the first active period of the new delegation when the validator was pending. The code assumes delegation starts in the *next* period, but for pending validators the actual delegation

## finding 1266 (HIGH) sha256:99a7a7f34edce855
The SP1 range program does not bind the public-values `l2BlockNumber` to the actual derivation endpoint reached by the guest. When derivation hits `EndOfSource`, `advance_to_target` retargets the requested block to the current safe head

## finding 1530 (HIGH) sha256:669a372f6bfdb583
When a tophat is unlinked from its admin, it is intended to regain its status as a tophat that is fully self-sovereign. However, because the `linkedTreeRequests` value isn't deleted, an independent tophat could still be vulnerable to

## finding 1561 (HIGH) sha256:d70f30dc2f81fca6
The [`recoverErc20`](https://github.com/across-protocol/across-token/blob/42130387f81debf2a20d2f7b40d9f0ccc1dcd06a/contracts/AcceleratingDistributor.sol#L131) function is meant to facilitate the recovery of any ERC20 tokens that may be

## finding 1589 (HIGH) sha256:bd516a51de7e92b1
When initializing a fraud proof via the `initializeFraudVerification` function of the `OVM_FraudVerifier` contract, the relevant [transaction is

## finding 1593 (HIGH) sha256:90f8c13da73fdc4b
The [`contributesToFraudProof` modifier](https://github.com/ben-chain/contracts-v2/blob/a935e276f5620b40802b52721e3474232e458f72/contracts/optimistic-ethereum/OVM/verification/Abs_FraudContributor.sol#L12) declared in the

## finding 1713 (HIGH) sha256:77dff61638208d38
It is possible for any user to create a malicious Augur market that can arbitrarily decide when to pay affiliate fees (including the 20% that should be directed to the source trader

## finding 1717 (HIGH) sha256:28fdb8386aef356c
A [`MarketFactory`](https://github.com/AugurProject/augur/blob/9a33c3269e812d0cb66d49b61a72db58e32e4749/packages/augur-core/source/contracts/factories/MarketFactory.sol) has a

## finding 1718 (HIGH) sha256:1703dc8d9c0e2027
By exploiting the critical vulnerability described in **“[C01] All CASH tokens approved to Augur can be emptied”**, any malicious user can move all CASH tokens approved to Augur, sending them to Market contracts. But the attacker does not

## finding 1737 (HIGH) sha256:de5ec7f1711e2b60
When the administrator calls [`reward`](https://github.com/pooltogether/pooltogether-contracts/tree/78ac6863f4616269f7d04a0ddd1d60bdfc454937/contracts/BasePool.sol#L321) or

## finding 1771 (HIGH) sha256:2472d23095b61d6e
The [`BigNumber`](https://github.com/BeamNetwork/currency/blob/de81d9bad4195e03f07aedd2a6817f0cb04a8c8d/contracts/VDF/BigNumber.sol) library internally stores its value in a `bytes` buffer. When it is initialized with a `uint256` or a

## finding 1883 (HIGH) sha256:7146fd56e96214b0
The current method of market creation involves calling `Factory.createMarket()` with a list of approved `_conditions` and `_references` accounts. If a registered template address has `templates[address(_template)].isOpen == true`, then any

## finding 1905 (HIGH) sha256:780002234b63879f
`Uniproxy.depositSwap` uses `_router` that is determined by the caller, which in turn might inject a “fake” contract, and thus may steal funds stuck in the `UniProxy`

## finding 1956 (HIGH) sha256:06cae2394168dd86
The `TokenDrop.initialize()` function is unprotected and can be called multiple

## finding 2087 (HIGH) sha256:07f01c78eef0d3b5
When traders open buy orders, they also transfer collateral tokens to the market maker contract. If the current batch is going to be cancelled, there is a chance that these collateral tokens will not be returned to the

## finding 2091 (HIGH) sha256:00ead1e091d95345
Fixed with [AragonBlack/[email protected]`9451147`](https://github.com/AragonBlack/fundraising/pull/157/commits/945114789434172e84b8449f75d5bca7cfa51812) by checking if token is tapped. Gas consumption is increased due to external call to

## finding 2109 (HIGH) sha256:948b7f8dd5c3a67c
``` /\*\* \* @dev Initializes a buffer with an initial capacity. \* @param buf The buffer to initialize. \* @param capacity The number of bytes of space to allocate the buffer. \* @return The buffer, for chaining. \*/ function init(buffer

