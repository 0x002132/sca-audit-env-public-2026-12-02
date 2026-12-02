---
name: foundry
description: Run and judge Foundry tests for an audit target — build, execute a two-actor timeline at -vvvv, capture the trace verbatim, prove the failing assertion is the claimed harm, and pass the negative control. Use when a claim needs execution evidence, when a PoC must be written or repaired, or when fuzz/invariant work must be bounded. Not for reading Solidity; that is the map's job.
status: active
language: solidity
---

# Foundry execution — the only step that turns a claim into a finding

A hypothesis becomes a finding when a test fails for the reason the claim names,
and the trace shows it. Nothing else does.

## Before the first line

1. `foundry.toml` in the target, not in `poc/`. Read `src`, `test`, `remappings`,
   `solc`, `evm_version`, `fs_permissions`, and any `[rpc_endpoints]`.
2. The commit is pinned: `git -C <target> rev-parse HEAD` and record it.
3. The claim is one sentence with an actor, an action and a value moved. If the
   sentence needs "could" or "might", it is not ready to test.
4. Which timeline uses it: attacker before victim, attacker after victim, or two
   attackers. A single-actor test proves a function runs, not that it is wrong.

## The run

```bash
cd <target> && forge build
forge test --match-test <name> -vvvv 2>&1 | tee poc/output.txt
```

`-vvvv` is the minimum for a finding: `-vv` shows logs only, `-vvv` shows stack
traces, and neither shows the call path, the state writes and the value movement
that the claim rests on. Capture stdout and stderr together, then strip only ANSI
codes and compiler-warning blocks. Never rewrite or truncate the trace.

Fork work adds `--fork-url` and pins the block: `--fork-block-number <n>`. An
unpinned fork makes the finding unreproducible next week.

Fuzz and invariant runs keep their own verbosity and their own full log:

```bash
forge test --match-contract <Invariant> --fuzz-runs 5000 -vv
forge test --match-contract <Invariant> --invariant-runs 256 --invariant-depth 64
```

## What the trace must show

- the call path from the entry point to the defect, with the actor's address;
- the state write or transfer the claim names (`emit`, `Transfer`, `SSTORE`);
- the assertion that fails, and it must be the harm, not setup, not a mock.

If the assertion is `assertEq(balanceBefore, balanceAfter)` after an attacker
call, the harm is missing. Assert the victim's loss or the invariant break.

## The negative control

The same test with the defect absent — guard enabled, patched copy, or the
pre-condition not built — must pass. A test that fails under both conditions
proves nothing about the defect. Put the control beside the PoC, not in the same
run log, and record both outputs.

## Style gate

`poc_lint` is the local judge: no internal tags in code or filename, single `//`
comments only, no `///`, at most five comment lines, imports from the audited
source at depth ≤ 3. Run it before asking anyone to read the PoC, and keep the
lint output with the PoC.

## Failure modes worth naming in the report

- assertion passes because the mock, not the contract, was exercised;
- the trace shows a revert that the test catches, so nothing moved;
- the fork block moved and the pool state changed underneath the test;
- the test reads a stale cached value that the contract never stores;
- the invariant is wider than the protocol (e.g. "total supply is constant" on a
  mintable token) and therefore cannot fail.

## Outputs per claim

`poc/<Claim>.t.sol`, `poc/output.txt` (verbatim `-vvvv`), the negative control and
its log, `poc_lint` result, and one line in `POC-REGISTRY.tsv` with commit, test
name, and the trace line that carries the harm.

A claim without all of these is `prose`, and the round gate fails it. That is the
intended outcome, not an obstacle to route around.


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
