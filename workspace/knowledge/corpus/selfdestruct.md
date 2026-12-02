# Selfdestruct (derived from solodit.db)

- tag_id: 14
- findings in corpus: 212
- sampled for this knowledge file: 212
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 70954 (CRITICAL) sha256:fe97b2e10f7df833
```solidity function recalculateNftPower(uint256 tokenId) public override returns (uint256 newPower) { // @audit execution allowed to continue when // block.timestamp == powerCalcStartTimestamp if (block.timestamp <

## finding 1753 (HIGH) sha256:2651c326e995a6e7
The [`BeamBootstrap`](https://github.com/BeamNetwork/beam-bootstrap-chain/blob/96beab1c5cfd41310bfba733ab7216426caf4a38/contracts/BeamBootstrap.sol#L10) contract stores its owner in the

## finding 1783 (HIGH) sha256:af55e1ff2f7bd6f6
The [`relay`](https://github.com/ripio/marmo-contracts/blob/d3fb5922a4f01e47d585343d08cccfad659b3584/contracts/Marmo.sol#L70) [function of

## finding 1831 (HIGH) sha256:71d848f921f70e35
As seen in line 7, the contract is [`Destructible`](https://github.com/OpenZeppelin/zeppelin-solidity/blob/v1.1.0/contracts/lifecycle/Destructible.sol): the owner can destroy it at any moment, forwarding the funds to an address. It should

## finding 1994 (HIGH) sha256:ff46afa3436903e8
When the `LootBoxController` is deployed, it also deploys an instance of `LootBox`. When someone calls `LootBoxController.plunder()` or `LootBoxController.executeCall()` the controller actually deploys a temporary proxy contract to a

## finding 2184 (HIGH) sha256:0e673d172dbf6606
The RocketMinipool contract uses the delegatecall proxy pattern. If the implementation contract is incorrectly set or is self-destructed, the contract may not detect failed

## finding 2260 (HIGH) sha256:595e0f417299b940
```solidity /// @dev Allow users to use functionality coded in a module, to be used with batch /// @notice Modules must not do any changes to the vault (owner, seriesId, ilkId), /// it would be disastrous in combination with batch vault

