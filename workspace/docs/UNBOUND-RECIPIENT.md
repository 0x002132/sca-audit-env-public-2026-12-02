# The unbound-recipient formula (axiom_report section 7)

**Why this page exists.** Round 6-8 question from the operator: *why is critical-extreme not found with
all the methods?* The measured answer was not "nobody looked" — 46 of 188 relay rows name the
cross-component layer and 20 of them were executed. It was that no mechanism pointed at the *class*
that paid. This page is that mechanism, with its measured precision on two targets.

## 1. The class

A value transfer reaches an address that is chosen by the caller and is **not covered by anything the
victim signed**: no EIP-712 field, no digest, no typed-data string names it. The victim's value moves to
a recipient the triggering actor selected.

The filed relay HIGH (R-082, `RelayExecutor.sol:276-278`) is exactly this shape: `_runCalls` transfers
`HUB.balanceOf(address(this), tokenInId)` to `callResolver`, and `callResolver` is absent from
`_hashTypedDataV4` digest (`:364-386`). Any per-function review sees a normal transfer; the class only
appears when the *recipient identity* is compared with the *signed field set*.

## 2. The formula

For every mapped path row:

1. the `calls` cell contains a value verb (`transfer`, `transferFrom`, `safeTransfer`, `safeTransferFrom`);
2. the function body calls that verb with an **address-typed parameter** in the recipient position;
3. that parameter name appears in **no** `keccak256("<Type>(<fields>)")` string in the contract;
4. two refinements decide whether it is live:
   - **arrow 2, role nature**: the body guard is read (`if (msg.sender != X)`, `require(msg.sender == X)`,
     `hasRole`/`onlyRole`, `onlyOwner`, signature verification) and classified
     `any-user` / `named-caller` / `self-only` / `role:<NAME>` / `owner-privilege` / `off-chain-signer` /
     `internal(caller-inherits-guard)`;
   - **arrow 1, entry lock**: for an internal payer the caller is resolved from the same map
     (a row whose `calls` cell names this function), its own body is read for a guard, and the entry is
     classified the same way. An `any-user` entry is the live case.

Output per candidate: `pays <param>`, `guard=[...] role=<class>`, `entry=<caller>@file:line
entry-role=<class>`, and the test obligation (supply a third-party address and measure the recipient's
delta). Implemented in `plugins/dsh-audit-guard/index.js` (`axiom_report` section 7); no new script, no MCP.

## 3. Measured on relay (`audits/relay-blind-20261123`)

`VERDICT: ... plus 4 unbound value recipient(s) are the first test obligations`

| candidate | role (body) | entry | entry role | outcome |
|---|---|---|---|---|
| `contracts/RelayExecutor.sol:269 _runCalls` | internal | `execute@:144` | **any-user** | the filed HIGH R-082 (1000/1000 captured, control 10) |
| `contracts/call-resolvers/ResolverSandbox.sol:41 run` | `only OWNER` | self:external | owner-privilege | closed by source, row R-093 |
| `contracts/call-resolvers/PoolResolverBase.sol:469 _sweep` | internal | `_sweepRequestTokens` | internal | covered by R-049 (resolver role) |
| `contracts/routers/MulticallRouter.sol:146 _transfer` | internal | `sweep@:87` | named-caller | covered by R-048 (`sweep` is self-only) |

Precision on this run: **1 live candidate out of 4, and it is the band that paid**. Zero false claims.

## 4. Measured on 1inch (`maps/1inch-lop`) — genericity

`value-verb rows=6 unbound-recipient candidates=4`: `ERC1155Proxy.sol:22`, `ERC721Proxy.sol:23`,
`ERC721ProxySafe.sol:23` (all pay `from`, which is `msg.sender` in those proxies) and
`NativeOrderFactory.sol:68 rescueFunds(address token, address to, uint256 amount)` — `external onlyOwner`,
so owner-privilege, closed by the same read. Same formula, different language surface, zero live
candidates on a target we already closed as all-informative.

## 5. Limits (measured, not asserted)

- The map's `guards` cell carries **modifiers only**; inline guards are invisible to it. Both refinements
  therefore read the source body. That is also why the first version reported `guard=[none mapped]` for
  `ResolverSandbox.run`, which does have a guard — the correction is in the tool, not in the row.
- The entry resolution is **one hop**. A payer reached through two internal frames is reported by its
  nearest mapped caller, which may itself be internal; `entry-role=internal` means "keep going", not
  "closed".
- The formula names a **test obligation**, never a finding. A candidate becomes a row only after its
  entry is reached by an actor with no role and the recipient's delta is measured against a control.
- It cannot see a recipient chosen by an off-chain service whose source is out of scope (relay's oracle
  credit path is such a case: `scope:oracle-side`).
