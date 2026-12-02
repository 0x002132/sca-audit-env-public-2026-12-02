# Front-Running (derived from solodit.db)

- tag_id: 6
- findings in corpus: 3034
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 15 (CRITICAL) sha256:65ffcb510432f09d
Due to insufficient slippage control, an attacker can sandwich Alchemix revenue checkpoints with a flash loan, stealing a portion of the tokens that should be distributed to veALCX

## finding 24 (CRITICAL) sha256:1e2e7beaaa14a3e0
The `Voter.pokeTokens()` allows an admin to vote on behalf of any veALCX token owner for a given set of gauges. It is assumed that the purpose of the function is to provide automated regular voting services by the Alchemix system. The

## finding 26 (CRITICAL) sha256:37d28ffd42f11eac
The curve pool contracts uses the famous "minimum amount to receive" argument for swap (exchange/exchange\_underlying functions) calls, this option allows a user who tries to exchange userA for userB to specify the minimum amount of tokenB

## finding 31 (CRITICAL) sha256:382e5ee3d94fbad4
The `checkpointTotalSupply()` function is in the `RewardsDistributor` and is callable by anyone. The function has an incorrect comparison of `>` instead of `>=`, and this can lead to a checkpoint being recorded when a timestamp is not yet

## finding 35 (CRITICAL) sha256:bf5fcd86c577dec8
1- When a user invokes `Voter.sol#vote()`\[#1] will update `lastVoted[_tokenId]` to

## finding 48 (CRITICAL) sha256:410c16700204d2b8
In current implementation, `Voter.distribute` is used to distribute ALCX among gauges, during the call there is an issue that a malicious user can back-run `Voter.distribute` to steal

## finding 52 (CRITICAL) sha256:026645bbd8ad4911
`RevenueHandler._melt` is used to swap normal token to alAsset(for example: WETH->alETH), but the slippage protection is inaccurate. So the function is subject to sandwich

## finding 67 (CRITICAL) sha256:5ac46b92ec366d41
Voters can vote for a particular pools in gauges only when new epoch start. Bribes are awarded based on the voting power at `EPOCH_END -

## finding 87 (CRITICAL) sha256:5e6861af687f279a
Sending wrong initial account data information at the beginning of transaction processing can cause loss of account

## finding 173 (CRITICAL) sha256:d1c749776c926bc0
An attacker can frontrun validator reward transactions across the entire network and disrupt the reward distribution

## finding 211 (CRITICAL) sha256:4f22aed67d899476
When blocks are streamed from Celestia before execution, there is no guarantee that they are in the correct order based on the priority of their transactions. This means that blocks could be executed in a different order than they were

## finding 223 (CRITICAL) sha256:f55527eb92135459
When digest blobs are submitted to Celestia, an attacker can re-send them in a different order and with a higher transaction fee than the DA light node so that they are reordered and streamed to Movement in a different order. As a result,

## finding 224 (CRITICAL) sha256:28362536accde7c2
This report is a straightforward demonstration of submitting a valid transaction to the REST API, which gets inserted into the mempool, sequenced for execution, and finally crashes all nodes executing the

## finding 228 (CRITICAL) sha256:504ac95c3097bcfc
Attackers can front-run transactions in Celestia mempool to manipulate the blob height to manipulate order of execution of transactions. This will cause transactions of many users of Movement revert unexpectedly in some

## finding 230 (CRITICAL) sha256:d4a9e0b571974f8f
Attackers can cause total shutdown network by exploiting missing of blob size check in DA Lightnode.\ The Blob Size Limit of Celestia is having a hard cap of 2 Mb. If submit blob size is greater than 2 Mb, then blobs are rejected.\ DA

## finding 241 (CRITICAL) sha256:c4552c3fdd98be7d
1. a (single) full node accepts submit\_transaction requests from users 2. The node applies various logic and validations (including transaction validation, prioritization, using core\_mempool logic etc.) to create a transaction batch that

## finding 273 (CRITICAL) sha256:6fb762873732ae2d
This issue stem in how the bad debt is calculated in `Transmuter` contract. in case of global bad debt happen, all redeem claim would get proportional amount of MYT. but user can avoid get the ratio amount and instead claimed full amount

## finding 284 (CRITICAL) sha256:757b5e10a3bb6c6a
In a sandwich attack, the attacker mints just 1 wei share for 1 wei long token deposit then donate higher than the victim's deposit amount to the Staking.sol vault before the victim's deposit is

## finding 299 (CRITICAL) sha256:205c6631c8d8a356
`staking` contract inherits ERC4626, which by default have inflation attack vulnerability for freshly deployed

## finding 301 (CRITICAL) sha256:9f0120626dce541b
{% hint style="danger" %} Critical: Front-running a donation and direct token transfers to the staking contract can permanently inflate shares and cause subsequent users to receive zero shares for their deposits, resulting in loss of

## finding 359 (CRITICAL) sha256:ecac7b62da29606f
In-scope asset: `https://github.com/base/base/releases/tag/v0.8.0-rc.15` (Base Azul Offchain Components). The vulnerable code is under `crates/consensus/gossip`, i.e. Base-native offchain consensus networking, and is not under the Base

## finding 373 (CRITICAL) sha256:c097efe2676904fe
The `compute_message_id` function in `libp2p-gossipsub` is vulnerable to a pre-validation decompression bomb. Because this hook executes on incoming messages *before* any rate-limiting, peer scoring, or application-level validation occurs,

## finding 597 (CRITICAL) sha256:22fd789932210bab
`apps/manager` validates registration input with a hand-written character blacklist instead of ENS normalization (ENSIP-15 / UTS-46). The label reaches `register()` unmodified, so the `namehash` written on chain differs from the `namehash`

## finding 742 (HIGH) sha256:3764ea8dcfd63187
The Swaylend market allows users to send price updates directly when interacting with several

## finding 749 (HIGH) sha256:fb50a9c5ea7fdaef
```rust // 1. Calculate reward fee in ST pub fn process_update_vault_balance( program_id: &Pubkey, accounts: &[AccountInfo], ) -> ProgramResult { ... let st_rewards = new_st_balance.saturating_sub(vault.tokens_deposited()); let

## finding 750 (HIGH) sha256:4283da8518499a8a
`EpochProcess` is managed by `EpochProcessStatus`, which has three statuses: `NotStarted`, `Started`, and `IndivudualGroupsProcessing`. They should change and cycle in this order, and each status has a different function that can be

## finding 783 (HIGH) sha256:143b012c3d562720
When the system is configured without whitelisted accounts, it completely bypasses transaction signature validation. As a result, an attacker can submit transactions with invalid or missing signatures, which will still be accepted into the

## finding 785 (HIGH) sha256:a19323a8216b471f
An edge-case allows duplicate transactions to be added to the mempool of the

## finding 787 (HIGH) sha256:f01bd6561095edd0
When the user modifies the gas price, the transaction may be executed repeatedly, or the modification may

## finding 794 (HIGH) sha256:eb586b02bb900048
``` pub struct Transaction { data: Vec<u8>, application_priority: u64, sequence_number: u64, id: Id, }

