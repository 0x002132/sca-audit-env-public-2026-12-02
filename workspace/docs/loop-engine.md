# Loop engine (2026-11-11)

The blind failure this replaces: an agent that reads its own corpus, agrees with
itself, and reports a finding no execution ever produced. The fix is not more
prompting. It is a loop whose every step is fed by a file that can disagree with
the agent — a gate exit code, a failing assertion, an untouched edge.

## Four loops, four different signals

| Loop | Unit | Signal that can say "no" | Where it lives |
|---|---|---|---|
| L1 site | one edge site or state writer | `eval.py --rows` exit code, `run_check`, `poc_lint`, a failing Foundry assertion | `audits/<run>/round*/COVERAGE.tsv` |
| L2 lesson | one refused row | the refusal text itself: `attempt=` missing, `defeat=` missing, `ticket=` missing, thin `analysed` | `LOOP.jsonl` + `AGENTS.md` rule table |
| L3 curriculum | which site to open next | counted gaps per reason, not the model's preference | `scripts/loop_next.py` |
| L4 judge | the round's claims | a second session that sees only artifacts and the trace | `poc_lint`, `lead_review`, `ralph` child verdict |

Only L1 produces evidence. L2 changes behaviour, L3 changes direction, L4
refuses a claim. A loop that skips L1 is self-talk with a timer.

## The driver

```bash
python scripts/loop_next.py --run audits/v4lend-evm-2026/round9 --record
```

It prints the gate verdict, the coverage counts, one next objective and a
`continue`/`stop` decision, and appends that decision to `LOOP.jsonl`. Exit 0 =
continue, 2 = stop. `--max-rounds` (default 20) and `--stagnation-n` (default 3)
are the bounds.

Decision rules, all measured:

- **done** — the row gate exits 0 and no unit is bare, thin, unticketed or prose.
- **stop / budget** — `LOOP.jsonl` already holds `max-rounds` entries.
- **stop / stagnation** — the last `n` rounds closed exactly the same rows
  (`valid_rows`, `refuted_bare`, `blocked` unchanged). Retrying is then forbidden:
  change the objective or record a fixture ticket.
- **continue** — otherwise, with the cheapest closable gap first:
  bare refutation (one field from valid) -> thin row -> unticketed block ->
  prose claim -> untouched edge.

Cheapest-first is deliberate: it raises `rows_valid` before it spends a round on
a new site, so the metric moves early and a stall is visible early.

## Wiring: how an objective reaches the session without a human

One driver, two surfaces: `scripts/loop_next.py` on the command line and the `loop_step` tool
from `dsh-audit-tools`, both reading the same driver so the CLI and the agent cannot disagree:

- **`loop_step` tool** (on demand, in-turn): `loop_step({ run, record })` returns
  the same JSON the CLI prints; `record: true` appends to `LOOP.jsonl`.
- **heartbeat** (when idle): every `HARNESS_LOOP_MS` (default 300 s) it runs the
  driver on `HARNESS_LOOP_RUN` (default `audits/v4lend-evm-2026/round9`), skips a
  busy session, and prompts the lead with the objective, the feedback and the one
  command to run next. No user input is required.

The anti-spin rule lives in the heartbeat, not the model: the signature is
`objective | dispositioned | prose | COVERAGE.tsv mtime`. Three identical
signatures means the session is producing text without moving a row, so it
writes `.state/loop.stop` and stops prompting. `.state/loop.done` is written when
the driver returns `stop/done`. Delete either file to re-arm.

`HARNESS_LOOP_MAX` caps how many repairs a single objective may receive. Set
`HARNESS_LOOP_MS=0` to keep the driver manual only.


## Stop ledger — why work stopped, with a receipt

`python scripts/stop_ledger.py` writes one JSON row per stop to
`.state/stop-ledger.jsonl`. Six reasons, each with a mandatory field:

| reason | must carry | meaning |
|---|---|---|
| `done` | — | the gate or a named artifact says complete |
| `blocked` | `--wait-on` | names the missing fixture, rpc, key |
| `question` | `--ask` | names who must answer |
| `budget` | `--note` | a measured cap was hit |
| `error` | `--receipt` | failing command or `file:line` |
| `stalled` | `--note` | three rounds closed the same rows |

`add` exits 2 and writes nothing when the field is empty. The driver writes rows
itself: `loop_step` and the heartbeat both record the decision, so a stop that
came from the gate is never lost to a forgotten habit. `report --days 7` prints
counts, `share_with_receipt`, and every row that could not justify itself.

