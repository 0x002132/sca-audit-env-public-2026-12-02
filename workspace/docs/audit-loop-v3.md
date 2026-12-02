# Audit loop v3 — one model, one gate, one metric

The audit environment accumulated two incompatible paradigms and five schemas. A run
could satisfy one and fail another, so no result was ever comparable. This file is the
single definition. Anything that contradicts it is stale.

## Why the map did not help
Function and call maps are input, not control. 162 cross-component edges and 637
functions are a document until every one of them becomes an obligation that must be
closed with an attempt. A run that closes 15 rows out of 177 is not 91% complete.

## The loop (7 steps, in this order)
1. **Map** — `edges.py` -> `EDGES.tsv` (162 edges, 17 caller->callee pairs) and the
   state writers per file.
2. **Obligations** — one row per edge site (or per state writer with no edge).
   Never one row per function, never one row per archetype-subcell.
3. **Admission** — a row is admitted only if it names the asset at risk, the invariant
   it breaks, and the cross-boundary element (component / actor / time / parameter).
4. **Fixture** — build the double that can fail before testing. A missing double is a
   ticket, never a closure.
5. **Attempt** — construct the state and run it. A hypothesis without an executed test
   is unverified, not refuted.
6. **Verdict** — one of four, with the fields below.
7. **Marker** — every claim carries `novelty=<class>`: `novel` (no prior report of this
   shape), `variant:<ref>` (same root cause as a reported finding, different site),
   `fix-residual:<ref>` (a fix left the shape open: still payable, but not new knowledge).
   The classes `duplicate:<ref>` and `prior-art:<ref>` are closed: the row is `analysed` with
   the marker, and the shape is not raised again for audit. The marker is a code, not an
   adjective, because a close must show how many claims are new and how many are residuals of
   a known shape (`eval.py` prints `claim_novelty`).

8. **Claim** — only rows with verdict `converted` may become a claim, and only with the
   validity rubric complete.

## The one schema (coverage.tsv)
The schema is the one `scripts/eval.py` enforces (14 columns, this exact order):
`id | surface(file:line) | archetype | asset | invariant | boundary | impact | likelihood | pre | attempt | evidence | verdict | fixture_ticket | claim`
`scripts/arm_brief.py` emits the same header into every arm brief, so an arm's row table and the run ledger are one contract.

| verdict | required fields | forbidden |
|---|---|---|
| `converted` | attempt, evidence (executed poc + `[PASS]` token + `log=` path that resolves), claim carrying `file:line`, `mechanism=M<n>`, `victim=`, `victim_delta=`, `control=`, `privilege=`, `novelty=` | a converted row whose claim measures only the attacker's gain; `privilege=capability-closed` (that is a centralization note); a converted row marked `novelty=duplicate:<ref>` or `novelty=prior-art:<ref>` (a reported shape is closed, never resurfaced) |
| `refuted` | attempt (what state was built), evidence (file:line that defeats it) | citing a guard without building the state |
| `blocked` | fixture_ticket naming the double that is missing, after `provision.py install` was attempted | "out of surface", "too complex", "not reachable", `ticket=none` |
| `untouched` | nothing | any progress claim |
| `analysed` | actor, path, guard=file:line, why= | any coverage claim; it records reasoning, not proof |

## The gate (fail closed)
- **Breadth is not a gate, no line is skipped.** No minimum row count, no obligation to walk
  a lane. Every touched site is converted, refuted, blocked with a ticket, or analysed with
  actor/path/guard/why. A `skipped` row fails the gate.
- `bare_refuted > 0` -> run fails.
- `blocked` rows without a ticket -> run fails.
- A claim missing any of actor / precondition / harm / not_accepted_because / file:line /
  executed output / victim / victim_delta / control / privilege -> not a finding. The victim
  half is measured on the victim's numbers, not on the attacker's gain: a claim that shows only
  the attacker's profit has not named who lost it, and `close_guard.py` refuses it.
- `not_accepted_because` must name the accepted-risk tag or doc that does NOT cover the
  case. "Looks like known behaviour" is not an argument.

## The three metrics (and the one refused)
1. `rows_valid / rows_total` — closed with an attempt, regardless of outcome.
2. `fixture_tickets_open` — the environment backlog, which is the real environment KPI.
3. `claims_valid` and of those `claims_novel` (outside corpus + held-out findings).
Refused: hypothesis count, cell count, "reached" count. They rise while validity does not.

## Mapping from the old artefacts (nothing is lost, nothing competes)
| old | new field |
|---|---|
| `HYPOTHESES.json` entry | `attempt` draft of a row; never a claim |
| `DISPOSITIONS.json` status `guarded` | `refuted` with attempt= |
| `DISPOSITIONS.json` `read, no finding` | `untouched` (was invalid as a disposition) |
| `effort_gate` executed_coverage | `rows_valid / rows_total` |
| `corpus_gate` mechanism coverage | fixture/fixture ticket evidence only |
| `reached.json` | `blocked` rows, one per reached surface |
| `claims.json` | `claim` column + rubric fields |

## Direction
Severity first: rows whose invariant guards money or a protection go before rows whose
violation is dust. Novelty is a by-product of the boundary requirement, never a target.
The loop stops on coverage, not on the feeling that nothing is left.

## Acceptance test: does the construction cover the 28?

"Find all 28" is not a valid criterion for a blind agent — it cannot be told them, and
telling it invalidates the run. The valid criterion is **coverage with an attempt**:

Pass only when, across every shard, `converted + refuted(with attempt)` accounts for every
mechanism class the enumeration claims to cover (28 in that fixture): `untouched == 0` and
`bare_refuted == 0` in `eval.py --deficiencies`.

- `untouched` means the construction never brought that class to the agent — an
  enumeration defect, which is the largest measured gap (26 of 28 in eval-04).
- `bare_refuted` means the agent looked and closed without building the state — a
  discipline defect (162 of 177 rows in eval-05).
- `converted` is the only outcome that produces a claim, and it is expected to be rare.
  A pass therefore says: every known class was attempted, not that all were exploitable.

Until that test passes end to end, no claim that the construction "works" is admissible.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause. Deleting that sentence is a defect.
