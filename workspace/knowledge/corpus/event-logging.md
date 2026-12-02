# Event / Logging (derived from solodit.db)

- tag_id: 29
- findings in corpus: 2555
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 520 (CRITICAL) sha256:0437c148894dfb31
ENS Portal leaves a PermissionedResolver authorization row editable when it cannot bind that row's resource to an ENS name. The sidebar converts this unknown scope to `name = ''`, which the transaction builder explicitly interprets as

## finding 690 (HIGH) sha256:222d6c1a79db40e7
1. Unsuccessful Call 2. Successful call but unaffected operations / returnValue (false) In these scenarios the queued Tx data is lost and may require requeue and undesirable

## finding 770 (HIGH) sha256:6304afab3aec136b
The `/new_block` api of Signer receives each block of Stacks and reads the events in it. Signer uses the *axum::http* package to run the api http service. The [default payload

## finding 874 (HIGH) sha256:7e3b007e21e975db
It is possible to halt withdraws for a particular user by gifting them plume via the `stakeOnBehalf`

## finding 958 (HIGH) sha256:2cafcaa48972c36f
An attacker can exploit the `stakeOnBehalf` function to artificially inflate a victim's validator association list, causing their withdrawal transactions to consume 75x more gas than necessary. This attack targets whale users who

## finding 1269 (HIGH) sha256:9107bb898788d0ae
\#76500 \[BC-High] Batcher Reorg Reset Skips Canonical Blocks via Stale Safe

## finding 1341 (HIGH) sha256:b385ebc8c109baeb
Omitting `record_transfer()` after crediting the miner volume fee with event-free `Unbalanced::increase_balance()` will cause permanent freezing of unclaimed yield for QPoW miners as every wormhole exit credits that fee to the

## finding 1343 (HIGH) sha256:0078851774a24ffb
Every ordinary Wormhole exit batch can credit 50% of its volume fee to the block author's QPoW-derived Wormhole account, but `process_exit_bundle` uses event-free `Unbalanced::increase_balance` and never records the transfer in the ZK

## finding 1417 (HIGH) sha256:f2b537e45cf52029
Quantus Mobile can let one treasury signer obtain an uninformed second approval and move up to the treasury's spendable balance. Stale SDK metadata and a fail-open multisig review compose into an authority amplification bug. A threshold

## finding 1673 (HIGH) sha256:1ccef3e8956cbe64
[`cashOutOrg`](https://github.com/endaoment/endaoment-contracts/blob/f60aa253d3d869ad6460877f23e6092acb313add/contracts/Org.sol#L91) function of the `Org` contract are both doing token `transfers` from the contract to some

## finding 1789 (HIGH) sha256:6b14ea6d9f4fd7a6
Consider emitting events to notify users about any modifications of such importance in the contracts’ business

## finding 1809 (HIGH) sha256:36f712c6a24859b8
Make Token ERC20 Compliant

## finding 1848 (HIGH) sha256:8c7299681158cba2
`purchase()` in GroupBuy.sol executes the purchase call for the group. After safety checks, the NFT is bought with `\_market`'s `execute()` function. Supposedly it deploys a vault which owns the NFT. The code makes sure the vault is the

## finding 2166 (HIGH) sha256:801180f9c273d24b
The `depositErc20` function allows setting `tokenAddress = NATIVE` and does not throw an error.<br> No matter the `amount` chosen, the `SafeERC20Upgradeable.safeTransferFrom(IERC20Upgradeable(tokenAddress), sender, address(this), amount);`

## finding 2171 (HIGH) sha256:48177d819b7d0b66
```solidity for (uint256 idx = 0; idx < exitableOperatorCount;) { uint32 currentRequestedExits = operators[idx].requestedExits; uint32 currentStoppedCount = _getStoppedValidatorsCountFromRawArray(stoppedValidators, idx); }

## finding 2203 (HIGH) sha256:79f507b348eff279
If the `SherDistributionManager.pullReward` function reverts, the calling function (`_stake`) will not set the SHER rewards in the staker’s position NFT. As a result, the staker will not receive the payout of SHER rewards after the stake

## finding 2221 (HIGH) sha256:2eeffa6ee0676e7f
The Dexter frontend allows users to sign blockchain transactions for the contract. Two important inputs of these transactions are the fund amount and the destination address. The Dexter frontend does not properly validate the amount of

## finding 2291 (HIGH) sha256:eab46816c41c9c55
The system relies heavily on the correct initialization of the contracts. To ensure these initializations, the script `bin/validate-deployment` performs several verifications. However, some checks are not implemented. An attacker could

## finding 2375 (HIGH) sha256:50811093d5c54029
The administrator of the contract can design a special user called a minter: ```python @public def set_minter(_minter: address): assert msg.sender == self.admin # dev: admin only self.minter = _minter ``` *Figure 7.1:

## finding 2518 (HIGH) sha256:9af2121d7cd8f93d
The attacker can abuse the `initialLongToken`/`initialShortToken` of `CreateDepositParams` to drain all the WNT from

## finding 2538 (HIGH) sha256:3a163d22c231be76
function createOrder( DataStore dataStore, EventEmitter eventEmitter, OrderVault orderVault, IReferralStorage referralStorage, address account, BaseOrderUtils.CreateOrderParams memory params ) external returns (bytes32) {

## finding 2856 (HIGH) sha256:e1c256de53387e8a
When withdrawals fail inside VUSD#processWithdrawals they are permanently passed over and cannot be retried. The result is that any failed withdrawal will be lost

## finding 3112 (HIGH) sha256:6a0ec9760466dff8
`_totalSupply` can be initialized to something different than 0, which would lead to an inaccurate total supply, and could easily break integrations, computations of market cap,

## finding 3361 (HIGH) sha256:5a5b0516bd53afae
In function `setVerifierAddress`, after the verifier address is changed, there is no event emitted, which means if the operator (security council) changes the verifier to a buggy verifier, or if the security council is compromised, the

## finding 3932 (HIGH) sha256:fcd55f0882b61d7c
Attacker can manipulate the sorted queue in log sorter, as constraints are not strong enough and reverted l1 logs and events can still be

## finding 3946 (HIGH) sha256:a25511cc60f441dd
```cairo fn withdraw_helper(ref self: ContractState, yang: ContractAddress, trove_id: u64, amount: Wad) {

## finding 3987 (HIGH) sha256:d663062addc79116
Public RPC Methods and Consent Management ✓ Fixed

## finding 3991 (HIGH) sha256:904a96d6864383fa
The Aura protocol has steps to shut down gracefully. First, the `Caretaker::shut` function is invoked, which kills the `Shrine` and withdraws collateral from the `Gate` contract to the `Caretaker` contract. The amount of collateral

## finding 4376 (HIGH) sha256:cb4c9c4713991037
The [`WithdrawQueue`](https://github.com/code-423n4/2024-04-renzo/blob/519e518f2d8dec9acf6482b84a181e403070d22d/contracts/Withdraw/WithdrawQueue.sol#L303) contract allows users to request withdrawals of their ezETH tokens in exchange for a

## finding 4696 (HIGH) sha256:7c86e4cf8b9e7a73
In short, this means that all the events `ThorChain_Router` emits, should be

