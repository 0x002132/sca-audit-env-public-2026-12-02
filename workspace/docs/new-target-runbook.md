# Starting a run on a new target (and a new program)

This file is the direction. It exists so a new target never starts from a conversation, and so a
run is never scored under a program whose terms do not apply. Every step names a command and the
exit code that closes it.

## 0. Two inputs, both required

1. **The target**: one or more checkouts under `targets/`.
2. **The program**: the venue whose payout framework applies, as a file in
   `config/program-terms/<program>.json`.

A run is scored under exactly one program. `program_terms.py band --run <run>` reads the program
from `<run>/PROGRAM.txt` and refuses to band under a different one, because a finding banded with
another venue's matrix is wrong by construction.

If the venue has no terms file yet, scaffold one and fill every number from the venue's own page:

```bash
python3 scripts/program_terms.py new --program <slug> --from relay
python3 scripts/program_terms.py check --program <slug>      # exit 1 on a missing tier or factor
```

`--from relay` copies the *structure*, not the numbers; the new file's `source` field says so.

## 1. Scaffold the run

```bash
python3 scripts/new_run.py --slug <name> --roots targets/a[,targets/b] --program <slug>
```

It writes `IN-SCOPE.txt` (walked from the roots, `lib/`, `node_modules/`, `out/`, `build/`
excluded), `TARGET-TYPE.md` (a stub with every required key), `PROGRAM.txt`, `TRIAGE.tsv` (the
venue's column header), `DOORS.tsv` (header only) and `NEXT.md` (the language order for this
target). Exit 0, or a refusal naming the missing root or the invalid terms file.

## 2. Walk the doors, in order

```bash
python3 scripts/doors.py --run audits/<run> --start-cycle 1   # exit 1 when a door is missing
```

The order is fixed: `audit_state`, `loop_step`, `target_map`, `role_map`, `lane_plan`,
`skill_research`, `skill_factory`, `blind_guard`, `rule_run`, `severity_guard`, `prose_guard`,
`skip_guard`, `close_guard`, `env_prune`, `skill_gate`, `skill_invariant_check`,
`knowledge_forge`. After the last door, the cycle starts again; `DOORS.tsv` records each walk.

## 3. Type and map before any hypothesis

Fill `TARGET-TYPE.md` (type, pays, mechanism, default_blind, mismatch_rows), then:

```bash
python3 scripts/code_map.py --root targets/<repo> --out maps/<run>/<repo> --all
python3 scripts/map_gate.py --maps maps/<run>/<repo> --root targets/<repo>   # exit 0 to proceed
```

## 4. Compose the skill set from the target, not from memory

```bash
python3 scripts/skill_compose.py --run audits/<run>          # writes SKILLS.md, exit 1 when stale
python3 scripts/program_terms.py check --program <slug>
```

An area with no covering skill is a `skill_scaffold` task (see `audits/relay-20261115/META-GAPS.md`
§3 for the nine-step creation sequence); opening a site with no skill and no gap row is the failure
the rule refuses.

## 5. Hunt in language order

Solidity, then Rust, then Move, then Func, then Go, then the off-chain languages — unless the
operator names a different order. The lane plan comes from `lane_plan --source targets/<repo>`;
each lane gets a disjoint file set and a named owner.

## 6. Every candidate is a row, every claim is banded

- A site examined becomes a row in `COVERAGE.tsv`: `converted` (claim + executed test + control),
  `refuted` (`attempt=` + `defeat=`), `blocked` (`ticket=`), or `analysed` (`actor=`, `path=`,
  `guard=`, `why=`). A bare refutation, a ticketless block and a thin analysed row are refused by
  `run_check` and by `loop_step`.
- A claim becomes a row in `TRIAGE.tsv`, and its band is computed:

```bash
python3 scripts/program_terms.py band --run audits/<run>      # exit 1 on an inconsistent row
```

An eligible row still has to clear the program's own gates before `report.json` is written:
exposure (does it run for anyone but its author), consent (is the only victim the signer), novelty
(already reported, or declared intentional).

## 7. Close, and loop

A close carries `rows_total`, the verdict counts, each gate's exit code, `gaps:` with a ticket per
gap, a `limits` line per bounded row, `direction:` with a boundary and a row, and a
`recommendation:` naming one next action and an owner. Never "complete". Then the door cycle runs
again.

## What changes when the program changes

Only `config/program-terms/<program>.json`. The tier names, the matrix, the modifiers, the refusal
grounds and the PoC rule all live there; the tool reads them, so a venue with tiers `Critical /
High / Medium / Low` and likelihood `Probable / Possible / Rare` bands with the same command as a
venue with `S1..S4` and `L1..L3`. The second venue's file in `config/program-terms/` is an
illustrative example, marked as such.
