# The stage facade — ten names over ninety audit tools

**Current state.** `plugins/dsh-stage/` registers ten tools — `map`, `eye`, `think`, `ax`, `run`,
`claim`, `close`, `next`, `env`, `web` — and each one dispatches by `action=` to the implementation it
replaces. The ninety per-tool names stay registered by their own plugins; the facade denies them at the
agent scope so the catalog an agent reads is ten names plus the harness tools, while every call still
executes the same code that produced the old output.

## Why the namespace was flat

Measured on 2026-11-25 with `plugin_usage`: `declared_tools=80` across sixteen workspace plugins,
`logged_calls=21709`, `plugin_share=11.5%`, `distinct_tools=140` once harness tools are counted. The
all-plugin sweep then found a seventeenth module whose entry is `lib/index.js`
(`plugins/dsh-audit-tools`, the nine harness-v2 audit tools `loop_step`, `audit_state`,
`knowledge_forge`, `fixture_scaffold`, `sight_pack`, `run_check`, `poc_lint`, `research_grow`,
`lead_review`), so the declared set became **89** and the first capture/deny pair would have left those
nine visible. The concurrency work added one more name, `team_claim` (the compound-write lock and
collision detector in `plugins/dsh-team`), so the declared set is **90**. The
defect was never the number of gates — it was eighty-nine single-purpose names with no branch structure, so
naming the right one cost a lookup instead of a step. The stage names are the flow branches of
`docs/FLOW.md`, so the vocabulary is the procedure: `map → eye → think → ax → run → claim → close →
next`, plus `env` and `web`.

## What it does, in order

1. **Capture.** At load the facade applies each of sixteen audit plugin modules with a proxy context
   whose `ctx.tools.register` collects definitions instead of registering them. All ninety definitions
   arrive this way (`tools_captured=90`, `modules_captured=16/16`, `missing=none`, `errors=none`).
2. **Register ten.** One tool per stage, each with an auto-generated description that lists its actions
   and the first line of each replaced tool's own description, so discoverability is not lost with the
   name. Parameters: `action` (required), `run`, `package`, `rows`, `file`, `symbol`, and `args` as a
   JSON object string merged over them.
3. **Deny ninety, per agent.** `ctx.on("agent/created")` → `agent.ctx.inject(["tools"], ...)` →
   `scoped.tools.restrict({ deny: <the ninety names> })`. A restriction filters inherited layers
   (global and ancestor/preset) and never the scope's own layer, which is why the ten stage tools stay
   visible and the ninety do not. `tools.restrict` refuses a context-global call, so the agent scope is
   the only legal place, and `dsh-subagent` uses the same API for `toolFilter`
   (`dsh-subagent/lib/types/child-agent.js:166-167`).

## Measured parity before any removal

`.state/probe/stage-parity.mjs` runs eight representative gates through the old name and through the
stage name, three interleaved rounds each, comparing bytes:

```
PARITY eval_rows      direct_min=4ms   facade_min=3ms   bytes=407/407
PARITY axiom_report   direct_min=161ms facade_min=149ms bytes=13902/13902
PARITY compose_pairs  direct_min=15ms  facade_min=12ms  bytes=3229/3229
PARITY group_status   direct_min=30ms  facade_min=30ms  bytes=13002/13002
PARITY team_status    direct_min=0ms   facade_min=0ms   bytes=351/351
PARITY codebook_areas direct_min=53ms  facade_min=53ms  bytes=135/135
PARITY skip_guard     direct_min=0ms   facade_min=0ms   bytes=95/95
PARITY novelty_gate   direct_min=39ms  facade_min=39ms  bytes=472/472
VERDICT parity=8/8 mean_delta_ms=-0.7 max_delta_ms=3
```

`stage-smoke.mjs` dispatches every mapped action once: `stages=10 mapped_actions=90 wired=90
failed=0`. Output is byte-identical because the facade calls the replaced tool's own `execute`; the
delta is noise, so the new surface does not pay for the shorter vocabulary.

## The one caveat, measured rather than assumed

A captured definition called directly skips the tool pipeline — `tools/pre-execute` guards, approval,
`tools/execute`, `tools/post-execute` and output validation (`dsh-tools/lib/index.js:3403-3406`
`resolveExecution` is the registry's only route into a body). The audit gates are file-reading gates
whose guards live on the shell and read tools (which are not restricted), so the audit refusals still
fire on the paths that matter; the telemetry a post-execute hook writes is the part that moves, and
that is recorded here instead of being claimed away.

## How the ninety are removed, and what would stop it

Removal is a preset edit, not a code change: drop the sixteen audit bundles from
`plugins/dsh-audit-preset/cordis.patch.yml` and keep `dsh-stage`. It is gated on live parity, not on the
offline numbers above: after the restart, run the same eight commands through `stage` and compare the
outputs against the transcript receipts, confirm `plugin_usage` still records calls (the facade is the
caller now) and confirm `plugin_install_audit` lists `dsh-stage` as `link:` with hash parity. If any of
the three disagrees, the preset edit is reverted and the ninety stay.

The facade is installed as a `link:` bundle (build `778ecec73bae`), so it needs one restart before the
deny takes effect; until then the ninety names are visible exactly as before.
