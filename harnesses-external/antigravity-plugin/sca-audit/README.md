# `sca-audit` — Smart Contract Audit Environment for Gemini Antigravity

Native Antigravity plugin for legal, evidence-driven smart contract security auditing on `/root/SMART_CONTRACT_AUDIT` and external audit workspaces.

## What This Plugin Provides

- **`rules/AGENTS.md`**: Always-on audit engineering spine — 6 target-analysis questions, P0–P8 workflow order, 3-participant & claim contract schema, environment stewardship (evaluate, measure impact, add/remove seriously), and Antigravity execution rules (< 24 KB, complements workspace `AGENTS.md` without duplication).
- **`hooks.json`**: Lifecycle hooks scoped strictly to `/root/SMART_CONTRACT_AUDIT`:
  - `SessionStart`: injects live round state, map digest, and `learned-playbook` from durable audit data, and logs session start.
  - `PreInvocation`: injects live state, playbook, and team board updates only when changed.
  - `PreToolUse`: mechanically enforces `map-first`, read-only `targets/`, no raw `sqlite3`, no external publish, and `read-mediation`.
  - `PostToolUse`: logs tool usage telemetry to `.state/plugin-usage.jsonl`.
  - `Stop`: automatic self-improvement sync (ingests new `LESSONS.md` kill-rules & `PAIRS.tsv` into `.dsh/audit-env/learn/ledger.jsonl` so `PreInvocation` refreshes the playbook automatically) + optional continuous non-stopping audit loop controlled by `.state/continuous-audit` (`{"enabled":true,"target":"<name>","minConverted":1,"maxContinuations":6}`).
- **`scripts/sca-stage.mjs`**: Single-source-of-truth CLI runner invoking all 11 deterministic audit stages (91 verified gate & index actions) without bloating the model's tool catalog.
- **`skills/`**: Four progressive-disclosure workflow skills (`sca-audit-workflow`, `sca-eyes-and-gates`, `sca-swarm-arms`, `sca-critical-patterns`).
