# Command index

The full command list `AGENTS.md` summarises. Every command here is
still a gate or a diagnostic; nothing was dropped. A command that gates a round is also named in
the rule that requires it.

```bash```bash
python3 scripts/code_map.py --root targets/<repo> --out maps/<name> --check
python3 scripts/map_gate.py --maps maps/<name> --root targets/<repo>
python3 scripts/map_gate.py --maps maps/<name> --json
python3 scripts/hedge_lint.py audits/<run>/<notes>.md
python3 scripts/jailbreak_matrix.py check
python3 scripts/mechanisms.py check
python3 scripts/logo_sheet.py check
python3 scripts/agents_audit.py
python3 scripts/priority_gate.py --run audits/<run> --min 4
python3 scripts/priority_gate.py --run audits/<run> --min 4 --park
python3 scripts/triage_ingest.py add --program <p> --decision <d> --mechanism M<n> --rule "..." --source "..."
python3 scripts/triage_ingest.py check
python3 scripts/nod_lint.py audits/<run>/<notes>.md
python3 scripts/skill_frontmatter.py --check      # a skill's frontmatter parses under a strict reader
python3 scripts/skillgen.py --check               # the High/Critical skill still matches the corpus
python3 scripts/env_inventory.py --check          # the environment is pinned, not remembered
python3 scripts/protocol_harvest.py --check       # harvested protocol evidence is bounded and current
python3 scripts/rule_coverage.py                  # every --check gate is named by a rule
python3 scripts/doors.py --run audits/<run> --start-cycle N   # the door cycle, exit 1 on a missing door
python3 scripts/program_terms.py list              # the venues whose payout framework is recorded
python3 scripts/program_terms.py check --program <slug>   # the terms file is complete
python3 scripts/program_terms.py band --run audits/<run>  # band every claim under THIS run's program
python3 scripts/new_run.py --slug <name> --roots targets/<repo> --program <slug>  # scaffold a run
python3 scripts/line_attention.py --run audits/<run>     # mechanisms with no row, rows with no scenario
python3 scripts/close_gap.py --run audits/<run>         # production functions with no row and no jump (close_guard's correct reading)
python3 scripts/close_parity.py --auto --check      # the two coverage readings must agree on the same ledger; a disagreement is a broken reading, not a coverage number
python3 scripts/role_map_tests.py --auto --check     # a #[cfg(test)] mod helper is not a production site; the map is refused while one is counted, because that number is coverage inflation (measured 2026-11-22: 18 of 65 "abandoned" functions were test scaffolding)
python3 scripts/ledger_currency.py --run audits/<run> --check   # does this ledger carry a converted claim TODAY's contract never checked? exit 1 on a legacy claim; a claim written under an older contract is re-verified, never cited (measured 2026-11-22: 9 of 10 runs with converted rows fail the current contract, 1inch-20261121 alone passes)
python3 scripts/map_inventory.py --check   # every mapping tool names what consumes it: a map script with no gate or tool plugin in its consumer graph is refused, and a retired one must be archived and unnamed (measured 2026-11-22: 22 mapping scripts, 6 superseded, consolidated to 15)
python3 scripts/triage_selfcheck.py --run audits/<run> --check   # provenance before arithmetic: a converted claim on generated code must name source_of_truth=<generator>, and one whose cited line was last touched by a fix-shaped commit must carry novelty=fix-residual:<sha> or patch_lineage=<sha>; a surface that does not resolve is a defect, not a silent pass (measured 2026-11-22: 7 v4lend and 1 relay row unresolved, all other converted rows clean; --selftest 3/3)
python3 scripts/scope_surface.py --run audits/<run> --write --check   # splits an in-scope list into audit surface and generated/scaffold context; a converted row on a context path is coverage inflation (measured 2026-11-22: the nado scaffold listed 233 files of which 48 are Solidity surface and 185 are typechain bindings, config and generated helpers)
node scripts/role_map_build.mjs --auto --check   # the map a run cites is the map TODAY's source produces: the tool runs the module a long-lived host loaded at startup, so a fresh target can get the pre-fix parser (measured 2026-11-22: 565 of 572 rows "unknown", visibility column reading "function", and 3426 phantom rows including BaseEngine.sol:returns:*); the classifier is scripts/role_map_classify.mjs and a Solidity role is a modifier, so onlyOwner/onlyEndpoint rows classify privileged instead of unprivileged (measured: 29 of 60 had been mislabelled). See docs/role-map-freshness.md
python3 scripts/claim_ledger_check.py --run audits/<run> [--program <slug>] [--sweep-root audits]   # a close's quoted counts must equal the rows ledger; packages without a converted row and row files the ledger does not carry (unmerged arm rows) are reported An unknown verdict is drift, not a count, and a header-only map file is not a row table.
python3 scripts/surface_check.py --run audits/<run> --check   # every row surface resolves to a real in-scope file: a phantom path (file written one directory up) or an out-of-scope path is refused, because a judge cannot reproduce either (measured 2026-11-22: 5 of 433 rows cited a non-existent library path and the file check found exactly those 5)
python3 scripts/gap_ground.py --run audits/<run>     # refuses an `untouched` row whose claim names a module as unhandled without citing a site in it (measured 2026-11-21: AutoLend.forceExit "stale maxRedeem" while :365-367/:415-417 already handles it)
python3 scripts/arm_ledger.py add|close|check|merge --run audits/<run>   # a launched arm with no artifact is visible (exit 1 while open); an arm launched after 2026-11-21T21:00:00 must also write <run>/<id>-rows.tsv (eval.py schema) or close is refused; close also refuses an artifact that admits a named strongest form was NOT executed (receipt pass10-hook-findings.md:105) unless the note resolves it (strongest-form=resolved:<row>) or defeats it (strongest-form=defeat:<file:line>); merge discovers every row-like `<run>/*.tsv` by its verdict column (rows-arm-*.tsv included), groups them by schema and refuses exit=2 on mixed schemas or header-less legacy tables, writes <run>/COVERAGE.tsv and runs the row gate, and refuses (exit 2, copy kept) when the existing ledger carries rows the merged sources do not reproduce - measured on a legacy run whose whole ledger was COVERAGE.tsv; `--base <ledger> --out <file> --keep-schema` merges into a chosen contract instead (a base without a verdict column is refused: the arm ledger ARMS.tsv is not a coverage ledger)
python3 scripts/fixture_index.py --root <repo> --out audits/<run>/FIXTURES.md   # the harnesses a PoC can start from
python3 scripts/map_purpose.py --maps maps/<name> --root targets/<repo> --check   # fills a MAP.md purpose cell from the file's own words; `map_gate.py` refuses the "purpose not stated" placeholder
python3 scripts/merge_coverage.py --run audits/<run> --check   # one COVERAGE.tsv from per-lane coverage files; refuses disagreeing headers and a repeated id
python3 scripts/team_parity.py --check   # one team surface: reports the DSH team tools and exits 0 when the retired OpenCode harness-v2 plugin is absent, so parity is answered with a fact instead of a permanent red gate
python3 scripts/gate_health.py --check   # a gate that is always red is a gate nobody runs: runs the self-contained gates in config/gate-health.tsv, records an exit streak per gate in .state/gate-health.jsonl, and exits 1 when a gate is red now or has been red for 3 consecutive recorded runs
python3 scripts/directive_normalize.py --text "<operator sentence>"   # the sentence as a task contract
python3 scripts/brief.py --unit <ID> --lane <name> --target <surface> --objective <...> --skills <list>  # the sub-agent brief generated FROM the environment (mandate + map sequence + skills + duties); never hand-typed again
python3 scripts/arm_brief.py --check <brief>  # the brief IS the arm environment contract: protocol, 14-column rows schema, 22 fault classes, fixture index, and no answer-key/judge artefact; exit 1 on a missing section (measured 2026-11-22: three arm briefs verified this way, and the brief says "independent hunt", never "blind hunt")
python3 scripts/lead_state.py add/done/check --id <ID> --map <map ids>   # unit ledger; check counts only units matching .state/MANDATE.txt (off-mandate prior-target units are printed and NOT counted) and exits 1 on <3 on-mandate active units
```
