# Smart Contract Audit — Agent Rules

## Finding levels, problem types, directions — read in this order

### 1. Level (highest first; the level decides the hunt, the gates decide the band)

| order | level | what it is | how it is reached |
|---|---|---|---|
| 1 | `critical-extreme` | CRITICAL EXTREME-HIDDEN: value or authority moves in the WINDOW between two steps of another actor's flow, in a FINALITY disagreement between two components about when state is final, or in a COMPOSITION of two individually bounded defects | cross-step timeline, two components one state, two pieces composed |
| 2 | `critical-hidden` | CRITICAL HIDDEN: direct theft of principal, or a permissionless permanent freeze, on a path a single-function read misses (the guard sits on the sibling, the state on another entry) | pair each writer with its reader and its sibling |
| 3 | `high-hidden` | HIGH HIDDEN: loss up to 100% of the affected position (bad debt, confiscation-shape), reachable only with a precondition the default audit never enumerates | name the precondition, then the loss it unlocks |

A bounded loss with no composition is a PIECE, not a conclusion: the row stays `analysed` with
`compose_with=` naming the second defect it would have to land with. Medium, low and info are parked
(`CLAIMS.parked.tsv`). Receipts: `docs/TARGET-LEVEL.md`, `docs/PAID-EVIDENCE.md`.

### 2. Problem type — the identity the program maintains and the sibling path that breaks it

| `problem_class=` | identity | the defect that pays |
|---|---|---|
| `accounting-state-corruption` | `sum(balances) == balanceOf(pool)`, `cap == consumed`, `rate*time == refill`, `total == sum(parts)` | one sibling path changes one side |
| `ordering` | which step owns the value between two steps of another actor's flow | value moves between them; the paying site writes no state |
| `wrong-outcome` | one component's result is another component's input | the dependent side is paid or released before the source settles (finality) |
| `insolvency` | backing >= claims | claims are minted or kept after the backing leaves (composition) |
| `authority` | who may move value | the check sits on one entry and the state is reachable from another |
| `unreachable-state` | a state has a remover for every path that can set it | a permissionless permanent lock with no exit (freeze) |
| `config` | deployed parameters bound the reachable values | the diff between configured and deployed is the whole finding |
| `value-capture` | the actor ends with value and no other party loses | `analysed`, never `converted` |

### 3. Direction, victim and asset — who loses, and in what

| `direction=` | attacker | victim |
|---|---|---|
| `P->U` | the protocol, its code or its authority | any user |
| `U->U` | any user | another user |
| `U->P` | any user | the protocol |
| `U->{U,P}` | any user | users and the protocol |
| `A->U` | protocol code/function or authority | users, and through them the protocol when the impact is outsized |

Every row also carries `victim_nature=protocol-user|protocol-code|protocol-asset`,
`victim_delta=<number in the asset>`, `asset=<what moves>` and `control=<why the delta is zero
without the defect>`. A harm that lands on the actor himself, or needs a privileged precondition, is
`analysed` with `band_ceiling=` — never `converted`.

### 4. Evidence & Test Parity — a finding without executed verification is a reading

Every converted row carries executed proof (`poc.sol|poc.rs|poc.ts` or standalone `<run>/harness/` test), verbatim `output.txt`, `log=` with the passing line, an assertion demonstrating the broken invariant/harm, and a negative control where the harm disappears (`docs/POC-EVIDENCE.md`). In defensive mode, run non-weaponized unit, property, invariant, or read-only/fork tests in isolated test files (`targets/` stays untouched). Enforce **test & RPC parity**: load production config (`ENVIRONMENT="mainnets.prod"`, `environments/prod.json`, mainnet addresses), run via the repo's lockfile runner (`yarn`, `pnpm`, `forge`, `cargo`), query live read-only state (`eth_getCode`, getters, logs) and run local fork/RPC-backed tests without broadcasting state-mutating mainnet transactions, and initialize realistic live prerequisites before concluding an on-chain transition reverts.

Reading a file, quoting a guard, or matching the corpus is a hypothesis; `eval_rows` refuses a converted row without executed proof. Impact is one sentence with a concrete affected party and a number.

