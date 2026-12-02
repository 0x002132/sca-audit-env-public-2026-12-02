# The audit loop — rows, verdicts, gates

`docs/audit-loop-v3.md` is the definition of the loop. This page is the operational contract a round
applies; nothing here or elsewhere defines a competing unit of work, gate or metric.

- **Unit**: one row per cross-component edge site (`audits/cetus-sui-20261113/EDGES.tsv`) or per
  state writer that has no edge. Not a hypothesis, not a function, not a subcell.
- **Verdicts**: `converted` | `refuted` | `blocked` | `analysed` | `untouched`. `refuted` needs `attempt=`
  (the state that was built, a token subset of `pre`) and `defeat=file:line`, and may not admit the
  strongest form was unmeasured
  (`eval.py`'s NEAR_FORM refusal turns it into `analysed`; four blind arms closed their nearest miss
  that way on 2026-11-21). `blocked` needs `ticket=<fixture>`, never "too complex". `untouched` is a
  gap, never a pass, and `read, no finding` is not a disposition.
- **No line is skipped.** Every site touched carries `converted`, `refuted` (attempt= + defeat=),
  `blocked: ticket=`, or `analysed` with `actor= path= guard=file:line why=`. `skipped` is refused.
  This binds the Lead too: an area it does not open is named untouched in the handoff, never
  presented as inspected.
- **Scope is closed.** Only the program's listed files are auditable (`IN-SCOPE.txt`); `run_check`
  refuses a cited `.sol` outside it. Dependencies and unlisted helpers are context, never a surface.
- **Gate (fail closed)**: `python ./audits/<run>/eval.py --rows <coverage.tsv>` exits 1 on any bare
  refutation or unticketed block.
- **Metrics**: `rows_valid/rows_total`, `fixture_tickets_open`, `claims_valid`. Refused as metrics:
  hypothesis count, cell count, "reached" count.
- **Retired as gates**: the old hypothesis / effort / corpus gates are diagnostics. The corpus is
  prior-art evidence, never a coverage obligation.
- **Severity** follows the venue's matrix (`docs/TARGET-LEVEL.md`), never a formula; **novelty** is a
  by-product of the boundary requirement (component / actor / time / parameter).

## The row contract, in columns

A `COVERAGE.tsv` row carries exactly fourteen tab-separated columns, in order: `id`, `surface`
(repo-relative `file:line`), `archetype`, `asset`, `invariant`, `boundary` (L1 function / L2 usage /
L3 cross-component / L4 input-output), `impact`, `likelihood`, `pre`, `attempt`, `evidence` (0..4),
`verdict`, `fixture_ticket`, `claim`. The `claim` column carries the mechanism id (`mechanism=M<n>`
from `config/defi-mechanisms.tsv`), the novelty marker (`novelty=novel|variant:<id>|fix-residual:<sha>`,
or `prior-art:<id>` on an analysed row), the measured numbers, `actor=`, `path=`, `guard=`, `why=`,
and for a refutation `defeat=<file:line>`. There is no separate `coverage`, `mechanism`, `novelty` or
`notes` column; a fifteenth field means a stray tab and the row is unreadable.

The two set columns are literal, not prose: `eval.py` splits `pre` and `attempt` on `,`, `;` and `|`
into tokens and computes `coverage = |attempt ∩ pre| / |pre|`, requiring `attempt` to be a subset of
`pre`. Sentence text produces tokens that never match, so coverage is 0.00, a `refuted` row stops
being closed surface and a `converted` row is refused for missing its precondition set. Write the
same token spelling on both sides, for example `pre={hook-registered,balance-400e18,delegate-bob}`
and `attempt={hook-registered,balance-400e18}`; put the sentence describing what was done in
`claim=`, never in `pre=` or `attempt=`.

`scripts/merge_coverage.py` is the only writer of a run's `COVERAGE.tsv`: lanes write
`COVERAGE.<lane>.tsv`, the Lead merges, and `--check current` proves the merged ledger is the one the
lane files describe.

## What a row must name

- **a mechanism** (`M<n>`) — a claim that cannot name its mechanism is not a claim (rule 24);
- **a victim who is not the actor** — a harm on the actor himself, or one that needs a privileged
  precondition, is a precondition, not a band (rule 23, `blind_guard` 3f);
- **the state it built** (`attempt=`) and, for a refutation, the `defeat=` line that shows the exit;
- **the layer** it tests, because the paying sites are the cross-component ones (L3) and the
  composition ones, which per-bounds probes cannot see;
