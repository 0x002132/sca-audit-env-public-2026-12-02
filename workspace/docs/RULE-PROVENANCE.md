# Rule provenance — a rule without a receipt is untested

A rule not in this table is a guess, and is labelled a guess where it is used.

| rule | status | receipt |
|---|---|---|
| closure needs `attempt=` and `defeat=` | tested | `eval.py --rows` on eval-05: 162 of 177 rows rejected, exit 1 |
| a stop must carry a receipt | tested | `stop_ledger.py add --reason blocked` without `--wait-on` exits 2 and writes nothing |
| the driver's stop is recorded, not remembered | tested | `loop_step` on `/tmp/opencode/loop-test/rounds/r1` wrote one `done` row carrying the gate message |
| a promise is a stop | tested (ledger), fast tick typechecked but not run | `add --reason promised` without `--note` exits 2; one recorded promise moved `share_with_receipt` 1.000 → 0.909 and listed it under `promised_not_done`; `HARNESS_PROMISE_MS` tick added, `tsc --noEmit` clean apart from the runtime-provided `@deepseek-ai/dsh-tools` import |
| sandbox must exclude prior findings | tested | 4 blind runs; none named a published mechanism from our files |
| unit = edge site, not function or subcell | testing | eval-06 on the 25 hook→vault sites |
| a fixture must be able to fail | partly tested | eval-04 `blocked_by` names 5 permissive doubles |
| novelty is a by-product of the boundary rule | untested | — |
| planted-bug canary | built 2026-11-23 | `gate_canary` on `audits/cetus-bounty-20261123`: `caught=10/10`, `escaped=0`, each refusal naming its own rule |
| severity = venue matrix | untested | no judged run since adoption |
| program scope list overrides the brief's asset list | tested | 2026-11-11 ruling: `SafeERC20.sol:375` accepted as a real defect, closed out of scope because the file is not in the program's 6; `scope_check.py --scope IN-SCOPE-PROGRAM.txt` is the mechanical form |
| a timestamp local must not cross vm.warp | tested | `scripts/warp_alias_check.py --check` exits 1 on 9 sites in 2 test files; the optimizer rematerialized `uint32(block.timestamp)` across a warp and the test measured the wrong window (receipt `audits/1inch-20261117/unit-U28-notes.md` S7) |
| a hypothesis is real code with a victim who is not the actor | tested 2026-11-23 | `blind_guard` 3f: controls in `.state/hyp-probe` gave `BLIND — 3 relapse(s)` for a fabricated surface, a self-victim and a privileged precondition, `PASS` for an any-user denial |
| the eyes are the index, not the search | tested 2026-11-23 | `blind_guard` 3g: ember before `ATLAS.json` → `BLIND` naming the missing index; after → `PASS` with `eyes: ATLAS.json, index.json` |
| an eval that attacks itself | tested 2026-11-23 | `gate_canary` grades every planted mutation against per-canary expected-rule regexes, so an unrelated coverage refusal counts `MISCAUGHT` and never `CAUGHT`; the `REVERT_ONLY` test in `judge()` runs unanchored and exempts a harm only when the same harm names a value movement (`VALUE_MOVED`), which is what makes "the call reverts" fail rule 23 |
| critical-only band is enforced | tested | `severity_guard` on a HIGH claim → `REFUSE band HIGH is not CRITICAL … a bounded loss is a PIECE`; on a CRITICAL claim with no `critical_shape` → `REFUSE no critical_shape`; with `critical_shape=window` and no `compose_with` → `REFUSE needs compose_with=`; the full claim → `ALLOW` (build `6741be65efdd`) |
| a claim states its deployment | tested | `severity_guard` refuses a CRITICAL/HIGH claim with no `deployment` field, and refuses `deployment=latent` at that band with the MEDIUM ceiling named (build `6d40142f6d26`; controls in `env/ENV-ASSESSMENT.md` Round 62) |
