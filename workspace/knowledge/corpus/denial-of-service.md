# Denial of Service (derived from solodit.db)

- tag_id: 9
- findings in corpus: 6104
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 24 (CRITICAL) sha256:1e2e7beaaa14a3e0
The `Voter.pokeTokens()` allows an admin to vote on behalf of any veALCX token owner for a given set of gauges. It is assumed that the purpose of the function is to provide automated regular voting services by the Alchemix system. The

## finding 44 (CRITICAL) sha256:b6db567a771b34e9
The identified vulnerability resides within the interaction between the `Voter.sol` and `Bribe.sol` contracts. Specifically, it involves the potential for inflating the vote totals by repeatedly "poking" (updating) a vote within a single

## finding 60 (CRITICAL) sha256:cd0afc83d9dde497
And the opposite is not happening on the withdrawal, this allows users to mess up all the Bribe's

## finding 86 (CRITICAL) sha256:93e8f709ae3615f9
The handler of the internal message 'binary/get\_account\_data\_by\_list' can cause transaction processing queue blocking because of the sharing the same locking

## finding 90 (CRITICAL) sha256:7b3bd28ce2b387ab
Shardeum validator nodes implemented in the <https://github.com/shardeum/shardeum> repository are vulnerable to complete DOS through the `eth_getBlockHashes` HTTP endpoint, which is publically available and does not require any specific

## finding 91 (CRITICAL) sha256:9e92de483707f2e9
Shardeum validator nodes implemented in the <https://github.com/shardeum/shardeum> repository are vulnerable to complete DOS due to lack of input validation in `Utils.safeJsonParse` from the `@shardus/types` package, which is used for

## finding 93 (CRITICAL) sha256:51c6249ad4620242
In shardeum endpoint `eth_getBlockHashes` handler, it takes in fromBlock and toBlock as query params. later down the line it would parse into an integer using `parseInt()`. The number is then use to control the for loop. The number is not

## finding 94 (CRITICAL) sha256:4b9f51fd54a69702
Shardeum validator nodes implemented in the <https://github.com/shardeum/shardeum> allow signing near-arbitrary data via the `signAppData` method exposed using the `sign-app-data` internal endpoint implemented in shardus-core. This allows

## finding 97 (CRITICAL) sha256:0d556aaeb3785838
The handler of the internal message 'binary/get\_account\_data\_with\_queue\_hints' can cause transaction processing queue blocking because of the sharing the same locking

## finding 101 (CRITICAL) sha256:6ffab4b268cc7494
Shardeum validator nodes are vulnerable to complete DOS due to lack of input validation in

## finding 104 (CRITICAL) sha256:8c25cba582e7a4a0
Shardeum validator nodes implemented in the <https://github.com/shardeum/shardeum> repository are vulnerable to complete DOS due to lack of input validation in `fixDeserializedWrappedEVMAccount`, which is used in internal endpoints.

## finding 109 (CRITICAL) sha256:7506059731ab4aa0
Shardeum validator nodes implemented in the <https://github.com/shardeum/shardeum> repository are vulnerable to complete DOS due to lack of input validation in `repair_oos_accounts`

## finding 112 (CRITICAL) sha256:efa569d9940a2da8
Hey team! As discussed on Ancillaries Discord channel, this report is a bundled set of systemic vulnerabilities touching components from both Shardeum: Core boost as well as Shardeum: Ancillaries boost reported with "Primacy-of-Impact"

## finding 130 (CRITICAL) sha256:a8f83d9ed7c97c87
There is no limit on the number of accounts that a validator can request from the archiver during network restoration, which can lead to a DoS attack on the archiver

## finding 141 (CRITICAL) sha256:dab5f64c9c28d42d
The lock in `internal_redeem_collateral_from_trove` is not released, causing a

## finding 151 (CRITICAL) sha256:007eec9e88bb3abc
The Archiver server is utilizing the vulnerable safeStringify function from the shardus/types library for JSON serialization. This vulnerability allows attackers to supply malicious data that can cause the function to allocate a

