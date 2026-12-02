# Unchecked Return Value (derived from solodit.db)

- tag_id: 10
- findings in corpus: 258
- sampled for this knowledge file: 258
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 72202 (CRITICAL) sha256:839deef29337a1b9
The relevant inheritance heirarchy is `TetherToken -> StandardTokenWithFees -> StandardToken ->

## finding 862 (HIGH) sha256:cff4daa5d4a7956c
The `selfCloseExit` function in the CollateralPool contract allows users to exit the pool and redeem their f-assets for collateral. However, due to unchecked return values in the downstream `redeemFromAgentInCollateral` call, users may

## finding 1572 (HIGH) sha256:7f2988f998d16fe1
The `DepositPaymaster` ignores the token transfer return value when [adding deposits](https://github.com/eth-infinitism/account-abstraction/blob/8832d6e04b9f4f706f612261c6e46b3f1745d61a/contracts/samples/DepositPaymaster.sol#L53),

## finding 1612 (HIGH) sha256:ec7b189e004ffe94
Throughout the protocol, oracles are relied upon to keep FEI stable, calculate payouts to users, and judge whether actions are eligible to be carried out. In addition to the vulnerabilities caused by oracles described in [C01](#c01), and

## finding 1663 (HIGH) sha256:fb209c2898a13045
The `CompoundPrizePool` contract interacts with the Compound system to [mint new

## finding 2019 (HIGH) sha256:5e7f398a5a465b06
Fixed by adding a `require` to validate the success/failure of

## finding 2177 (HIGH) sha256:818c6019401bb032
``` function repayBorrowInternal(uint repayAmount) internal nonReentrant returns (uint, uint) { uint error = accrueInterest(); if (error != uint(Error.NO\_ERROR)) { // accrueInterest emits logs on errors, but we still want to log the fact

## finding 2178 (HIGH) sha256:34e42f63060bc3b2
`IComptroller.exitMarket()`, `IComptroller.enterMarkets()` may return a non-zero uint on error but none of the Providers check for this error condition. Together with [issue

## finding 2393 (HIGH) sha256:4e31a4123019054b
Transfers of collateral tokens can silently fail, causing a loss of funds

## finding 2396 (HIGH) sha256:240c4d24a9a0c493
The `CurveAMO_V3` contract does not check the return value of a call to transfer tokens from the `collateral_token` contract to the pool address. Without this check, such transfers could

## finding 3147 (HIGH) sha256:4ce9b809d96fe8fc
Some tokens (like USDT) don't correctly implement the EIP20 standard and their `transfer`/`transferFrom` functions return `void`, instead of a success boolean. Calling these functions with the correct EIP20 function signatures will always

## finding 4241 (HIGH) sha256:71c31e4ebb7b2be3
H-5: Anyone can steal pool shares from lender group if no-revert-on-failure tokens are used

## finding 6794 (HIGH) sha256:b5905afbf3842ee2
`partial_sha256_var_interstitial` function is used with a partially computed sha256 hash created with `partial_sha256_var_start` and a partial message to generate an interstate hash. However, when the input message’s size (`N`) is less

## finding 7137 (HIGH) sha256:f042da34fa4b854e
A thorough review of the regulation module's Keeper implementation reveals several instances of inadequate or missing error handling. These issues can lead to silent failures, unexpected behavior, or potential security

## finding 7215 (HIGH) sha256:61f403cdd442a097
```rust pub fn root_from_proof<L>( leaf: L, leaf_idx: LeafIdx, leaves_len: LeafIdx, proof: &[[u8; 32]], digest_cb: impl Fn(L, &mut sha2::Sha256), ) -> [u8; 32] { let ceil_log2_n: u8 = leaves_len.checked_next_power_of_two().unwrap().ilog2()

## finding 7258 (HIGH) sha256:a856b14c625dffbd
The vulnerability lies in how Solidity’s inheritance hierarchy and the `super` keyword determine which parent implementation is prioritized when overriding a

## finding 7324 (HIGH) sha256:b36815bb30d67760
A withdrawal request gets finalised through an oracle report from the AccountingOracle to the Lido contract. Lido in turn checks the report’s data using the

## finding 55445 (HIGH) sha256:6b4c8f0c52019f4c
Some tokens (like USDT) don't correctly implement the EIP20 standard and their `transfer`/`transferFrom` functions return `void`, instead of a success boolean. Calling these functions with the correct EIP20 function signatures will always

## finding 63506 (HIGH) sha256:b7005d7f0e41d67c
In `ArbitrumBranchBridgeAgent`, the `_performCall()` is overridden to directly call `RootBridgeAgent.anyExecute()` instead of performing an ``AnyCall`` cross-chain transaction, as `RootBridgeAgent` is also in Arbitrum. However, unlike

## finding 70581 (HIGH) sha256:dce76309d6885a84
ray_div_down floor-divides amount * RAY / index , so any positive repayment smaller than index / RAY produces 0 . DebtToken::burn_scaled uses that value as amount_scaled and never rejects the zero case. When the borrower’s remaining scaled

## finding 70584 (HIGH) sha256:ad844efd8490cb87
Dust cleanup burns more debt than callers account for

## finding 9653 (MEDIUM) sha256:bdfe65920e45b854
The `MoonwellWETHStrategy` and `MoonwellUSDCStrategy` contracts on Optimism fail to check return codes from Moonwell's `mint()` and `redeemUnderlying()` functions, which follow Compound's convention of returning 0 on success and non-zero

## finding 9675 (MEDIUM) sha256:695e3b798e7ca4e2
The `MoonwellUSDCStrategy` contains a vulnerability due to **unchecked return values** from external protocol calls. Specifically, the strategy calls `mint()` on the underlying mToken contract **without verifying success**, assuming these

## finding 9679 (MEDIUM) sha256:f12cafa7d46172b4
When Moonwell’s `mint` fails without reverting, the underlying never leaves the strategy and remains

## finding 9756 (MEDIUM) sha256:6bbb203787b0de2e
In the Alchemix V3 MYT adapters for Moonwell (Optimism), the strategies call Compound-style Moonwell functions that return a uint error code (0 = success), and do not always revert on failure. Specifically, redeemUnderlying(amount) can

## finding 9764 (MEDIUM) sha256:6f167abc69862f91
The Moonwell strategies (`MoonwellUSDCStrategy`, `MoonwellWETHStrategy`) use `mint()` and `redeemUnderlying()` functions that can return error codes instead of reverting on failure. The strategies don't check these return values, causing

## finding 9773 (MEDIUM) sha256:ce6e23ce2e6a9d8d
`MoonwellUSDCStrategy` and `MoonwellWETHStrategy` contracts interact with Moonwell mToken contracts (`mint` and `redeemUnderlying`) during allocation and deallocation but do not check the return values from these calls. Moonwell's mToken

## finding 9830 (MEDIUM) sha256:1b0188b397830d6d
`base-consensus` safe-head consolidation ignores the Jovian `min_base_fee` field when comparing L1-derived payload attributes to an already-imported unsafe block. If the unsafe block header encodes the same EIP-1559 elasticity and

## finding 10019 (MEDIUM) sha256:f962ad4791bb9a88
ENS Manager discovers a user's existing PermissionedResolver from its historical factory deployment event but never verifies the proxy's current implementation. A delegate who was legitimately granted `ROLE_UPGRADE` can install

## finding 10054 (MEDIUM) sha256:9805dff5a800834c
During my audit of the UFP (unsigned fixed-point number) implementations in the sway-libs , this logic vulnerability were identified. This could lead to incorrect calculations in any smart contracts or scripts relying on this function and