- **the identity it breaks, when the harm is accounting** — `identity=<the program's own arithmetic>`
  such as `sum(balances)==balanceOf(pool)`, `cap==consumed`, `rate*time==refill`,
  `totalVoting==sum(votes)`, `reward_per_unit*balance==accrued`, plus the measured value on each
  side. A harm described with a balance/rate/share/cap/budget/solvency word is an accounting claim
  whatever `critical_shape=` it carries, and `severity_guard` refuses it without `identity=`.
  Measured basis: of the 775 finding-shaped corpus criticals accounting is 30% and theft 13%, and
  near-duplicate titles disagree on root in 96% of pairs (`docs/CRITICAL-CORPUS-READ.md`).
- **the impact direction it carries** — `direction=` one of the five (operator 2026-11-24,
  m02470/m02471): `P->U` protocol to any user, `U->U` any user to any user, `U->P` any user to the
  protocol, `U->{U,P}` any user to both, `A->U{impact U,P}` protocol code/function or authority to any
  user with impact on user and protocol (`docs/IMPACT-DIRECTIONS.md`). The direction the protocol's own
  books cannot see (D2, D4) is the one it is impossible for the protocol to find, and the one this hunt
  targets. A folder dispositions all five; a direction with no row creates the unit, it does not stay
  silent, and the close note carries the per-direction count plus the reason for any zero.

## Executed evidence is mandatory for every closed row (operator rule, 2026-11-24)

A row is closed only with `evidence>=3` and a `trace=<path>` that exists under the arm's `poc/`
directory. `analysed` and `refuted` are not exemptions: a guard readable in source is a hypothesis
until a test shows it firing. A row that cannot be executed today is `blocked` with
`ticket=<command> exit=<code>`, never `analysed` with evidence 1-2.

`scripts/eval.py` enforces evidence>=3 only for `converted`, so a lane can currently merge
empty-reading rows as analysed/refuted and still exit 0 (measured: nado r9 win lane 3/14 executed,
triage 9/14). Until a plugin gate refuses it, the Lead refuses to merge a lane whose analysed or
refuted rows carry evidence<3 and sends the lane back for execution. `eval.py --rows` exit 0 is not
evidence that the lane executed.

## Two row kinds: claim row and file-disposition row (operator rule, 2026-11-24)

"No file is skipped" and "every closed row is executed" pull in opposite directions when a file
carries no value exit: an interface, a constants file, a mock. The ledger resolves it with two kinds
of row, and a lane states which kind it filed:

- **claim row** — a candidate site. `converted`, `refuted` or `analysed` with `evidence>=3`, a
  `trace=` under the arm's `poc/`, and the measured numbers. This is the only kind that can carry a
  band, and the only kind a report may cite.
- **file-disposition row** — a file with no candidate. Verdict `analysed`, `evidence=2`, and the
  claim carries `actor=`, `path=<function at file:line>`, `guard=<file:line>`, `why=<why no
  third-party value exit survives here>`, and `reading=<the functions and declarations actually
  read>`. It closes the file's coverage and nothing else: it cannot become a claim, a report row or
  a composition partner without being re-opened as a claim row.

A file-disposition row is dishonourable when the file does contain a value exit and the row uses
`evidence=2` to avoid executing it; that is the case the Lead's merge check looks for, and the file
is sent back. Measured receipt for why this section exists: nado r9 folder 1 (`core/contracts/`, 48
in-scope files) closed with 14 files covered and 39 with zero rows — including `PerpEngine.sol`,
`ClearinghouseLiq.sol` and `OffchainExchange.sol`. The close was withdrawn; a folder is closed only
when each in-scope file carries a claim row or a file-disposition row.

## A jump is a function, and it carries the reason it was not rowed

`close_guard` matches coverage surfaces to ROLE-MAP line ranges, so a file-disposition row covers the
functions above its cited line and leaves the rest abandoned. The second kind of record is
`JUMP-LEDGER.tsv` (columns `source`, `to_function`, `reason`, `covered_by`): one entry per production
function that is deliberately not separately rowed, with the row that carries the file's surface and
the measured reason. A jump is not a skip of the file — the file's other rows are what makes it
legible. Measured receipt: relay-periphery r9 had 41 abandoned functions from 8 covered by 14 rows;
the ledger named each helper (`_getCallsHash`, `_getFundingHash`, `_getRelayerWitnessHash`, the
NonTstore twins, the ERC721/1155 receiver hooks) with the row that owns its surface, and close_guard
then read 49/49 covered, 0 abandoned.