## finding 160 (CRITICAL) sha256:7b78f5476753b2a4
```javascript const joinRoute: P2P.P2PTypes.Route<Handler> = { method: 'POST', name: 'join', // eslint-disable-next-line @typescript-eslint/ban-ts-comment // @ts-ignore handler: async (req, res) =>

## finding 163 (CRITICAL) sha256:3076b39f685ef51f
Archiver has a data subscription service via websocket to core and store these data to a disk. During the write to disk, archiver will do the stringify operation to the data. The problem lies within the stringify function that shardus

## finding 174 (CRITICAL) sha256:ab1c72992dbb2ad6
This report describes a vulnerability in the same mechanism as our report #33925 (<https://bugs.immunefi.com/dashboard/submission/33925>), which we submitted during the first Shardeum Core boost.\ Even though the internal plaintext

## finding 177 (CRITICAL) sha256:15e5f0320b534ec4
This is the same bug that was already submitted in past contests, but was incorrectly fixed:[34484](https://reports.immunefi.com/shardeum-core/34484-bc-critical-tricking-legit-node-to-signed-maliciously-contr...) and

## finding 182 (CRITICAL) sha256:e379803cf627b2e0
Unstaking will decrease the totalSupply, by the amount being unstaken, but won't transfer the tokens until, the unstake process gets completed. This will effect the computation of accumulatedDeptRewardsYeet. Meaning that the unstaken

## finding 186 (CRITICAL) sha256:0158d7853b3dae49
The `StakeV2::accumulatedDeptRewardsYeet()` function calculates the accumulated rewards returned by the zapper. Any excess rewards are deposited into the vault, with the minted shares distributed to stakers as rewards. However, pending

## finding 190 (CRITICAL) sha256:9f85beabbdbf5384
```javascript pub async fn execute(&self) -> Result<(), anyhow::Error> { // Get the

## finding 193 (CRITICAL) sha256:ad99027da6a74977
The Movement blockchain does not verify sender account balances before adding transactions to the mempool and publishing them in DA. As a result, attackers can submit transactions from accounts with insufficient funds, allowing them to

## finding 194 (CRITICAL) sha256:37bf4f3b10edbecd
when users invokes the startUnstake function they request unstake, invoking this function decrease the balance of user and the totalSupply by the unstake amount, then after 10 days of invoking this function, users are able to transfer

## finding 196 (CRITICAL) sha256:6134ae27517f1e1e
In StakeV2 contract, we assume that zapper swaps are not 100% efficient, so we created a function accumulatedDeptRewardsYeet to calculate yeet rewards which are not distributed yet. The assumption is that difference between

## finding 200 (CRITICAL) sha256:175723a58f4e564b
The `StakeV2.accumulatedDeptRewardsYeet` function wrongly considers tokens locked for the `VESTING_PERIOD` as the accumulated rewards. So locked tokens can be distributed to the vault and then claimed as rewards. This causes that part of

## finding 201 (CRITICAL) sha256:e165222d8f50b50d
```solidity function startUnstake(uint256 unStakeAmount) external { require(unStakeAmount > 0, "Amount must be greater than 0"); require(stakedTimes[msg.sender] < STAKING_LIMIT, "Amount must be less then the STAKING_LIMIT constant");

## finding 208 (CRITICAL) sha256:fccdd624d3ecf70d
The `StakeV2::accumulatedDeptRewardsYeet` function does not account tokens that are currently getting vested, which could cause the manager to user those funds to mint vault shares. Causing insolvency in the redeeming of staking

## finding 210 (CRITICAL) sha256:df5b0524e7b5f7d2
A critical Denial of Service (DoS) vulnerability exists in Movement Network's Data Availability (DA) layer where the zstd decompression process lacks size limits. The current implementation in the `into_da_blob` function decompresses blob