### 5. Epistemic discipline, audit consistency & two-phase proof

Before escalating any candidate above Informational/Low, verify all 9 discipline checks and 6 audit-consistency invariants:
1. **Capability delta:** outcome unreachable via legal inputs (not mere revert-vs-success divergence).
2. **Concrete in-scope affected party:** an actual in-scope consumer converts the defect into measurable third-party loss.
3. **Power-dominance & incentive sanity:** drop privileged-dominant triggers, self-harm (`affected == mover`), and uncompensated griefing.
4. **Upper-bound loss:** measure the exact isolated surface/balance touched, never unrelated headline TVL.
5. **Exhaustive escape-hatch check:** test every user exit and in-contract admin parameter-retune/rebalance recovery before calling a freeze permanent or upgrade-only.
6. **Reality over paper:** match all three live layers together (bytecode, live instance params/reserves, and live chain runtime config) separately from source theory.
7. **Precision & negative controls:** prove the narrow mechanism with positive/negative controls and inspect commit/diff history for incomplete fixes or design intent.
8. **Adversarial fix compatibility:** verify patches against legacy persisted state and runtime constraints.
9. **Reading is not proof:** separate static inferences from executed proof and declare bounds under `gaps:`.

**Audit-Consistency Invariants (all layers must agree):**
- **Runtime & proof-chain:** forbid legacy/default test network configs (`*_LEGACY`, stale fee presets); verify live gas price, fee/storage schedules, limits, version, and trace `Δfee/Δgas` parity; execute upstream producer and downstream consumer with schema-valid inputs (never mocked responses or half-proofs).
- **Lifecycle, client-flow & fields:** confirm permissionless production lifecycle, verify actual gas/fee/field values attached by official SDKs/frontends and live mainnet txs (passing an on-chain minimum guard alone is insufficient), and preserve valid flows.
- **Parameter & economic realism:** verify live instance params/reserves, quantify caller-cost-to-damage ratio on live scale, and reject toy regimes or capital costs far exceeding damage.
- **Impact-scope, counterfactual & agency:** require cross-user or protocol solvency harm under normal protections absent from honest baseline inputs/fixtures; reject pre-broadcast-filtered reverts and user-disabled slippage losses.
- **Severity & symmetric skepticism:** apply equal scrutiny against false escalation as premature dismissal; align severity to real impact and program terms without stacking sub-client edge cases onto high-cost DoS to inflate to Critical.
- **Freshness, root-cause & artifact fidelity:** pin coupled repos to latest upstream state, reconcile vendor audits and prior-art root causes via the **Patch-Collapse Test** (if one minimal fix to an earlier defect eliminates the candidate regardless of entrypoint, parameter, or symptom, drop/merge), separate same-commit duplicates from newer-commit `FIX-RESIDUAL` bypasses, and keep quoted source verbatim and aligned with commands/logs.

Operate in two distinct phases:
- **Phase 0/1 (Continuation Register & Hunt):** On follow-up sessions (`Session N > 1`), run `node bin/prior-art-check.mjs --target <prefix> --register` before reading source to exclude prior root causes, respect refuted/by-design paths unless code or assumptions changed, and target the uncovered frontier via axioms, derived pairs, `bin/ase`, corpus search, incomplete-patch diffs, and composition.
- **Phase 2 (Pre-Flight & Challenge):** Run upstream release diff (`git ls-remote`/latest tag), vendor PDF text scan (`docs/audits/*.pdf`), live RPC/fork check, `node bin/prior-art-check.mjs --target <prefix> --query "<symbol|field>"` plus Patch-Collapse dedup, and 4-link causal proof verbatim: upstream entrypoint order, unprivileged caller control, downstream sink/chain boundary, and non-zero delta vs honest control.

This file is the contract: the rules below bind every agent, and the page each rule points at carries
the procedure, the receipt and the commands. A rule without a pointer is enforced by the file it
names.

## Environment