## What each outside project contributes

| Project | What to take | What not to take |
|---|---|---|
| [reflexion](https://github.com/noahshinn/reflexion) (3.4k) | the Evaluator -> verbal reflection -> next attempt shape; L2 is that, with the evaluator replaced by the gate | its episodic memory as evidence; a reflection is a lesson, never a finding |
| [Voyager](https://github.com/MineDojo/Voyager) (7.3k) | automatic curriculum: pick the next task at the edge of current skill, from executed feedback and errors; skill library of verified programs | the LLM self-verifier as the last word; here `eval.py` verifies |
| [o11y-dev/reflect](https://github.com/o11y-dev/reflect) (20, Apache-2.0) | the loop contract: task contract -> execution evidence -> review -> installed workflow -> comparable future tasks -> measured impact; skills as versioned procedures with a registry | a hosted dashboard; nothing needs to leave the machine |
| [opencode-agent-harness](https://github.com/MoHelmyNY/opencode-agent-harness) (MIT) | loop-continuation on `session.idle` with backoff, stall watchdog, edit-loop guardrails, subagent cap — and its own 16-task eval with mutation tests | its local-model assumptions |
| [dzianisv/opencode-plugins](https://github.com/dzianisv/opencode-plugins) (MIT) | a hidden judge session that reads the turn and answers PASS/FAIL, then injects the failure back so the turn continues; "78% of stops are premature" | unconditional continuation; the judge must see artifacts |
| [0-SOFT/0-CODE](https://github.com/0-SOFT/0-CODE) (MIT) | external supervisor for OpenCode: one process per turn, shared gate logic, stop on blocker/done/iteration cap/budget cap, file lock against two loops on one project | its roadmap file as the objective source — our objective comes from the gate |
| [anthropics/scone-bench](https://github.com/anthropics/scone-bench) (Apache-2.0) | the scoring idea: a real historical contract, a verifier that must extract value — the closest thing to an external truth for audit skill | nothing to install |

`ralph` already gives bounded fresh-agent rounds (`{"done","summary","handoff"}`);
the driver supplies the objective and the refusal that each round must answer.

## Anti-blindness rules that the loop enforces

1. A claim with no executed trace is `prose`, and prose fails the gate.
2. A lesson reaches `AGENTS.md` only through the provenance table: rule +
   status + receipt. A rule without a receipt is labelled a guess.
3. The judge never reads the finder's reasoning, only `COVERAGE.tsv`, the PoC
   and its `-vvvv` output.
4. Novelty is never an objective. Closing a gap is.
5. Any change to the harness is scored on the frozen set before it stays: run the
   same rows with and without the change, keep it only if `rows_valid` rises.

## Not adopted

- Infinite Plan-Build-Commit plugins that commit and push unattended: they
  optimise activity, not validity, and they touch target code.
- Auto-compaction "continue" loops with no artifact gate: they produce long runs
  that cannot be scored.
- Anything that writes to the audited target outside a PoC directory.

## The stop that leaves no artifact: the closing sentence

Every other stop leaves a file. The sentence that ends a turn leaves nothing, and
it was the single largest cause of work stalling in this workspace: the agent
wrote "next I will close the call-path gap", the turn closed, and nothing ran it.

Three things now make that stop visible and recoverable:

- **The ledger refuses an excuse.** `scripts/stop_ledger.py` has a `promised`
  reason. A promise is not a done state; `report` counts it under
  `promised_not_done` and it never counts as justified, so `share_with_receipt`
  falls when turns end this way.
- **The transcript is read, not self-reported.** `promiseFromTranscript()` in
  `scripts/loop_next.py` looks at the last assistant message: if
  its final part is text (no tool call follows) and the tail matches a promise
  shape (`next I will`, `let me`, `saya akan`, `selanjutnya saya`, ...), that text
  is the promise. This is the part that does not depend on the agent cooperating.
- **A fast tick asks for it by name.** `HARNESS_PROMISE_MS` (default 60 s) calls
  `promiseAsk()`, which quotes the promise back to the lead session and asks it to
  do the work now, or to record `blocked --wait-on <thing>`. The same promise
  repeated more than twice is recorded as `stalled`, so the tick cannot spin.

`AGENTS.md` rule 9 states the discipline: a turn ends on a tool call, not on a
closing sentence.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause. Deleting that sentence is a defect.
