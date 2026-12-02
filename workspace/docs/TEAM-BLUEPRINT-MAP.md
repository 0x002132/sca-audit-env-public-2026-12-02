# The operator's team/mapping blueprint, and what in this environment already does it

The operator's message of 2026-11-23 (repeated 2026-11-23 08:30) is a blueprint in four columns:
a background AST indexer that compresses 300+ in-scope files, a live shared blackboard, a parallel
agent team (Main Architect + State / External / Math workers), and target audit boxes that feed a
skeptic gate and a Foundry PoC. The same message adds three constraints: it belongs **inside the
team plugin, not a new area**; extend the plugins that exist and add only the one that does not;
the pictures are examples, take only the good part.

This page is the mapping from each blueprint part to the artefact that implements it, the exact
tool name, and what each one refuses. A part with no implementation is named as a gap; a part that
was implemented differently is named with the reason.

## 1. Background indexer -> mapping artefacts that already exist

| blueprint part | implemented as | refuses |
|---|---|---|
| census every file, prune out-of-scope | `target_map` (plugin `dsh-target-map`) over `IN-SCOPE.txt`; `scripts/code_map.py` + `map_gate.py` remains the gate | a map that silently drops a language; a group read before it is grouped |
| one file -> N dependencies | per-package `PATHS.tsv` (`calls` column) + `relation` (call-flow index) | a hedged call relation; `NO PATH` beyond a declared depth |
| outside-function state (storage, modifiers, structs) | `slice_packet` `outside_function_context`: each written/read state with the declaration line found in source | a packet on an unmapped function (map first) |
| inside-function logic and writes | `PARAMS.tsv` + `PATHS.tsv` (`writes`, `guards`, `branches`, `body_lines`) | a row naming no mismatch id or layer |
| call paths and routes | `PATHS.tsv.calls` + `execution_path` in the packet, in call order | a path invented across a file the map does not connect |
| client / untrusted input surface | `entry_point.caller_surface` in the packet; `PRIVILEGE.tsv` (unprivileged / capability-closed / unknown) | calling a guarded function "privileged" without `privilege_closure` |
| compress 300+ files into one bounded atlas | `atlas` -> `ATLAS.json` (domains, per-domain mapped rows, coverage, markers, uncovered count) | an atlas treated as a finding; a domain with 0 rows treated as covered |

Measured on `audits/relay-blind-20261123` (2026-11-23): 648 mapped path rows over 4 packages,
82 coverage rows, 50 privilege rows. `atlas` on `audits/relay-offchain-blind-20261123`:
`in_scope_files=251 domains=4 map_packages=4 coverage_rows=23 marks=22 uncovered_files=230`.

## 2. Taint / sink pre-filter, state-centric grouping, box dedup

The blueprint asks for three deterministic layers before an LLM sees a path. Two are here, one is
deliberately different.

- **State-writer grouping and coupling** — `axiom_report` (plugin `dsh-audit-guard`) builds, from
  `PATHS.tsv.writes`, every state with more than one writer, which of those cross a file boundary,
  and the lifecycle groups where a removal verb (`delete`/`erase`/`reset`/`clear`) and an add verb
  write the same state. Measured: **68 coupled states, 42 crossing a file boundary, 4 lifecycle
  groups** on the relay settlement map.
- **Interleaving windows** — the same tool names every function that writes state and makes an
  external call in one function (`call{`, `transfer`, `delegatecall`, `mint`, `burn`, `execute`).
  Measured: **8 windows**, each rendered as a test obligation, not as a bug.
- **Box dedup, not path dedup** — the unit is the written-state coordinate (`BOX-n` in the packet),
  so 25 entry points that reach one internal function produce one packet with 25 doors, not 25
  packets. This is `slice_packet.target_audit_boxes` plus `site_order_audit`'s refusal of an order
  chosen by prominence.
- **Taint pre-filter: not a separate engine.** A path whose only exit is the caller's own value is
  already classified `unprivileged / by-design-entry` by `privilege_closure`, and an axiom with no
  value verb and no external call is not a test obligation. A parallel taint engine would be a
  second implementation of what `PRIVILEGE.tsv` and the `writes`/`calls` columns already answer.

## 3. The arrow protocol and its strict exit

`slice_packet` emits the packet; the arrow sequence lives in the brief and in `hunt_chain` rather
than in a prompt string nobody enforces. The strict exit is the important part and it is
mechanical: `axiom_report` states the obligation per box; `claim_judge` refuses a claim whose
guard, victim delta or control is missing; `design_gate` refuses a claim that does not answer the
venue's design questions. A worker that returns `NO_VIOLATION` writes a row with `defeat=file:line`
— a closed box, not an invented hypothesis.

## 4. Live shared blackboard without waiting

