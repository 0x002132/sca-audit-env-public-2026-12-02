# Privilege closure — why a claim is accepted, and the question no guard detector asks

Status: active since 2026-11-21. Script `scripts/privilege_closure.py`, tool `privilege_closure`
(plugin `dsh-target-map`), selftest row in `plugins/selftest.mjs`. Outputs `PRIVILEGE.tsv` +
`PRIVILEGE.json`.

## 1. The acceptance rule is about the actor, not the guard

A claim is not refused because a function carries `onlyOwner`. It is refused because the
*trigger* needs an actor the venue will not let you be. Quoted from the venue's own text
(Code4rena, "Severity classifications", fetched 2026-11-21 from
`https://docs.code4rena.com/competitions/severity-categorization.md`):

- "All roles assigned by the system are expected to be trustworthy and to invoke the relevant
  privileged functions of the system responsibly and in the best interest of the protocol."
- "Reckless admin mistakes are invalid. Assume calls are previewed."
- "Direct misuse of privileges should be submitted within a QA report."
- "Mistakes in code only unblocked through admin mistakes should be submitted within a QA Report."
- "Privilege escalation issues are judged by likelihood and impact."
- "Any execution scenario involving privileged functions that can result in a vulnerability if the
  function is used with reasonable assumptions may be classified up to a medium severity level
  depending on likelihood and impact."
- "3 — High: Assets can be stolen/lost/compromised directly (or indirectly if there is a valid
  attack path that does not have hand-wavy hypotheticals)."

Three consequences, in order:

1. A trusted role is assumed honest. A bug whose only trigger is that role's misuse is QA, never
   High — and the word "trusted" is the venue's, not the auditor's.
2. **Privilege escalation is not a centralization note.** If an untrusted address can *become*
   the role, the escalation is judged by likelihood and impact like any other attack. So the
   question "can the attacker hold this capability?" is a first-class question, not a footnote.
3. The victim test is separate: a harm that lands only on the party who signed the parameter is a
   configuration/QA matter (`Conditional on user mistake` in the same document).

## 2. The missing logic: privilege is a closure property

Every analyzer in the wild — Slither's access-control detectors, TRACE (arXiv:2510.19254),
CKG-LLM (arXiv:2512.06846), the centralization-risk catalogues (arXiv:2312.06510) — starts from
the same premise: *a sensitive function should carry a check*. They detect the absence of a
guard. None of them asks who can satisfy the guard.

That inversion is the finding surface this tool adds:

