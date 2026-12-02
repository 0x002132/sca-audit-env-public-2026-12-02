# Proxy / Upgrade (derived from solodit.db)

- tag_id: 13
- findings in corpus: 13544
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 12 (CRITICAL) sha256:95360695311ce224
The `RevenueHandler.sol` contract accepts the repayments from the Alchemix protocol and splits it to users based on their locked VE positions. However, this contract will eventually reach a state of insolvency because unclaimed revenue is

## finding 47 (CRITICAL) sha256:5f01b9fc6505af3e
The `RevenueHandler` contract receives the revenue from Alchemix protocol. One part of the revenue is sent to the treasury. The rest is distributed to users that have $veToken. Each $veToken can claim rewards once per epoch. Anyone can

## finding 48 (CRITICAL) sha256:410c16700204d2b8
In current implementation, `Voter.distribute` is used to distribute ALCX among gauges, during the call there is an issue that a malicious user can back-run `Voter.distribute` to steal

## finding 49 (CRITICAL) sha256:1b2aa07f0b46e1db
`RevenueHandler.checkpoint` isn't correctly when `tokenConfig.poolAdapter` is **0**, which cause `epochRevenues` record wrong number, so some users will claim more token than expected, and other user can't claim the

## finding 111 (CRITICAL) sha256:8c272a7f09c055e4
2 routes listen to "sync trie hash" requests: the `Binary` route and the `Internal`

## finding 151 (CRITICAL) sha256:007eec9e88bb3abc
The Archiver server is utilizing the vulnerable safeStringify function from the shardus/types library for JSON serialization. This vulnerability allows attackers to supply malicious data that can cause the function to allocate a

## finding 227 (CRITICAL) sha256:8fd9fcc7e6ad4192
```rust public fun can_be_executed(multisig_account: address, sequence_number: u64): bool acquires MultisigAccount { ... sequence_number ==

## finding 256 (CRITICAL) sha256:0b8a5e66e4295623
If one of the deposit methods is invoked with partial fill enabled in the DEX swap, some of the user's sent tokens can be left in the contract, and the contract does not attempt to refund

## finding 257 (CRITICAL) sha256:95a5f60c2fa5e538
{% hint style="danger" %} Critical: An attacker can grant themselves the ability to spend any ERC20 token that the contract holds by invoking OKX methods with a malicious teller contract and specific OKX swap parameters. {% endhint

## finding 258 (CRITICAL) sha256:9ec281f5943bdf3d
The `DexAggregatorWrapperWithPredicateProxy.sol` contract is vulnerable to a permanent freeze of user funds when interacting with the 1inch DEX aggregator. If a user initiates a swap using the `depositOneInch` or `depositAndBridgeOneInch`

## finding 259 (CRITICAL) sha256:f911f9fed15c460d
In `DexAggregatorWrapperWithPredicateProxy.depositOneInch`, unspent funds from a partial swap are sent back to the contract but never deposited into `BoringVault` or returned to the

## finding 261 (CRITICAL) sha256:6c7896a0c4fd18d0
In `depositOkxUniversal` and `depositAndBridgeOkxUniversal` from `DexAggregatorWrapperWithPredicateProxy`, unspent funds from a partial swap in the OKX Router are left in the wrapper contract but never deposited into the vault or returned

## finding 262 (CRITICAL) sha256:4ad3bbb7a791437a
I have identified a critical vulnerability in `DexAggregatorWrapperWithPredicateProxy` where partial fills during swaps (via 1inch path) can permanently trap the remaining source tokens (`srcToken`) inside the wrapper contract and leave a

## finding 263 (CRITICAL) sha256:2586c16235c8d623
This traps user funds inside the wrapper and exposes dangling approvals that can be abused if the external spender (router/aggregator) is

## finding 265 (CRITICAL) sha256:ffe58eb03ea9ff37
Funds are not properly refunded to a user who initiates a swap via the dex

## finding 300 (CRITICAL) sha256:0efcdf00ea572f22
A vulnerability in the AlchemistV3 contract enables an external liquidator to exploit the payment-only path during a liquidation, causing a depletion of the protocol's funds. If exploited on the mainnet, the liquidator could receive more

## finding 307 (CRITICAL) sha256:35d1ed22966dd6d5
```solidity /// @notice User stake entries stored as arrays per staker. /// @dev Public getter: stakes(user, i) → (shares, timestamp). mapping(address staker => Stake[] times) public stakes;

