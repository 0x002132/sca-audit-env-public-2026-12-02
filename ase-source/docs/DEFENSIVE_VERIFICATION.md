# PoC-Free Defensive Verification Methodology (F7)

**Status:** Active Standard (Milestone M2 — Feature F7)  
**Scope:** Polyglot Defensive Verification across Solidity, Move (Aptos & Sui), Rust (NEAR/Anchor), Cairo (Starknet), FunC (TON), TypeScript/JS, Go, Vyper, and Python  
**Aligned Rules & Contracts:**
- `/root/SMART_CONTRACT_AUDIT/AGENTS.md` (evidence & negative-control discipline, Hard Rules 2–3, 6, 23)
- `/root/SMART_CONTRACT_AUDIT/docs/REPORTABILITY.md` (7 reportability gates)
- `/root/SMART_CONTRACT_AUDIT/docs/privilege-closure.md` (capability closure & guard forwarding)
- `/root/.gemini/config/plugins/sca-audit/skills/sca-eyes-and-gates/SKILL.md:25-65` (4-Link Proof, Anti-Inflation Calibration, PoC-free defensive source-audit mode)
- `/root/.gemini/config/plugins/sca-audit/rules/AGENTS.md` (6 thinking questions & 9-point Epistemic Discipline)
- `PROJECT.md § Interface Contracts` (`bin/ase --json` CLI contract)

---

## 1. Purpose & Strictly Defensive Boundary

Traditional smart-contract verification treats a live exploit transaction (`poc.sol`, `poc.ts`, mainnet-fork drain) as the only non-reading proof (`AGENTS.md:45-53`). However, in **defensive source-audit mode** (`sca-eyes-and-gates/SKILL.md:65`), generating functional exploit code, raw transaction calldata, or asset-draining harnesses is prohibited.

**F7 replaces weaponized exploit execution with a 5-pillar formal static + bounded-SMT verification protocol** powered by the All-Seeing Eyes (`bin/ase`) Holographic Semantic Graph & Cross-VM Lens. It satisfies the same evidentiary bar—reachability, negative control (`control_delta == 0`), downstream consumer harm, recovery-path falsification, and concrete mathematical state deltas—with **zero weaponized payloads**.

### 1.1 Defensive Allowlist vs. Weaponization Denylist

| Category | Strictly Allowed (Defensive) | Strictly Forbidden (Weaponized / Unsafe) |
|---|---|---|
| **Code & Graph Inspection** | Read-only `bin/ase` queries (`slice`, `callgraph`, `stateflow`, `storage`, `seams`, `recovery`, `stats`) via `subprocess.run(..., shell=False)` | Direct file reads inside `targets/` or `aurora-audit/` from `defensive/*.py`; `sqlite3` CLI invocations (`hard-rules:3`); `shell=True` |
| **Control & State Modeling** | Bounded `z3-solver` abstract state-transition proofs returning symbolic `Int`/`Bool`/`BitVec` witnesses; optional isolated `solc-0.8.30` Z3 BMC/CHC `assert` SMTChecker (`compiler_smt`); sibling-function diffing | ABI-encoded exploit calldata (`0x...` `>=72` hex chars, `abi.encodeWithSelector`/`encodeCall`, `encodeFunctionData`, `abi.encodePacked` + `bytes4(keccak256(...))`, `bytes.fromhex`), transaction signing, private keys/mnemonics, RPC fork drains, Solidity `import` / `assembly` / `.call` / `.delegatecall` / `.staticcall` / `selfdestruct` / `tx.origin` |
| **Harness & Execution** | Offline JSON fixture verification; structural invariant sweeps (`check_invariants.py`); non-weaponized unit/property assertions | `vm.(startBroadcast\|broadcast\|createSelectFork\|rollFork\|ffi\|prank\|deal\|etch\|store\|roll\|warp)`, `hevm.*`, `eth_sendRawTransaction`, `forge script --broadcast`, `anvil --fork-url`, `eval()`, `exec()`, `getattr(..., 'eval')`, `shell=True`/`shell=1` |
| **Target Repositories** | Zero edits; `bin/ase index` reads via `--roots-file` into an isolated DB inside `all-seeing-eyes/` | Modifying any file in `targets/`, `aurora-audit/`, `SMART_CONTRACT_AUDIT/scripts/`, or `plugins/sca-audit/{rules,skills}` |

