# Research direction (current)

The environment finds what its classes can name. This page states the classes it names today, the
classes it does not, and the source each gap was learned from. A class here is a mechanical
predicate over the map, not a topic.

## What the environment names today

| class | predicate | consumer |
|---|---|---|
| window | a value verb moves money and no state write records it, then a call follows | `axiom_report` §4, `blind_guard` 3d |
| unbound recipient | an address parameter receives value or a credit and no `keccak256("<Type>(...)")` string names it | `axiom_report` §7/§7b, `blind_guard` 3e |
| persistence destination | an account is persisted from a parameter into a money table | `axiom_report` §8 |
| coupling | one state written by more than one function, counted across file boundaries | `axiom_report` §2 |
| lifecycle | a removal verb and an add verb write the same state | `axiom_report` §3 |
| assumption | a state is read and never written in scope | `axiom_report` §5 |

## What it does not name, and where that came from

**Validator divergence (web2.5 seam).** An off-chain service and an on-chain contract verify the
same signature with different rules: Go accepts `v` 0/1 and high-`s`, OpenZeppelin rejects both. Each
component is correct; the pair is exploitable. Source: Decurity, "A Web2.5 Vulnerability Story:
Between Backend and Onchain" (https://www.decurity.io/research/a-web2-5-vulnerability-story, fetched
2026-11-23). No gate in this workspace compares the off-chain verifier with the on-chain verifier.

**Revert as leak.** A service broadcasts a transaction carrying a secret or preimage before the
contract-side check that can reject it. The revert is public, so the secret becomes public: "a revert
is still a leak" (same source). No gate asks whether calldata contains a value whose purpose is to
stay hidden.

**Parallel cross-chain assumption.** The same source: two claims submitted in parallel, one fails,
the other already landed. Our `§8` sees a persisted account, not a pair of in-flight calls.

**Non-atomic drains.** "Not Every Drain Is Atomic" (https://rescue-window.decurity.io/) measures how
much a drain could have been stopped after the first transaction. It is the commercial form of the
drain that completes across several transactions, and the environment's own form is the window class.
window class; the missing piece here is amplification: one defect repeated N times, not one large
defect.

**Anchor constraint misreads.** "Auditing Solana Anchor constraints"
(https://www.decurity.io/research/auditing-solana-anchor-constraints) calls misreading account
constraints a recurring critical source. `axiom_report` §7b detects an `UncheckedAccount` identity but
does not enumerate the constraint types present (`has_one`, `seeds`, `constraint`, `owner`), so a
row cannot state the missing constraint kind.

## Direction

1. Add `axiom_report` §9 *validator divergence*: a file pair where an in-scope service verifies a
signature (`ecrecover`, `verifyMessage`, `verifyTypedData`, `Signature.from`, `secp256k1`) and a
contract verifies the same type, with the normalization each side applies printed. A row is owed per
pair.
2. Add `axiom_report` §10 *revert leak*: calldata assembled in scope that carries a field named
`secret|preimage|witness|sessionSig|nullifier` and a contract call that can revert on it.
3. Extend §7b to name the constraint types present on an `UncheckedAccount` neighbour, so a Rust row
states which constraint is missing rather than that a field is unchecked.
4. Measure amplification for the one converted window: the same defect on the next order, with the
rescue window in minutes, not the existence of a single drain.

Each item is a plugin change (`plugins/dsh-audit-guard`), verified through the module apply() with a
positive and a negative control, and recorded in `env/ENV-ASSESSMENT.md`. An external page supplies a
shape, never proof; the row still needs an executed trace.
