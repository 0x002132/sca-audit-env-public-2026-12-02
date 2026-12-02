# Gates are filters, not improvements

A gate does one thing: it rejects output that does not carry its evidence. It does not
make the model reason better, and a run that passes is not a better audit — it is a
smaller one. The distinction matters because "the gate raises precision" invites the
false belief that the next run will find more; it will not. Recall comes from reading
more surface and building more fixtures, which no linter can supply.

| filter | rejects | cannot do |
|---|---|---|
| `eval.py --rows` | a row without `attempt=`/`defeat=`/`ticket=`, a bare refutation | decide whether the row was the right one to open |
| `coverage.tsv` algebra | illegal verdict combinations, coverage < 1.00 claimed as refuted | raise coverage |
| `close_lint.py` | menus, permission requests, prose skips, limits without a row, private-function parking, hedges, missing direction | choose the direction |
| `directive_lint.py` | deferral phrases, skills without a directive | make a directive obeyed |
| `hedge_lint.py` | modal softeners (`may`/`might`/`apparently`) in a claim line | know whether the claim is true |
| `nod_lint.py` | praise before a check | make the check exist |
| `claim_lint.py` | claim words without a pointer | verify the pointer |
| `report_check.py` | missing screenshot, malformed CWE/CVSS, tone slop, restated sections | write the report |
| `provision.py require` | a `blocked` row that never tried to install | install it for you |
| `skill_lint.py` / `skill_contract_lint.py` | unreachable, section-less, stale-tool skills | make a skill useful |
| `map_gate.py` | hypotheses without a target type or a map | map the target |
| `priority_gate.py` | medium/low claims in a critical-only run | find the critical one |
| `bench_eval.py` | a technique that misses the planted case | find a new class |

Two consequences, both measured:

- A filtered run reports fewer claims, not stronger ones. `runs/ld-2026-11-12` went from
  "2 converted" to a failed gate without gaining a single new fact.
- The filters share one blind spot: none of them can tell a well-chosen row from a
  badly-chosen one. That is why `direction:` is a human-checked field and why
  `docs/audit-loop-v3.md` puts the unit of work before the verdict.

The wording to use: "the gate rejects X" — never "the gate improves Y".
