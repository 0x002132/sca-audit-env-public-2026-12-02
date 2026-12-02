# SMART_CONTRACT_AUDIT — index

A blind-audit workspace that runs one way: a mandate becomes a map, the map becomes slices, a slice
becomes rows, a row becomes a claim, and a claim becomes a package or a refusal. The rules are
`AGENTS.md` and they are binding; this page only points at things.

## Read in this order

| page | what it states |
|---|---|
| `AGENTS.md` | the contract: environment, hard rules 1–28, where every procedure lives |
| `docs/FLOW.md` | the branch tree root-down: mandate → type+map → eyes → hypothesis → mechanism → execution → claim → package → close → next unit |
| `docs/TOOL-WIRING.md` | every tool as a token transform: what it consumes, what it emits, which step consumes the emission |
| `docs/DSH-RUNTIME.md` | DSH runtime surface, workspace plugins, `billion-context` lanes, and data paths |
| `docs/TARGET-LEVEL.md` | the CRITICAL and `high-hidden` target bands, the shapes that reach them, and what a problem is (not a gap) |
| `docs/LOOP-ROWS.md` | the 14-column row contract and `eval_rows` |
| `docs/REPORTABILITY.md` | the seven gates a proven defect passes before it is filed |
| `docs/PAID-EVIDENCE.md` | the classes venues actually paid, with cited numbers |
| `env/ENV-ASSESSMENT.md` | the dated decision ledger: every environment change with its receipt |

## Data

| data | path |
|---|---|
| prior-art corpus | `.dsh/audit-data/solodit.db` (read-only through `scripts/audit_brain.py`; never raw SQL, never `sqlite3`) |
| mechanism cards, knowledge, checklist | `.dsh/audit-data/{cards.db,knowledge,checklist}` |
| findings packages | `.dsh/findings/<program>/<finding>/{report.md,poc.*,output.txt,novelty.md,design.md}` |
| runs | `audits/<run>/` — `COVERAGE.tsv` (merged from `COVERAGE.<lane>.tsv`), `<arm>-rows.tsv`, `ROUND-CLOSE.md`, `_poc/` |
| targets | `targets/<repo>/` — read-only while auditing |
| state | `.state/` — mandate, active run, guard counters, plugin usage |

## How a round runs

1. `directive_normalize` the operator's sentence into a task contract; `new_run.py --slug … --roots
   targets/<repo> --program <venue>` scaffolds the run.
2. `target_map` → `map_gate` → `role_map` → `lane_plan` → `atlas` → `axiom_report`; `blind_guard`
   refuses a run whose hypotheses are older than its map or that carries no index artefact.
3. Arms are registered with `team_register` — one lane per arm, **one hunting mode per live arm**
   (`execution | differential | invariant | window | history | capability | quote`,
   `docs/ARM-MODES.md`).
4. Each row is written by the arm in its own `<arm>-rows.tsv`; the Lead merges with
   `merge_coverage.py` and gates with `eval_rows`, `surface_check.py`, `claim_ledger_check.py`,
   `close_lint.py`, `skip_guard`, `close_guard`.
5. A claim is filed only when `claim_judge` accepts the ordered chain and its package is rendered by
   `report_generator.py` into `.dsh/findings/<program>/<finding>/`.

## Status

Latest round numbers, gate exits and open gaps are in `audits/<run>/ROUND-CLOSE.md`, not here. Target bands are CRITICAL (`critical-extreme` / `critical-hidden`) and `high-hidden`; a bounded loss is a piece, and a problem names two sites (or one site and one step), the shared state, and the order that makes the program's own arithmetic wrong.
