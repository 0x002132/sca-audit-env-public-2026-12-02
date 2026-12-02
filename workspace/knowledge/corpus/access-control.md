# Access Control (derived from solodit.db)

- tag_id: 2
- findings in corpus: 6218
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 47 (CRITICAL) sha256:5f01b9fc6505af3e
The `RevenueHandler` contract receives the revenue from Alchemix protocol. One part of the revenue is sent to the treasury. The rest is distributed to users that have $veToken. Each $veToken can claim rewards once per epoch. Anyone can

## finding 53 (CRITICAL) sha256:1ecc42ab18fa559d
in the reset function in Voter contract which could be used only once per epoch , it accrueFlux for the tokenID and add the accrued amount in the unclaimed Flux balance , using the following scenario a malicious attacker could accrueFlux

## finding 54 (CRITICAL) sha256:8c6622697e10e2ee
Lack of Access control in `poke()` function allows unlimited accrual of flux token thus breaking assumed invariants set by the

## finding 75 (CRITICAL) sha256:7024f5086044ca0d
Users are able to claim more FLUX rewards than they should simply by merging their tokens. Since the `merge()` operation increases the `_to` token's balance, the `_from` token can simply increment its unclaimed FLUX through `voter.reset()`

## finding 155 (CRITICAL) sha256:5f164e99dd29fc1f
A vulnerability in the `collectCycleData` function allows a malicious Validator to manipulate the Archiver by processing a fake cycle controlled entirely by the Validator. This issue enables the Validator to override legitimate cycles,

## finding 182 (CRITICAL) sha256:e379803cf627b2e0
Unstaking will decrease the totalSupply, by the amount being unstaken, but won't transfer the tokens until, the unstake process gets completed. This will effect the computation of accumulatedDeptRewardsYeet. Meaning that the unstaken

## finding 185 (CRITICAL) sha256:20de035f86158142
By publishing Celestia blobs with arbitrary data, an attacker can make the deserialization step into a `DaBlob` struct fail. As a consequence, full nodes are not able to retrieve any blocks from DA light nodes and the network is

## finding 205 (CRITICAL) sha256:c3a2467334bff849
The Movement full node relies on the Celestia blob.GetAll function to retrieve DA blobs from a given height range. Because Celestia namespaces are not permissioned zones, an attacker can insert their own blocks into this range. They can

## finding 227 (CRITICAL) sha256:8fd9fcc7e6ad4192
```rust public fun can_be_executed(multisig_account: address, sequence_number: u64): bool acquires MultisigAccount { ... sequence_number ==

## finding 234 (CRITICAL) sha256:d305f283049e026f
The batch\_write rpc call can be abused by attackers to write malformed transactions to the Celestia network. When this is read back as a block the node panics and

## finding 239 (CRITICAL) sha256:9fc299e4d9f54743
The batch\_write rpc call can be abused by attackers to write arbitrary data to the Celestia network. Anyone running the DA Light Node is at

## finding 247 (CRITICAL) sha256:1938d997f6028377
There is a critical vulnerability in the `_detect_transfer_restriction` and `_detect_account_transfer_restriction` functions that allows critical transfer and account restrictions to be bypassed if the `Paraclear_transfer_registry`

## finding 252 (CRITICAL) sha256:330c2448a8227187
When `transfer_registry_address` is not yet configured, `_detect_account_transfer_restriction` will skip the check. However, `_detect_account_transfer_restriction` is the only mechanism for enforcing the `account_transfer_partial`

## finding 347 (CRITICAL) sha256:5161388a6b20e579
When `_earmark` is called in consecutive blocks, the `queryGraph` interval becomes zero-length, causing no funds to be earmarked. As a result, transmuter redemptions are never paid and users debt won't be

## finding 380 (CRITICAL) sha256:e33679f57e29a489
The Resolver Roles UI groups all role assignments by account without preserving the role's resource. If the same account has roles on two names handled by one PermissionedResolver, the UI displays a single row containing both names and the

## finding 381 (CRITICAL) sha256:1bd3e50982e92686
Registration and migration grant the name owner **permanent ROOT roles on the per-HCA PermissionedResolver** (`authorizeNameRoles(0x00, ROLES_ALL, wallet, true)` in `packages/smart-account/src/providers/rhinestone/registration-calls.ts`

## finding 383 (CRITICAL) sha256:5fc0447e3fd33e1d
``` ownerOf(tokenId("alice")) == attacker ownerOf(tokenId("ALICE")) == victim tokenId("alice") != tokenId("ALICE")