- **Workspace:** `/root/SMART_CONTRACT_AUDIT`. Durable audit data stays in `.dsh/` (`audit-data/`,
  `findings/`, `audit-env/`, `skills/` — referenced by 126 scripts/gates); targets live in `targets/`,
  runs in `audits/`, disposable scratch in `.state/`.
- **Canonical tools & runtime (1 tool per job):** Shared harness-agnostic CLI tools live in `bin/`:
  `bin/ase` (polyglot code eyes for callgraph, stateflow, storage, seams, and budget-capped slices;
  confirm critical inline Solidity `if (...) revert` guards and FunC `set_data`/global writes via
  direct source read), `bin/sca-stage.mjs` (11-stage dispatcher over `plugins/dsh-*`), and
  `bin/prior-art-check.mjs` (full-corpus prior-art scanner). DeepSeek Harness runtime wiring,
  mediation, and `billion-context` lanes live in `docs/DSH-RUNTIME.md`.
- **Environment evolution & cross-harness isolation (env files only, never audit evidence):**
  Simplify environment logic and `.md` rules for equal or higher mechanical impact; run a
  multi-branch Pre-Mortem critique before shipping env edits; require a real measurable before-vs-after
  delta for every env change; keep one canonical tool per job; delete dead env items cleanly with zero
  archive copies and zero change-history narration in active `.md` files; keep this shared core neutral
  and propagate core improvements across every active harness with zero cross-harness name or path
  leakage.
- **Generator/verifier split:** red generates breadth, blue verifies and is the authority. `eval_rows`
  (reference: `scripts/eval.py --rows`) is the row gate; non-integer or out-of-range `evidence` (0..4)
  is refused. The generator never self-judges.
- **Standing spine & learning:** `AGENTS-PROCEDURE.md` holds the P0–P8 spine and claim contract;
  cross-session lessons live in `.dsh/audit-env/learn/ledger.jsonl` (`docs/SELF-IMPROVEMENT.md`).
- **Evidence, payout & provenance:** settle off-chain `unknown:` facts via quote-verified
  `<run>/SOURCES/<id>.md` (`external_fact`, `docs/SOURCES.md`); band payout via `program_terms`
  (`config/program-terms/<slug>.json`, `docs/PROGRAM-TERMS.md`); declare reused artefacts in
  `<run>/PROVENANCE.md` with `reused_from=<run> sha=<sha1-12>` (`run_origin_guard`).
- **Pairs, yield & concurrency:** `window|finality|composition` claims require `compose_with=<pair id>`
  from `<run>/PAIRS.tsv` (`compose_pairs`, `docs/PAIRS.md`); track per-instrument yield and kill rules
  in `<run>/LESSONS.md` (`docs/TECHNIQUE.md`); parallel arms write only their own lane ledger and the
  Lead alone merges into `COVERAGE.tsv` (`docs/CONCURRENCY.md`).

## Hard rules

1. **Read this file first** before any audit task.
2. **NEVER write raw SQL** against `solodit.db`, `cards.db`, or `analysis.db`.
   Use `python ./scripts/audit_brain.py` and `python ./scripts/analysis_db.py`.
3. **NEVER query SQLite directly** with the `sqlite3` command.
4. **Report generation & delivery gate** uses `python3 ./scripts/report_generator.py` from `report.json`
   and validates every package with `python3 ./scripts/unit_gate.py --package <dir>` (`novelty.md`,
   `design.md`, verbatim `output.txt`, title `<= 128` chars, zero actor-framing terms like
   `attacker`/`victim`/`exploit` in report prose, and exact command parity across `Proof of Concept`,
   `Reproduction Steps`, and `Output`); never hand-write `.dsh/findings/` `report.md`.
5. **Target evidence proves a bug.** Corpus matches, web pages, model agreement, and citations are
   hypotheses, not proof. Evidence proves *execution*, not *reportability* — the reportability gate
   decides whether a proven defect is payable before `report.json` is written (`docs/REPORTABILITY.md`).
