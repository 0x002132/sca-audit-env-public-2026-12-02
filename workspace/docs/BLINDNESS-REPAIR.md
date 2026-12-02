# Blindness repair — type → map → gate

The default audit fails in a measurable way: it describes public functions, treats a guard as a
proof, and stops at a file boundary. Three artefacts replace that.

- `prompts/STOP-DEFAULT-AUDIT.md` — the pattern-break prompt for the first message of a session or
  the system prompt of a sub-agent. It forbids the six relapse sentences and requires
  `TARGET-TYPE.md`, `MAP-NOTES.md`, `SITES.tsv`, `HYPOTHESES.md` before any claim.
- `docs/target-type-and-maps.md` — the type table (dex/cex/vault/lending/bridge/oracle/perps/
  staking/governance/payments), the map contract, and the vault mismatch catalogue V1–V14.
- `scripts/code_map.py` + `scripts/map_gate.py` — the map and the gate.
- `docs/new-target-runbook.md` + `scripts/new_run.py` + `scripts/program_terms.py` — the direction
  for a new target and a new program: the run scaffold, and the venue's payout framework as data
  per program.

Round-gating commands (the full list with every diagnostic: `docs/COMMAND-INDEX.md`):

```bash
python3 scripts/map_gate.py --maps maps/<name> --root targets/<repo>          # type + map before hypothesis
python3 scripts/role_map_build.mjs --auto --check                             # the actor map is today's parser output
python3 scripts/eval.py --rows audits/<run>/COVERAGE.tsv                      # row contract, fail closed
python3 scripts/skill_compose.py --run audits/<run> --check                   # skill plan, stale = exit 1
python3 scripts/novelty_gate.py --package .dsh/findings/<program>/<finding>   # novelty receipt
python3 scripts/design_gate.py --package .dsh/findings/<program>/<finding>    # five triage questions
python3 scripts/unit_gate.py --package .dsh/findings/<program>/<finding>      # package battery
python3 scripts/triage_ingest.py check && python3 scripts/agents_audit.py     # lessons + AGENTS.md
python3 scripts/map_inventory.py --check && python3 scripts/eval_attack.py --check
python3 scripts/close_lint.py audits/<run>/CLOSE.md && python3 scripts/close_parity.py --auto --check
```

A file boundary is not a permission, a guard is not a refutation, and "follows the standard" is a
recognition, not a conclusion. For a vault, the audit object is a logic mismatch between two parts of
the system, not an attacker in the dark. Receipts: `maps/ember-code` (29 files, 460 functions, gate
exit 0) and `docs/target-type-and-maps.md` §3 (14 vault mismatch rows).
