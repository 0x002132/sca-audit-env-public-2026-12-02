# Race Condition (derived from solodit.db)

- tag_id: 22
- findings in corpus: 647
- sampled for this knowledge file: 647
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 159 (CRITICAL) sha256:7cd4af8ee04f3cd8
By injecting fake `setCertTime` transactions, a malicious actor can fill the queue and reject other users' transaction. It effectively stops the network from processing new

## finding 181 (CRITICAL) sha256:2b02224452194d35
Movement Full Node can accept multiple blocks at the same height (e.g., `height = H`) without any fork-choice or chain selection logic. This makes the node vulnerable to network partitions or byzantine validators producing conflicting

## finding 594 (CRITICAL) sha256:9519669d45328e4f
After the disclosed Explorer and wallet confirmations, one checkbox labeled **Set Pubkey — Can set public key records** at the visible **Root (all nodes)** scope makes Explorer submit `grantRootRoles(4096, holder)` from the

## finding 621 (CRITICAL) sha256:071f4d55964b8f99
The ENS Manager single-name renewal route can validate and display the expiry of one ENS name while preparing a paid renewal for a different, attacker-owned

## finding 54554 (CRITICAL) sha256:5d0b7be40e522b93
Berachain Beaconkit Security Review Auditors Dtheo, Lead Security Researcher Shotes, Lead Security Researcher Guido Vranken, Lead Security Researcher Sujith Somraaj, Security Researcher Report prepared by: Lucas Goiriz February 1,

## finding 54709 (CRITICAL) sha256:02b7bc625c43c323
Berachain Beaconkit Security Review Auditors Dtheo, Lead Security Researcher Shotes, Lead Security Researcher Guido Vranken, Lead Security Researcher Sujith Somraaj, Security Researcher Report prepared by: Lucas Goiriz February 1,

## finding 929 (HIGH) sha256:8319f735986272d6
The `ArcToken::distributeYieldWithLimit` function, which distributes rewards to token holders in batches, is vulnerable if token balances change between batch executions (due to mint, burn, transfers). An attacker can exploit this by

## finding 1442 (HIGH) sha256:dd48b57e97cd27f2
The allocator sizes and commits cover using `vault.totalAssetsAt(vault.currentPeriodStart())`. The vault later computes the maximum payout for that same cover period by querying the same historical timestamp