## finding 2348 (HIGH) sha256:2097277e276904dc
```solidity function _delegate(address implementation) internal { assembly { // Copy msg.data. We take full control of memory in this inline assembly // block because it will not return to Solidity code. We overwrite the // Solidity

## finding 2397 (HIGH) sha256:e4d8a5581c613547
```solidity function _delegate(address implementation) internal virtual { // solhint-disable-next-line no-inline-assembly assembly { // Copy msg.data. We take full control of memory in this inline assembly // block because it will not

## finding 2422 (HIGH) sha256:ab67ed4cabb4b813
```solidity abstract contract MorphoStorage is OwnableUpgradeable, ReentrancyGuardUpgradeable { ``` _Figure 6.1:

## finding 2680 (HIGH) sha256:68a3d5c8bb006327
The EasyTrack implementation contract is left uninitialized during deployment, allowing an attacker to execute **EasyTrackStorage_init()** to take control of the underlying implementation contract and exploit a vulnerability in the

## finding 2687 (HIGH) sha256:4f22471c4937b038
The opcode `CREATE2` creates a new contract at a deterministically generated address. The address is calculated from the contract bytecode, a salt, and the sender address. Since the address is deterministic, we can recreate it using the

## finding 2744 (HIGH) sha256:75abd84a67d4412a
Most severe issue:<br> **A Seller or Fee recipient can steal ETH funds from the buyer when he is making a single or bulk execution. (Direct theft of

## finding 2787 (HIGH) sha256:c0e670047ff02d1d
contract AttackContract { function getValidatorWithdrawalVaultImplementation() public view returns(address) { return address(this); } function getNodeELRewardVaultImplementation() public view returns(address) { return address(this); }

## finding 2970 (HIGH) sha256:f8f61cb6fb6aa09c
``` AssertionError: expected '0' to equal '1000000000000000000 ' at Context.<anonymous> (/0xPolygonHermez/zkevm-testvectors/tools/ethereum-tests/gen-inputs.js:452:92) at process.processTicksAndRejections

## finding 3153 (HIGH) sha256:7d2c86fcc511c1e8
There are a number of contracts which inherit `UUPSUpgradeable.sol`, namely; `GovernanceAction.sol`, `PauseRouter.sol` and

## finding 3255 (HIGH) sha256:36022a490b5e2324
```solidity ///Save gas left uint256 gasLeft = gasleft(); . . . . //Transfer gas remaining to recipient SafeTransferLib.safeTransferETH(_recipient, gasRemaining - minExecCost); //Save Gas uint256 gasAfterTransfer = gasleft(); //Check if

## finding 3256 (HIGH) sha256:8f6f42035f6e1df5
The `anyExecute` method is called by the `Anycall Executor` on the destination chain to execute interaction. The user has to pay for the remote call `ExecutionGas`; this is done at the end of the call. However, if there is not enough

## finding 3495 (HIGH) sha256:ced925a0ad15e783
All TOFT and USDO modules have public functions that allow an attacker to supply an address `module` that is later used as a destination for a delegatecall. This can point to an attacker-controlled contract that is used to selfdestruct the

## finding 3624 (HIGH) sha256:f4fdb449b9f5e205
Destruction of the EnsoWallet implementation contract

## finding 3813 (HIGH) sha256:14b44e7a29591aea
After a proposal passes the vote threshold, there is a delay before it can be executed so that hosts get a chance to `veto` it if they wish. If all hosts voting in favour of the proposal, then this veto period is

## finding 3840 (HIGH) sha256:b83d22e8ef431887
``` op_callcode: // takes // fix argsOffset swap3 FIX_MEMOFFSET() swap3 // fix retOffset swap5 FIX_MEMOFFSET() retSize] swap5 retSize] // check can call CHECK_CALLCODE() retSize] // [gas, address, value, argsOffset, argsSize, retOffset,

## finding 3842 (HIGH) sha256:2ed1c976dbeb830a
![Figure 7.1: The “Memory Layout” section of the HyVM

## finding 3846 (HIGH) sha256:8a54170c21e17268
The clone-with-immutable-args pattern is unsafe to use when one of the immutable arguments controls an address being delegated

## finding 3859 (HIGH) sha256:ce02bd3b50d7daec
_Submitted by 0xA5DF, also found by 242, 0x, 0xsanson, Critical, sorrynotsorry, unforgiven, and

## finding 4269 (HIGH) sha256:fcea532255aecd94
The [`CoreSystem`](https://github.com/latticexyz/mud/blob/12a9eb1afb18a7f7cb43d774cabb2d5af7c74e6b/packages/world/src/modules/core/CoreSystem.sol#L18) contract is [registered in the

## finding 4338 (HIGH) sha256:7712390714497efd
In the `VoterV3` contract, users [vote](https://github.com/ThenafiBNB/THENA-Contracts/blob/2bb84cf6bb429e9bac8ac8464f4546da855ef4ca/contracts/VoterV3.sol#L410-L416) in order to receive rewards from `gauges`. During each epoch, rewards are

## finding 5063 (HIGH) sha256:cc7bc14d79bf5bcb
Amount withdrawable by buyer can be set to a smaller value

## finding 5096 (HIGH) sha256:302e0560e312ca29
Most severe issue:<br> **A Seller or Fee recipient can steal ETH funds from the buyer when he is making a single or bulk execution. (Direct theft of

## finding 5451 (HIGH) sha256:e0a0be5f2f81c97e
@internal @view def lookup() -> PoolState: return PoolState({ base_collateral : 10_000_000_000_000_000_000_000_000, quote_collateral : 10_000_000_000_000_000_000_000_000,

