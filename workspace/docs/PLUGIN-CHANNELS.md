# Plugin channels — a tool is not the only way a capability reaches the model

Measured 2026-11-26 by applying every module under `plugins/dsh-*` with a proxy context and recording what it
registers (`.state/probe/channels.mjs`). The count is what the plugin registers at load, not what the docs claim.

| plugin | tools | tool names | context (assembled bytes) | hooks |
|---|---|---|---|---|
| dsh-audit-guard | 16 | `severity_guard run_origin_guard claim_judge axiom_report skill_factory env_prune prose_guard skill_research plugin_install_audit plugin_usage db_independence doc_hygiene site_order_audit guard_status eval_rows gate_canary` | — | `tools/pre-execute`, `tools/post-execute` |
| dsh-audit-tools | 9 | `loop_step audit_state knowledge_forge fixture_scaffold sight_pack run_check poc_lint research_grow lead_review` | — | — |
| dsh-codebook | 10 | `codebook_build codebook_label codebook_find codebook_explain codebook_areas codebook_ingest findings_logic corpus_digest fault_implications codebook_stats` | — | — |
| dsh-claim-gates | 8 | `design_gate novelty_gate impact_check by_design_check fixture_index impact_chain upgrade_diff patch_archaeology` | — | — |
| dsh-target-map | 8 | `target_map role_map lane_plan relation privilege_closure atlas slice slice_packet` | — | — |
| dsh-team | 6 | `team_register team_board team_inbox team_status team_dispatch team_claim` | — | `tools/pre-execute` |
| dsh-rule-runner | 4 | `rule_list rule_map rule_run rule_enforcement` | — | — |
| dsh-skill-forge | 4 | `skill_list skill_read skill_check skill_link` | — | — |
| dsh-repo-graph | 3 | `repo_graph group_status group_next` | — | — |
| dsh-skill-author | 3 | `skill_scaffold skill_invariant_check skill_gate` | — | — |
| dsh-blind-guard | 2 | `blind_guard actor_census` | — | — |
| dsh-directive | 2 | `directive_normalize line_attention` | — | — |
| dsh-program-terms | 2 | `program_terms external_fact` | — | — |
| dsh-skip-guard | 2 | `skip_guard close_guard` | — | — |
| dsh-technique | 1 | `technique_ledger` | — | — |
| dsh-learn | 1 | `learn` | `learned-playbook:1680` | — |
| dsh-thinking | 10 | `think_reuse think_protocol think_hard think_check think_era env_contract submitted_marks prior_shapes hunt_chain compose_pairs` | `audit-discipline-habit:4771`, `agent-flow:8106`, `audit-procedure:5714`, `run-map:802`, `audit-skills:11094` | `tools/post-execute` |
| dsh-stage | 0 | — (registers the ten dispatchers over the captured definitions) | — | `tools/pre-execute`, `tools/post-execute` |
| dsh-audit-preset | 0 | — | — | — |

`plugins=19 tools=91 sections=6 context_bytes=32447 (framing excluded) hooks=4 plugins`.

## What each plugin actually carries, and what it costs (measured 2026-11-26)

`.state/probe/plugin-channels.mjs` applies all 19 modules, joins `.state/plugin-usage.jsonl`
(32,228 logged calls) and prints bytes and calls per plugin. The registration grew to 92 tools /
55,161 B of descriptions / 7 sections / 39,650 B of context / 7 hooks / 94,811 B of plugin text.

The first fact is the answer to "does the token go through every plugin": **no**. Two plugins carry
context and the other seventeen carry none until a tool is called.

