---
name: eoa-boundary
description: 'Use when auditing solidity code for EOA boundary assumptions: tx.origin standing in for authorization, msg.sender == tx.origin as an EOA-only gate, code.length / extcodesize / isContract as a contract gate, an EOA holding admin or owner authority, EIP-7702 delegation, ERC-4337 account validation. Triggers: "eoa", "tx.origin", "extcodesize|code.length|isContract|onlyEOA|noContract", "7702", "4337|validateUserOp".'
language: solidity
area: auth
status: draft
sources: ["2185", "8021", "9023", "12066", "18506", "19690", "21327", "21446"]
---

# eoa-boundary

An account's kind is not a security property. `tx.origin`, `code.length` and the
EOA/contract split are proxies for beliefs the code never states, and EIP-7702
turns every one of those proxies into a moving target.

## When this fires

- `tx.origin` appears in a condition that decides who may act.
- `msg.sender == tx.origin` is used as an "only a person" gate.
- `code.length`, `extcodesize`, `isContract`, `hasCode`, `onlyEOA`, `noContract`
  decide whether an address may call.
- A single key holds owner, admin, timelock or fee authority.
- `0xef0100`, `authorization_list`, `validateUserOp` or `EntryPoint` appear: the
  target runs account abstraction, and the EOA/contract boundary is now dynamic.

## Mechanism

Six wrong beliefs, one per family. Each is a state the code trusts and the EVM does
not guarantee.

| id | belief | why the belief is false |
|---|---|---|
| EOA-1 | the originator of the transaction is the caller to trust | every contract between them is a proxy the attacker supplies |
| EOA-2 | `msg.sender == tx.origin` holds only at the top frame | a delegated EOA calls repeatedly inside one transaction |
| EOA-3 | an account with no code cannot run code | `extcodesize` is 0 inside a constructor, and 23 for a 7702 delegation indicator |
| EOA-4 | one key is a sufficient authority root | there is no timelock, no multisig and no recovery path |
| EOA-5 | an EOA cannot act with contract semantics | after delegation the account has code and storage |
| EOA-6 | the EntryPoint validates the user | the account implementation defines its own signature scheme; the protocol defines none |

## Procedure

1. **Name the asset and its owner.** Funds, shares, role, nonce. No other-actor
   delta: park the row.
2. **Name the invariant the guard is supposed to enforce**, not the guard. "Only
   the owner may move funds" is the invariant; `tx.origin == owner` is one attempt
   at it.
3. **Build the state that breaks the invariant** and name the permissionless step
   that reaches it. A step that needs the victim to sign the attacker's calldata is
   EOA-1 phishing, and phishing alone is MEDIUM.
4. **Remove the wrong belief** and show the harm disappears in the same harness,
   same accounts, same block.

For EIP-7702, add these six checks before inventing a variant:

- **Delegate takeover** — the signature must cover `nonce`, `value`, `gas`, `target`
  and `calldata`; less lets a sponsor pick the effect.
- **Front-run initialization** — no initcode, so setup is not atomic; the delegate
  must recover the EOA's signature over setup calldata with `ecrecover`.
- **Storage collision** — two delegates writing one slot overwrite each other;
  ERC-7201 namespaced roots are the check.
- **`EXTCODESIZE` returns 23** for `0xef0100 || address`, while `CODESIZE` returns
  the size at the target.
- **`tx.origin` invariants break** — balance, nonce and top-frame equality all stop
  holding once an account delegates.
- **Relayer griefing** — the authorized account invalidates its authorization or
  sweeps the asset and the sponsor pays the gas.

For ERC-4337 the trust graph is account to EntryPoint to bundler to paymaster to
aggregator. Audit `validateUserOp` for replay (chain id, EntryPoint, nonce, expiry)
and for a signature that binds no caller; a paymaster that sponsors any `userOp` is
an open gas account.

## Detection in a new repo

| what | pattern |
|---|---|
| EOA-1 | `tx\.origin` |
| EOA-2 | `msg\.sender\s*==\s*tx\.origin|tx\.origin\s*==\s*msg\.sender` |
| EOA-3 | `\.code\.length|extcodesize|isContract|is_contract|hasCode|onlyEOA|noContract` |
| EOA-4 | `owner\s*=\s*msg\.sender|DEFAULT_ADMIN|timelock` beside a single-address setter |
| EOA-5 | `0xef0100|authorization_list|SET_CODE_TX_TYPE` |
| EOA-6 | `validateUserOp|EntryPoint|handleOps|paymaster|aggregator` |

## Proof

- the public entry point that reaches the site, or `scripts/reach.py <map> <fn>`
  printing the public path
- the account state that makes the belief false: code length, delegation
  indicator, authority address, with `file:line`
- the value or authority delta owned by another actor, in a numeraire
- the negative control: correct check in place, same test, harm gone

## Refusals

- A `tx.origin` in a `view` function, a `code.length` check in a health monitor, or
  an EOA owner behind a 48-hour timelock has no other-actor delta: park it.
- A revert, a failed assertion or a blocked sequence is a precondition, not a
  finding. The harm must survive every documented, permissioned next step.
- A guard on the line after the write is not an attempt.
- A check that runs only after the external call is not a gate.
- If the only victim signed the parameter that creates the state, the row is a
  configuration requirement.

## Sources

- Finding 2185 — `tx.origin` in RocketStorage authentication, Trail of Bits, HIGH.
- Finding 8021 — `isContract` whitelist bypassed through a constructor, HIGH.
- Finding 9023 — EIP-7702 order-dependent delegated-status mismatch, HIGH.
- Findings 12066, 18506, 19690 — `noContract` / `isContract` gates failing.
- Findings 21327, 21446 — 7702 reentrancy and `tx.origin` phishing.
- Full row list with mechanism tags: `CORPUS.tsv` beside this file (66 rows: 8 HIGH,
  19 MEDIUM, 37 LOW, 2 INSIGHT, 0 CRITICAL).

## Gate

A claim from this skill is reportable only after `eval.py --rows` accepts the row
(`mechanism=` set, `attempt=` and `defeat=` present for a refutation) and the
reportability gate for exposure, consent and novelty passes. The procedure above is
this skill's own filter, not a substitute for that gate: a site that fails step 1 or
step 2 is parked in `CLAIMS.parked.tsv`, never written as a critical finding.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause.
