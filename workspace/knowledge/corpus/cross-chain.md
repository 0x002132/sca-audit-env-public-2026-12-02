# Cross Chain (derived from solodit.db)

- tag_id: 20
- findings in corpus: 5898
- sampled for this knowledge file: 1000
- source: scripts/audit_brain.py (approved reader, no raw SQL)

## finding 5 (CRITICAL) sha256:d1c5fbfdbc44f87e
The OmnichainStaking faciliates staking of Locker NFTs. When Locker NFT arrive to Staking, it credits the beneficiary with equivalent `lpPower` or `tokenPower` for the `power` of the sent NFT. Users can later redeem their NFTs by passing

## finding 108 (CRITICAL) sha256:52327063c7345933
In Shardeum, no single node stores the entire state of the blockchain. A dynamic sharding system is used and the address space is divided into multiple shards, each managed by a different set of

## finding 159 (CRITICAL) sha256:7cd4af8ee04f3cd8
By injecting fake `setCertTime` transactions, a malicious actor can fill the queue and reject other users' transaction. It effectively stops the network from processing new

## finding 181 (CRITICAL) sha256:2b02224452194d35
Movement Full Node can accept multiple blocks at the same height (e.g., `height = H`) without any fork-choice or chain selection logic. This makes the node vulnerable to network partitions or byzantine validators producing conflicting

## finding 203 (CRITICAL) sha256:5d996364c08612e5
An attacker can craft blocks that exceeds Celestia’s \~2 MiB blob limit. Because the sequencer does not split or retry large blocks, such a block is **rejected by Celestia**, yet the sequencer proceeds as if it were valid. This situation

## finding 256 (CRITICAL) sha256:0b8a5e66e4295623
If one of the deposit methods is invoked with partial fill enabled in the DEX swap, some of the user's sent tokens can be left in the contract, and the contract does not attempt to refund

## finding 258 (CRITICAL) sha256:9ec281f5943bdf3d
The `DexAggregatorWrapperWithPredicateProxy.sol` contract is vulnerable to a permanent freeze of user funds when interacting with the 1inch DEX aggregator. If a user initiates a swap using the `depositOneInch` or `depositAndBridgeOneInch`

## finding 261 (CRITICAL) sha256:6c7896a0c4fd18d0
In `depositOkxUniversal` and `depositAndBridgeOkxUniversal` from `DexAggregatorWrapperWithPredicateProxy`, unspent funds from a partial swap in the OKX Router are left in the wrapper contract but never deposited into the vault or returned

## finding 376 (CRITICAL) sha256:816d1b6c2d0dcf11
Because nested SCALE `RuntimeCall`s are not length-delimited, this is more than a display error. An attacker can construct one byte string that is a complete, canonical call under both schemas but has different call boundaries and

## finding 377 (CRITICAL) sha256:6d58946f6ffc8962
The reversible-transfers pallet exists to guarantee that an attacker who steals a high-security account's key still cannot move its funds: every outflow must be delayed and cancellable by the guardian, or recoverable by the guardian. That

## finding 378 (CRITICAL) sha256:db084ee77ce15a9b
Worth stating up front, because the obvious question about a defect this direct is why nobody has reported it. Four properties make it close to invisible to the usual review methods, and each one had to be worked around to reach

## finding 380 (CRITICAL) sha256:e33679f57e29a489
The Resolver Roles UI groups all role assignments by account without preserving the role's resource. If the same account has roles on two names handled by one PermissionedResolver, the UI displays a single row containing both names and the

## finding 386 (CRITICAL) sha256:87e87cbe3e420a11
Transferring an unwrapped V1 `.eth` name moves the BaseRegistrar ERC-721. It does not update the ENS registry `owner` or resolver. Until the recipient calls `reclaim()`, the previous owner remains the name's manager and controls its

## finding 391 (CRITICAL) sha256:cfdc74a109a0aeb8
The Portal confirms **"Remove user from all roles"** but, when one account has both root-wide and name-scoped resolver roles, it constructs a transaction that revokes only one name-scoped resource. The transaction succeeds while the

