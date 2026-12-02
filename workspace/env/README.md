# Two environments, two directions, two homes

This workspace holds an **audit harness** and, at any time, one or more **audit targets**. They are
different environments with different artifacts, and mixing them is what made a round answer a
question about the harness with a fact about the target.

| | harness environment | target environment |
|---|---|---|
| what it is | plugins, tools, gates, skills, the loop, the door cycle, the operator channel, the harness's own upgrade path | the code under audit: scope list, maps, coverage rows, findings, triage, program terms |
| home | `env/`, `scripts/`, `plugins/`, `config/`, `docs/` | `audits/<run>/`, `maps/<run>/`, `targets/<repo>/` |
| direction file | `env/ENV-DIRECTION.md` | `audits/<run>/NEXT.md` |
| inventory | `env/ENV-INVENTORY.tsv`, `env/SKILLS-AUDIT.tsv` | `audits/<run>/IN-SCOPE-MAP.tsv`, `LANG-MAP.md` |
| upgrade | `env/UPGRADE.md` (plugins, skills, provision, profile links) | `audits/<run>/TARGET-UPGRADE.md` (does the target code have an upgrade path at all) |
| a defect here is | a harness gap: a tool nobody runs, a skill nobody can dispatch, a guard with two implementations | a target finding: a value or authority delta reachable by an actor |

The split rule: an artifact is a harness artifact when removing the target would leave it unchanged.
`DOORS.tsv` and `TRIAGE.tsv` stay with the run because they record *this run's* cycles and claims;
`doors.py` and `program_terms.py` live in `scripts/` because they are tools.

Moved here on 2026-11-16 after the operator pointed out that harness findings had been recorded
inside the target run: `ENV-AUDIT.md`, `META-GAPS.md`, `DIRECTIVE.tsv` (from `audits/relay-20261115/`)
and `doors.py` (to `scripts/`). The old paths hold a one-line pointer so earlier citations still
resolve.
