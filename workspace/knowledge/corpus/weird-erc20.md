# Weird ERC20 (derived from solodit.db)

- tag_id: 28
- findings in corpus: 1817
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 260 (CRITICAL) sha256:73b27cbfe59a3a5f
Because 1inch supports partial fills, it may pull only 995 of 1,000 USDT and return 5 USDT to the wrapper. The allowance is decremented by only the 995 consumed, leaving 5 units of non-zero allowance behind, so the next `safeApprove(...,

## finding 398 (CRITICAL) sha256:3a89796aa2b8eff2
`useTransferName` labels each step of a name transfer with a deterministic id built from the name and the step kind only. Starting a new attempt resets the hook's own guard but leaves the transaction manager untouched, and the modal picks

## finding 505 (CRITICAL) sha256:dacd9d6003dfb605
91640 w a critical bulk renewal signs a different label than the name displayed so the fee renews an unintended name displayed vs signed mismatch&#x20;

## finding 513 (CRITICAL) sha256:cecca6912736ae6f
91724 w a critical extending a name from the address page renews the ensip 15 normalized twin while every screen shows the raw indexer name so the fee extends someone else s registration

## finding 573 (CRITICAL) sha256:7c4c80797a5ea9d3
`.eth` labels are not normalized on-chain. The registrar hashes the label string it is handed, so `Nike.eth` and `nike.eth` are two independent registrations with two different owners. Normalizing a label before hashing therefore does not

## finding 597 (CRITICAL) sha256:22fd789932210bab
`apps/manager` validates registration input with a hand-written character blacklist instead of ENS normalization (ENSIP-15 / UTS-46). The label reaches `register()` unmodified, so the `namehash` written on chain differs from the `namehash`

## finding 1279 (HIGH) sha256:710d7a46ef590f40
That historical value is not reduced when a claim from the previous period is paid during the current period. Firelight explicitly permits a claim to be paid in its capture period or the following period. Consequently, a legitimate period

## finding 1400 (HIGH) sha256:8ac24e4c29db0cb8
An ordinary staker can back-run a legitimate allocation commitment with a full withdrawal in the exact period-boundary block, changing the historical period-start asset lookup from the amount that authorized the commitment to zero.

## finding 1545 (HIGH) sha256:9230783bfad502df
However, the `DefaultAccount` contract enforces that [`v` must be either 27 or 28](https://github.com/matter-labs/system-contracts/blob/4ad1f26ae205d5a973216d141833e0ac37d72ec8/contracts/DefaultAccount.sol#L179). This causes problems in

## finding 1651 (HIGH) sha256:eb821d0c6bfa843a
The [`deposit`](https://github.com/swapnet-protocol/swapnet-lite/blob/66ce8f3e529410a5272b7a57c8391fcb80a375fd/packages/contracts/contracts/Escrow.sol#L421) function within `Escrow.sol` allows users to [transfer an ERC20

## finding 1721 (HIGH) sha256:8c7569bdb1c426ba
In the [`FillOrder`](https://github.com/AugurProject/augur/blob/9a33c3269e812d0cb66d49b61a72db58e32e4749/packages/augur-core/source/contracts/trading/FillOrder.sol#L363)

## finding 1725 (HIGH) sha256:7be61fa33ea48c0c
The following mismatches between the [EIP 777 specification](https://eips.ethereum.org/EIPS/eip-777) and the related implementation contracts (*i.e.*

## finding 1737 (HIGH) sha256:de5ec7f1711e2b60
When the administrator calls [`reward`](https://github.com/pooltogether/pooltogether-contracts/tree/78ac6863f4616269f7d04a0ddd1d60bdfc454937/contracts/BasePool.sol#L321) or

## finding 1738 (HIGH) sha256:b483f564fb280676
Before each new draw is created, [the previous one must be rewarded](https://github.com/pooltogether/pooltogether-contracts/tree/78ac6863f4616269f7d04a0ddd1d60bdfc454937/contracts/BasePool.sol#L281). In the reward process, the

## finding 1830 (HIGH) sha256:c908f3ba12cb37be
The condition isn't checked now as the whole balance is used instead of the Yeti tokens bought back from the market. As it's not checked, the amount added to `effectiveYetiTokenBalance` during rebase can exceed the actual amount of the

## finding 1897 (HIGH) sha256:f5da54716fa28061
Remediated as per the 1inch team in [1inch/[email protected]`9ddc086`](https://github.com/1inch/limit-order-protocol/commit/9ddc086dc8ee377ae7966e013213977d732ba865) by adding a check that reverts when `actualTakingAmount >