## finding 385 (CRITICAL) sha256:43f2f3f5357b37d6
The Explorer's resolver roles table merges an account's grants from every resource into one row. The sidebar then picks a single name out of that row and builds one name-scoped `authorizeNameRoles(..., false)` call, while the subtitle says

## finding 391 (CRITICAL) sha256:cfdc74a109a0aeb8
The Portal confirms **"Remove user from all roles"** but, when one account has both root-wide and name-scoped resolver roles, it constructs a transaction that revokes only one name-scoped resource. The transaction succeeds while the

## finding 395 (CRITICAL) sha256:303bc0f3f88189a1
The Explorer's resolver-roles page groups a delegate's roles from every resource of a `PermissionedResolver` into one table row, but "Remove user" and "Save" submit a single revocation scoped to one resource. Role bits held at any other

## finding 396 (CRITICAL) sha256:2c97cc7070dea608
`groupRolesByAccount` keys its map on the role row's `account` and discards the row's `resource`. One table row therefore represents an account's roles across every resource of a `PermissionedResolver`. The sidebar then picks a single name

## finding 404 (CRITICAL) sha256:942c38c343507e8d
On the resolver roles page, a row whose resource cannot be matched against the resolver's current node list ends up with an empty name, and the helper that builds the transaction treats an empty name as root scope. An administrator editing

## finding 405 (CRITICAL) sha256:234bc22a66919668
(Exploiting the 7-day session-key design as described in the Known Issues is not eligible; a weakness that grants authority beyond its stated lifetime or permissions is in scope.) * Causing the application to display or pre-fill an

## finding 409 (CRITICAL) sha256:562dd0da1dbb17ad
A PermissionedResolver assigns write roles (`SetAddr`, `SetText`, …) per *resource*. The `ROOT_RESOURCE` (`bytes32(0)`) grants a role over **all names** the resolver serves; a per-name resource (`keccak256(namehash(name), 0)`) grants it

## finding 433 (CRITICAL) sha256:a83c92dff398ea5b
The Explorer's `/$name/ownership` and `/$name/ownership/transfer` routes read one name two different

## finding 435 (CRITICAL) sha256:c493724df3d75210
At public competition commit `1c9b47f18fcddd2e864dfe385c4171061c9811ae`, the Explorer groups resolver permissions by delegate account without preserving which ENS name owns each permission. When one delegate has roles on two names that

## finding 442 (CRITICAL) sha256:514431e5bd414eff
The Explorer combines a user’s resolver permissions across root and name-specific resources into one row, but its **Remove user from all roles** workflow revokes only one name-specific resource. A removed user can therefore retain global

## finding 443 (CRITICAL) sha256:51160c66a9fcbf08
At competition commit `1c9b47f18fcddd2e864dfe385c4171061c9811ae`, Explorer loses the resource scope of an officially supported text-key- or coin-type-scoped resolver role. When an owner edits that delegate's row, the missing scope becomes

## finding 444 (CRITICAL) sha256:9cef7f595314d0f3
Portal's shared `DataTable` does not provide TanStack with a semantic row ID, so resolver-role rows are identified by their array index. `ResolverRolesSidebar` uses that positional `row.id` to decide whether to reset its permission

## finding 445 (CRITICAL) sha256:f398ff0c17c543ee
The ENS Portal combines resolver permissions from multiple name resources into one account row, but its **Remove user** action revokes roles for only one of those resources. A delegated account that appears to have been removed can

