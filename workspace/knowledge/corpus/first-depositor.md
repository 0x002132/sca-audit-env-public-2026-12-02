# First Depositor (derived from solodit.db)

- tag_id: 16
- findings in corpus: 682
- sampled for this knowledge file: 682
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 280 (CRITICAL) sha256:1c5608aeac2ae1b5
The `Staking.sol` inherits ERC4626 from solady. This ERC4626 contract uses the ERC20 `balanceOf(address(this))` function to keep record of the total assets in the contract. The `totalAssets()` function of `Staking.sol` can be increased by

## finding 281 (CRITICAL) sha256:6b73ea1f0e4c0c05
The `Staking` contract inherits from the ERC4626 standard. This contract is susceptible to a well-known exploit referred to as the "first depositor inflation attack." This vulnerability occurs due to the lack of protective mechanisms in

## finding 283 (CRITICAL) sha256:44c79205081b0af5
{% hint style="danger" %} Severity: Critical — Griefing / inflation attack possible allowing a malicious first staker to cause subsequent stakers to lose funds. {% endhint

## finding 284 (CRITICAL) sha256:757b5e10a3bb6c6a
In a sandwich attack, the attacker mints just 1 wei share for 1 wei long token deposit then donate higher than the victim's deposit amount to the Staking.sol vault before the victim's deposit is

## finding 285 (CRITICAL) sha256:2de4b9d020aa7940
The `Staking` vault initializes with zero total supply and relies on the vanilla `ERC4626` share math from Solady. Without any seeded liquidity or virtual share offsets, the first depositor can donate tokens to the vault and dramatically

## finding 299 (CRITICAL) sha256:205c6631c8d8a356
`staking` contract inherits ERC4626, which by default have inflation attack vulnerability for freshly deployed

## finding 301 (CRITICAL) sha256:9f0120626dce541b
{% hint style="danger" %} Critical: Front-running a donation and direct token transfers to the staking contract can permanently inflate shares and cause subsequent users to receive zero shares for their deposits, resulting in loss of

## finding 311 (CRITICAL) sha256:ae2c3ec31230631f
The `Staking` contract is vulnerable to a first-deposit attack where an attacker can manipulate the share distribution mechanism to mint disproportionately large shares, effectively stealing user

## finding 313 (CRITICAL) sha256:178ba0678bacf5a7
A critical cross-contract vulnerability exists between `BelongCheckIn.sol` and `Staking.sol` that enables malicious venues to execute devastating first-depositor inflation attacks. This vulnerability allows malicious venues to exploit

## finding 317 (CRITICAL) sha256:3b4de6fb5dff530c
{% hint style="danger" %} Critical: direct theft of any user funds (other than unclaimed yield) is possible. {% endhint

## finding 54468 (CRITICAL) sha256:600fdf753b676e44
Kiln: Phase 2 Security Review Auditors Alireza Arjmand, Lead Security Researcher Optimum, Lead Security Researcher StErMi, Lead Security Researcher Zigtur, Lead Security Researcher Report prepared by: Lucas Goiriz September 3,

## finding 54506 (CRITICAL) sha256:5b21221d2df1de9f
Crown Smart Contracts Security Review Cantina Managed review by: Devtooligan, Security Researcher Phil, Associate Security Researcher June 27,

## finding 54543 (CRITICAL) sha256:13f8c367be4208a4
USDai & sUSDai Security Review Cantina Managed review by: Phaze, Lead Security Researcher Anurag Jain, Security Researcher May 12,

## finding 54663 (CRITICAL) sha256:b39cbf7b1645f654
Nation Contracts Security Review Cantina Managed review by: Cryptara, Security Researcher Mario Poneder, Security Researcher May 8,

## finding 54692 (CRITICAL) sha256:422750770b8dfe3d
Kintsu MonadContracts Core Security Review Cantina Managed review by: Kaden, Lead Security Researcher Rvierdiiev, Security Researcher October 15,

## finding 54693 (CRITICAL) sha256:521e39e768ac203b
Contents 1 Introduction 2 1.1 AboutCantina . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . .2 1.2 Disclaimer . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . .

## finding 54783 (CRITICAL) sha256:2b6919b5b6463de9
Steakhouse: Leveraged Lending ERC4626 Yield Vault Security Review CantinaManagedreviewby: R0bert,LeadSecurityResearcher Eric Wang,LeadSecurityResearcher Jonatas Martins,SecurityResearcher

## finding 71379 (CRITICAL) sha256:3d9b278b93eaeab5
2. The current implementaion has `impairedAssetBalance` and `impairedVaultBalance` and each of them has its relevant transfer functions. It is not clear why these are necessary. Based on the context given by the team during the call, we

## finding 72488 (CRITICAL) sha256:d243e5414ece79a8
```solidity function fulfillCancelRedeemRequest(address controller) public onlyOperatorOrStrategy { _fulfillCancelRedeemRequest(_requestIds[controller], controller); _reduce(controller, _vaultStates[controller].pendingRedeemRequest); }

## finding 72489 (CRITICAL) sha256:a9fddd6deb6a1b1f
```solidity } else { // if controller had an existing active requestID requestId =

## finding 73466 (CRITICAL) sha256:a756b139ddb4cbe9
```solidity return (userData[_user].stableValueNet * MetaData.stableValueNet) / totalSupply; // user_shares * pool_value / total_shares

## finding 857 (HIGH) sha256:5aab47dcc4d092eb
The `_collateralToTokenShare` function in `CollateralPool.sol` applies a *top-up* bonus on the first chunk of collateral needed to reach the target pool-collateral ratio. However, because it recalculates that bonus slice against the

## finding 1061 (HIGH) sha256:5e4d2c3c807a8c0b
The Alchemix V3 protocol tracks locked collateral (rawLocked) in yield token terms but fails to update these values when the yield token's exchange rate appreciates. When redemptions occur, the \_sync() function calculates each user's

## finding 1089 (HIGH) sha256:17fdfdf68b19b6f6
The Staking contract's `distributeRewards` function is vulnerable to a frontrunning attack. A malicious user with access to large deposits can monitor the mempool for pending reward distributions, frontrun by depositing a substantial

## finding 1785 (HIGH) sha256:f97246956cec3cd7
function getTokensForShares(uint256 shares, address asset) public view override returns (uint256 amount) { if (shares == 0) return 0; // @audit should divided by vaultDecimals amount =

## finding 1852 (HIGH) sha256:8534aa2df2f5d210
balanceUnderlying() returns values scaled with CToken decimals instead of the underlying

## finding 1862 (HIGH) sha256:ffc83ba4f6725f3c
balanceUnderlying() returns values scaled with Idle LP token decimals instead of the underlying

## finding 1863 (HIGH) sha256:466c6b61de4a3049
balanceUnderlying() returns values scaled with CToken decimals instead of the underlying

## finding 1864 (HIGH) sha256:35b7fe35d8b2c354
withdrawFromProtocol() converts its `_amount` argument from `vaultCurrency` into `LP Token` decimals and use the resulting amount in a Provider calcShares() call, while all Providers expect input amount for calcShares() to have underlying

## finding 1885 (HIGH) sha256:fd4c206dc0aa203f
<https://github.com/code-423n4/2022-01-insure/blob/main/contracts/PoolTemplate.sol#L807> if there is no liquidity in the pool, the first deposit determines the total liquidity, if the amount is too small the minted liquidity for the next

