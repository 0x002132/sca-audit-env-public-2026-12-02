# Flow — the audit as a tree, root down

One round is a tree. The root is the mandate; each branch is a stage that turns one kind of token
into another; a leaf is either an artefact the next branch consumes or a refusal that sends the work
back up. Read it top down: nothing below a branch starts before that branch emits.

```
                        MANDATE  (the operator's sentence + .state/MANDATE.txt + .state/active-run)
                           │        tools: directive_normalize
                           │        emits: the task contract (clauses, intents, constraints)
   ┌───────────────────────┼─────────────────────────────────────────────┐
   │                       │                                             │
[1] TYPE + MAP         [2] EYES                                    [3] HYPOTHESIS
   │                       │                                             │
   ├ target_map            ├ codebook_find / codebook_explain           ├ fault_implications
   │   → MAP.md, PATHS.tsv ├ slice_packet → SLICES/<id>.json            │   → site + class prior
   ├ role_map              ├ slice → one bounded slice                  ├ findings_logic
   │   → ROLE-MAP.tsv      ├ atlas → ATLAS.json                         │   → family shape + control
   ├ codebook_build        └ codebook_areas                             ├ think_reuse / hunt_chain
   │   → index.json                                                     │   → links a claim needs
   ├ lane_plan                                                          └ blind_guard 3f
   │   → LANE-PLAN.tsv                                                     refusal: no file:line,
   ├ codebook_stats                                                        self-victim, privileged
   └ map_gate                                                              precondition
       refusal: no TARGET-TYPE.md / no map         │
                                                    │
   ┌────────────────────────────────────────────────┼───────────────────────────────────┐
   │                                                │                                   │
[4] MECHANISM                                  [5] EXECUTION                       [6] CLAIM
   │                                                │                                   │
   ├ axiom_report §1–§8                             ├ fixture_index                     ├ novelty_gate
   │   → AXIOMS.md (coupling, windows,             │   → FIXTURES.md                   │   → NOVEL / KNOWN /
   │      unbound recipients, destinations)         ├ fixture_scaffold                  │      FIX-RESIDUAL / DUP
   ├ fault_implications                             │   → compiling timeline            ├ design_gate
   ├ think_era / think_hard                         ├ runner (forge/hardhat/cargo/sui/  ├ magnitude_gate
   │   → era prior, hard units                     │   go/pytest) + rule_run (*.py)    │   → band by delta ratio
   ├ line_attention                                 │   → output.txt (raw log)          ├ severity_guard
   │   → mechanisms with no row                    └ poc_lint                          │   → ALLOW / REFUSE
   └ blind_guard 3d/3e                                 refusal: no trace,                ├ claim_judge
       refusal: a window or an unbound                 reconstructed Output            │   → ordered chain
       recipient with no row                                                        ├ privilege_closure
                                                                                     ├ submitted_marks / prior_shapes
                                                                                     ├ triage_selfcheck
                                                                                     └ by_design_check
                                                                                         refusal: a drop that
                                                                                         cites "by design" untested
   ┌─────────────────────────────────────────────────┼──────────────────────────────────┐
   │                                                 │                                  │
[7] PACKAGE                                     [8] CLOSE                          [9] NEXT UNIT
   │                                                 │                                  │
   ├ report_generator.py                             ├ skip_guard (zero-row files)      └ loop_step
   │   → report.md                                   ├ close_guard (production /            → one objective
   ├ unit_gate (package battery)                     │   covered / abandoned)                 + continue|stop
   ├ findings_tree_check                             ├ claim_ledger_check (counts)
   └ poc_lint (code rules + trace)                   ├ close_lint (shape, gaps, stop:)
                                                     ├ knowledge_forge (mechanism index)
                                                     └ line_attention (thin rows)
```

## Tokens on the tree

| token | produced by | consumed by |
|---|---|---|
| **observation** — a `file:line`, a map row, a definition, a measured number, a trace line | the eyes (branch 1–2) and execution (branch 5) | hypothesis and mechanism |
| **verdict** — an exit code, `ALLOW`/`REFUSE`, a row verdict | every gate | the next thinking step, as a feedback edge |
| **artefact** — a map, a packet, a log, a package, a close note | the branch that emits it | the branch below it |
| **prose** | nothing in this tree | nothing: a turn that ends in prose emits a token no branch consumes |

## Refusals are edges, not failures

Every leaf refusal keeps its own name, so the repair is where the refusal points:

| branch | refusal | what the tree does next |
|---|---|---|
| 1 | `map_gate`: no `TARGET-TYPE.md` or no map | back to branch 1, not to a hypothesis |
| 2 | `blind_guard` 3g: rows with no index artefact | back to branch 1–2, build the index |
| 3 | `blind_guard` 3f: no `file:line`, self-victim, privileged precondition | back to branch 3, with the exact line named |
| 4 | `blind_guard` 3d/3e: a window or an unbound recipient with no row | the row is written at branch 4, not argued in prose |
| 5 | `poc_lint` (`.sol` Foundry) / trace check: missing `-vvvv` or verbatim log | back to branch 5, re-run |
| 6 | `claim_judge` / `severity_guard` / `magnitude_gate` | the refusal text names the missing link, which is an input token to branch 3 or 4 |
| 7 | `unit_gate` / `findings_tree_check` | the package is repaired or demoted to evidence |
| 8 | `close_lint` / `claim_ledger_check` | the close note is a record, so it is rewritten from the ledger |

## Which page states which branch

| branch | page |
|---|---|
| the flow in full, 79 tool rows with consumes → emits → consumer | `docs/TOOL-WIRING.md` |
| unit, verdicts, gates, the row contract | `docs/LOOP-ROWS.md`, definition in `docs/audit-loop-v3.md` |
| type + map contract | `docs/target-type-and-maps.md`, `docs/new-target-runbook.md` |
| the thinking protocol P0–P7 | `docs/THINKING.md` |
| claim gates and reportability | `docs/REPORTABILITY.md`, `docs/TARGET-LEVEL.md` |
| PoC evidence bar | `docs/POC-EVIDENCE.md` |
| package location and PoC code rules | `docs/FINDING-PACKAGE.md` |
| what the eyes consult | `docs/codebook.md`, `docs/FINDINGS-LOGIC.md` |
