# The runtime surface — DSH, plugins, and the data path

## Runtime

The runtime is DeepSeek Harness (`dsh web`) with the workspace plugins loaded from `plugins/dsh-*`;
this is the only runtime the workspace wires. `bin/dsh-audit` starts no bridge, sources no extra env
file and syncs no external model catalog, and `~/.dsh/profiles/web/cordis.patch.yml` declares 7
providers, all tokenharbor/experientiallabs routes. `.state/backups/` holds the rollback copies of the
prior profile and launcher.

## The orchestrating surface

The orchestration is a small set of primitives, not a gate engine.

| capability | surface | use |
|---|---|---|
| agent teams | `team_register`, `team_board`, `team_inbox`, `team_status`, `team_dispatch` (plugin `dsh-team`) | durable arms, one instrument per arm, a shared blackboard file |
| session search | `session_search`, `session_event_search`, `session_trace` | reuse earlier evidence instead of re-deriving it |
| ralph loops | `ralph` | bounded fresh-agent iteration toward one immutable objective |
| persistent terminals | `terminal_open/send/read/list/close` | long-running shells that survive tool calls |
| token usage | `/tokens` TUI panel, footer meter | input, cache read/write, output, cache-hit % |
| developer tools | `dsh` CLI (`--help`), DevTools | config/agent/path/heap inspection |
| plugin install | `plugin_manager`, `plugin_market`, `plugin_install_audit` | a `file:` copy instead of a `link:` dep; a bundle missing from `dsh.profile.bundles` |
| auto authorization review | `ctx.permission.hook("evaluate")` | the model reviews non-read actions before execution |
| shell budget | `ctx.shell.hook("create.before")` | per-command timeout |

Operating rules:

- The root session is the **Team Lead**. Only it registers arms or interrupts them.
- Three arms means three different instruments (`docs/ARM-MODES.md`): execution | differential |
  invariant | window | history | capability | quote; `team_register` refuses a second live arm in a
  mode already held.
- A teammate returns concrete paths, commands and outputs. "Looks good" is not a result.
- `ralph` children end with `{"done":boolean,"summary":"...","handoff":"..."}`; an unparsed answer is
  not completion.
- Persistent terminals are for state that must survive across calls. Short commands belong in `shell`.

## Data path

The workspace data path is `.dsh/`: the real directories are `.dsh/audit`, `.dsh/audit-data`,
`.dsh/audit-env`, `.dsh/findings` and `.dsh/skills`, and every reference in `scripts/`, `plugins/`,
`config/`, `prompts/`, `env/`, `docs/`, `bin/`, `codebook/`, `bench/`, `AGENTS.md` and
`README.md` name them. The DSH skill registry `/root/.dsh/skills` (126 symlinks) and the
compatibility roots `.agents/skills` and `.claude/skills` resolve into `.dsh/skills`;
`scripts/findings_tree_check.py` resolves `.dsh/findings`; `report_generator.py` refuses an `--out-dir`
outside it. Run artefacts under `audits/` and `.state/` keep the path they were written with: they are
evidence, not configuration.

Data locations: `.dsh/audit-data/solodit.db` (prior-art corpus), `cards.db` (mechanism cards),
`checklist/`, `knowledge/`; `.dsh/findings/` (generated reports);
`.state/archive/workflow-pre-rebuild-20261030/` (retired workflow v1 source).

## Plugin authoring stays DSH-only

`relation` lives in `plugins/dsh-target-map`, `rule_enforcement` in `plugins/dsh-rule-runner`, and the
hard-rules 6/3/7 refusals plus `guard_status` in `plugins/dsh-audit-guard` (a `tools/pre-execute`
hook). Two gates cover them: `node plugins/selftest.mjs` and `node plugins/guard-selftest.mjs`. The
audit logic stays in `scripts/*.py`; each plugin is a registration. A plugin directory carries
`cordis.patch.yml` and `package.json` with `"dsh": {"bundle": {"patch": "./cordis.patch.yml"}}`, and
the profile installs it as `link:` so an edit is live.

## Context lane — billion-context (`bili`)

A local model-traffic proxy that folds consumed conversation into layered summaries and injects four
tools (`compress`, `decompress`, `search_context`, `acp_status`). Installed 2026-11-24 from
`https://github.com/ranxianglei/billion-context`; the judgment and the risk it carries are recorded in
`env/ENV-ASSESSMENT.md` (Round 68).