## Folder close and repo close are different gates (measured 2026-11-24)

`scripts/eval.py --rows --close` is a REPO-level gate: it fails on `0 converted claims`, which is
right for a round that says the repo was audited and wrong for a folder that was read and did not pay.
A folder close is judged by `close_guard` (no abandoned production function), `skip_guard` (no
zero-row in-scope file), `close_lint` (the note names gaps, stop and direction) and
`claim_ledger_check` (the counts). Measured receipt: relay-periphery r9 folder
(`targets/relay-periphery/src`, 10 files, 2004 lines) closed 14 rows (11 analysed, 3 refuted, 0
converted), 49/49 production functions covered, 0 zero-row files, close_guard exit 0, eval --rows
exit 0, eval --close exit 1 on `0 converted`. Both numbers are quoted, and no row was converted to
make the repo gate green: a folder that does not pay is a measured fence, not a failure of the gate.


## The row gate is a tool, not a script

`eval_rows` applies the contract above inside the plugin body: verdict vocabulary, `pre`/`attempt` coverage algebra, the converted evidence bar, blocked tickets, the analysed tuple with template reuse, duplicate ids and evidence 0..4. `scripts/eval.py` remains the reference implementation and the `rule_run` entry; a bare `python3 scripts/eval.py` is refused by `env-mediation` with the `eval_rows` name in the message. `gate_canary` plants ten fabrications in a copy of the ledger and grades `CAUGHT | MISCAUGHT | ESCAPED` against the rule each mutation should trip, so the gate is tested by attacking it.

`rows_valid` excludes an `untouched` row: untouched is a gap, never a disposition, so it cannot raise the valid count. Measured parity on `audits/ember-20261123`: both the tool and `scripts/eval.py --rows` report `rows_total 78 rows_valid 72 ratio 0.923 mean_coverage_of_closed 0.966` (6 untouched, 0 skipped). Every summary line starts `eval_rows: <ledger> build <sha1-12>`, and that hash is captured once when the plugin module is imported (`MODULE_BUILD`), so it names the code answering rather than the file on disk: after an edit the old build keeps reporting until one restart, which is the same seam `plugin_manager` names `restart-required / unmanaged-plugin`.

## Mechanism disposition before a close

`scripts/line_attention.py` reads `<run>/MECHANISMS.tsv` and exits 1 until every id in
`config/defi-mechanisms.tsv` is either named by a row (`mechanism=M<n>` in the row text) or dispositioned
in that file. Columns: `id`, `area`, `mechanism`, `status` in {`attended`, `not-applicable`}, `basis`.
`basis` names the row that attended the mechanism, or the measured absence that makes the mechanism
inapplicable to the in-scope files (a searched construct, not an opinion). Start from
`config/MECHANISMS-template.tsv`; a mechanism left blank is unattended, which is the refusal, not a pass.

## Measurement, citation and the receipt matcher

Two conventions, because a gate reads them differently:

- `key=value` is a MEASUREMENT. `skip_guard` extracts every `key=NNN` token from a row's claim and
  requires it to appear literally in one of the receipts the row cites (`trace=` **and** `log=`
  are both searched, since a measurement usually lands in the `-vv` capture while `trace=` carries
  the `-vvvv` run). Write the numbers you measured this way — `delta=400 gas=569889 before=1000`.
- `file.sol:NNN` is a CITATION. A bare `symbol :NNN` is read as a line reference and is not searched
  in the trace. Cite every guard and defeat line in full (`targets/.../RelayExecutor.sol:276`), never
  as a slug that embeds a path (`derived-at-RelayExecutor.sol:276` is parsed as a path and refused by
  `surface_check`).

Hex payloads (`0x…`, `hex"…"`, bare hex words) and `yyyymmdd` run ids are stripped before extraction,
so quoting raw encoded bytes in a claim cell no longer manufactures a "number not in trace" gap. The
repair and its measurement are recorded in `env/ENV-ASSESSMENT.md` (defect 2, 2026-11-25).

### Captures are append-only evidence

A row's `log=`/`trace=` points at a file that must keep containing the passing line the row cites.
Overwriting a capture (new harness, same filename) silently invalidates every row that cited the old
one, and the ledger will not tell you. Rule: a new harness gets a new capture filename; before a row is
appended, its id is checked against the ledger and every `test_` name it cites is checked against the
capture. Receipt: `audits/relay-core-20261125/MAP-NOTES.md` (2026-11-25), where the repair was verified
name by name (201 cited tests, 178 captures, 0 missing).