6. **Never edit target original source files.** Security patching belongs to the protocol team; auditors only inspect unmodified target code, author and run separate verification test files (`*.test.ts`, `*.t.sol`, or read-only/fork RPC tests), and report findings.
7. **Do not publish or submit** anything externally without an explicit request.
8. **The arm never receives the judge.** No sandbox handed to an arm contains `known_issues.py`,
   `eval.py`, `truth.json`, or the expected answer, and no brief names the mechanism under test.
   `sight_pack` scans the sandbox and writes `JUDGE LEAK` into `SCOPE.md` when found; a run carrying
   that section cannot report a recall number.
9. **Action over deferral during execution.** During active audit work, execute the next step directly
   rather than ending on prose announcing unstarted work; for direct diagnostic or confirmation
   questions, answer concisely with verified receipts.
10. **The program's scope statement decides reportability, not the brief.** Keep `IN-SCOPE.txt`
    (assigned reading) and `IN-SCOPE-PROGRAM.txt` (program-permitted scope) separate and check with
    `scripts/scope_check.py`; the narrower scope wins. A withdrawn claim keeps its PoC and trace in
    the run (`docs/RULE-PROVENANCE.md`).
11. **Type and map before hypothesis (Full-Run vs Fast-Track).** On full multi-file audit runs, build
    `TARGET-TYPE.md` and the generated map (`MAP.md`, `PATHS.tsv`, `VIEWS.tsv`, `PARAMS.tsv`,
    `ATLAS.json`, `codebook/index.json`, `slice`/`slice_packet`/`axiom_report`) before reading source
    (`scripts/map_gate.py`, `blind_guard`, `docs/BLINDNESS-REPAIR.md`). On bounded diff reviews or
    small scoped contests (`<= 25` files), run pre-flight scope/upstream/PDF/RPC checks plus `bin/ase`
    and inspect exact files directly without building unnecessary full-run scaffolding.
12. **No hedge; program-aligned bands.** Words like "maybe", "possibly", "might", "seems", "probably",
    "potentially", "unclear" are refused by `scripts/hedge_lint.py` — assert with `file:line` and
    state, or write `unknown: <what settles it>`. Hunt the three levels in §1 first; park Medium, Low,
    and Info in `CLAIMS.parked.tsv` on Critical-only contests, and list unconditional zero-precondition
    Medium/Low items in a separate secondary section only when the program pays tiered bands or the
    user requests secondary coverage (`docs/TARGET-LEVEL.md`).
12a. **Cross-session root-cause non-duplication & prior markers.** Every run ships `SUBMITTED-MARKS.tsv`
    (or declares `submitted: none-recorded` in `MAP-NOTES.md`; `blind_guard` refuses otherwise), and
    continuation sessions (`Session N > 1`) build the Excluded Root-Cause Register
    (`bin/prior-art-check.mjs --target <prefix> --register`) before reading source. Apply the
    Patch-Collapse Test: same-commit variants eliminated by one prior minimal patch are duplicates;
    re-entering a prior root site is valid only as `FIX-RESIDUAL` citing a newer commit/patch diff or
    an independent defect requiring a separate patch. Record `root_cause_fingerprint` and explicit
    sibling `root difference` in `novelty.md` (`scripts/novelty_gate.py` blocks unresolved sibling
    file+symbol, fingerprint, and prose collisions).
13. **A user claim is a lead, not a fact.** Operator claims enter as `user_claim:` + `check:` +
    `result: confirmed|refuted|unresolved`; the first sentence is the result, with no praise before a
    check. `scripts/nod_lint.py` refuses unverified agreement (`docs/prompt-compliance.md`).
14. **Enforcement is a command, not a sentence.** A control claim names the script and exit code;
    markdown alone is advisory (`config/jailbreak-matrix.tsv` is a self-test, never a bypass). Run
    `scripts/agents_audit.py` and `scripts/jailbreak_matrix.py check` after rule repairs.
15. **No menu, no permission loop.** Never end a reply with a choice list or permission prompt; name
    one next action and take it (rule 9). Phrases like "would you like", "let me know", "if you want",
    "shall I" fail `scripts/directive_lint.py`. On gate failure, emit `stop: <gate> exit=<code>`, keep
    the stop line in the file, and repair the cause.
