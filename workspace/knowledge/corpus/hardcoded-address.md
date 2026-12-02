# Hardcoded Address (derived from solodit.db)

- tag_id: 24
- findings in corpus: 1186
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 242 (CRITICAL) sha256:a982a51aed25503b
The light node's batch\_write function processes incoming transactions by iterating through each one individually and performing potentially expensive validation (like deserialization, signature checks, and whitelist lookups) before

## finding 361 (CRITICAL) sha256:f66950fa48bc663d
The Base consensus-layer gossipsub stack registers a custom `message_id_fn` (`compute_message_id`) that decompresses every incoming gossip message using `snap::raw::Decoder::decompress_vec` **before** any signature verification,

## finding 392 (CRITICAL) sha256:fde11ffdc3c1322e
A user who transfers an ENS name in the Explorer app, and types the recipient's ENS name instead of pasting a raw address, can irreversibly send that name to an address they never chose. In the cases this report covers, that address

## finding 406 (CRITICAL) sha256:abb52d266b53aff6
89516 w a critical v1 v2 migration assigns the migrated name s resolver to a third party and grants them the role that keeps it

## finding 412 (CRITICAL) sha256:6a59652c99b258b4
The Manager app never applies ENS name normalisation (ENSIP-15 / `ens_normalize`) anywhere in its registration path — not on URL input, not on search input, not in validation, not before the availability check, and not before building the

## finding 420 (CRITICAL) sha256:92dc684d703f53c8
The Quantus SDK fetches several fields of the chain's identity (genesis hash, spec version, transaction version) from the RPC endpoint that will receive the transaction and signs them without validating against any sort of local chain

## finding 441 (CRITICAL) sha256:0530c91ed5f22e7b
The Explorer app collapses every resolver-role assignment for an account into one UI row, even when those assignments belong to different on-chain resources such as the resolver root, `alice.eth`, and `bob.eth`. The row is presented as a

## finding 470 (CRITICAL) sha256:aaf55ca4f66fc5cc
90907 w a critical the migration flow silently grants a third party permanent role set resolver over the user s name and destroys the only revocation path in the same transaction

## finding 488 (CRITICAL) sha256:9775112a798d681b
`/resolver/$address/roles` is the Explorer's permission editor for a `PermissionedResolver`. It is the screen an operator uses to give someone the ability to write records for their names, and to take it

## finding 491 (CRITICAL) sha256:e79de82660740cf1
The ENS Portal's Registry roles page applies the Registry role vocabulary to any address its discovery and indexer pipeline labels as a registry, without ever verifying the underlying contract type. On a genuine ENSv2 Registry, role bit 0

## finding 507 (CRITICAL) sha256:7e71de9c3df70513
When a user types an ENS name into any "ENS name or address" input in the Explorer and that name has no `addr` record, the app falls back to an ownership lookup. For an unwrapped `.eth` second-level name that lookup returns the **wrong

## finding 518 (CRITICAL) sha256:beedc2ec530b1a98
ENS v1 separates a name's registrant (the ERC-721 holder on the BaseRegistrar) from its controller (the `owner` entry in the ENSRegistry). `BaseRegistrar.safeTransferFrom` moves the registrant and leaves the controller untouched. Only

## finding 519 (CRITICAL) sha256:2f42a4cdf8b82007
91848 w a critical editing a record scoped resolver delegate silently submits grantrootroles authority over every name on the resolver

