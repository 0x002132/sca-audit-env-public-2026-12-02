# Harness matrix

Every language needs its own runner. A property written for Foundry will not run on
a Move package, and `sui move test` has no built-in fuzzer — the grid loop is the
substitute. This directory holds the templates and a working proof per language.

| source language | runner | property shape | proof in this repo |
|---|---|---|---|
| Solidity | `forge test` (built-in fuzz + invariant) | `invariant_*` / `function testFuzz_*` | `harnesses/templates/foundry/` |
| Solidity | `tools/bin/echidna` | `echidna_*` returning bool | `harnesses/smoke/EchidnaSmoke.sol` (ran, found the failure) |
| Solidity | `tools/bin/medusa` | `echidna_*` compatible | installed, config template below |
| Move (Sui) | `sui move test` | `#[test]` + grid loops, `#[expected_failure]` as control | `harnesses/proof/move_grid` (3/3 pass) |
| Rust | `cargo test` + proptest | `proptest!` with ranges | `harnesses/proof/rust_grid` (2048 cases pass) |
| Go | `go test` | `testing/quick` or `rapid` | `harnesses/proof/go_grid` (ok) |

## What each one proves

- A green suite says the tests that exist pass. Nothing more.
- A grid test says "no violation in this grid"; the axes and bounds must be written
  in the report, or the result is not reproducible.
- A fuzzer that finds nothing is a bounded negative: campaign length, seed, corpus
  and dictionary are part of the claim.
- A fuzzer that finds something is a candidate until the failing call sequence is
  replayed deterministically and a negative control shows the harm vanishing with
  the defect removed.

## Move: why a grid, not a fuzzer

`sui move test` runs `#[test]` functions; there is no input generator. The harness is
therefore a loop over the axes a fuzzer would sample (bin step, deposit size, skew,
direction), plus one `#[expected_failure]` test that proves the property can fail.
That second test is the negative control: without it, a passing grid proves only that
the loop ran.

## Running the proof

```bash
sui move test                     # harnesses/proof/move_grid → 3/3 pass
tools/bin/echidna harnesses/smoke/EchidnaSmoke.sol --contract EchidnaSmoke --test-mode property
bash scripts/harness_doctor.sh    # capability matrix for this host
```