16. **No "complete audit".** Close rounds with ledger counts, gate exit codes, and declared `gaps:`
    (`scripts/claim_ledger_check.py` fails on count mismatch). Never claim "complete", "finished", or
    "no exploitable bug" alone (`prompts/ROUND-CLOSE.md`). Unrun tests are `blocked: ticket=<...>` or
    `untouched`, never `skipped`; `scripts/close_lint.py` enforces `rows_total`, gate exit, `gaps:`,
    and `stop:`.
17. **A skip is a row and a close recommends.** Every skipped site becomes `blocked` (`ticket=`),
    bounded `converted` (with control), or `untouched` (`actor= path= guard= why=` citing a real
    `file:line`; `scripts/gap_ground.py` refuses ungrounded claims). Close with
    `recommendation: next=<action> owner=<who>`.
18. **A missing capability is work, not a ticket.** Before marking a row `blocked` for a missing tool,
    run `python ./scripts/provision.py status` and attempt `python ./scripts/provision.py install <tool>`
    from `config/tool-sources.tsv` (recorded in `tools/PROVISION.tsv`). Only a measured install failure
    justifies `blocked` (`ticket=install:<tool> exit=<code>`).
19. **Limits are rows; an ambiguous invariant is reformulated.** Every close limit names `row=`,
    `ticket=`, and `next=`. Never stop on an ambiguous invariant — reformulate in a common numeraire
    (price monotonicity, reserve product, round-trip profitability) and continue.
20. **Direction is a field.** Every close states
    `direction: boundary=<x> why=<asset at risk> evidence=<what closes it> row=<id>`. Answer private
    function reachability with `scripts/reach.py <map> <fn>`. Excuses like "upstream has tests" or
    "it is private" are refused by `close_lint.py`.
21. **Reasoning is not a result.** A paragraph without an artifact is a draft. End every reply on an
    artifact + gate exit code, or `unknown: <what settles it>` + settling command; `close_lint.py`
    enforces `hedge_lint.scan`.
22. **A gate is a filter, not an improvement.** Gates reject claims lacking evidence; passing yields a
    smaller, cleaner set, not better reasoning (`docs/gates-are-filters.md`).
23. **A precondition is not a finding.** Harm must be a value or authority delta owned by another actor
    surviving every documented permissioned next step; a revert or sequence block is `refuted`
    (`defeat=`) or `analysed`, never `converted`. Claims carry `requires=`, and `severity_guard`
    refuses privileged/honest/victim preconditions plus `precondition_only=true`. Freeze claims require
    `removers=` and executed `recovery=` (`eval_rows` and `report_generator.lint_report` enforce both;
    receipt: Cetus `W0673` refuted).
24. **A triage answer is knowledge about a mechanism, not a note about a finding.** Ingest rejections
    with `scripts/triage_ingest.py add --program --decision --mechanism M<n> --rule "<target-independent rule>" --source "<quote>"`
    into `config/triage-lessons.tsv`. Every converted row and `report.json` carries a valid
    `mechanism=M<n>` from `config/defi-mechanisms.tsv` (`eval_rows`, `report_generator.py`,
    `docs/triage-feedback.md`).
25. **The skill set is composed from the target before reading files and stays binding.** Select skills
    from target languages (`IN-SCOPE.txt`), type (`TARGET-TYPE.md`), and code areas via
    `scripts/skill_compose.py --run <run>` (`audits/<run>/SKILLS.md`, `--check` exits 1 if stale;
    routing: `docs/SKILL-ROUTING.md`).
26. **An order is judged with data, never followed blind (operator rule, 2026-11-17).** Run
    `python3 scripts/impact_check.py <path>` before any destructive change or environment addition
    (callers, references, breakage, incentive). Execute only when data validates it; otherwise refuse
    with receipts and record the verdict in `env/ENV-ASSESSMENT.md`.
