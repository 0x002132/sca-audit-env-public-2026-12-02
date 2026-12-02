# PoC evidence — execution, output, and the Hardhat harness

The audit does not stop at the target code. The PoC output is evidence and is read line by line.

## Foundry (default)

- Run every Foundry PoC with `forge test -vvvv` by default. `-vv` (logs only) and `-vvv` (stack
  traces) do not show the execution trace and are not acceptable for a finding.
- Capture the raw output verbatim into `output.txt`. Only ANSI codes and compiler-warning blocks may
  be stripped (the generator does this); never rewrite, truncate, or hand-edit the trace.
- The trace must show the call path, the state writes, and the value movement the finding claims. A
  passing test whose trace does not show the claimed harm is not evidence.
- Record the exact executed command. `poc_review.execution.command` carries `-vvvv` and
  `poc_review.execution.log_ref` points at the raw log.
- Fuzz/invariant harnesses keep their own verbosity but still capture the full run log.

## Hardhat (first-class harness, same evidence bar)

Foundry is the default harness, not the only one. A Solidity PoC may be written against the target
repo's own Hardhat project when the repo ships Hardhat tests or when the claimed state needs its
deployment fixture (`hardhat-deploy`, typechain fixtures, mainnet fork). The evidence bar is
identical; only the way the trace is produced differs, because Hardhat has no `-vvvv`:

- record the exact command actually run (`npx hardhat test <file>` on the repo's pinned config, or
  the repo's own `npm test` script) in `poc_review.execution.command`, and set
  `poc_review.execution.harness` to `hardhat`;
- capture the raw log verbatim into `output.txt` — no rewriting, no truncation, no hand-edit; only
  ANSI codes and compiler-warning blocks may be stripped;
- the log must show the call path and the state/value movement the claim depends on, so the
  assertion is visible in the log and not only in the pass/fail line: enable the harness's own
  tracing (`console2.log` / `console.log`, `hardhat-tracer`, `--verbose`, or an emitted event per
  state change);
- the failing assertion is the claimed harm, not setup or a mock; a negative control passes without
  the defect and the harm disappears;
- `poc_review.execution.log_ref` points at the raw log, exactly as for a Foundry trace.

Other first-class harnesses use the same bar with their own verbosity: `cargo test` for Rust/Anchor
(`--nocapture`, plus the program-test logs), `sui move test` / `move test` for Move, `jest`/`vitest`
for TypeScript targets, `snforge test` for Cairo, `go test -v` for Go, and `pytest -vv` for Python.

## Runtime Config, Client-Flow & Recovery Parity (Mandatory)

- **Three-layer live parity:** matching live bytecode alone is insufficient. Pair live bytecode with (1) live deployed instance parameters/reserves and (2) live mainnet network runtime config (gas price, fee/storage schedules, compute/block limits, active protocol version). Never run gas-budget, OOG, or resource-limit PoCs on legacy or stale repository test configs (`*_LEGACY`, outdated simulator fee tables); verify `Δfee / Δgas` directly from the captured trace against live mainnet pricing.
- **Supported client-flow check:** before claiming honest users trigger a failure at a low attached gas/fee or edge input that passes an on-chain guard, verify the actual values attached by official SDKs/frontends and recent live mainnet transactions.
- **Cost-to-damage & in-contract recovery check:** measure caller capital cost vs actual third-party damage on live scale, and execute both user exit paths and existing in-contract admin parameter recovery (parameter retune, rebalance, retry) inside the harness before claiming a freeze requires a code upgrade or governance timelock.

## Defensive verification (unit, property & invariant controls)

When operating in strictly non-exploit defensive mode, replace weaponized drain payloads with
defensive unit, property, or invariant tests executed in isolated temporary copies (`targets/`
remains read-only): assert the exact broken invariant or guard asymmetry on a positive case, pair it
with a negative control showing `delta == 0` when the invariant/guard holds, and capture the raw
test runner log verbatim into `output.txt`.

Receipt: the 1inch duplicate ruling (2026-11-22, prior report `1inchSC-392`) was produced on a
Hardhat harness with `7 passing` against the pinned `token-plugins` 2.0.0 tree — the harness was
accepted as evidence, and the report closed on novelty, not on the harness.