| plugin | calls | text bytes | B per call | verdict from the measurement |
|---|---|---|---|---|
| dsh-stage | 884 | 17,557 | 19.9 | load-bearing shim; the param-forwarding defect was the top friction, now refused before the action |
| dsh-rule-runner | 880 | 1,187 | 1.3 | cheapest high-traffic channel; keep |
| dsh-audit-guard | 637 | 10,387 | 16.3 | `eval_rows` is the row gate; keep, its three defects were repaired today |
| dsh-team | 323 | 1,705 | 5.3 | keep |
| dsh-target-map | 320 | 3,416 | 10.7 | `slice`/`atlas`/`slice_packet` are the mandated eye; keep |
| dsh-codebook | 178 | 4,397 | 24.7 | underused relative to its cost; keep until a round calls `codebook_areas` and reports no gain |
| dsh-thinking | 114 | 38,125 | 334 | **worst ratio in the set** — 85 % of plugin context for 0.35 % of plugin calls; its sections are the always-on protocol, so the cost is the protocol, not the calls. `audit-skills:11,094` is the first candidate to cut (the skill catalog also lists it) |
| dsh-skip-guard | 101 | 1,116 | 11 | keep: it and `blind_guard` gate the close |
| dsh-blind-guard | 101 | 1,064 | 10.5 | keep |
| dsh-claim-gates | 63 | 2,975 | 47.2 | keep; `severity_guard` was dead through the facade, repaired |
| dsh-directive | 47 | 938 | 20 | keep |
| dsh-program-terms | 35 | 1,226 | 35 | keep |
| dsh-skill-author | 17 | 831 | 48.9 | merge candidate with dsh-skill-forge (7 tools, one family, 1.9 KB) |
| dsh-learn | 16 | 7,216 | 451 | one call in 2,000, but its 5,941-byte playbook is read at every assembly — value is the assembly, not the calls; repaired today |
| dsh-repo-graph | 11 | 872 | 79 | keep only for multi-repo targets |
| dsh-skill-forge | 7 | 1,084 | 155 | merge candidate with dsh-skill-author |
| dsh-technique | 3 | 715 | 238 | merge candidate: its ledger is the same data family as dsh-learn's `effect` |
| dsh-audit-preset | 0 | 0 | — | **delete candidate**: registers nothing measurable; it is a bundle/preset edit, not a tool |

Non-plugin calls are 28,491 of 32,228 (**88.4 %**): `bash` alone is 15,807 (49 %), then `read` 5,816,
`grep` 1,305, `edit` 1,276, `compress` 1,201. Plugin tools are 3,737 (11.6 %). So the plugin layer is
not the throughput channel — it is a thin gate layer over a shell-driven loop, and a plugin that pays
context bytes without gating a close is paying for nothing.

A deletion is not proposed here: rule 26 needs `env impact_check <path>` and a verdict in
`env/ENV-ASSESSMENT.md` before any of the four candidates above is removed or merged.

## The four channels and what each costs

| channel | how it reaches the model | cost | fails when |
|---|---|---|---|
| **tool** | the model must elect it, then the harness runs it | one call of the model's attention and one round trip; measured plugin share **10.4 %** of 27,279 logged calls, ad-hoc bash 47.1 % | the model does not call it, or the model has no function-calling; a tool nobody calls does not exist |
| **context** (`systemPrompt.section` / `promptContext`) | the harness assembles it into the prompt **before** the API call | tokens on **every** turn (measured: `agent-flow` 8,106 B, `audit-skills` 11,094 B, `audit-procedure` 5,714 B, `audit-discipline-habit` 4,771 B, `learned-playbook` 1,680 B, `run-map` 802 B) | the section is too long (budget) or stale (must state current truth) |
| **hook** (`tools/pre-execute`, `tools/post-execute`, `agent/created`, …) | the harness fires it on a lifecycle event, no election | no tokens until it acts; it may write state or refuse | the event never fires for the path, or the hook throws (it must swallow) |
| **data** (files, `config/*.tsv`, `docs/*.md`) | inert until a tool or a section reads it | zero at assembly | nothing reads it — then it is decoration |

`dsh-audit-preset` is data (a bundle list). `dsh-stage` is a hook plus the captured definitions. Everything
else in the table is a tool surface, and the two that carry context (`dsh-thinking`, `dsh-learn`) are the only
places where this environment can make the model smarter **without the model asking**.

## Why this matters for a model behind an API key

The harness builds the request, so the **context** channel is model-agnostic: Claude, Gemini, GPT or DeepSeek
behind a key all receive the same assembled sections byte for byte, and the same hooks run for each. The
**tool** channel is the only one that depends on the model: it needs function-calling support, and it needs the
model to decide the call is worth it. That is the measured reason this environment looked stagnant — its
knowledge was almost entirely behind the tool channel (`plugin_share=10,4 %`, `eyes=1,4 %` of calls) while the
ecosystems that keep developing put their index in the prompt and their reflexes in hooks.

