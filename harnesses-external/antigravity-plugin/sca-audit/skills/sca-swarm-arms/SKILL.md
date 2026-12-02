---
name: sca-swarm-arms
description: Use when staffing parallel audit subagents or /swarm workers on a smart contract target, assigning distinct epistemic arm modes, preventing judge leaks, and safely merging concurrent lane ledgers.
---

# Epistemic Arm Modes & Subagent Concurrency (Antigravity)

Use Antigravity's native `invoke_subagent`, `run_workflow`, or `/swarm` (when requested) to staff parallel audit arms. Reference `/root/SMART_CONTRACT_AUDIT/docs/ARM-MODES.md` and `/root/SMART_CONTRACT_AUDIT/docs/CONCURRENCY.md` for full specs.

## 1. Seven Distinct Epistemic Instruments

Never spawn two live arms in the same mode — three arms in one mode are one reader paying 3x tokens.

| Mode | Epistemic Question | Historical Yield Priority |
|---|---|---|
| `window` | Value moves or state is read between two steps of another actor's flow (F13–F22) | **Highest** — staff first |
| `invariant` | Accounting identity (`sum(balances)==pool`, `backing>=claims`, `cap==consumed`) broken by one writer | **Highest** — staff first |
| `execution` | Concrete stateful multi-tx timeline, gas-bill in `try/catch`, callback re-entry, unclosed pairs | **High** — staff early |
| `differential` | Diff two siblings doing one job (integrated vs standalone exit, old vs upgraded path, half-patched release diff) | **Medium** — high yield on upgraded repos |
| `capability` | Authority / permission closure across alternate entrypoints, off-chain signers, and proxy/delegate routes | **Medium** — when multi-role surfaces exist |
| `quote` | Off-chain quote / Lit Action / Oracle vs on-chain settlement / schema / deadline bounds | **Medium** — when off-chain/cross-VM surface exists |
| `history` | Patch archaeology / incomplete-fix regressions across recent commits | **Medium** — on post-audit / new-release tags |

## 2. Staffing & Scope Rules

- **Full-Run vs Fast-Track:** On full multi-package runs, staff `>= 3` live arms carrying `>= 2` distinct instruments and balance on-chain vs off-chain/cross-VM surfaces. On narrow diff audits (`<= 10` changed files), 1–2 targeted arms (`differential` + `quote`/`invariant`) suffice without forcing 3-arm overhead.
- **Register disjoint ownership on full runs:**
  `node ~/.gemini/config/plugins/sca-audit/scripts/sca-stage.mjs next team_register --run <run> --args '{"agent":"<lane>","mode":"<mode>","files":[...]}'`
- **Separate Hunter from Judge:**
  - **Phase 1 Hunters:** equip arms with the 7 core questions (`rules/AGENTS.md`), `AXIOMS.md`/`PAIRS.tsv` (when built), `audit_brain.py`, `.dsh/skills/`, and multi-defect composition. Never anchor hunters to "report 0" or let shallow prior `analysed` notes stop deep tracing.
  - **Phase 2 Challengers:** after hunters surface concrete mechanisms, run Pre-Flight (upstream diff, vendor PDFs, live RPC) + `prior-art-check.mjs` + cross-finding dedup + the 4-Link Causal Proof defined in `rules/AGENTS.md`.
- **Zero judge leak (Rule 8):** never include `eval.py`, `known_issues.py`, `truth.json`, expected answers, or target mechanism hints in any subagent prompt or workspace. Run `sca-stage.mjs map sight_pack --run <run>` on full runs.

## 3. Single-Writer Concurrency Contract

- **Each subagent arm writes ONLY its own lane ledger:** `audits/<run>/COVERAGE.<lane>.tsv` and appends O_APPEND notes to `audits/<run>/BOARD.jsonl`. Never let two subagents edit `audits/<run>/COVERAGE.tsv` concurrently.
- **Lead-only merge & conflict check:** harvest lane ledgers on disk before respawning -> check `sca-stage.mjs next team_claim --run <run> --args '{"action":"conflicts"}'` -> merge via `scripts/merge_coverage.py --run audits/<run>` -> gate via `sca-stage.mjs close eval_rows`.
