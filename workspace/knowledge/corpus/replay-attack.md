# Replay Attack (derived from solodit.db)

- tag_id: 21
- findings in corpus: 446
- sampled for this knowledge file: 446
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 209 (CRITICAL) sha256:9241ea6135c73989
A critical vulnerability exists in Movement Network's Data Availability (DA) layer where the blob ID verification process is incomplete. The current implementation only verifies the signature against the computed ID but **does not verify

## finding 54508 (CRITICAL) sha256:9ca060aae5eaec94
Stackup Keystore Security Review Auditors Gerard Persoon, Lead Security Researcher Kaden, Lead Security Researcher Tnch, Security Researcher Hake, Associate Security Researcher Report prepared by: Lucas Goiriz August 18,

## finding 54530 (CRITICAL) sha256:60a9b017d1dc7401
Zyfi Permissionless multi- signer paymaster Security Review Cantina Managed review by: Deadrosesxyz, Lead Security Researcher Chris Smith, Security Researcher August 7,

## finding 54536 (CRITICAL) sha256:53142f5d99373b40
Tenbin Security Review Auditors Phaze,Lead Security Researcher R0bert,Lead Security Researcher OmParikh, Security Researcher RScodes,Associate Security Researcher Report prepared by: LucasGoiriz February2,

## finding 54542 (CRITICAL) sha256:c7089e074d3b55f4
Neutrl Contracts Security Review Cantina Managed review by: Anurag Jain, Security Researcher Ladboy233, Security Researcher July 17,

## finding 54673 (CRITICAL) sha256:a1c333f6cb088726
Uniswap Foundation: Kyber Hook Security Review Auditors Alireza Arjmand, Lead Security Researcher R0bert, Lead Security Researcher Akshay Srivastav, Security Researcher 0xluk3, Associate Security Researcher Report prepared by: Lucas Goiriz

## finding 54674 (CRITICAL) sha256:6050c52fe90a28c2
Coinbase Echo Security Review Cantina Managed review by: 0xRajeev, Lead Security Researcher Jay, Security Researcher March 13,

## finding 54711 (CRITICAL) sha256:f7071783e2499086
Overprotocol vCISO Security Review Auditors Dtheo, Lead Security Researcher Jtraglia, Lead Security Researcher Shotes, Security Researcher Report prepared by: Lucas Goiriz July 22,

## finding 54752 (CRITICAL) sha256:9587b1181035a851
SeaDrop Security Review Auditors Harikrishnan Mulackal, Lead Security Researcher Sawmon and Natalie, Lead Security Researcher Dravee, Security Researcher Devansh Bantham, Apprentice Parth Patel, Apprentice Report prepared by: Pablo Misirov

## finding 54765 (CRITICAL) sha256:1121a1772096a9c0
Byzantine Finance Atlas.sol Security Review Cantina Managed review by: Rikard Hjort, Lead Security Researcher Om Parikh, Security Researcher December 15,

## finding 54769 (CRITICAL) sha256:732c026148339578
LayerN L2Rollup Security Review Cantina Managed review by: Rikard Hjort, Lead Security Researcher Defsec, Security Researcher Zigtur, Security Researcher September 30,

## finding 54771 (CRITICAL) sha256:67c088c519d3ca79
Level Money contracts Security Review Cantina Managed review by: Milotruck, Security Researcher Xiaoming90, Security Researcher Delvir0, Junior Security Researcher Tchkvsky, Junior Security Researcher October 5,

## finding 54798 (CRITICAL) sha256:1608130a1c746552
Superform core Security Review Review by: Cergyk, Security Researcher Akshay srivastav, Associate Security Researcher Windhustler, Associate Security Researcher September 17,

