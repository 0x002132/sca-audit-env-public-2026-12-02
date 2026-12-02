# Governance (derived from solodit.db)

- tag_id: 18
- findings in corpus: 9214
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 2 (CRITICAL) sha256:0cc6194b180884bb
There is on lock on `PoolVoter.sol`. The voting results can be manipulated by repeatedly staking and unstaking in

## finding 3 (CRITICAL) sha256:4656f6de643334ce
The split() function of VestedZeroNFT allows a user to split a tokenId to two tokens, using the desired ratio. VestedZeroNFT is a vesting solution, allowing anyone to mint a vesting token who will eventually emit the entire locked

## finding 4 (CRITICAL) sha256:695be48f2431a5be
The OmnichainStaking's unstake function allows anyone to unstake any token by just burning associated voting power, since voting power is based on locked balance and lock duration so two different NFTS with different locked balances can

## finding 5 (CRITICAL) sha256:d1c5fbfdbc44f87e
The OmnichainStaking faciliates staking of Locker NFTs. When Locker NFT arrive to Staking, it credits the beneficiary with equivalent `lpPower` or `tokenPower` for the `power` of the sent NFT. Users can later redeem their NFTs by passing

## finding 6 (CRITICAL) sha256:bfc06614944729aa
The unstakeLP and the unstakeToken functions at the OmnichainStaking contracts allow a user to burn ZEROvp tokens in order to get back user-defined tokenIds. This enables malicious parties to unstake tokens they don't rightfully

## finding 7 (CRITICAL) sha256:4f8b47e60253dffa
Direct theft of User's VestedZeroNFT by using split function to mint a new NFT to take most fraction of the theft NFT of other

## finding 8 (CRITICAL) sha256:96f6218b648f34ef
Users stake their veNFT into the contract `OmnichainStaking`; as a result, ERC20 token representing their staking power will be

## finding 9 (CRITICAL) sha256:531fe6929cfe666b
Wrong implementation in `VestedZeroNFT::split()` causes users' NFT to be stolen by anyone. Specifically, the problem arises from the `ERC721Upgradeable.sol::_requireOwned` check in `VestedZeroNFT::split()` which fails to check the caller

## finding 10 (CRITICAL) sha256:794e7ad0bf42d838
The absence of the `onlyNewEpoch(_tokenId)` modifier in the `poke(uint256 _tokenId)` function of the `Voter.sol` smart contract allows anyone to call `poke(uint256 _tokenId)` multiple times within the same transaction, inflating his

## finding 11 (CRITICAL) sha256:7dd8f3dfb1098c56
A user can mint infinite FLUX token by simply calling `voter.poke()` as many times as they want. Each time `poke()` is called, it subsequently calls `_vote()` which calls `FLUX.accrueFlux()`, allowing a user to mint at

## finding 12 (CRITICAL) sha256:95360695311ce224
The `RevenueHandler.sol` contract accepts the repayments from the Alchemix protocol and splits it to users based on their locked VE positions. However, this contract will eventually reach a state of insolvency because unclaimed revenue is

## finding 13 (CRITICAL) sha256:0bdc3b0f0090eeec
Throughout the `VotingEscrow` contract, there are several functions that conduct a binary search to determine the first entry containing a timestamp that's before or equal to a target timestamp. In some of these functions, the binary

## finding 14 (CRITICAL) sha256:24577a6b64117061
The poke function facilitates users to vote with the same weight for each pool in each epoch easily. The problem is that this function does not use a onlyNewEpoch modifier. As a result, an attacker could potentially call this function

## finding 16 (CRITICAL) sha256:f86604bb04133a38
A user can increase their unclaimed Flux token amount by the abuse of `VotedEscrow.merge()` and

## finding 17 (CRITICAL) sha256:393df334bed11617
A user can increase their unclaimed Flux token amount by calling `Voter.poke()` multiple

## finding 18 (CRITICAL) sha256:1e42a9e31761a2b8
3- The attacker calls `Voter.reset(tokenId1)` and accrues rewards for his token with id `tokenId1` based on the balance of BPT he deposited when minting the

## finding 20 (CRITICAL) sha256:af31fd45d81175fc
```solidity // ... contract VotingEscrow is IERC721, IERC721Metadata, IVotes, IVotingEscrow { // ... function merge(uint256 _from, uint256 _to) external { require(!voted[_from], "voting in progress for token"); // ...

## finding 21 (CRITICAL) sha256:5b7a1ed72b5151e8
The attacker can change `totalVoting` at the first second of a new epoch and steal all reward for an

## finding 22 (CRITICAL) sha256:8d24561adef65e2b
If an attacker makes a deposit before the `Voter.distribute` function is called in a new epoch, the `Bribe.totalVoting` becomes smaller than the actual sum of votes. This discrepancy provides the attacker with an opportunity to steal funds

## finding 23 (CRITICAL) sha256:6d684854eda01b27
After a user votes, they can call poke however many times they want. This accrues Flux each time it recasts their vote. Giving them access to either Ragequit and withdraw early or leave the unclaimed flux and max boost their future votes,

## finding 24 (CRITICAL) sha256:1e2e7beaaa14a3e0
The `Voter.pokeTokens()` allows an admin to vote on behalf of any veALCX token owner for a given set of gauges. It is assumed that the purpose of the function is to provide automated regular voting services by the Alchemix system. The

## finding 25 (CRITICAL) sha256:5a9d365046aaea0e
Flux token implements a standard ERC20 token with extra features. Flux tokens are accrued by users of VotingEscrow when voting in the contract Voter. Flux tokens can be used to: i) exit a ve-position early by paying a penalty fee when

## finding 27 (CRITICAL) sha256:c6003bb6e5b80126
Theft of unclaimed yield of the revenue in the RevenueHandler contract by claimming and merge the tokens

## finding 28 (CRITICAL) sha256:76b0040730bddbe3
```solidity // ... contract Voter is IVoter { // ... function poke(uint256 _tokenId) public { // Previous boost will be taken into account with weights being pulled from the votes mapping uint256 _boost =

## finding 29 (CRITICAL) sha256:fd0a85eeeca6fdc2
In the 3rd interaction with ChainSecurity (referred to as `Version 3`) the `poke(...)` and `pokeTokens(...)` functions were added to Alchemix's

## finding 30 (CRITICAL) sha256:bf51e8e534c4a986
```solidity // ... contract Voter is IVoter { // ... function claimBribes(address[] memory _bribes, address[][] memory _tokens, uint256 _tokenId) external { require(IVotingEscrow(veALCX).isApprovedOrOwner(msg.sender,

## finding 32 (CRITICAL) sha256:2577140da6bd78fc
The `RevenueHandler` contract has a `checkpoint()` function that records revenue amounts for each token in each epoch. There is a mistake in the logic of non-alchemic tokens, because it assumes the entire token balance is new revenue for

## finding 33 (CRITICAL) sha256:252486e7b6787747
This report demonstrates how a user can claim rewards for an epoch he didn't vote for, causing solvency issues as the users who voted cannot receive their share of

## finding 34 (CRITICAL) sha256:4812057ae32d3754
This report is so short because the bug is straightforward to explain and

## finding 35 (CRITICAL) sha256:bf5fcd86c577dec8
1- When a user invokes `Voter.sol#vote()`\[#1] will update `lastVoted[_tokenId]` to

