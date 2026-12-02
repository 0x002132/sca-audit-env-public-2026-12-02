# Command rules (STRICT)

## Never

- Write raw SQL against `solodit.db`, `cards.db`, or `analysis.db`.
- Run `sqlite3` directly.
- Hand-write `report.md`.
- Dump unbounded output; bound every query.

## Approved database entry points

```bash
python ./scripts/audit_brain.py stats
python ./scripts/audit_brain.py route --signals "..." --runtime evm
python ./scripts/audit_brain.py lookup --term "Reentrancy" --runtime evm --limit 5
python ./scripts/audit_brain.py prior-art --query "<root-cause terms>" --runtime evm --mode all --limit 50
python ./scripts/audit_brain.py finding --id <finding_id> --max-chars 20000
python ./scripts/corpus_section.py --id <finding_id>
python ./scripts/analysis_db.py ...
```

## Round operations

```bash
python ./scripts/loop_next.py --run <run> [--record]
python ./scripts/audit_ctl.py --run <run> [--full]        # one compact control line; full log in .state/ctl/
python ./scripts/stop_ledger.py add --reason <done|blocked|question|budget|error|stalled|promised> --note "..."
python ./scripts/stop_ledger.py report --days 7
python ./scripts/assumptions.py check audits/<run>/ASSUMPTIONS.md --root targets/<target>
python ./scripts/scope_check.py <run>/DISPOSITIONS.tsv --scope <run>/IN-SCOPE.txt
python ./scripts/stack_doctor.py [--prune]
python ./scripts/warp_alias_check.py --check <test roots>
python ./scripts/output_verbatim_check.py --report <report.md> --trace <output.txt>
python ./scripts/design_gate.py --package .dsh/findings/<program>/<finding>
python ./scripts/novelty_gate.py --package .dsh/findings/<program>/<finding>
python ./scripts/magnitude_gate.py --claim '<json: band, asset_amount, victim_delta, privilege_required>'
```

`warp_alias_check` refuses a timestamp local that crosses `vm.warp` (exit 1 on hits).
`output_verbatim_check` refuses a reconstructed Output block (phantom gas numbers, test names,
contract names or log keys). `design_gate` refuses a package whose `design.md` does not answer the five
triage questions (dampers+enabled?, model-vs-defect?, structural-or-race?, pair-in-bounds?,
beneficiary-set?). `novelty_gate` refuses a finding without a `novelty.md` receipt (verdict
NOVEL/KNOWN/FIX-RESIDUAL/DUP + sources checked) and reports ledger/known-issues/sibling overlaps.
`magnitude_gate` decides the band by the measured delta ratio, never the class name (exit 1: bounded
loss ceils at MEDIUM; unmeasured ceils at MEDIUM; preconditions re-band Critical→High).

The full round-gating list, with every diagnostic and its exit code: `docs/COMMAND-INDEX.md`.

## Report generation (the only path)

```bash
python ./scripts/report_generator.py --report report.json --poc poc.sol --poc-output output.txt
python ./scripts/audit_brain.py validate --report report.json --evidence evidence.json --target-root <target-repo>
python ./scripts/audit_brain.py verify-receipt --report report.json
```