## finding 328 (CRITICAL) sha256:2dc28aa4975f33c8
there is a problem in the`_resolveRepaymentFee()` function, this function is calculates the full repayment fee and returns that amount, and when it's deducting from the user's account, it only takes what's actually available. and If the

## finding 333 (CRITICAL) sha256:ddf7071281c63237
There’s an accounting issue in the liquidation logic that occurs after a force repay. When a user’s account doesn’t have enough collateral left to cover the liquidator fee, the protocol still transfers the full fee to the liquidator using

## finding 346 (CRITICAL) sha256:b1fb6ebe93d4410c
`account.rawLocked` is recalculated every time the `_sync` function invoked. it is crucial for the value to be updated because it is used to calculate how much collateral need to be removed every `_sync` . however there are no mechanism to

## finding 350 (CRITICAL) sha256:8eae751a41db4216
there is an issue in the repay function that is removes all earmarked debt when a user repays, regardless of the repayment amount. and this is creates an asymmetry where users lose their protection during redemptions, so their collateral

## finding 360 (CRITICAL) sha256:8fbf684be03aa41e
Every Base consensus node derives a gossipsub `message-id` by Snappy-decompressing the raw message bytes inside `compute_message_id`, which runs on the hot, pre-validation path for every inbound gossip message from every mesh peer. Because

## finding 371 (CRITICAL) sha256:a1ef775903c92092
`base-consensus` does not validate the declared decompressed size of snappy-compressed gossipsub messages before decompressing them. The OP implementation for instance checks and ensures `DecodedLen <= maxGossipSize` before decompression.

## finding 379 (CRITICAL) sha256:e3cc476d12cd2fc9
Quantus offers two account-protection features that the runtime deliberately wires together: **high-security mode**, which restricts an account to a closed whitelist of four calls, and **social recovery**, which requires refundable

## finding 384 (CRITICAL) sha256:cd4d30128ff7f7ac
Every name registered through the Manager smart account flow is pointed at one `PermissionedResolver` shared by the whole account, and each registration grants the registrant `ROLES.ALL` at that resolver root

## finding 399 (CRITICAL) sha256:ed48b677d522396e
Quantus allows a reversible transfer to use a timestamp delay as short as 12 seconds, but its timestamp inherent accepts a block timestamp almost 30 seconds ahead of the importing node's clock. The timestamp-aware Scheduler processes

## finding 411 (CRITICAL) sha256:2815ae54508b5754
The Explorer's resolver roles page collapses every grant an account holds into one table row and then infers a single scope for it, so "Remove user" revokes the name-scoped grant and silently leaves the resolver-wide (root) one in place.

## finding 413 (CRITICAL) sha256:a5605a1d58f3bae8
The resolver roles page merges an account's root and per-name role records into one row. The sidebar labels a mixed row as **“Global roles (all names)”** and the confirmation says the user will be removed **“from all roles.”** However,

## finding 421 (CRITICAL) sha256:74aa6db01e3b9ac6
The Quantus runtime verifies every transaction's ML-DSA signature under the empty FIPS 204 context (`ctx = None`) — the same context its from-scratch signing scheme uses for generic message signing. FIPS 204 provides `ctx` specifically to

## finding 453 (CRITICAL) sha256:e799f38a5593422f
The resolver roles screen groups role holders by account, so an account with roles on several names of one resolver is drawn as a single row covering all of them. "Remove user" then builds a resource scoped authorization write out of a