All declarative claim specs (`defensive/claims/*.json`) and runtime arguments pass through `defensive/safety.py` before any analysis runs.

---

## 2. Epistemic Calibration & Verdict Semantics

Every verification run emits one of three machine-readable verdicts, accompanied by explicit `falsification_reasons[]` and mandatory `limitations[]` (`Epistemic Discipline` #6 & #9):

### 2.1 Verdict Definitions

1. **`PASS`** *(Claim Confirmed)*  
   All applicable pillars succeed:
   - **Pillar 1 (Semantic Slicing):** A connected causal path exists from entrypoint through guards/seams to the target state sink or mismatch with verbatim `file:line` anchors.
   - **Pillar 2 (Negative Control):** Either the target lacks a guard/update enforced by a sibling/honest control, OR bounded Z3 proves `!invariant` is `SAT` on the target transition and `UNSAT` on the control transition (`capability_delta > 0`), OR a concrete storage/cross-VM structural violation is present.
   - **Pillar 3 (Caller / Consumer):** An unprivileged actor (`trust_role == "none"`, `victim != mover`) can reach the defect with upstream signature/hash guards preserved, AND at least one in-scope downstream consumer or cross-VM seam translates it into third-party impact.
   - **Pillar 4 (Recovery Paths):** For freeze/lockout claims (`claims_permanent_freeze == true`), **zero** state-independent recovery/remover paths exist.
   - **Pillar 5 (Defensive Invariants):** Structural sweep (`stateflow`, `storage`, `seams`) or bounded SMT model confirms the invariant violation.

2. **`FALSIFIED`** *(Claim Disproven / Positive Control Holds)*  
   At least one falsifying gate triggers:
   - **Privilege Closure (`capability-closed`):** All callers are `private`/`internal`, M1 `PropagateAuthGuards` marks the target or all reaching entrypoints `is_unprivileged_callable == false` / `unprivileged_reachable == false`, or every public entrypoint enforces a trusted role guard (`onlyAdmin`, `onlyOwner`, `onlyProtocolConfig`, `onlyBridgeAdapter`, `Role::DAO`) or Move capability-reference parameter (`&AdminCap`, `&mut OwnerCap`, `*Capability`, without blocking ordinary Move data objects such as `&mut Pool`, `&Storage`, `&Clock`, `&TxContext`).
   - **Downstream Guard Forwarding:** A callee along the execution path enforces the expected guard (`privilege-closure.md:74-77`).
   - **Zero Capability Delta:** Honest/sibling control produces the identical reachable state (`control_sat == "SAT"` alongside `target_sat == "SAT"`), or Z3 proves the invariant holds on the target transition (`target_sat == "UNSAT"`).
   - **Trust / Self-Harm Exclusion (`Epistemic Discipline` #3):** Triggering requires a trusted role to deviate (`trust_role != "none"`), `victim_ne_mover == false` (self-harm), or upstream signature/hash checks fail (`upstream_guard_preserved == false`).
   - **Zero Downstream Consumer (`Epistemic Discipline` #2):** No in-scope consumer or cross-VM seam consumes the affected state.
   - **Independent Escape Hatch (`AGENTS.md` Rule 23):** For freeze claims, at least one accessible recovery path (`withdraw`, `cancel`, `refund`, `unpause`, `set_pause_flags`, `upgrade`) executes independently of the corrupted state variable(s).

3. **`INCONCLUSIVE`** *(Insufficient Static Certainty)*  
   Emitted conservatively whenever any required pillar cannot determine truth without guessing:
   - Target symbol is missing from the `bin/ase` index or `files_indexed == 0`.
   - Critical causal hops contain `unresolved_edges > 0` (e.g., unresolvable dynamic dispatch, `delegatecall`, or dynamic CPI target) or truncated slices without sufficient evidence.
   - Off-chain / live deployment configuration (`unknown:`) is required and absent from static evidence.
   - Bounded Z3 solver returns `UNKNOWN` (timeout or non-linear arithmetic limit).

### 2.2 Mandatory `limitations[]` & `gaps:`
Because static slicing and bounded SMT cannot observe live on-chain storage, RPC state, mempool ordering, or runtime oracle keys (`Epistemic Discipline` #6 & #9), every report MUST emit non-empty `limitations[]` detailing:
- Static-only posture (`SKILL.md:65`),
- Any missing/adapted fields tracked by `ase_client.py` (`missing_fields`),
- Unresolved dynamic edges or truncated slices,
- SMT solver bounds (`timeout_ms`) or fallback status.

---

## 3. The 5 Pillars & Exact Mapping to `bin/ase --json`

| Pillar | Security Question | `bin/ase --json` Queries Consumed | Decision Rules (`PASS` / `FALSIFIED` / `INCONCLUSIVE`) |
|---|---|---|---|
| **1. Semantic Slicing** | Does a complete causal path connect entrypoint, guards, seams, and target sink with verbatim `file:line` citations? | `ase query slice --symbol <S> --depth N --budget-lines M --json`<br>`ase query callgraph --symbol <S> --direction both --depth N --json`<br>`ase query seams --repo <R> --json` | **PASS**: Symbol resolves and connected causal path reaches state writes, guards, or target-scoped cross-VM seams (budget `omitted_items` logged in `limitations[]`).<br>**FALSIFIED**: Complete non-truncated slice proves claimed state sink is never mutated/touched.<br>**INCONCLUSIVE**: Symbol absent, DB empty, or critical hop cut by `unresolved_edges > 0`. |
| **2. Negative-Control Checks** | Does the target permit a state/capability delta absent in an honest or guarded sibling control? | `ase query slice --symbol <S>` vs `ase query slice --symbol <Sibling>`<br>`ase query stateflow --state <Var> --repo <R> --json`<br>`ase query callgraph --symbol <S> --direction callees --json`<br>(+ bounded `z3-solver` / `solc-0.8.30` BMC/CHC) | **PASS**: Target lacks guard/update enforced on sibling OR Z3 / `solc` SMTChecker yields `target_sat == SAT` & `control_sat == UNSAT` (or structural skew/collision/target-scoped mismatch).<br>**FALSIFIED**: Target or callee already enforces all expected guards; SMT yields `target_sat == UNSAT`; or `control_sat == SAT` (zero delta).<br>**INCONCLUSIVE**: Sibling unresolved and no SMT/stateflow evidence, or SMT returns `UNKNOWN`. |
| **3. Caller / Consumer Graphs** | Can an unprivileged actor reach `<S>` (`Link 1–2`) AND does an in-scope consumer/seam convert it to third-party harm (`Link 3–4`)? | `ase query callgraph --symbol <S> --direction both --depth N --repo <R> --json`<br>`ase query seams --repo <R> --json`<br>`ase query stateflow --state <Var> --repo <R> --json` | **PASS**: Target resolves with unprivileged entrypoint (or explicit `public`/`external`/NEAR trait entrypoint), `trust_role == "none"`, `victim_ne_mover == true`, `upstream_guard_preserved == true`, and `>= 1` target-scoped consumer, seam, or state reader exists.<br>**FALSIFIED**: `capability-closed` (internal-only or trusted role gates all callers), `trust_role != "none"`, `victim_ne_mover == false`, upstream guard rejects input, or `0` target-scoped consumers.<br>**INCONCLUSIVE**: Target unresolved, zero resolved public entrypoints without explicit `public`/`external` visibility, or cut by unresolved callers. |
| **4. Recovery-Path Enumeration** | For freeze/lockout claims, does any state-independent escape hatch restore the asset/state? | `ase query recovery --symbol <S> --repo <R> --json`<br>`ase query stateflow --state <CorruptedVar> --repo <R> --json` | **NOT_APPLICABLE**: Non-freeze claim (`claims_permanent_freeze == false`; recovery paths still logged in `details`).<br>**PASS**: Freeze claim with `0` state-independent recovery paths.<br>**FALSIFIED**: At least one accessible recovery/remover path operates independently of `<CorruptedVar>`.<br>**INCONCLUSIVE**: Freeze claim with missing recovery metadata. |
| **5. Defensive Unit / Property / Invariant Checks** | Does an accounting, auth-matrix, cross-VM schema, or storage-layout invariant fail structurally or in a bounded SMT model? | `ase query storage --contract <C> --repo <R> --json`<br>`ase query stateflow --repo <R> --json`<br>`ase query seams --repo <R> --json`<br>`ase stats --json`<br>(+ bounded `z3-solver` / `solc-0.8.30` BMC/CHC) | **PASS**: Structural violation on target (`coupled_writer_skew`, `storage_collision`, target-scoped `cross_vm_mismatch`, or target-matched production `unguarded_paths`) OR SMT `target_sat == SAT`.<br>**FALSIFIED**: Target resolved with clean structural checks and SMT `target_sat == UNSAT`.<br>**INCONCLUSIVE**: SMT returns `UNKNOWN`, target unresolved, or required structural data missing. |

---

## 4. 4-Link Proof Mapping & Anti-Inflation Calibration

Every `verify_claim.py` report explicitly emits `four_link_summary`, mapping `sca-eyes-and-gates/SKILL.md:31-35` to automated verification outputs:

1. **`link1_upstream_entry`** *(Upstream Entrypoint Order)*: Pillar 1 confirms a connected slice from an entrypoint AND `links.upstream_guard_preserved == true` (hashes/attestations/signatures still validate on mutated inputs).
2. **`link2_unprivileged`** *(Unprivileged Attacker Control & Trust Split)*: Pillar 3 confirms `trust_role == "none"`, `attacker_nature` is unprivileged, and callers are not `capability-closed` by trusted-role modifiers.
3. **`link3_consumer`** *(Downstream Sink & Consumer)*: Pillar 3 confirms `>= 1` in-scope downstream consumer (`links.downstream_consumers`, `seams`, or `stateflow` readers) and `victim_ne_mover == true`.
4. **`link4_delta_vs_control`** *(Concrete Delta vs. Honest Control)*: Pillar 2 confirms non-zero capability delta (`target_sat == SAT` with `control_sat == UNSAT`, or verified guard/coupled-writer/cross-VM divergence against sibling).

### Anti-Inflation Calibration (`SKILL.md:45-50`)
- **Capability Delta:** Identical reachable state on control (`control_sat == SAT` with `target_sat == SAT`) forces `FALSIFIED`.
- **Concrete In-Scope Consumer:** `0` downstream consumers forces `FALSIFIED`.
- **Power-Dominance & Self-Harm:** `trust_role != "none"` or `victim_ne_mover == false` forces `FALSIFIED`.
- **Upper-Bound Loss:** Claims record bounded impact (e.g., `<= 1000` normalized dust units in Claim 7) in `notes` / `severity_hint`, never conflating isolated dust buffers with total protocol TVL.
- **Exhaustive Escape-Hatch Check:** Pillar 4 enumerates all recovery paths before allowing any `permanent_freeze` claim to pass.

---

## 5. Repo-Wide Structural & Semantic Sweeps (`defensive/check_invariants.py`)

Before or alongside individual claim verification, `check_invariants.py` performs 5 automated defensive sweeps across an indexed `bin/ase` database (or offline fixture):

1. **`coupled-writers`**: Identifies multi-variable peer accounting skew in `stateflow`—both explicit fixture `coupled_with` / `missing_coupled_writes` / `skew_against` metadata and live co-mutated state pairs scoped by `(repo, container)`—without duplicating single-variable guard parity checked by `sibling-parity`.
2. **`sibling-parity`**: Groups production writers mutating the same state variable scoped by `(repo, container, state_name)` (filtering test/handler/mock/fixture/E2E contracts, `/test/` transition paths, self-peer FQN collisions, and read-only clock/getter names such as `clock.timestamp_ms`, `block.timestamp`, `get_*`) and flags siblings missing auth, role, balance, or reentrancy guards enforced by peers.
3. **`recovery-independence`**: Cross-references lock/pause/freeze states in `stateflow` against `recovery` paths; flags lock states with zero accessible removers or where every remover depends on the corrupted/locked variable.
4. **`storage-collision`**: Inspects `storage` layouts for overlapping EVM slot/byte offsets across C3 inheritance chains, shadowed variables, or proxy layout mismatches, keyed by `(contract_symbol_id or contract, repo, file, language, storage_namespace)` and excluding test contracts.
5. **`cross-vm-seams`**: Inspects `seams` for cross-VM / cross-repo producer-consumer mismatches (parameter count, bit-width/type, endianness/decimal scaling, missing replay/refund guards across Move/Rust/Cairo/FunC/Solidity/TS).

---

## 5.1 Bounded SMT Backends (`z3_ast` and Optional `solc-0.8.30` SMTChecker)

`defensive/smt_verifier.py` supports two complementary, non-weaponized formal verification backends:

1. **AST-Compiled `z3-solver` (`abstract_model`)**:
   - Parses mathematical transition constraints (`preconditions`, `target_transition`, `control_transition`, `invariant`) via `ast.parse(..., mode="eval")` over a strictly whitelisted AST subset (`Int`, `Bool`, `Real`, `BitVec(W)`). Zero `eval()`/`exec()` calls.
   - Safe integer division/modulo semantics and `Z3Exception`/`ZeroDivisionError`/`ValueError` handling convert malformed formulas cleanly into `UNKNOWN` rather than crashing.
2. **Compiler-Backed `solc-0.8.30` Z3 BMC/CHC SMTChecker (`compiler_smt`)**:
   - Optional `compiler_smt` object on `abstract_model` or top-level `ClaimSpec` (`engine`: `"bmc"` | `"chc"` | `"auto"`, `timeout_ms`: `1..30000`, `target_source`, optional `control_source`, `solc_bin` defaulting to `/root/.svm/0.8.30/solc-0.8.30`).
   - `defensive/safety.py` (`validate_compiler_smt_source` and `validate_solc_command`) enforces that snippets are self-contained defensive Solidity `assert(...)` checks with zero `import` statements, zero inline `assembly`, zero `.call` / `.delegatecall` / `.staticcall` / `selfdestruct` / `tx.origin`, zero cheatcodes/calldata, and zero `targets/`/`aurora-audit/` path references.
   - **Loop Soundness Guard (BMC vs. CHC):** `solc-0.8.30`'s BMC engine defaults to a 1-iteration loop bound and can emit `"Assertion violation check is safe"` on buggy multi-iteration loops (`for`/`while`/`do`). Therefore `smt_verifier.py` strips comments/strings, detects loop constructs (`\b(?:for|while)\s*\(|\bdo\s*\{`), automatically escalates `bmc`/`auto` snippets containing loops to `chc` (recording `solc_smtchecker_chc` in `SmtResult.backend`), and refuses to map any BMC `"proved safe"` output on loop-bearing code to `UNSAT` (conservatively returning `UNKNOWN` instead).
   - Executes `solc-0.8.30 --model-checker-engine <bmc|chc> --model-checker-solvers z3 --model-checker-targets assert --model-checker-timeout <ms> --model-checker-show-proved-safe --model-checker-show-unproved` in an isolated `tempfile.TemporaryDirectory()`, pairing `target_source` (`SAT` on `Assertion violation happens here` + parsed `Counterexample` witness) against `control_source` (`UNSAT` on `proved safe`).
   - Gracefully falls back to `SKIPPED` (`available=false`) if `solc-0.8.30` is absent or `UNKNOWN` on solver timeout; when both `abstract_model` and `compiler_smt` are supplied, cross-backend disagreement conservatively yields `UNKNOWN`.

---

## 6. Operational & `read-mediation` Workflow

Because `PreToolUse` `read-mediation` (`dsh-audit-guard/index.js:1696-1747`) blocks inline interpreter scripts (`python3 -c` / `node -e` / heredocs) and raw `cat`/`grep` when commands mention `targets/`, defensive verification follows a strict clean pipeline:

1. **Build Isolated Index (via `--roots-file`):**
   ```bash
   /root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase index \
     --roots-file <roots_manifest.txt> \
     --db <isolated_db_path> --json
   ```
2. **Run Repo-Wide Invariant Sweep (`defensive/check_invariants.py`):**
   ```bash
   python3 /root/.gemini/antigravity/scratch/all-seeing-eyes/defensive/check_invariants.py \
     --db <isolated_db_path> \
     [--repo <repo_name>] \
     [--checks coupled-writers,sibling-parity,recovery-independence,storage-collision,cross-vm-seams] \
     [--ase-bin /root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase] \
     [--format json|markdown|both | --json] [--out <file_or_dir/>] [--fail-on-violations]
   # Offline fixture mode: replace --db <path> with --fixture <json_or_dir>
   ```
   - Exit `0`: Sweep completed with zero violations (or `--fail-on-violations` not set).
   - Exit `1`: CLI, `bin/ase`, or `safety.py` violation.
   - Exit `2`: `--fail-on-violations` set and `violated > 0`.
3. **Author Declarative Claim Spec (`defensive/claims/<claim>.json`):**
   Define target symbol (`<repo>::<Container>::<symbol>` FQN matching `bin/ase`), sibling control, participant trust split, downstream consumers, recovery claim, and optional bounded Z3 `abstract_model` and/or `compiler_smt` (validated by `safety.py`).
4. **Verify Claim (`defensive/verify_claim.py`):**
   ```bash
   python3 /root/.gemini/antigravity/scratch/all-seeing-eyes/defensive/verify_claim.py \
     --db <isolated_db_path> \
     --claim-spec /root/.gemini/antigravity/scratch/all-seeing-eyes/defensive/claims/<claim>.json \
     [--depth 5] [--budget-lines 120] \
     [--ase-bin /root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase] \
     [--format json|markdown|both | --json] [--out <file_or_dir/>] \
     [--expect PASS|FALSIFIED|INCONCLUSIVE] [--strict]
   # Ad-hoc mode: --symbol <S> --claim-type <type> [--sibling <Sib>] [--state <Var>] [--repo <R>] [--language <lang>]
   # Offline fixture mode: replace --db <path> with --fixture <json_or_dir>
   ```
   - Exit `0`: Claim resolved and matched `--expect` (if supplied).
   - Exit `1`: Schema, CLI, `bin/ase`, or `safety.py` violation.
   - Exit `2`: Verdict did not match `--expect`.
   - Exit `3`: Verdict is `INCONCLUSIVE` with `--strict` enabled.
5. **Audit Reporting:**
   Attach verbatim `file:line` citations from `ase` slices, `four_link_summary`, `smt_result` (including `backend`), and `limitations[]` (`gaps:`) to the audit ledger. Never emit exploit transactions or calldata.