## finding 1829 (HIGH) sha256:b4c3d5dad19d0f4a
`preallocate` in Crowdsale.sol [L239](https://github.com/CoinFabrik/ico/blob/142f43f3bec4afd0ffff3fce06946cf67cb0272f/contracts/Crowdsale.sol#L239) has no checks regarding the amount of tokens being non-zero, the receiver address being

## finding 1832 (HIGH) sha256:e85293dd28ec0fb4
`finalize` function from `FinalizableCrowdsale` is overriden by `MANACrowdsale` in [line 115](https://github.com/decentraland/mana/blob/a13905356378cc0153dd3c2153c8ceae6400970d/contracts/MANACrowdsale.sol#L115). The modified version

## finding 2014 (HIGH) sha256:e9f27b124c457d3f
1. Now all functions in the Orchestrator revert on incorrect arguments. 2. All functions in Loihi in general revert on incorrect

## finding 2096 (HIGH) sha256:38c5741de97b21e9
It should be noted that the changes are scattered and modified in the final source code, and this behaviour of IN3-server code is outside the [scope of this

## finding 2224 (HIGH) sha256:76681182ed3af1bc
The goal of these functions is to give permission to a third party to spend tokens. Once the function `approve(spender, value)` has been called by a user, `spender` can spend up to `value` tokens of the user by calling `transferFrom(user,

## finding 2251 (HIGH) sha256:905fd02d1ec65cac
```solidity function repay(address _reserve, uint256 _amount, address _onBehalfOf) external payable nonReentrant { uint256 compoundedBorrowBalance = core.getUserCompoundedBorrowBalance(_reserve, _onBehalfOf); uint256 principalBalance =

## finding 2289 (HIGH) sha256:ad31346d152d7a43
The goal of these functions is to grant permission to a third party to spend tokens. Once the function `approve(spender, value)` has been called by a user, `spender` can spend up to `value` tokens of the user by calling `transferFrom(user,

## finding 2305 (HIGH) sha256:37c36b991a321c88
Possible race condition when wXTZ owns tokens

## finding 2420 (HIGH) sha256:4d95e246afe6770f
```solidity IERC20Minimal(token).increaseAllowance(contractAddr, adjustedAmount); ITransferWithBeneficiary(contractAddr).transferWithBeneficiary(token, adjustedAmount, beneficiary, data); ``` *Figure 11.1:

## finding 2720 (HIGH) sha256:4ce7f1b0bc9f97ae
If we assume that the settlement token may contain a callback on transfers (typical for ERC777 standard tokens), the secondary fee account can re-enter `poolUpkeep()` and receive fees again. This can be repeated to effectively drain the

## finding 2813 (HIGH) sha256:2c7761b4c25d9602
A malicious user can get the `ArbitrumSwaps` contract to revert on each `USDT` swap on Uniswap, because of a well-known attack vector of the token implementation. The problem is in the following code from `UniswapAdapter.sol` and is

## finding 2815 (HIGH) sha256:d0c15cd1934c3f56
The `_splitValue` method in `SemiFungible1155` does not follow the Checks-Effects-Interactions pattern and it calls `_mintBatch` from the ERC1155 implementation of OpenZeppelin which will actually do a hook call to the recipient account as

## finding 2913 (HIGH) sha256:614f930732351fef
When a user sends tokens from Ethereum to NEAR, the tokens are locked on the Ethereum side, and the LP-Relayer is responsible for releasing the tokens on the NEAR side once the proof of transaction has been received. The LP-Relayer has a

## finding 3233 (HIGH) sha256:2ea904d326c655d8
The signing request message does not display the user account used to sign the message. A malicious dapp may pretend to sign a message with one account while issuing an RPC call for a different

## finding 3271 (HIGH) sha256:ca83f2eef077d02e
The purpose of the `retrieveDeposit` function is to enable a user to be able to redeem a deposit they entered into the system. The mechanism works based on the promise that this function will be able to forcefully make the root bridge

## finding 3751 (HIGH) sha256:55621fcf61820ee0
These functions can be called to give permission to a third party to spend tokens. When a user calls the `approve(spender, value)` function, the spender can spend up to the value of the caller’s tokens by calling `transferFrom(user, to,

## finding 3799 (HIGH) sha256:9a4e3128bd332e48
The liquidity providers deposit `WETH` into the `PerpetualAtlanticVaultLP` which in turn provides the required collateral for put options writing. Writing puts locks collateral and to write more puts excess collateral is needed. Once a put

## finding 4201 (HIGH) sha256:a62c4e22daea6d1e
When the pool token stops being used in the position, the `_removePositionData` function is called. However, it assumes that `poolToken` that is passed as a parameter always exists in user token array, which is not always the case. In the

## finding 4557 (HIGH) sha256:1aadf527c5edf5ef
The issue has been fixed in [PR197](https://github.com/Consensys/linea-ens/pull/197/commits/e8967d69669779817d9751b6ca4f9c3ab8aff1e0) by allowing the ENS client contract passing a block range of within 24 hours (86400\) in the `extraData`

## finding 4889 (HIGH) sha256:86e4bb9f2f894c89
In the `inference_synthesis` package, the inference synthesis process is utilizing non-deterministic ranges. This non-deterministic behavior can lead to inconsistent state across different nodes, particularly for any data saved from the

## finding 5093 (HIGH) sha256:134e6bf368220a3e
1. The debt position of the unhealthy borrower is liquidated, and the `futureValue` is paid to the Size contract by the liquidator,while the liquidator gets an equivalent amount plus reward in terms of collateral tokens from the unhealthy

## finding 5380 (HIGH) sha256:6ee505c42694fa38
1. Data from the Balancer Vault (usually token balances via `Vault.getPoolTokens()`). 2. Data from Balancer pools (usually BPT supply via

