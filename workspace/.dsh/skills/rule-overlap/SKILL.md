---
name: rule-overlap
description: Hunt the ordering and overlap class — valid inputs that are legal, but delivered simultaneously, out of sequence, or not starting at 1. Builds an executable ordering matrix, classifies every row as as-designed / fail-closed / accepted-but-surprising, and only then decides whether any row carries a band. Use when a round has run out of single-call hypotheses, when a parser or batch sits in scope, or when the user asks for "rules that overlap".
status: active
language: any
---

# Rule overlap and ordering

A single call has no order. A batch, a parser, a nonce, a counter and a lock all do.
This class of defect is not "input is malformed"; every input here is **valid** and
the code accepts it. The question is what the code does when the same bytes arrive
in a different sequence, when two rules cover the same state, or when the sequence
starts at 3 instead of 1.

Three outcomes are possible for each row, and only the third can become a finding:

| class | meaning | can it be a finding? |
|---|---|---|
| as designed | accepted, state is what the caller asked for | no |
| fail closed | rejected, nothing changed | no — but quote the guard, it is a receipt |
| accepted, surprising | accepted, result differs from the naive reading of the API | **only if a value path is reachable** |

## Procedure

1. **Write the rules down per file, not per function.** For each in-scope file list:
   who must act, what state must already hold, and which other file's rule touches
   the same bytes or slot. A rule with no second rule touching it is a single-call
   hypothesis; send it back to the normal loop.
2. **Find the pairs.** The productive pairs are always one of:
   - one blob, two decoders (`length`-dispatched, selector-dispatched, versioned);
   - one state word, two writers (nonce, counter, allowance, lock, bitmap);
   - one batch, many stages (permit then pull, lock then call, approve then spend);
   - one parser, several consumers indexing the same payload.
3. **Build the matrix as a test file**, one test per row, named
   `test_order_<the ordering being varied>`. Vary the order, keep the content legal.
   A file that only varies content proves nothing about ordering.
4. **Assert state, not just the return value.** After each stage, read the storage
   the next stage depends on (allowance, nonce counter, lock, counter, bitmap).
   A revert with no state read is a weaker receipt than a revert plus "the counter
   is still 0".
5. **Classify every row and write it down** in `audits/<run>/ORDERING.md`: test
   name, ordering varied, observed result, class, and the `file:line` that decides
   it. A row without a decision is not a row.
6. **Apply the band test to the surprising rows only.** A row carries a band when:
   (a) the library itself moves value on the accepted ordering, (b) a listed
   consumer feeds caller-controlled data into a value path on that ordering, or
   (c) a wrong offset write redirects funds. Otherwise it is Informational at most,
   and it is stated as such.
7. **Record it in the run artifacts**: a `DISPOSITIONS.tsv` row per site with
   `attempt=` naming the ordering test, and an `ASSUMPTIONS.md` line per surprising
   rule in `<claim> (<path>:LINE) actor=<who> breaks-if=<observation>` form.

## What "not starting at 1" looks like in real code

| shape | what to vary | typical outcome |
|---|---|---|
| permit nonce | submit nonce 5 then 2 (bitmap) vs 1 before 0 (EIP-2612) | one family accepts any order, the other rejects — a **rule conflict** |
| counter base | `initAndAdd(base, delta)` on an empty slot vs a live one | base ignored when non-zero — the same call means two things |
| packed field with a `+1`/`-1` convention | leave the field at 0, or at its max | 0 expands to `type(uint256).max`; max wraps to 0 |
| index-based parse | read the entry at absolute offset 62 | parses exactly those bytes; no index exists to validate intent |
| batch stage | pull before permit, permit twice, lock then return without unlock | fail closed, or a guard held for the rest of the transaction |
| overlapping views | two slices over the same bytes | both readable; no partition requirement |

## Pitfalls that cost real time

- **Static vs dynamic struct ABI.** A struct of value types is encoded inline in
  the head; assuming an offset pointer produces a phantom "wrong slot" bug. Check
  the interface before trusting a hand-computed offset.
- **`bytes calldata` parameters.** Most of these libraries take `calldata`; a
  memory blob needs an external harness function, and `X.f()` may report
  "member not found" when the real error is the data location.
- **`expectRevert` binds to the next external frame.** Wrap the call in an external
  helper (`Ops.decrease`, `Ops.withdraw`) instead of calling a library directly.
- **Read state through the deployed address.** After `vm.etch(PERMIT2, code)`,
  `mock.calls()` reads the mock's own address, which is empty; call
  `Mock(CONSTANT_ADDRESS).calls()`.
- **`using Lib for T` needs the right location.** `bytes memory` does not bind to
  a `bytes calldata` extension; convert or move the test into a contract that
  receives calldata.
- **Address identity is not masked.** `SafeERC20` documents that dirty high bits
  are the caller's job; a token that reads them will revert. That is a caller
  contract, not a library defect — say so explicitly.
- **Transient state is keyed by `(address, slot)`**, survives the frame, and is
  cleared only at the end of the transaction. A leak is bounded by the transaction.

## Scope before band

A surprising row in a file the program does not list is a withdrawn claim, not a
finding. Keep two scope files (`IN-SCOPE.txt` read, `IN-SCOPE-PROGRAM.txt` report)
and run `scripts/scope_check.py <rows> --scope IN-SCOPE-PROGRAM.txt` before writing
anything. Receipt: `audits/solidity-utils-20261111/SCOPE-RULING.md` — a proven
defect in `SafeERC20.sol:375` was accepted as real and closed out of scope.

## Refusals

- Refuse a row that only asserts a revert. Add the state read.
- Refuse "accepted therefore vulnerable". Acceptance is not value movement.
- Refuse a matrix built from a mock that does not enforce the rule being varied
  (e.g. a Permit2 mock that ignores nonces proves nothing about nonces).
- State in the artifact what the matrix does **not** show; that section is what
  keeps a surprising row from being read as a finding.

## Workspace receipts

- `audits/solidity-utils-20261111/poc/test/Ordering.t.sol` — 19 rows over 14 files.
- `audits/solidity-utils-20261111/ORDERING.md` — the classified matrix.
- `audits/solidity-utils-20261111/ASSUMPTIONS.md` — lines 30-36 are the ordering
  claims, each with `actor=` and `breaks-if=`.


## Reportability (all targets)

Evidence gathered here proves execution; it does not make a finding payable.
Before any row becomes a submission, check `AGENTS.md` section "Reportability
gate": **exposure** (is the component deployed or SDK/backend-referenced, or does
it run only when its author deploys it?), **consent** (is the harmed party
someone other than the actor who signed or invoked the misconfigured input, and
does no doc name a supported alternative?), **novelty** (same root cause already
reported, or declared intentional?). Any failure: keep the evidence, mark the row
`analysed` with the failing gate named, do not file.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause. Deleting that sentence is a defect.
