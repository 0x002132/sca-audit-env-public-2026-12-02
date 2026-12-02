---
name: proxy-initialization
description: Use on any upgradeable or clone-based contract — test whether initialize() can be front-run, called twice, or skipped entirely, and whether the implementation storage is left uninitialised; prove it by taking a role or a balance in the proxy, not by a revert.
area: upgrade
language: solidity
status: draft
sources: ["36402", "49100", "64050", "docs/target-type-and-maps.md"]
---

# proxy-initialization

The initializer is an authorisation gate that only exists once. If it can be skipped,
repeated, or reached on the implementation directly, the actor becomes the admin.

## When this fires

- `initialize(`, `__init`, `reinitializer(`, `initializer` modifiers, or a factory
  that calls `clone` / `deployProxy`.
- The implementation contract is deployed and left uninitialised.
- A versioned proxy (`UUPSUpgradeable`, `ERC7201`) with `_authorizeUpgrade`.

## Mechanism

Two model disagreements produce every case:

1. **"Initialised" is stored in one place, the role is granted in another.** An
   implementation that writes `_initialized` only in the proxy leaves the
   implementation itself callable; whoever calls it first owns it, and if the proxy
   delegatecalls into it, that owner is the proxy's owner.
2. **The guard is evaluated on a different instance than the state it protects.**
   `initializer` counts on the proxy storage slot; a clone that shares the
   implementation's storage, or a proxy upgraded to a new implementation with a new
   initializer, resets the count to zero.

Third shape: the initializer is callable through the implementation constructor's
absence — no `_disableInitializers()` in the constructor.

## Procedure

1. Read the proxy pattern: transparent, UUPS, beacon, minimal clone, diamond.
2. Find every initializer and its guard; list the storage slot each guard writes.
3. Deploy or fork the pair (proxy + implementation) and call the initializer on the
   implementation address with an actor that is not the deployer.
4. Call the initializer twice on the proxy, then upgrade and call it again.
5. Assert the role or balance change on the proxy, not on the implementation.
6. Control: repeat on a build where the constructor calls `_disableInitializers()`
   and the delta must vanish.

## Detection in a new repo

`rg -n "initialize\(|initializer|reinitializer|_disableInitializers|_authorizeUpgrade"`

Then `code_map.py` for `PATHS.tsv` rows with `vis=public` and a name matching
`init|upgrade|set[A-Z]`, and `PURPOSE.tsv` to see whether the file is a proxy, an
implementation, or both.

## Proof

- The transaction that grants a role or moves a balance in the proxy.
- The storage slot read before and after (`cast storage <proxy> <slot>`).
- The negative control with `_disableInitializers()` in place.
- Gate: `forge test -vvvv` exit 0 plus `eval.py --rows` for the row.

## Refusals

- An uninitialised implementation with no delegatecall path and no value is a note.
- "The deployer calls initialize in the same transaction" is a deployment procedure;
  test it as a race only if a third party can land between the two calls.
- A `require(initialized)` on a function that no proxy reaches is not a gate.

## Sources

- Finding 36402 — upgrade initializer that never executes due to modifier misuse.
- Finding 49100 — chained initializers across parent contracts.
- Finding 64050 — initialisation surface in a protocol contract.
- `docs/target-type-and-maps.md` — upgrade mismatch row (V10, V22).

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause. Deleting that sentence is a defect.