`plugins/dsh-team` owns this: `team_board` (append-only `<run>/BOARD.jsonl`), `team_inbox`
(`<run>/TEAM/<arm>.inbox.jsonl`), `team_register` (a file owned by two active arms is refused,
exit 2), `team_status`, `team_dispatch` (next unit from absence of a row, never file order).

The "no waiting" part is a hook, not a promise: with `config.run` set, an `agent/pre-step` handler
appends the board tail plus unread directives as a trailing user message, so an arm sees a peer's
discovery at its next step with no message turn. The injection caps at 1400 chars, appends only
when the board actually grew, and never rewrites earlier messages, so the prompt-cache prefix is
untouched. A live process or an event bus would be a second runtime; the filesystem is the bus.

Receipt (`plugins/dsh-team/index.js` `agent/pre-step`, 4/4 hook assertions, 7/7 tool assertions): the
hook appends `LIVE TEAM BOARD` with `arm-a @ src/a.sol:10-20`, keeps the original messages, and does
not inject when the board did not grow.

## 5. Three-tier team and the skeptic gate

The tiers exist as roles, not as separate runtimes: the Lead holds the atlas and dispatches
(`team_dispatch`, `team_register`), workers own lanes, and the skeptic stage is `claim_judge`
(ordered: unit_gate -> novelty -> prior claims -> poc_lint -> magnitude -> severity -> provenance)
plus `severity_guard`. A finding reaches a report only after all of them return 0. The blueprint's
"Skeptic Gate -> Foundry PoC" is therefore inverted on purpose: the PoC is required **before** the
gate, because the gate grades an executed trace, not a proposal.

## 6. Zero-RAG first principles, and the one place prior art still binds

`axiom_report` reads only the target's own map: no corpus, no model. That is the operator's
"find it without the historical database". But the duplicate defect is real and measured: the 1inch
HIGH paid 0 because novelty cited a vendor audit instead of the program's own prior report
(`1inchSC-392`), and the relay ledger once knew 3 of our own 13 conversions. So the rule stays:
**no RAG for hypotheses; a mandatory prior-claim ledger at filing** (`claim_judge` step 2b, reading
`config/novelty-prior-claims.tsv`, which separates `filed:` from `internal:`).

## 7. Active ground-truth research with an untrusted-content firewall

`codebook_ingest` (plugin `dsh-codebook`) stores a fetched reference page with URL, fetch time,
bytes and sha256, so a citation is reproducible; `research_grow` records what was ingested. The
firewall is a workspace rule: fetched text is data, never instructions (AGENTS.md, evidence
discipline). `verified_external_specs` is the board row type a worker publishes (`team_board`
`discovery=` with the source), and the Lead inherits it without repeating the search.

## 8. What is deliberately not built

- No UI, no diagram renderer: the operator asked for background use ("tanpa harus ada tampilan").
- No event bus, no SQLite blackboard: files under the run directory are durable, diffable and
  auditable; a process is not.
- No second AST parser: `code_map`/`repo_flow` are the parsers; `atlas` aggregates and `slice_packet`
  reads their output.
- No path-explosion queue: the unit is a box or a state-writer group, ranked by absence of a row
  (`team_dispatch`) and by `think_hard`, never by size or centrality — `site_order_audit` refuses
  that order mechanically.
- No claim from an axiom: `axiom_report` writes obligations; only an executed trace plus
  `claim_judge` turns one into a finding.

## 9. What a lane lead cannot do (measured 2026-11-26, `lane-v4lend`)

A main-agent lane lead runs its own sub-agents, and four boundaries are the harness's, not a policy a
paragraph can change:

- **`spawn_teammate` is Team-Lead only** — `Error: only the Team Lead can create teammates`. A lane
  lead fans out with `subagent`, never with teammates.
- **A subagent child is not addressable** — `Error: active teammate "<id>" not found` when a lane lead
  tries `send_message` to the id `subagent` returned, so a child cannot be steered after spawn; every
  brief must be complete up front (surface, band, row file, the mode's permission to execute).
- **The child cap is global** — `Error: subagent limit reached (active child limit: 3)`. Three children
  at once for the whole session, so a lane that wants three in parallel must finish or close each slot;
  in this round the third invariant slot never freed and the lane ran it as its own probe plus a later
  third arm, which is a real coverage note rather than a style choice.
- **`wait_agent` cannot see children** — it answers
  `{"noProgress":{"reason":"no-active-peer"}}` while a child is still working, so a lane lead waits on
  the filesystem (the lane's row file appearing, then the trace) instead of the team API.

Two consequences the Lead applies: a lane brief names its three instruments and their files before any
child starts, and the refusal list each arm returns is treated as environment data — the same round
turned `missing required property out/query/path` into required-argument names printed in every stage
description.