| lane | how it is wired | version check |
|---|---|---|
| dsh `web` | profile bundle `billion-context` (`bili-native` + `bili-compaction-gate`), host-managed, lane proxy on a self-managed port | `dsh --profile web --dump-config \| grep bili` |
| jcode | `providers.tokenharbor.base_url` = `http://127.0.0.1:8787/bili/https://tokenharbor.ai/v1`; proxy mode (text-tag folding), not plugin mode, because jcode has no plugin seam | `tools/bin/jcode run --json 'Reply with exactly X'` |
| opencode | host-managed cache copy | `bili plugin list` |
| headless dsh | **not wired** (`dsh installed as a dsh bundle in 1/2 profiles`); adding it is `dsh plugin --profile headless add billion-context` plus the bundles list, and it disables dsh auto-compaction for that profile | `bili plugin list` |

The user-zone daemon is a systemd user unit, so the jcode lane survives logout and reboot:

```
systemctl --user status bili.service      # active; Restart=always, linger enabled
curl -s http://127.0.0.1:8787/__bili/health   # {"ok":true,"version":"0.1.216",...}
curl -s http://127.0.0.1:8787/__bili/stats    # per-session tokens, cacheHitPct (healthy 96-99%)
bili doctor                                   # global + every lane + live processes
```

Rollback is one line each: `cp -p tools/jcode-home/config.toml.bak-bili-* tools/jcode-home/config.toml`
puts jcode back on the direct endpoint, and `systemctl --user disable --now bili.service` stops the
daemon. A stopped daemon breaks the jcode lane, not dsh: the dsh lane spawns its own proxy. An
already-running jcode process keeps the base URL it started with, so a session that predates the edit
stays direct until it restarts; new processes route through the proxy (`/__bili/stats` carries them as
`pfa-*` sessions).

Compression is conversation storage, never the store of record: a folded range cannot delete a row, a
ledger entry or a receipt, and evidence still has to cite `file:line` (rules 5, 17, 21). `decompress`
exists for the case where a folded range is needed again.

## Disk and caches

`python scripts/stack_doctor.py` separates what is regenerable from what is evidence and prints both
sizes. `--prune` deletes only the closed allowlist: npm cache, python bytecode, `~/.cache/opencode`,
`/tmp/opencode` entries older than seven days, floorplan history older than fourteen, directories
whose only content is a deleted runtime's logs older than seven. Nothing under `audits/`, `targets/`,
`.state/` or `.dsh/audit-data/` is ever a candidate — that is where the findings live. Adding a path
to that list is a decision, not a config tweak.

## DSH mediation, prompt sections, and plugin lifecycle

The details below apply specifically when running under DeepSeek Harness (`dsh web`), keeping
workspace `AGENTS.md` harness-agnostic and under 24 KB.

- **Retired workflow v1:** the 3-gate `audit_start` / `audit_scope_*` / `audit_team_*` chain is
  retired and not callable; source lives in `.state/archive/workflow-pre-rebuild-20261030/`.
- **Env-driven model routing:** `HARNESS_<ROLE>_MODEL` -> `HARNESS_TEAM_MODEL` -> `HARNESS_MODEL` ->
  session default (lets red and blue lanes use distinct models without editing code).
- **Plugin mediation & live build markers:** `eval_rows` (`plugins/dsh-audit-guard`) wraps
  `scripts/eval.py --rows` (never shell-import the script to claim a gate ran). Gate commands run
  through `rule_run` or the named plugin tool because `env-mediation` refuses bare
  `python3 scripts/<gate>.py` calls (`DSH_RAW_GATES=1` is maintenance-only). `map-first` refuses
  raw glob/grep over `targets/`. A `link:` plugin edit takes effect only after restart, proven by
  the `(build <sha1-12>)` marker printed by the tool.
- **Heartbeat:** an unstarted next-step promise creates a `promised` row watched by
  `HARNESS_PROMISE_MS` (default 60 s).
- **Auto-assembled DSH prompt sections:** `plugins/dsh-thinking/index.js` registers `agent-flow`
  (order 640), `run-map` (645), `audit-skills` (646), `audit-procedure` (648, `AGENTS-PROCEDURE.md`
  plus dynamic `liveState()`), `thinking-stances` (649), and `audit-discipline-habit` (650);
  `plugins/dsh-learn/index.js` registers `learned-playbook` (300) over
  `.dsh/audit-env/learn/ledger.jsonl` (authoritative mechanics in `docs/SELF-IMPROVEMENT.md`).
  See `docs/PLUGIN-CHANNELS.md`, `docs/STAGE-FACADE.md`, and `docs/CONCURRENCY.md` for measured
  parity and concurrency primitives (`appendLine`, `atomicWrite`, `team_claim`).