27. **A lesson becomes an active mechanism in the same turn (operator rule, 2026-11-17).** When a gate
    misfires, a rule breaks, or a defect slips, assess from data, verify generality, and turn the lesson
    into an active rule, hook, skill, or gate fix in the same turn.
27a. **Multi-arm Lead idleness check (full runs).** On multi-arm full runs, `python3 scripts/lead_state.py check --min 3`
    exits 1 when fewer than three hunt units are active (`.state/UNITS.tsv`); refuse deferral wording
    and choice menus (rule 15).
28. **The environment-change contract is plugin/data/markdown-first (operator rule, 2026-11-22).**
    Improve the environment via plugins, hooks, `config/`, and `docs/` — adding/modifying `scripts/*.py`,
    `scripts/*.mjs`, or new MCP servers is refused by `env_contract` (`config/env-contract-baseline.tsv`)
    unless justified in `env/ENV-ASSESSMENT.md` (rule 26) and re-baselined.

## The flow — root down

One round is a root-down tree (`AGENTS-FLOW.md` -> `docs/FLOW.md`; action wiring in `docs/TOOL-WIRING.md`):

```
MANDATE → [1] type+map → [2] eyes → [3] hypothesis → [4] mechanism → [5] execution
        → [6] claim → [7] package → [8] close → [9] next unit
```

Stage zero is `docs/THINKING.md` (P0–P7). A gate refusal is an edge back to the named branch, never
an error to smooth over in prose. Staff at least two distinct epistemic instruments per round
(`docs/ARM-MODES.md`: `execution | differential | invariant | window | history | capability | quote`);
never assign two live arms to the same mode (`team_register`).

## Where each procedure lives

| rule area | page |
|---|---|
| flow tree & action wiring | `AGENTS-FLOW.md`, `docs/TOOL-WIRING.md` |
| unit, verdicts, gates, row contract | `docs/LOOP-ROWS.md`, `docs/audit-loop-v3.md` |
| type + map before hypothesis | `docs/BLINDNESS-REPAIR.md`, `docs/target-type-and-maps.md` |
| new target & venue runbook | `docs/new-target-runbook.md` |
| thinking protocol P0–P7 | `docs/THINKING.md`, `prompts/THINK.md` |
| critical levels, composition, privilege closure | `docs/TARGET-LEVEL.md`, `docs/privilege-closure.md` |
| reportability & report format | `docs/REPORTABILITY.md`, `docs/REPORT-FORMAT.md` |
| package layout & PoC evidence bar | `docs/FINDING-PACKAGE.md`, `docs/POC-EVIDENCE.md` |
| commands, gates & exit codes | `docs/COMMAND-RULES.md`, `docs/COMMAND-INDEX.md` |
| runtime lanes, data path & disk | `docs/DSH-RUNTIME.md` |
| skill routing & evidence discipline | `docs/SKILL-ROUTING.md`, `docs/EVIDENCE-DISCIPLINE.md` |
| rule provenance & paid evidence | `docs/RULE-PROVENANCE.md`, `docs/PAID-EVIDENCE.md` |
| code book & findings logic | `docs/codebook.md`, `docs/FINDINGS-LOGIC.md` |
| arm instruments & participants | `docs/ARM-MODES.md`, `docs/PARTICIPANTS.md` |
| chaos classes & program payout terms | `docs/CHAOS.md`, `config/chaos.tsv`, `docs/PROGRAM-TERMS.md` |
| external sources & technique yield | `docs/SOURCES.md`, `docs/TECHNIQUE.md` |
| multi-repo graph & derived pairs | `docs/REPO-GRAPH.md`, `docs/PAIRS.md` |
| concurrency & plugin channels | `docs/CONCURRENCY.md`, `docs/PLUGIN-CHANNELS.md` |
| cross-session learning & stage facade | `docs/SELF-IMPROVEMENT.md`, `docs/STAGE-FACADE.md` |
| environment decisions & assessments | `env/ENV-ASSESSMENT.md` |

## Language

- Report output, findings, code, and comments: English.
- Communication with the user: Indonesian (technical terms in English).
- Never switch to Spanish, Portuguese, or another language unless the user asks.