## finding 1988 (HIGH) sha256:117fcff422df24bf
``` function incentivize( address sender, address receiver, address operator, uint amountIn ) external override onlyFei {

## finding 2005 (HIGH) sha256:88fea61efed30b53
`MetaSwap.swapUsingGasToken()` allows users to make use of gas tokens held by the `MetaSwap` contract itself to reduce the gas cost of

## finding 2020 (HIGH) sha256:ea5a0f761fc3f3a1
ERC1400/1410 enable “partially fungible tokens” in that not all tokens are equivalent. A specific use case is placing restrictions on some tokens, such as lock-up

## finding 2024 (HIGH) sha256:aabd28da2c9ef0b6
As noted in [the README](https://github.com/ConsenSys/codefi-audit-internal-2019-06/blob/f559a5c1d90f403014b014cd5e42e6e3a6c625cc/code/README.md#erc777), the `ERC777` contract is not actually compatible with [ERC

## finding 2058 (HIGH) sha256:3e1c6873f0e7ca37
``` But it’s not checked during `burn` function and it’s possible to “burn” locked tokens. Tokens will be burned, but `locked` amount will remain the same. That will result in having more `locked` tokens than the balance which may have

## finding 2074 (HIGH) sha256:ceabb9508c992593
`safeRagequit` no longer exists in the Pull Pattern update. `ragequit` is considered safe as there are no longer any ERC20 transfers in its code

## finding 2076 (HIGH) sha256:fc771592d0cee024
The main reason for the emergency processing mechanism is that there is a chance that some token transfers might be blocked. For example, a sender or a receiver is in the USDC blacklist. Emergency processing saves from this problem by not

## finding 2338 (HIGH) sha256:08812814aba7d10b
Although the ERC20 standard suggests that a transfer should return true on success, many tokens are non-compliant in this regard (including high profile, like USDT) . In that case, the .transfer() call here will revert even if the transfer

## finding 2393 (HIGH) sha256:4e31a4123019054b
Transfers of collateral tokens can silently fail, causing a loss of funds

## finding 2396 (HIGH) sha256:240c4d24a9a0c493
The `CurveAMO_V3` contract does not check the return value of a call to transfer tokens from the `collateral_token` contract to the pool address. Without this check, such transfers could

## finding 2400 (HIGH) sha256:eae06633b9838fc7
FraxSwap offers a new type of swap called a “long-term swap,” which executes certain swaps over an extended period of time. Users can cancel or withdraw from long-term swaps and recover all of their purchased and unsold

## finding 2431 (HIGH) sha256:43455e59a11766fc
```solidity function changeSupply ( uint256 _newTotalSupply ) external onlyVault returns ( uint256 ) { require (_totalSupply > 0, "Cannot increase 0 supply"); ... _totalSupply = _newTotalSupply; ... rebasingCreditsPerToken =

## finding 2439 (HIGH) sha256:f6716869c01f7622
The OUSD token contract allows users to opt out of rebasing effects. At that point, their exchange rate is “fixed”, and further rebases will not have an impact on token balances (until the user opts in). The `rebaseOptOut` is a public

## finding 2515 (HIGH) sha256:49156dc2e06068a6
The protocol has a rebasing mechanism that allows to sync the inflation multiplier between both L1 and L2 chains. The call to rebase is permissionless (anyone can trigger it). Insufficant checks allow a malicious actor to rebase to an old