## finding 401 (CRITICAL) sha256:a06da1e63ab28819
The registration machine labels its four on-chain steps with module level constants. Every registration, of every name, by every user, reuses `tx-reg-deploy-resolver`, `tx-reg-commit`, `tx-reg-approve` and `tx-reg-register`. The history

## finding 403 (CRITICAL) sha256:6753f322fba7e071
`getLabel` normalizes a name before the transfer flow derives its registry token id. ENSv2 keys entries by the raw label string, so on any page whose name is not already normalized the flow addresses a different entry than the one

## finding 413 (CRITICAL) sha256:a5605a1d58f3bae8
The resolver roles page merges an account's root and per-name role records into one row. The sidebar labels a mixed row as **“Global roles (all names)”** and the confirmation says the user will be removed **“from all roles.”** However,

## finding 425 (CRITICAL) sha256:5133104e26a6d376
89917 w a critical the app acts on a different ens name than the one it displays and just verified you own an unsolicited airdrop turns get rid of this junk into irreversible loss of a valuab&#x20;

## finding 426 (CRITICAL) sha256:461e87c56e6c2499
The ENS Manager app renders a name's profile by resolving the **owner/expiry from the normalized name** but the **records — including the "Main receiving address" — from the raw, un-normalized URL name**. Because `namehash` does not

## finding 427 (CRITICAL) sha256:d9671533e7e4b48b
The live scope was re-observed read-only on 22 August 2026. Its exact row uses an open-ended `such as` list containing modified transaction arguments or parameters, substituted contract addresses, and submitted malicious transactions; it

## finding 434 (CRITICAL) sha256:5541e3aa1fd361ee
The Manager's renewal route `/renew/$name` resolves one page from two different

## finding 438 (CRITICAL) sha256:fe892496fcaab335
On every wormhole settlement, the miner's share of the volume fee is credited to the QPoW block author with a bare balance increase and **no corresponding ZK-tree leaf**. The block author address is wormhole-derived (Poseidon over

## finding 443 (CRITICAL) sha256:51160c66a9fcbf08
At competition commit `1c9b47f18fcddd2e864dfe385c4171061c9811ae`, Explorer loses the resource scope of an officially supported text-key- or coin-type-scoped resolver role. When an owner edits that delegate's row, the missing scope becomes

## finding 444 (CRITICAL) sha256:9cef7f595314d0f3
Portal's shared `DataTable` does not provide TanStack with a semantic row ID, so resolver-role rows are identified by their array index. `ResolverRolesSidebar` uses that positional `row.id` to decide whether to reset its permission

## finding 447 (CRITICAL) sha256:8cf00a2636306c5f
Manager preserves a raw decomposed Unicode (NFD) ENS name through registration, Dashboard ownership display, selection, and confirmation, but `setPrimaryNameWithHca` normalizes it to the composed NFC form only when constructing the

## finding 450 (CRITICAL) sha256:6496a2c8bb1cfd79
The Manager app (`apps/manager`) renews `.eth` names. Its renew route takes the name from the URL. The route's admission check reads the expiry of the **ENSIP-15 normalized** form of that name from chain, so the confirm screen shows the

## finding 451 (CRITICAL) sha256:bdbc794791dabd7b
The Explorer app (the Portal, `apps/portal`) lets an owner transfer an ENSv2 name. In ENSv2 a name is an ERC-1155 token held in a registry contract, and its token id comes from the hash of the name's first label (its labelhash). The

## finding 458 (CRITICAL) sha256:83c50e859799378f
Portal fetches the authoritative `labelhash` for every ENSv2 subname from Panoptes, but drops that identity before rendering the deletion table. It later reconstructs a label from the displayed name and sends the string through the frozen

## finding 465 (CRITICAL) sha256:88f080c2acbde5e9
ENS Portal gives one route name two incompatible ENSv2 identities in its Change Resolver flow. Packet-based owner, registry, and current-resolver reads preserve a 66-byte label written as `[64 lowercase hex characters]`, so they operate on

## finding 469 (CRITICAL) sha256:ec1af94dbdedccc3
The Explorer's resolver role editor merges every scope an account holds into a single table row, then writes changes back to only one of those scopes. When an account holds roles at both the resolver root resource and a per-name resource,