## finding 522 (CRITICAL) sha256:ef42d9cdd7950b93
```tsx if (tld === 'eth' && labels.length >= 2) { const v2 = await resolveV2EthOwner(client, name) if (v2) { return { owner: v2.owner, registryAddress: v2.registryAddress, protocolVersion: 'ENSv2', } } }

## finding 527 (CRITICAL) sha256:3946b07671169a61
When a user migrates an **unwrapped** `.eth` 2LD from ENSv1 to ENSv2, the Manager app takes a "manager" address from the V1 subgraph's `owner.id` field (the ENSv1 registry controller) and, if it differs from the registrant, without telling

## finding 536 (CRITICAL) sha256:10bd426633930c02
Every time `packages/smart-account` registers a name for a smart-account wallet (HCA), it deploys the wallet a `PermissionedResolver` and grants the wallet `ROLES_ALL` **at the resolver's root resource** (`authorizeNameRoles(hex"00",

## finding 539 (CRITICAL) sha256:63be79780aac0b82
92239 w a critical one ticked permission on a record scoped row makes the explorer s roles page sign grantrootroles authority over every name the resolver serves with no scope shown on any sc&#x20;

## finding 560 (CRITICAL) sha256:119093ebb4331c30
Portal combines all PermissionedResolver role assignments for one account into one row, even when they belong to different resolver resources. The row still displays both names, but **Remove user** does not revoke both raw assignments. It

## finding 578 (CRITICAL) sha256:97c22b926448f3bb
92626 w a critical manager bulk renewal renders the raw indexer name on every row and signs the normalized label so the victim s stablecoins extend a registration that appears nowhere in the dialog

## finding 587 (CRITICAL) sha256:cbbada08b7f6048f
The Manager's profile route accepts the name from the URL with almost no validation and never normalizes it. Ownership and expiry are then resolved from the ENSIP-15-normalized name (`profileOwner.ts:25` and

## finding 594 (CRITICAL) sha256:9519669d45328e4f
After the disclosed Explorer and wallet confirmations, one checkbox labeled **Set Pubkey — Can set public key records** at the visible **Root (all nodes)** scope makes Explorer submit `grantRootRoles(4096, holder)` from the

## finding 642 (CRITICAL) sha256:ae0f66129d77246e
An attacker who owns an unmigrated ENS v1 name can make the Manager app tell a specific victim, unprompted, that the victim owns that name, and then suppress the warning that would tell the victim otherwise. The victim renews the

## finding 667 (CRITICAL) sha256:c484b9c9672ec656
The project allows makers to specify an amount of an assetId they are requesting. However, they will only ever get 1 unit of that assetId when an order is filled, but will pay the whole price of the

## finding 671 (CRITICAL) sha256:251e8539eacaa38f
An issue has been identified that allows a malicious actor to sell only one token, even if the Buy Order specifies a greater quantity. This vulnerability effectively bypasses the intended order

## finding 673 (CRITICAL) sha256:c8429282953c0ed9
When a *Sell* order is executed the amount of assets sold to the taker is always 1. Once an order is executed it is deleted. If there were more than 1 asset amount on that order they are locked in the exchange

## finding 677 (CRITICAL) sha256:7441bb0865cc401e
Thunder Exchange lacks proper validation during the `update_order` function for sell-side orders. When transferring assets back to the user, the exchange may transfer an incorrect amount of previously stored assets, allowing an attacker to

## finding 680 (CRITICAL) sha256:e9616c6acf6e268a
The `ExecutionResult` in the libraries incorrectly sets the amount to a constant value of 1 in the `s1` function. If a victim places a buy-side order with an amount greater than 1, the order is placed successfully. However, after

## finding 54507 (CRITICAL) sha256:6e300fb3c805c068
Semantic Layer Security Review Auditors Noah Marconi, Lead Security Researcher Mario Poneder, Security Researcher Tnch, Security Researcher Report prepared by: Lucas Goiriz July 27,

## finding 54658 (CRITICAL) sha256:8483602d2c086f39
Morpho Midnight Bundler [8de7076] Security Review Auditors Milo Truck, Lead Security Researcher Saw-mon and Natalie, Lead Security Researcher Jonatas Martins, Security Researcher Report prepared by: Lucas Goiriz August 10,

## finding 54684 (CRITICAL) sha256:05b8734dc18c4a49
Coinbase: Nitro Enclave TEE Security Review Cantina Managed review by: Zigtur, Lead Security Researcher 0xHuy0512, Security Researcher March 30,

