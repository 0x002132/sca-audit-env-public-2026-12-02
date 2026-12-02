---
name: sca-audit-workflow
description: Use when starting, resuming, scoping, or driving a legal smart contract security audit run through the P0-P8 workflow, selecting the next high-yield audit unit, or dispatching deterministic audit stages via sca-stage.mjs.
---

# Smart Contract Audit Workflow (P0–P8)

Follow the root-down audit tree in `/root/SMART_CONTRACT_AUDIT/docs/FLOW.md` and `/root/SMART_CONTRACT_AUDIT/docs/THINKING.md`. Treat gate refusals as routing edges back to the missing evidence token.

## Universal Stage Dispatcher (`sca-stage.mjs`)

```bash
STAGE="node ~/.gemini/config/plugins/sca-audit/scripts/sca-stage.mjs"
$STAGE list                       # list all 11 stages
$STAGE <stage> list               # list actions & required parameters
$STAGE close stage_status         # verify 17/17 modules & 91 actions wired
```
- Cross-session Exclusion Register (run BEFORE reading source in `Session N > 1`):
  `node ~/.gemini/config/plugins/sca-audit/scripts/prior-art-check.mjs --target <prefix> --register`
- Full-corpus prior-art query:
  `node ~/.gemini/config/plugins/sca-audit/scripts/prior-art-check.mjs --target <prefix> --query "<symbol|field|function>"`

| Stage | Purpose | Key Actions |
|---|---|---|
| `map` | Branch 1: type, map, lanes, codebook build | `target_map`, `role_map`, `lane_plan`, `codebook_build`, `repo_graph`, `actor_census`, `sight_pack` |
| `eye` | Branch 2: index-first reading | `atlas`, `slice`, `slice_packet`, `codebook_find`, `codebook_explain`, `codebook_areas`, `relation` |
| `think` | Branch 3: corpus reuse & pair derivation | `think_reuse`, `think_hard`, `think_era`, `hunt_chain`, `compose_pairs`, `findings_logic`, `fault_implications` |
| `ax` | Branch 4: target axioms | `axiom_report` (§1–§8 coupling, windows, unbound recipients, destinations) |
| `run` | Branch 5: execution & PoC lint | `rule_run`, `fixture_index`, `fixture_scaffold`, `poc_lint` |
| `claim` | Branch 6: claim reportability & severity | `claim_judge`, `severity_guard`, `novelty_gate`, `design_gate`, `impact_chain`, `by_design_check`, `submitted_marks` |
| `close` | Branch 8: ledger & close validation | `eval_rows`, `skip_guard`, `close_guard`, `blind_guard`, `run_origin_guard`, `run_check`, `gate_canary` |
| `next` | Branch 9: unit selection & team coordination | `group_next`, `team_register`, `team_claim`, `team_board`, `team_status`, `technique_ledger`, `loop_step`, `audit_state` |
| `env` | Workspace stewardship & impact check | `impact_check`, `env_contract`, `rule_enforcement`, `doc_hygiene`, `prose_guard`, `skill_factory` |
| `web` | External quote-verified facts & payout terms | `external_fact`, `program_terms`, `research_grow` |
| `learn` | Cross-session learning ledger | `playbook`, `ingest_lessons`, `ingest_pairs`, `add`, `score`, `promote`, `effect`, `stats` |

## Round Startup Sequence (Full-Run vs Fast-Track)

1. **Pre-Flight Reality Check & Continuation Register (mandatory for BOTH Full-Run and Fast-Track):**
   - **Continuation Exclusion Register (`Session N > 1`, before reading target code):** run `prior-art-check.mjs --target <prefix> --register` and read `$STAGE learn playbook` to lock out all prior found/submitted root causes (apply the **Patch-Collapse Test**: drop any same-commit variant eliminated by one minimal patch to an excluded root cause), respect prior refuted/by-design paths unless code or assumptions change, and steer hunting to the **uncovered frontier** (untouched modules, seams, or new diff hunks).
   - **Upstream release & diff:** check latest public tag/commit (`git ls-remote` / `git diff old..HEAD`) to drop patched issues and spotlight half-patched sibling code (`FIX-RESIDUAL`).
   - **Vendor audit PDFs:** extract and search text from any in-repo audit PDFs (`docs/audits/*.pdf`).
   - **Live protocol RPC check:** inspect `prod.json` / protocol docs for official RPC URLs; verify live deployed bytecode (`eth_getCode`), getters, and recent logs — and prepare to run standalone read-only/fork tests (`*.test.ts`, `*.t.sol --fork-url <RPC>`) against that RPC without broadcasting state-mutating transactions.
2. **Choose Execution Track:**
   - **Fast-Track (bounded release diff or small scoped contest `<= 25` files):** skip redundant full-run scaffolding; index with `ase` and inspect exact scoped files + off-chain/cross-VM seams directly.
   - **Full-Run (large multi-package protocol):** verify `.state/active-run`, build `TARGET-TYPE.md`, `map/PATHS.tsv`, `codebook/index.json` / `ATLAS.json`, and `SUBMITTED-MARKS.tsv` (`map target_map`, `map codebook_build`, `claim submitted_marks`), run `ax axiom_report`, `think compose_pairs`, and `python3 /root/SMART_CONTRACT_AUDIT/scripts/skill_compose.py --run audits/<run> --write`.

## Close Discipline

- **No hedge words** (`maybe`, `possibly`, `might`, `probably`, `unclear`): assert with `file:line` + state, or record `unknown: <question>` plus the settling command.
- **No menu / permission loops during execution:** name one concrete next action and take it; on gate refusal, emit `stop: <gate> exit=<code>` and repair the cause.
- **No "complete audit":** close with exact counts, gate exit codes, declared `gaps:`, and next `direction:`.
- **Continuous audit mode:** write `{"enabled":true,"target":"<name>","minConverted":1,"maxContinuations":6}` to `/root/SMART_CONTRACT_AUDIT/.state/continuous-audit`; disarm with `{"enabled":false}`.