| verdict | meaning | band ceiling |
|---|---|---|
| `unprivileged` | public value exit, no capability demanded | high or critical (but `priority=by-design` means the caller's own value, which is not a bug) |
| `capability-open` | a guard exists, and a permissionless path in the same repo mints/grants/transfers/initializes the capability it demands | high or critical — the escalation path *is* the evidence |
| `capability-init-window` | the capability goes to the first caller of a public initializer | no band without deployment evidence (atomic init vs uninitialised proxy) |
| `capability-closed` | every acquisition site is itself privileged | not payable — a centralization note |
| `guard-weak` | `tx.origin` stands in for authorization | high or critical (EOA boundary) |
| `unknown` | non-public entry, or an identity/custom check | no band; settle with `scripts/reach.py` or by reading the compared symbol |

`P0`–`P4` naming used verbally in this workspace maps onto the same ladder: P0 unprivileged,
P1 capability-open (escalation), P2 init-window, P3 closed/trusted, P4 unknown.

## 3. How the closure is computed

1. **Value exits.** A public/payable entry whose body moves value: transfers, mints, burns,
   withdrawals, `delegatecall`, `selfdestruct` (Solidity/Vyper), `transfer::public_transfer`,
   `coin::take`, `balance::split` (Move), `invoke`, lamport writes (Rust), and the equivalents in
   Sway/Cairo. View/pure definitions are excluded by their own keyword, not by a name list.
2. **The demanded capability.** Modifiers are read from the declaration window (first line to the
   line that opens the body): every token after the argument list that is not a language keyword
   or a pure lock/pause is a capability — including a project's own `onlyBridgeAdapter`. A body
   check (`require(msg.sender == owner())`, `has_role(...)`, `tx_context::sender(ctx) == ...`) is
   the fallback when no modifier exists. `msg.sender` comparisons are `identity`, and a `tx.origin`
   comparison is `guard-weak` because any contract can relay the call.
3. **Acquisition sites.** `transferOwnership` / `setOwner` / `changeAdmin` (owner),
   `grantRole` / `set<Role>` / `add<Role>` (role), capability-object construction (Move
   `AdminCap { .. }` transferred out), and public `initialize` / `init` (init window). A site is
   `open` only if it is a public entry, carries no goal guard, is not a test helper, and does not
   forward to a guarded callee.
4. **Forwarding.** A setter that only validates and then calls
   `IEmberVault(vault).setOperator(msg.sender, ...)` has no guard in its own body; the capability
   is enforced downstream. Matching a guarded callee by name closes it. Reading only the caller's
   body is how a forwarded capability looks free.
5. **Recursion.** The closure is followed up to depth 3 with a loop cut: `OperatorCap` is handed
   out by `add_operator`, which itself demands `&AdminCap`, which a public `init` hands to its
   first caller. One hop would call that closed; the resolver reports the chain.

## 4. Measured, not asserted

Three targets and one control, 2026-11-21:

| target | files / defs / value exits | unprivileged | open | init-window | closed | unknown |
|---|---|---|---|---|---|---|
| `targets/ember` (Solidity) | 21 / 1460 / 49 | 22 | 0 | 0 | 15 | 12 |
| `targets/nado-contracts` (Solidity) | 33 / 1150 / 37 | 15 | 0 | 0 | 9 | 13 |
| `targets/cetus-bounty` (Move) | 39 / 2322 / 101 | 50 (by-design) | 0 | 5 | 4 | 42 |
| `.tmp/priv-control` (control) | 1 / 12 / 4 | 1 | 1 | 1 | 0 | 1 |

Ember is the negative control for the closure: `bridgeMint` is guarded by `onlyBridgeAdapter`,
`EmberProtocolConfig.setVaultBridgeAdapter` forwards to `IEmberVault.setBridgeAdapter(msg.sender,
...)`, and the vault's setter is `onlyProtocolConfig onlyAdmin(caller)` — so the capability is
closed, and the tool says so instead of inventing an escalation.

The positive control proves the mechanism rather than the target: `Vault.sol` has an unguarded
`setBridge`, an unguarded `initialize`, `bridgeMint` under `onlyBridge`, `ownerMint` under
`onlyOwner`, and `withdrawTo` with no guard. Result: `capability-open src/Vault.sol:17 bridgeMint
-> src/Vault.sol:9 setBridge`, `capability-init-window src/Vault.sol:21 ownerMint ->
src/Vault.sol:13 initialize`, `unprivileged src/Vault.sol:25 withdrawTo`, `unknown
src/Vault.sol:40 _mint`. Guard the `setBridge` line and the same fixture reports closed.

## 5. Limits (enforced by the tool's own `unknown` bucket)

1. Depth 3, first-candidate traversal. A closure that needs a fourth hop, or a path that is not
   the first candidate found, is reported closed. The count of `unknown` and the note column are
   the honest measure of this.
2. Forwarding matches the callee by NAME, not by argument binding. A same-named guarded function
   that is not the one called closes the site incorrectly.
3. Init windows carry no band by construction: whether one is real depends on deployment (proxy
   uninitialised at a public address) — that is deployment evidence, never an inference.
4. Move `public(friend)` visibility and custom role helpers (`checked_package_version`,
   `check_pool_manager_role`) can land in `unknown` or `unprivileged`; read them.
5. `recipient` is a heuristic. `priority=candidate` is a filter for a human read, not a finding.
6. A guarded callee in another repo or package is invisible, so a closure can appear open when its
   real guard is out of scope. That is a scope statement, not a bug.

## 6. Where it sits in a round

- Before writing `actor=` in a row: run it on the target and cite
  `PRIVILEGE.tsv:<file>:<line>` with the verdict.
- Before banding a High/Critical whose trigger needs a role: the row must show
  `capability=capability-open` with the granting `file:line`, or the band is refused (rule 23:
  a precondition is not a finding; `severity_guard` refuses the claim until this evidence exists).
- A `capability-closed` row is `analysed` with `why=` naming the trusted role — a centralization
  note, never a converted row.
- A `capability-init-window` row becomes a claim only with deployment evidence; without it the row
  stays `blocked: ticket=deployment-evidence`.

Command:

```bash
python3 scripts/privilege_closure.py --root targets/ember --out audits/<run>/privilege
python3 scripts/privilege_closure.py --root targets/ember --out .tmp/p --site contracts/EmberETHVault.sol:1150
```

## 7. Provenance

- Venue text: Code4rena severity classifications (fetched 2026-11-21, URL above).
- Prior art that stops at "missing check": TRACE arXiv:2510.19254, CKG-LLM arXiv:2512.06846,
  centralization risk arXiv:2312.06510, SMACS arXiv:2003.07495.
- Local receipt: `plugins/selftest.mjs` exercises the tool (38 tools, 0 failures); control fixture
  results above; ember/nado/cetus runs above.