## finding 72106 (CRITICAL) sha256:ce96c3e52800729c
The current implementation at lines 184-199 in `SecuritizeOnRamp.sol`: ```solidity function executePreApprovedTransaction( bytes memory signature, ExecutePreApprovedTransaction calldata txData ) public override whenNotPaused { bytes32

## finding 72520 (CRITICAL) sha256:8d4e92661435f28e
function verifySignature( address signer, address investor, address token, uint256 amount, bytes memory signature ) internal view returns (bool result) { //@audit-issue => No nonce on the hash of the signature @> bytes32 structHash =

## finding 778 (HIGH) sha256:2d7e14759e637f46
A logic flaw in how the server calculates salt expiration allows replay of JWT tokens in Zano's Wallet RPC. Specifically, the code uses `epee::misc_utils::get_tick_count()`—which returns milliseconds—to determine `ticks_now`, but the

## finding 799 (HIGH) sha256:5f0ec9ad4582b3e3
Nodes maintain a pool of "**used sequence numbers**" (`UsedSequenceNumberPool`) to ensure that only transactions with valid sequence numbers are added to the

## finding 1938 (HIGH) sha256:6f4b82517ee8a849
Addressed with zer0-os/[[email protected]](/cdn-cgi/l/email-protection) by avoiding the use of digital signatures and storing the domain request data

## finding 2022 (HIGH) sha256:33db261318e0f734
The salt-based certificate controller prevents signature replay by storing each full signature. Only a signature that is exactly identical to a previously-used signature will be

## finding 2138 (HIGH) sha256:b16e2efd349520a8
The `postIncomingMessages` function calls `_callReceiverContract(fromChainHash, messages[i], startingCounter + 1)` which gives control to a contract that is potentially attacker controlled *before* updating the

## finding 2207 (HIGH) sha256:ef6659bfd58842de
Further, another malicious party (who is neither the owner nor third party) can revoke any permission given to third parties. If an owner submits a signature giving permission to a third party, this malicious party can easily resubmit this

## finding 2259 (HIGH) sha256:89afdb457a16d763
![Figure 8.1](path/to/figure) The reconstruction of the permit parameters in `ERC20Permit` as signed by the `owner`, notably omitting the

## finding 2561 (HIGH) sha256:5008f4709cfb768d
When NFTs are minted using the `FixedPriceSignatureMinterV2.sol` contract, the user is able to input any quantity to mint. As long as this amount is less than the quantity that has been signed for, the transaction will succeed and the

## finding 2568 (HIGH) sha256:4afda37af3067d51
When MTA tokens are burned on L1 to generate MTy tokens on L2, the message is passed using Optimism's Cross Domain Messenger

## finding 2656 (HIGH) sha256:427e001ee3d75bce
1. **Step 1:** MsgA (Send ETH to Trent) — `invoke2(signer=Alice, Co-Signer=Bob, from=Alice)` (Here MsgA has been signed by Bob with a nonce of 1) 2. **Step 2:** Bob gets authorized as a signer and his own cosigner — `signer=Bob,

## finding 3179 (HIGH) sha256:5fe827d3bd5c6c89
Upon observing a valid `send` on the first identity, the same transactions can be replayed on the second identity by an attacker calling `send` with the same arguments and just changing the `identity` to the second

## finding 3581 (HIGH) sha256:847d40c626c1fce5
When combined with unlimited approvals (refer to Medium.1), orders placed on one network could be "replayed" on a forked network without the account owner's consent. ##### Recommendation To prevent replay attacks, it is recommended to

## finding 3750 (HIGH) sha256:b85eab553bbfd817
Risk of reuse of signatures across forks due to lack of chain ID validation

## finding 3869 (HIGH) sha256:80e3847972d878cb
The `L2CrossDomainMessenger` calls `relayMessage()` with `msg.value`: ```solidity abi.encodeWithSelector( this.relayMessage.selector, messageNonce(), msg.sender, _target, msg.value, _minGasLimit, _message )

## finding 3885 (HIGH) sha256:5ed52a9413cf44e9
Failed proposal can be committed again and eth stolen from migration contract in combination with other vulnerabilities

