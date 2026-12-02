# Centralization (derived from solodit.db)

- tag_id: 3
- findings in corpus: 1315
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 146 (CRITICAL) sha256:099d62a92d452880
The SBTC Signers collaborate to achieve threshold signing of Stacks & Bitcoin transactions using the WSTS fire protocol designed by Trust Machines. The implementation used is in the WSTS repo owned by Trust machines. This implementation

## finding 207 (CRITICAL) sha256:bc470ff8c601a767
Movement DA Light Node serves as a broker between DA Layer to Sequencer and Execution Layers. In order to save storage size, batch of transactions are compressed using zstd by DA Light Node (running alongside a Sequencer Node) before

## finding 370 (CRITICAL) sha256:d220d03e03212349
The compute`_message_id` function in Base's Rust gossip layer performs unbounded snappy decompression on every received GossipSub message before any validation, rate limiting, or peer scoring can intervene. A single attacker-crafted 10 MiB

## finding 388 (CRITICAL) sha256:6b078551aa19cb8e
A high-security account is supposed to be unable to move funds immediately. Transfers are delayed and a guardian can cancel them. The runtime enforces this on the *call* only. It never looks at the

## finding 392 (CRITICAL) sha256:fde11ffdc3c1322e
A user who transfers an ENS name in the Explorer app, and types the recipient's ENS name instead of pasting a raw address, can irreversibly send that name to an address they never chose. In the cases this report covers, that address

## finding 406 (CRITICAL) sha256:abb52d266b53aff6
89516 w a critical v1 v2 migration assigns the migrated name s resolver to a third party and grants them the role that keeps it

## finding 428 (CRITICAL) sha256:4bcdc97e7504da25
The transfer route authorizes the connected wallet against the raw name from the URL, but the transfer hook silently normalizes that name before looking up the ERC-1155 token ID. ENSv2 can contain two distinct on-chain labels where one

## finding 461 (CRITICAL) sha256:988b8cffbebdccaf
Portal can display and confirm the transfer of an attacker-created uppercase ENS gift while its destructive transfer pipeline silently derives and signs the token ID of the victim's distinct lowercase ENS name. An attacker can register an

## finding 475 (CRITICAL) sha256:ca4e02ae32eb0b7e
The Explorer's transfer flow authorises and displays the **raw** route parameter but derives every write from the **ENSIP-15-normalised** label, so the name it acts on is not the name it shows. An attacker registers a decoy 2LD whose raw

## finding 482 (CRITICAL) sha256:7227b4f554410bee
The Manager's `/$name` page issues two on-chain lookups for the **same** route parameter under **two different canonicalisation rules** and renders both results on one page: the owner and expiry come from the ENSIP-15-**normalised** name,

## finding 507 (CRITICAL) sha256:7e71de9c3df70513
When a user types an ENS name into any "ENS name or address" input in the Explorer and that name has no `addr` record, the app falls back to an ownership lookup. For an unwrapped `.eth` second-level name that lookup returns the **wrong

## finding 511 (CRITICAL) sha256:a4b7d117630a2b61
`PermissionedRegistry` keys every entry by `LibLabel.id(label) = keccak256(bytes(label))` and performs no normalization or charset validation; neither does `ETHRegistrar.register`. `Foo.eth` and `foo.eth` are therefore two distinct names

## finding 517 (CRITICAL) sha256:a73a799cde44a606
The Explorer's renewal flow gates and displays on the **raw** name a user selected, but builds the renewal transaction — and quotes its price — from the **normalized** form of that name. `Foo.eth` and `foo.eth` are distinct registry

## finding 533 (CRITICAL) sha256:eb287c9101cd9894
The Manager's renewal route derives **which ENS registration the renewal acts on** twice, from the same URL parameter, and reconciles the two

## finding 539 (CRITICAL) sha256:63be79780aac0b82
92239 w a critical one ticked permission on a record scoped row makes the explorer s roles page sign grantrootroles authority over every name the resolver serves with no scope shown on any sc&#x20;

## finding 541 (CRITICAL) sha256:721c7add036075b6
92278 w a critical both renewal routes prove one ens name is renewable and then bill the user to renew a different one

## finding 543 (CRITICAL) sha256:d973c6b1c0298b6c
```ts const displayName = resolveDomainLabel(domain) // Use the canonical normalized name for the on-chain label — the display name // may be unnormalized (e.g. mixed case) and would hash to the wrong label. const name =

## finding 554 (CRITICAL) sha256:39ce39bfbdf4fb6d
Spent the afternoon in the migration service and hit this while tracing what actually gets granted on-chain during a v1→v2 upgrade. Writing it up now. It's not a records bug, it's who ends up holding a role on the migrated

## finding 555 (CRITICAL) sha256:b48527853bfb53c4
Portal (the in-scope **Explorer app**) uses two different on-chain identities in one ownership-transfer flow. It reads and displays the raw decomposed NFD name `cafe\u0301.eth`, but its role and token-ID helpers normalize that name to

## finding 587 (CRITICAL) sha256:cbbada08b7f6048f
The Manager's profile route accepts the name from the URL with almost no validation and never normalizes it. Ownership and expiry are then resolved from the ENSIP-15-normalized name (`profileOwner.ts:25` and

## finding 596 (CRITICAL) sha256:ac43dacad60d8347
apps/manager never applies ENSIP-15 normalization to a name before using it as a lookup key or rendering it. The sibling app apps/portal does, and refuses to render a non-normalized name. Because the manager omits this, its profile page

## finding 603 (CRITICAL) sha256:5d46bb607e1a9bd7
The Explorer's Extend flow re-normalizes the name for the renewal transaction but displays it without re-normalizing — two copies of one variable in one hook: the displayed title (`useRenewalTransactions.ts:459-460`) and the raw `name`

## finding 621 (CRITICAL) sha256:071f4d55964b8f99
The ENS Manager single-name renewal route can validate and display the expiry of one ENS name while preparing a paid renewal for a different, attacker-owned

## finding 694 (HIGH) sha256:3efa2fbcf7fbcee7
The `PufferVault` contract orchestrates asset management across different protocols, including interactions with external protocols like Lido and EigenLayer for staking and withdrawals. However, the current implementation lacks handling

## finding 757 (HIGH) sha256:4b42409f6b4efa78
The handling of sweep-signatures allows the transaction coordinator to execute `sweep` transactions without other signers being aware of it. This allows him to sweep users' transactions without sBTC being minted on Stacks, causing those

## finding 769 (HIGH) sha256:123a86d1f30802f5
The current implementation of the `wsts` library allows a single signer to prevent any signature request from being finalized due to how `signature_shares` are gathered after the

## finding 773 (HIGH) sha256:3e52e051445c1d3e
```rs let (outbound_packet, operation_result) = match coordinator_state_machine.process_message(&packet) { Ok(val) => val, Err(err) => { tracing::warn!(?packet, reason = %err, "ignoring packet");

## finding 892 (HIGH) sha256:97a0299b37401510
Because `DEFAULT_ADMIN_ROLE` is the highest privileged role in an AccessControl setup,

## finding 942 (HIGH) sha256:b0741505559a3f6b
A rounding mismatch between how validator commission and per-user commission are computed causes a systematic loss (burn) of reward funds. Validator commission uses floor division while user commission uses ceiling division. The mismatch

## finding 989 (HIGH) sha256:dd7dff708249e564
Because anyone can `stakeOnBehalf(staker)` and permanently append distinct validators to a victim’s `userValidators`, and many public flows iterate that array, an attacker can force the victim’s operations (withdrawals, claims, restakes)