So the rule for anything new: **does it have to be chosen?** If the answer is no, it does not belong in a tool.
A prompt section, a hook and a data table reach every model without a vote.

## Who owns each block of the assembled prompt (measured 2026-11-26)

The question "does context come through every plugin?" has a measured answer: **no, and it should not.**
Of the 21 installed plugins, two carry prompt context, four carry lifecycle hooks, seventeen carry
tools, and the rest are data. Measured by applying every module with a recording context
(`.state/probe/prompt-attribution.mjs`):

| block | owner | bytes | proof |
|---|---|---|---|
| `harness:identity` | DSH itself | 48 | `dsh-system-prompt/lib/index.js:228-232` — the only prompt section the harness registers |
| `deployment:persona-prefix` / `-suffix` | DSH, from the profile | 0 / 0 | `personaPrefix` is unset in `/root/.dsh/profiles/web/cordis.patch.yml`, so both sections are empty |
| runtime context (cwd, sandbox policy, approval policy, time) | DSH, per step | per step | `dsh-system-prompt/lib/index.js:44-52` (`CONTEXT_ORDERS`), not a section |
| `AGENTS.md` | the instruction loader | 31,130 | loaded as instruction text, never as a section |
| the five thinking/habit sections | `plugins/dsh-thinking` | 29,876 | `audit-procedure` 6,015 (a function, re-read every assembly), `agent-flow` 7,378, `audit-skills` 11,086, `audit-discipline-habit` 4,761, `run-map` 636 |
| `learned-playbook` | `plugins/dsh-learn` | 1,782 | a function over `.dsh/audit-env/learn/ledger.jsonl`, re-read every assembly |
| 91 tool descriptions | 18 plugins | 57,123 | the tool channel — the largest single block, and the one you pay for on every call |

So the "thinking" text is ours, not a DSH default: DSH contributes the 48-byte identity line, the two
empty persona slots and the per-step runtime context, and every procedural sentence an agent follows
comes from `AGENTS.md` and the six sections above. `AGENTS.md` is 31 KB and the sections are 31 KB, so
half the standing instruction is the contract and half is the procedure — and both are readable as files.

A capture is a sandbox, never a rehearsal against the live registry. `plugins/dsh-stage` reads the 90
definitions by applying each module against a context whose `systemPrompt.section`, `context`,
`variable`, `on` and `once` registrations are counted and dropped, and whose `tools.register` collects
the definition; `action=stage_status` prints `side_effects_suppressed=<n>` plus the first twelve names,
so a module that registers context while being captured is visible rather than counted twice. Measured:
`31,658 B` across `6` sections with `sections_owner=[dsh-thinking, dsh-learn]`,
`stages=10 mapped_actions=90 wired=90 failed=0`, parity `8/8` byte-identical.


## Where each channel's state lives

| path | tree | safe to prune | carries |
|---|---|---|---|
| `.dsh/` | durable environment | **never** | `audit-data/` (solodit.db, cards.db), `findings/`, `skills/`, `audit-env/profile.json`, `audit-env/evolve-log.jsonl`, `audit-env/learn/` (the lesson ledger) |
| `.state/` | disposable runtime scratch | yes by decision, per `env_prune` allowlist | `.state/plugin-usage.jsonl` (telemetry), `.state/locks/` (concurrency), `.state/probe/` (probes), `.state/backups/`, `.state/active-run` |
| `~/.dsh/` | harness home | no (it is not this workspace) | profiles, sessions, attachments |

The lesson store moved from `.state/learn/` to `.dsh/audit-env/learn/` on 2026-11-26 (build `dsh-learn`
recorded in `env/ENV-ASSESSMENT.md` Round 93): a lesson is knowledge, and `.state/` is the tree a prune is
allowed to delete — this workspace already deleted `.state/scratch`, `.state/tmp`, `.state/c7home` and
`.state/smartcontract-ai.db` in one cleanup. `dsh-learn` migrates the legacy files on first load
(`migrateLegacy`) and keeps reading/writing the durable path only.
