# Signature Verification (derived from solodit.db)

- tag_id: 11
- findings in corpus: 3884
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 100 (CRITICAL) sha256:fc6cfd21cf8fe0f3
In shardeum there's a mechnism that can extends the expiration date of a stake certificate by the node that is belong to the particular staking. Such transaction is considered internal tx type 5, according to enum ( see ref.1) Athough

## finding 115 (CRITICAL) sha256:117b6b24f0a68958
1. Bypass stake certificate validation, allowing for non-staking nodes and network take-over 2. Bypass nodes removal validation, allowing to remove nodes from the

## finding 117 (CRITICAL) sha256:aee6fd9a0d357dd8
Shardeum validator nodes utilizing the `shardus-core` package (<https://github.com/shardeum/shardus-core>) are vulnerable to arbitrary account data manipulation in the network through the sharded account hash trie consensus mechanism

## finding 122 (CRITICAL) sha256:5a7cbeae9dbcea48
An attacker's active node from the execution group can change the account balance after a transaction involving this account has been processed by the

## finding 126 (CRITICAL) sha256:6965f20fd87bee87
Shardus \`TransactionConsensus.verifyAppliedReceipt\`, responsible for verification of 66%+ consensus across transaction execution group, is not checking for uniqueness of execution group signatures, only about its count, allowing

## finding 127 (CRITICAL) sha256:ffc5b4fad0c7391b
\`validateTxnFields\` can be bypassed by sending transaction that has both \`isDebugTx\` and \`isInternalTx\` flags. This allows to ignore several checks in multiple internal TX

## finding 149 (CRITICAL) sha256:60f145dc9a43d31c
The gist of the vulnearbility is legit node are blindly signing the payload send by another active validator which in the case of malicious node it'll conceal malicious properties along with legitimate infromation for `sign_app_data`

## finding 154 (CRITICAL) sha256:a3142020363749a5
In shardeum there is an internal transaction type called setCertTime Tx, which persumably does what it say, it is possibily used to extend the time of a stake certification. The transaction looks like

## finding 157 (CRITICAL) sha256:f77579c68a58fc88
1. Bypass stake certificate validation, allowing for non-staking nodes and network take-over 2. Bypass nodes removal validation, allowing to remove nodes from the

## finding 158 (CRITICAL) sha256:7b2227d8556c3edd
1. Bypass stake certificate validation, allowing for non-staking nodes and network take-over 2. Bypass nodes removal validation, allowing to remove nodes from the

## finding 161 (CRITICAL) sha256:4af5890bc90cfd21
Bypass the signature of `SetCertTime` transaction, which allows for draining any validators

## finding 162 (CRITICAL) sha256:08ccc3c017bcc305
Bypass the signature of `SetCertTime` transaction, which allows for draining any validators

## finding 164 (CRITICAL) sha256:da3e3b9b699f1123
1. Bypass stake certificate validation, allowing for non-staking nodes and network take-over 2. Bypass nodes removal validation, allowing to remove nodes from the

## finding 166 (CRITICAL) sha256:d76c7aab84a5d613
A vulnerability in the `storeReceiptData` function allows a malicious validator to bypass signing validation. This enables them to store arbitrary receipts and overwrite any account data on the archive server. (Including Global

## finding 170 (CRITICAL) sha256:1261a7481146269b
This report describes a bypass to the fix implemented after our report #33632 made in the first Shardeum Core

## finding 171 (CRITICAL) sha256:7de34d10b32610a2
When submitting a Global Transaction (Global Tx) Receipt, the transaction ID (`txId`) is not included in the signed object that validators

## finding 176 (CRITICAL) sha256:e1dcd4776974389a
This is the same bug that was already submitted in past contests, but was incorrectly fixed:[34484](https://reports.immunefi.com/shardeum-core/34484-bc-critical-tricking-legit-node-to-signed-maliciously-contr...) and

## finding 178 (CRITICAL) sha256:9d7075d290f0355b
Multiple vulnerabilities in receipt signature verification allow an attacker with an active node connected to the archiver to modify any account

## finding 179 (CRITICAL) sha256:8833cca084ae8657
In shardeum tech stack, crypto-utils lib is responsible for signing the payloads. The vulnearbility exist within the lib for the failure to sanitize and strictly control the signatures. The problem is a single singer with same payload can

## finding 180 (CRITICAL) sha256:dc82305efbe182d7
An attacker can bypass full validation of the SetCertTime transaction and drain the node's staking account

## finding 193 (CRITICAL) sha256:ad99027da6a74977
The Movement blockchain does not verify sender account balances before adding transactions to the mempool and publishing them in DA. As a result, attackers can submit transactions from accounts with insufficient funds, allowing them to

## finding 209 (CRITICAL) sha256:9241ea6135c73989
A critical vulnerability exists in Movement Network's Data Availability (DA) layer where the blob ID verification process is incomplete. The current implementation only verifies the signature against the computed ID but **does not verify

## finding 210 (CRITICAL) sha256:df5b0524e7b5f7d2
A critical Denial of Service (DoS) vulnerability exists in Movement Network's Data Availability (DA) layer where the zstd decompression process lacks size limits. The current implementation in the `into_da_blob` function decompresses blob

## finding 227 (CRITICAL) sha256:8fd9fcc7e6ad4192
```rust public fun can_be_executed(multisig_account: address, sequence_number: u64): bool acquires MultisigAccount { ... sequence_number ==

## finding 242 (CRITICAL) sha256:a982a51aed25503b
The light node's batch\_write function processes incoming transactions by iterating through each one individually and performing potentially expensive validation (like deserialization, signature checks, and whitelist lookups) before

## finding 361 (CRITICAL) sha256:f66950fa48bc663d
The Base consensus-layer gossipsub stack registers a custom `message_id_fn` (`compute_message_id`) that decompresses every incoming gossip message using `snap::raw::Decoder::decompress_vec` **before** any signature verification,

## finding 364 (CRITICAL) sha256:1274e3114dd723ee
The `compute_message_id` function in Base's gossip layer (`crates/consensus/gossip/src/config.rs:104`) calls `snap::raw::Decoder::decompress_vec()` on every inbound P2P gossip message **before** block-level validation, before signature

## finding 365 (CRITICAL) sha256:9802a0e5a156b996
The zkVM proof executor does not use the same Azul precompile table as normal Base execution. In Azul, normal Base execution rejects `bn254Pairing` inputs above the Jovian/Azul size limit of `81,984` bytes. The proof executor starts from

## finding 366 (CRITICAL) sha256:dec130cd3feba1dc
Base Azul consensus gossip accepts Snappy-compressed block messages from remote libp2p/gossipsub peers. The node decompresses attacker-controlled gossip message bytes before enforcing a decompressed-size bound or validating the payload

## finding 421 (CRITICAL) sha256:74aa6db01e3b9ac6
The Quantus runtime verifies every transaction's ML-DSA signature under the empty FIPS 204 context (`ctx = None`) — the same context its from-scratch signing scheme uses for generic message signing. FIPS 204 provides `ctx` specifically to

