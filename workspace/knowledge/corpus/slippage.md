# Slippage (derived from solodit.db)

- tag_id: 15
- findings in corpus: 4973
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 15 (CRITICAL) sha256:65ffcb510432f09d
Due to insufficient slippage control, an attacker can sandwich Alchemix revenue checkpoints with a flash loan, stealing a portion of the tokens that should be distributed to veALCX

## finding 26 (CRITICAL) sha256:37d28ffd42f11eac
The curve pool contracts uses the famous "minimum amount to receive" argument for swap (exchange/exchange\_underlying functions) calls, this option allows a user who tries to exchange userA for userB to specify the minimum amount of tokenB

## finding 52 (CRITICAL) sha256:026645bbd8ad4911
`RevenueHandler._melt` is used to swap normal token to alAsset(for example: WETH->alETH), but the slippage protection is inaccurate. So the function is subject to sandwich

## finding 154 (CRITICAL) sha256:a3142020363749a5
In shardeum there is an internal transaction type called setCertTime Tx, which persumably does what it say, it is possibily used to extend the time of a stake certification. The transaction looks like

## finding 167 (CRITICAL) sha256:4076c288dba50dc9
User can falsely get very large rewards by reporting a false `nodeActivatedTime` in an `InitRewardTimes`

## finding 168 (CRITICAL) sha256:d0a6351091cda301
User can falsely get very large rewards by reporting a false `nodeDeactivatedTime` in

## finding 169 (CRITICAL) sha256:3d9076b954499045
The validations in `InitRewardTimes` and `ClaimRewards` transactions aren't enough to validate that a user didn't already receive rewards for a certain activity

## finding 259 (CRITICAL) sha256:f911f9fed15c460d
In `DexAggregatorWrapperWithPredicateProxy.depositOneInch`, unspent funds from a partial swap are sent back to the contract but never deposited into `BoringVault` or returned to the

## finding 264 (CRITICAL) sha256:7202eaff966eee8e
The DexAggregatorWrapperWithPredicateProxy contract fails to clean up token approvals after DEX swaps, creating a critical vulnerability when aggregators consume less than the approved

## finding 265 (CRITICAL) sha256:ffe58eb03ea9ff37
Funds are not properly refunded to a user who initiates a swap via the dex

## finding 353 (CRITICAL) sha256:15dd3571fde5237c
When a user redeems a position during periods of liquidity shortage, the Transmuter contract finalizes the position as if it were fully settled, burning the associated NFT and unlocking the entire nominal lock amount, even though only a

## finding 654 (CRITICAL) sha256:dfce1d60d90dce49
There is Silent Stack overflow on variables between cross-contract calls can

## finding 718 (HIGH) sha256:e9b6f058d93202b1
The `rewardDistributor:_depositIntoBalancerPool` uses totalSupply from the balance pool to calculate the expected BPT amount out. But the balancer docs recommend using getActualSupply instead of

## finding 726 (HIGH) sha256:c33988e7b547931e
When `alchemicNFT` holders claim FLUX, the amount to claim is calculated relative to the amount that Patron NFT holders claim, which dramatically underestimates the amount to

## finding 764 (HIGH) sha256:10c1f8c9a887c988
1. Rewards "eat up" the initial deposited amount of the users which could leave some of them unable to redeem the initially deposited Algo amount. 2. This also means that the rewards will be claimed. on 'first come - first serve' basis and

## finding 771 (HIGH) sha256:04d8cbaa7e91073c
When a signer acts as a coordinator, it will initiate some sBTC stacks contract calls. And he can set the tx fee for these contract calls. These tx fees will be rewarded to the miners of the stacks

## finding 781 (HIGH) sha256:537675872f9be490
Users claiming rewards through `StakeV2`'s claim functions: `claimRewardsInNative()` , `claimRewardsInToken0()`, `claimRewardsInToken1()` and `claimRewardsInToken()`, which are designed to handle reward claims in a single output token

## finding 792 (HIGH) sha256:8acf0a6e11e65fe5
The leftover tokens after a zapping action is sent from `Zapper` to the contract `StakeV2`. These tokens are unhandled by `StakeV2`, causing the tokens to be permanently stuck in the

## finding 808 (HIGH) sha256:3ecc9286538a4ab1
In the Zapper contract, the function `zapOutToToken0` calls `_yeetOut` to convert vault share tokens into `token0` and `token1`.\ However, after receiving tokens, it does not swap **all amount** of the received `token1` (`token1Debt`) into

## finding 812 (HIGH) sha256:88e1202c36eaffbf
1. **Vault Token Redemption & Liquidity Removal:**\ Zapper redeems the vault tokens and removes liquidity from Kodiak. This step yields two underlying tokens:\ See:

## finding 816 (HIGH) sha256:4222abdb00c43f70
When claiming rewards from `StakeV2`, vault tokens are zapped out via the zapper contract. However, if a user specifies a smaller `inputAmount` for the token swap, any excess tokens are erroneously sent to `StakeV2` and become permanently

## finding 842 (HIGH) sha256:92cb3fe575a09ddf
The announcer owner can repeatedly use the `announcer_mutate` operation to change their `atom_announcer` coin's `INNER_PUZZLE_HASH` and then re-register the announcer using the `announcer_register` operation with the new hash in the

## finding 844 (HIGH) sha256:58af8451eec231c0
After making a collateral reservation, minter (user) has to perform a payment on underlying chain to agent's designated address with a correct amount and payment reference in the memo (for XRP

## finding 849 (HIGH) sha256:0c89944764ed7225
In previous submission, specifically: #41764, I proposed an attack scenario where a malicious agent can circumvent the challenge system and perform multiple payments on the same

## finding 857 (HIGH) sha256:5aab47dcc4d092eb
The `_collateralToTokenShare` function in `CollateralPool.sol` applies a *top-up* bonus on the first chunk of collateral needed to reach the target pool-collateral ratio. However, because it recalculates that bonus slice against the

## finding 950 (HIGH) sha256:e3b9acabff524a1e
There is a logical flaw in the jackpot mechanism where, after week 12, the `jackpotPrizes` mapping will return 0 for any jackpot prize

## finding 958 (HIGH) sha256:2cafcaa48972c36f
An attacker can exploit the `stakeOnBehalf` function to artificially inflate a victim's validator association list, causing their withdrawal transactions to consume 75x more gas than necessary. This attack targets whale users who

## finding 1027 (HIGH) sha256:ea17db94f23c6431
`TokeAutoEthStrategy` , upon an `_allocate` call, deposits assets to the `AutopilotRouter` to obtain shares and then stakes the shares to start generating rewards. Upon depositing however, the `minSharesOut` is hardcoded to 0 in the

## finding 1032 (HIGH) sha256:b25ba242cc2df10f
The adapter's `deallocate` function returns the requested deallocation amount instead of the actual amount received from the external strategy, causing the vault to pull more funds than the adapter actually withdrew. This creates an

## finding 1034 (HIGH) sha256:4f244959785c8781
`_swapExact()` is used to perform an exact USDC amount swaps to LONG via uniswap and vice

