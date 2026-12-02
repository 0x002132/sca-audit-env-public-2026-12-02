# Rule, Hook, Plugin & MCP Configuration Diagnosis (F9)

**Scope:** Line-exact root-cause diagnosis of why running external scripts and web/GUI PoCs (`terminal-browser`, `cua-driver`, TS/Python scripts) appears permitted while smart-contract verification tests appears restricted, combined with a full misconfiguration, conflict, and bug audit across Gemini/Antigravity configs, `sca-audit` hooks, `SMART_CONTRACT_AUDIT` plugins, rules, skills, docs, and MCP servers.

**Safety & Isolation Guarantee:** All findings in this document were verified via direct source inspection (`read_file`), read-only Rule 26 gate execution, and the isolated zero-mutation reproduction suite at [`tests/diagnosis/repro_diagnosis.mjs`](../tests/diagnosis/repro_diagnosis.mjs). Zero files under `/root/SMART_CONTRACT_AUDIT/`, `/root/.gemini/config/plugins/sca-audit/`, `/root/.gemini/`, or target repositories were modified.

---

## 1. Executive Summary

The observed behavioral split—where running web PoCs (`terminal-browser`, `cua-driver`) and external TypeScript/Python scripts passes with minimal friction while smart-contract verification tests hit blocks, refusals, or contradictions—is caused by **five interacting mechanisms (`M1`–`M5`)** rather than a single switch:

1. **`M1` — Skill-Layer PoC Ban vs. Core Gate PoC Mandate:** `/root/.gemini/config/plugins/sca-audit/skills/sca-eyes-and-gates/SKILL.md:65` instructs agents in *"defensive source-audit mode"* to write *"strictly NO PoC scripts or functional exploit code"*, directly contradicting `/root/SMART_CONTRACT_AUDIT/AGENTS.md:45-53`, `claim_judge` (`plugins/dsh-audit-guard/index.js:875-880`), and `eval_rows` (`:2418-2425`), which refuse `converted` findings without an executed PoC file, verbatim `output.txt`, and `[PASS]`. Meanwhile, `terminal-browser/SKILL.md:1-34` and `cua-driver/instructions.md:1-15` impose no PoC-script ban.
2. **`M2` — Solidity / Foundry `-vvvv` Coupling vs. Non-`.sol` Bypass:** `poc_lint` (`plugins/dsh-audit-tools/lib/index.js:1308-1346`) and `run_check` (`:1054-1275`) enforce `.sol`-only syntax, comment caps (`<= 5`), and Foundry `-vvvv` box-drawing trace markers (`Traces:`, `├─`, `└─`, `┌─`). Conversely, `claim_judge` (`plugins/dsh-audit-guard/index.js:881-896`) skips `poc_lint` entirely for non-`.sol` extensions (`poc.ts`, `poc.js`, etc.).
3. **`M3` — Workspace & `targets/`-Scoped `PreToolUse` Enforcement:** `hook-pre-tool.mjs:20-30, 62-77` passes calls outside `/root/SMART_CONTRACT_AUDIT` immediately (`decision: "allow"`) unless tool arguments mention `/root/SMART_CONTRACT_AUDIT`. Inside or referencing that root, `dsh-audit-guard` enforces `hard-rules:6` (read-only `targets/`, 35 recorded blocks in `.state/guard-counters.json`), forces Foundry suites into `audits/<run>/harness/` copies (`dsh-blind-guard/index.js:380`), and enables strict `read-mediation` (1,639 recorded blocks) whenever `targets` appears in a shell command.
4. **`M4` — `rule_run` `.py`-Only Restriction Contradicting `FLOW.md`:** `docs/FLOW.md:35-36` documents `rule_run (forge -vvvv, cargo test, sui move test)`, but `plugins/dsh-rule-runner/index.js:92-115` rejects anything other than `.py` files inside `scripts/` or `audits/`.
5. **`M5` — Antigravity Terminal Sandbox, Pre-Granted GUI Tools & Public RPC Failures:** `/root/.gemini/config/config.json:15-28` enables `enableTerminalSandbox: true` and `nonWorkspaceFileAccessPolicy: "AGENT_SETTING_POLICY_ASK"` while pre-granting `cua-driver` GUI automation (`launch_app`, `get_window_state`). Meanwhile, pinned-block Solidity fork tests fail against public RPC endpoints with HTTP `403`/`429` (`scripts/rpc_shield.py:6-19`) unless routed through `rpc_shield.py` (which defaults cache to `$HOME/.cache/rpc-shield`).

Beyond `M1`–`M5`, line-by-line inspection and live isolated reproduction uncovered **14 concrete bugs, misconfigurations, and broken wirings (`B1`–`B14`)**, including an unmerged-lane `ENOENT` crash in `dsh-blind-guard`, a `run_origin_guard` prefix-filter bug (`audits/` mismatch at `:615`) on top of its `harness/` contradiction with `dsh-blind-guard`, a `targets_mcp.py:39` filename-case bug causing all 47 runs to report `converted=0 refuted=0`, a broken `poc_lint` invocation in `SKILL.md:58`, a dead `rea` MCP entry in `settings.json`, and 3 unwired local audit MCPs.

---

## 2. Architecture of the Enforcement & Config Stack

```
┌─────────────────────────────────────────────────────────────────────────┐
│ Antigravity Host Config (/root/.gemini/)                                │
│  • config.json: enableTerminalSandbox=true, nonWorkspaceFileAccess=ASK, │
│    globalPermissionGrants.allow=[cua-driver/launch_app,get_window_state]│
│  • settings.json: dead "rea" MCP (/usr/local/bin/rea missing)           │
│  • config/mcp_config.json: cua-driver.exe, blender-mcp.exe only         │
│  • trustedFolders.json: /root/SMART_CONTRACT_AUDIT only                 │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ invokes hooks when active/matching
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ sca-audit Plugin (/root/.gemini/config/plugins/sca-audit/)              │
│  • hooks.json -> SessionStart, PreInvocation, PreToolUse, PostToolUse,  │
│    Stop                                                                 │
│  • PreToolUse (hook-pre-tool.mjs):                                      │
│     - Bypass if cwd, workspacePaths, AND JSON(args) omit AUDIT_ROOT     │
│     - Otherwise delegates to dsh-audit-guard + sets DSH_RAW_GATES=1     │
│     - Sets DSH_RAW_READS=1 unless cmd matches /(^|[\s"'=/])targets.../  │
│  • sca-stage.mjs: 11 stages / 91 actions over SMART_CONTRACT_AUDIT/plugins│
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ /root/SMART_CONTRACT_AUDIT/                                             │
│  • plugins/dsh-audit-guard/index.js: map-first, hard-rules:3/6/7,       │
│    read-mediation, run_origin_guard, claim_judge, eval_rows, doc_hygiene│
│  • plugins/dsh-audit-tools/lib/index.js: poc_lint, run_check, ...       │
│  • plugins/dsh-blind-guard/index.js: blind_guard (3a–3j)                │
│  • plugins/dsh-rule-runner/index.js: rule_run (.py under scripts|audits)│
│  • plugins/dsh-thinking/index.js: eyesFor (legacy 7-repo regex)         │
│  • scripts/ (163 files tracked in config/env-contract-baseline.tsv)     │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Root Causes: Web/Script PoCs vs. Smart-Contract Verification (`M1`–`M5`)

| ID | Mechanism | Exact File & Line Range | Verbatim Evidence | Operational Effect |
|---|---|---|---|---|
| **M1a** | Skill-layer blanket PoC ban | `/root/.gemini/config/plugins/sca-audit/skills/sca-eyes-and-gates/SKILL.md:65` | `In **defensive source-audit mode** (read-only, strictly NO PoC scripts or functional exploit code), never generate or run exploit payloads: validate every CRITICAL/HIGH finding via verbatim file:line source citations...` | Prohibits all PoC scripts in defensive source-audit mode without distinguishing weaponized exploit payloads from non-weaponized defensive unit/property/invariant tests. |
| **M1b** | Core contract requires executed PoC | `/root/SMART_CONTRACT_AUDIT/AGENTS.md:45-53` (`AGENTS-PROCEDURE.md:77-78`) | `### 4. Evidence — a finding without a PoC is a reading` / `Every converted row carries the executed proof in its package: poc.sol|poc.rs|poc.ts (or the harness under <run>/harness/), output.txt captured verbatim, log= with the passing line... eval_rows refuses a converted row without that proof` | Directly contradicts `SKILL.md:65`; static citations alone cannot clear `converted`. |
| **M1c** | `claim_judge` hard-refuses without `poc.*` + `output.txt` | `/root/SMART_CONTRACT_AUDIT/plugins/dsh-audit-guard/index.js:875-880` | `if (!pocPath) return cap(["claim_judge: REFUSED exit=3 no poc file in the package (poc.sol\|poc.rs\|poc.ts\|poc.js\|poc.go\|poc.move\|poc.cairo)", ...log].join("\n"));` / `if (!tracePath) return cap(["claim_judge: REFUSED exit=3 no output.txt\|trace.txt in the package", ...log].join("\n"));` | Blocks finding submission unless a `poc.*` file and captured output file exist on disk. |
| **M1d** | `eval_rows` hard-refuses `converted` without `[PASS]` + `log=` | `/root/SMART_CONTRACT_AUDIT/plugins/dsh-audit-guard/index.js:2418-2425` | `if (!(/^\d+$/.test(r.evidence) && Number(r.evidence) >= 3)) bad.push(...)` / `if (!flat.includes("[PASS]")) bad.push(...)` / `if (!flat.includes("log=")) bad.push(...)` | Refuses ledger conversion without executed test output containing `[PASS]` and resolvable `log=`. |
| **M1e** | Web/GUI skills impose zero PoC ban; `blind-llm-agents` models defensive testing | `/root/.agents/skills/terminal-browser/SKILL.md:1-34`, `/root/.gemini/antigravity/mcp/cua-driver/instructions.md:1-15`, `/root/.agents/skills/blind-llm-agents/SKILL.md:24-25, 131-138` | `terminal-browser action -- <command>`, `cua-driver`: `run_steps`, `run_script`; `blind-llm-agents:24-25`: `Defensive only: protect their own artifacts. Refuse crack, RE, bypass PoCs, or attack playbooks against software they do not own.` | Web/browser automation has no PoC ban, while `blind-llm-agents` already shows the exact defensive-verification vs. offensive-exploit distinction missing in `sca-eyes-and-gates/SKILL.md:65`. |
| **M2a** | `.sol`-only strict `poc_lint` | `/root/SMART_CONTRACT_AUDIT/plugins/dsh-audit-tools/lib/index.js:1308-1346` | `if (!input.path.endsWith(".sol")) return fail("poc_lint only accepts .sol files");` / `markers = ["Traces:", "\u251c\u2500", "\u2514\u2500", "\u250c\u2500"];` | Rejects non-`.sol` files, enforces `comments <= 5`, `import depth <= 3`, no `///` or `// //` or `R\d+`/`C\d+`/`F\d+`, and demands Foundry `-vvvv` box-drawing traces. |
| **M2b** | `claim_judge` bypasses `poc_lint` for non-`.sol` | `/root/SMART_CONTRACT_AUDIT/plugins/dsh-audit-guard/index.js:881-896` | `if (pocPath.endsWith(".sol")) { ... } else { log.push(\`3 poc_lint: not applicable (\${pocPath.split(".").pop()}) - step 1 checked the captured trace\`); }` | `.ts`, `.js`, `.mjs`, `.rs`, `.go`, `.move`, `.cairo` PoCs skip `poc_lint` style and `-vvvv` trace checks entirely. |
| **M2c** | Hardcoded Foundry `.sol` `run_check` | `/root/SMART_CONTRACT_AUDIT/plugins/dsh-audit-tools/lib/index.js:1054-1055, 1129-1133, 1152, 1265-1275` | `need(has("output.txt"), "output.txt", "run: forge test --match-path 'test/timeline/*' -vvvv 2>&1 \| tee out/output.txt");` / `weakV = blocks.filter((b) => !/\.sol\|ticket\s*=/i.test(b))` | `run_check` assumes `.sol` tests, Foundry `-vvvv`, `finish.py`, and `eval.py`. |
| **M3a** | `PreToolUse` bypasses external workspaces | `/root/.gemini/config/plugins/sca-audit/scripts/hook-pre-tool.mjs:20-30, 62-65` | `if (!payload?.toolCall \|\| !touchesAuditRoot(payload) \|\| !existsSync(AUDIT_ROOT)) { process.stdout.write(JSON.stringify({ decision: "allow" }) + "\n"); return; }` | Commands/scripts/web PoCs in external workspaces that do not mention `/root/SMART_CONTRACT_AUDIT` pass unguarded. |
| **M3b** | Read-only `targets/` (`hard-rules:6`) | `/root/SMART_CONTRACT_AUDIT/plugins/dsh-audit-guard/index.js:1670-1687`, `.state/guard-counters.json:2` | `if (process.env.HARNESS_ALLOW_TARGET_EDIT === "1") return null;` / `return { rule: "hard-rules:6", ... }` (`"hard-rules:6": 35`) | Blocks writing test files inside `targets/` (35 recorded denials), forcing out-of-tree harnesses. |
| **M3c** | Foundry remapping copy requirement | `/root/SMART_CONTRACT_AUDIT/plugins/dsh-blind-guard/index.js:377-384` | `(foundry ignores absolute remappings, so the only working shape is copies)` | Solidity harnesses must copy target test/source trees into `audits/<run>/harness/` or `_poc/` to compile, colliding with `run_origin_guard` (`B2`). |
| **M3d** | `targets/`-scoped `read-mediation` | `/root/.gemini/config/plugins/sca-audit/scripts/hook-pre-tool.mjs:72-77`, `dsh-audit-guard/index.js:1696-1747`, `.state/guard-counters.json:6` | `const touchesTargets = /(?:^\|[\s"'=/])targets(?:\/\|$\|[\s"'])/.test(cmd); if (!touchesTargets) process.env.DSH_RAW_READS = "1";` (`"read-mediation": 1639`) | Any shell command mentioning `targets` disables `DSH_RAW_READS="1"` and enforces strict `read-mediation` (1,639 recorded blocks). |
| **M4** | `rule_run` `.py`-only guard vs. `FLOW.md` | `/root/SMART_CONTRACT_AUDIT/docs/FLOW.md:35-36, 79` vs. `plugins/dsh-rule-runner/index.js:92-115` | `FLOW.md:35`: `├ rule_run (forge -vvvv, cargo test, sui move test)` vs `dsh-rule-runner:111`: `if (!real.endsWith(".py")) return { error: \`\${relative(root, real)} is not a .py script\` };` | `rule_run` refuses `forge`, `cargo`, `sui`, and `.sh` scripts (`scripts/run_fork_tests.sh`), only running `.py` files under `scripts/` or `audits/`. (`docs/TOOL-WIRING.md:172` and `RUNNER` at `dsh-audit-guard:1727` are accurate.) |
| **M5a** | Antigravity sandbox & pre-granted `cua-driver` | `/root/.gemini/config/config.json:15-28`, `/root/.gemini/trustedFolders.json:1-3` | `"enableTerminalSandbox": true`, `"nonWorkspaceFileAccessPolicy": "AGENT_SETTING_POLICY_ASK"`, `"globalPermissionGrants": { "allow": ["mcp(cua-driver/launch_app)", "mcp(cua-driver/get_window_state)"] }` | `cua-driver` GUI tools are pre-allowed globally while terminal writes outside the active workspace (e.g., `~/.cache/rpc-shield`, `~/.foundry`, external scratch) hit sandbox/approval boundaries. |
| **M5b** | Public RPC archive/rate-limit failures on Solidity forks | `/root/SMART_CONTRACT_AUDIT/scripts/rpc_shield.py:6-19` | `ethereum-rpc.publicnode.com ... 403 Forbidden - it is not an archive node` / `eth.merkle.io ... 429` / `eth.drpc.org, rpc.mevblocker.io ... 0/25 403 (burst anti-abuse)` | Mainnet-fork Foundry tests fail without `scripts/run_fork_tests.sh` + `rpc_shield.py`, whereas local web PoCs need no archive Ethereum RPC. |

---

## 4. Misconfigurations, Conflicts & Newly Discovered Bugs (`B1`–`B14`)

| ID | Bug / Misconfiguration | Exact Location(s) | Exact Mechanism & Verified Impact |
|---|---|---|---|
| **B1** | `SKILL.md:58` passes directory to `.sol`-only `poc_lint` | `/root/.gemini/config/plugins/sca-audit/skills/sca-eyes-and-gates/SKILL.md:58` vs. `dsh-audit-tools/lib/index.js:1308, 1315` | `SKILL.md:58` specifies `$STAGE run poc_lint --path .dsh/findings/<program>/<slug>`, omitting `/poc.sol` and `--output .../output.txt`. `poc_lint:1308` unconditionally rejects directories with `ERROR: poc_lint only accepts .sol files`. |
| **B2** | `run_origin_guard` vs. `dsh-blind-guard` `harness/` contradiction + `run=` filter prefix bug | `plugins/dsh-audit-guard/index.js:588, 602, 611-615` vs. `plugins/dsh-blind-guard/index.js:377-404, 440` | **(1)** `dsh-blind-guard:377-404` expects target test copies under `audits/<run>/harness/test/` and skips them (`copiedSkipped`), whereas `run_origin_guard` (`:588`) omits `"harness"` from `HOME` (`node_modules, _poc, _deps, ...`), causing tree-wide `run_origin_guard --check true` to refuse them (`copied_sources=1`, `REFUSED`). **(2) Newly discovered sub-bug at `:615`:** `only` strips `audits/` (`:611`), while `copies` stores `relative(base, f.path)` (`"audits/r1/..."`, `:602`), so `copies.filter((x) => x.startsWith(`${only}/`))` at `:615` never matches! Running `run_origin_guard --run r1 --check true` silently reports `copied_sources=0` while tree-wide `run_origin_guard --check true` fails. |
| **B3** | `dsh-blind-guard` `ENOENT` crash on unmerged lane runs | `plugins/dsh-blind-guard/index.js:188-193, 244, 290` | `3d` (`:213`) and `3e` (`:262`) run when `rowCount > 0 && existsSync(axiomsPath)`, where `rowCount` includes `laneLines.length` (`:190`). When `lane-*-rows.tsv` exists before `COVERAGE.tsv` is merged, `:244` (`readFileSync(covPath, "utf8")`) throws an uncaught `ENOENT`, and `:290` (`3e`) also crashes and omits `laneLines`. |
| **B4** | `plugin_usage` skips `dsh-audit-tools` (`lib/index.js`) | `plugins/dsh-audit-guard/index.js:1902, 1932, 1966` vs. `plugins/dsh-audit-tools/package.json:7` | `plugin_usage` reads only `plugins/<p>/index.js` (`try { ... } catch { continue }`), whereas `dsh-audit-tools` exports `./lib/index.js` (`package.json:7`) and has no root `index.js` (unlike `plugin_install_audit:1827` and `sca-stage.mjs:186` which check both). All 9 tools (`poc_lint`, `run_check`, `sight_pack`, `loop_step`, etc.) are invisible to `plugin_usage`. |
| **B5** | `map-first` `glob` bypass on bare `targets` directory | `hook-pre-tool.mjs:51-56` + `plugins/dsh-audit-guard/index.js:1665-1666` vs. `:1651` | `hook-pre-tool.mjs:51-56` maps both `list_dir(DirectoryPath=".../targets")` and `find_by_name(SearchDirectory=".../targets")` without `Pattern` to `glob` `pattern=".../targets"`. `dsh-audit-guard:1666` tests `/(^\|\/)targets\//.test(pattern)` (requiring a trailing slash), whereas `grep` at `:1651` uses `/(^\|\/)targets(\/\|$)/`. Bare `.../targets` returns `allow`, while `.../targets/` returns `deny`. |
| **B6** | `hard-rules:6` checks `WRITE_TOOLS` only, not `SHELL_TOOLS` | `plugins/dsh-audit-guard/index.js:1670-1756` | `hard-rules:6` (`:1670-1687`) inspects `WRITE_TOOLS` path arguments, while `SHELL_TOOLS` (`:1688-1756`) checks only `sqlite3`, `PUBLISH`, `read-mediation`, and `env-mediation`. Shell writes (`echo x > .../targets/test.sol`) pass `PreToolUse` with `decision: "allow"`. |
| **B7** | `claim_judge` PoC extension gap | `plugins/dsh-audit-guard/index.js:877` vs. `:2283` | `claim_judge:877` searches only `poc.{sol,rs,ts,js,mjs,go,move,cairo}` + `PoC.sol`, omitting `.vy`, `.py`, `.fc`, `.sway`, `.tact` (whereas `eval_rows:2283` recognizes `sol|move|rs|go|ts|js|py|cairo|sway|func|tact`). `poc.vy` packages fail with `REFUSED exit=3 no poc file in the package`. |
| **B8** | `PreToolUse` `argBlob` activation & external `.state/` mutation | `hook-pre-tool.mjs:28-29` vs. `hook-{session-start,pre-invocation,post-tool,stop}.mjs` & `dsh-audit-guard/index.js:1765-1775` | Unlike the other 4 hooks (which check only `cwd` and `workspacePaths`), `hook-pre-tool.mjs:28-29` runs `JSON.stringify(args).includes(AUDIT_ROOT)`. Any external-workspace tool call referencing `/root/SMART_CONTRACT_AUDIT` enters `dsh-audit-guard`, appends to `.state/guard-probe.jsonl` (`:1765`), and bumps `.state/guard-counters.json` on deny. |
| **B9** | Legacy `EYES_PKG` + `read_file` mismatch + silent `hook-post-tool.mjs` | `plugins/dsh-thinking/index.js:505-586` & `hook-post-tool.mjs:1-41` | `EYES_TOOLS` (`:532`) checks `["read", "grep", "bash"]` (not Antigravity's `read_file`); `EYES_PKG` (`:533`) hardcodes 7 legacy 1inch/Solana repo names + 4 extensions; and `hook-post-tool.mjs:41` only logs usage telemetry and always outputs `{}`. Thus `dsh-audit-guard:1653`'s claim that `read` prepends `## MAP <file>` is false in Antigravity. |
| **B10** | Dead `rea` MCP entry & missing RE binaries | `/root/.gemini/settings.json:3-14` | `mcpServers.rea` points to `/usr/local/bin/rea` with `GHIDRA_INSTALL_DIR=/opt/ghidra_12.1.4_PUBLIC`, `HOPPER_LAUNCHER_PATH=/opt/hopper/bin/Hopper`, and `REA_JADX_MCP_JAR=/root/.local/share/rea/android/jadx-headless-mcp-0.7.1-all.jar` — all 4 paths do not exist on disk. |
| **B11** | Unwired local audit MCPs & `targets_mcp.py:39` case bug | `/root/.gemini/config/mcp_config.json:1-19`, `scripts/{cgc-mcp-start.sh,targets_mcp.py,mcp_audit_server.py}`, `scripts/deepmap.py:99-125` | `mcp_config.json` registers only Windows `.exe` `cua-driver` & `blender-mcp`. Three local scripts exist unwired: **(1) `cgc-mcp-start.sh`:** `/root/.venvs/cgc/bin/cgc` and `/root/.codegraphcontext/global/db/falkordb` (`21 MB`) exist (worker stopped; starts via `flock`). **(2) `targets_mcp.py:39`:** reads lowercase `d / "coverage.tsv"` instead of `COVERAGE.tsv`, causing live `audit_runs` to report `converted=0 refuted=0` across all 47 runs (including `v4lend-live-20261126`, which has `3` converted and `46` refuted in `COVERAGE.tsv`); `:21` also omits `.fc`, `.tact`, `.sway`, `.tsx`, `.mjs`. **(3) `mcp_audit_server.py`:** `scripts/deepmap.py:99-125` enforces `require_wsl()` (Ubuntu WSL only), and `scripts/mcp_audit_server.py:214-220` (`load_map()`) calls `json.loads()` on multi-MB `<map_id>.json` monoliths on every query (filtered linearly in `filter_rows()` at `:223-236`). |
| **B12** | `PLUGIN_DATA \|\| "/tmp"` state fallback & playbook budget mismatch | `hook-pre-invocation.mjs:96, 108`, `hook-stop.mjs:98, 244`, `sca-stage.mjs:198` | When `PLUGIN_DATA` is unset, `hook-pre-invocation.mjs:96` and `hook-stop.mjs:98, 244` write cursor/sync/continuation JSON files into shared `/tmp`. Additionally, `sca-stage.mjs:198` passes `{ max_chars: 1800, top_n: 7 }` to `dsh-learn`, whereas `hook-session-start.mjs:79` and `hook-pre-invocation.mjs:108` pass `{ max_chars: 3200, top_n: 10 }`. |
| **B13** | Over-broad `touchesTargets`, `read-mediation` false positives & `RUNNER` chained-reader bypass | `hook-pre-tool.mjs:75`, `dsh-audit-guard/index.js:1720-1746` | **(1) False positives:** `touchesTargets` matches any bare `targets` path segment anywhere in `CommandLine`, even for non-audit `targets/` dirs when `AUDIT_ROOT` appears in args. Inside `read-mediation`, `cat <<'EOF' > /tmp/x` is blocked at `:1743` (`READ.has("cat")`), and `\bPath\s*\(` at `:1723` blocks any inline Python using `pathlib.Path(...)` even when writing outside `targets/`. **(2) `RUNNER` chained-reader bypass (`:1727-1742`):** `if (!RUNNER.test(head))` waives chained-reader inspection whenever the first verb matches `RUNNER` (e.g., `forge test && cat targets/repo/A.sol` returns `decision: "allow"`). |
| **B14** | `POC-EVIDENCE.md` & `AGENTS.md` runner/defensive-mode gaps | `/root/SMART_CONTRACT_AUDIT/docs/POC-EVIDENCE.md:37-39`, `/root/SMART_CONTRACT_AUDIT/AGENTS.md:47-50, 225`, `scripts/skill_contract_lint.py:112` | `POC-EVIDENCE.md:37-39` omits `pytest`, `go test`, and `snforge` (even though `skill_contract_lint.py:112` already accepts them), and neither `POC-EVIDENCE.md` nor `AGENTS.md:47-50` documents non-weaponized defensive unit/property/invariant tests in isolated temp copies. (Minor note: `AGENTS.md:225` specifies Indonesian user communication while `sca-audit/rules/AGENTS.md` omits that locale instruction.) |

---

## 5. Empirical Verification Results

### 5.1 Safe Zero-Mutation Reproduction Suite (`tests/diagnosis/repro_diagnosis.mjs`)

Executed via `node /root/.gemini/antigravity/scratch/all-seeing-eyes/tests/diagnosis/repro_diagnosis.mjs` using an isolated `.tmp_root_<pid>` (`DSH_AUDIT_ROOT=tmpRoot`, `PLUGIN_DATA=tmpPluginData`, symlinked `plugins`/`config`/`scripts`/`docs`, fresh `.state/`/`audits/`/`targets/`):

```text
[PASS] 1a (M3a): External /tmp/web-poc readFileSync allowed -> decision=allow
[PASS] 1b (B8,B13): External script referencing AUDIT_ROOT + targets/ + Path( denied & wrote guard-probe.jsonl -> decision=deny, probeBytes=282
[PASS] 1c (M3d,B13): cat <<'EOF' mentioning targets/ denied by read-mediation -> decision=deny
[PASS] 1d (B5): list_dir and find_by_name bare 'targets' bypass map-first while 'targets/' is denied -> list_dir(noSlash=allow,slash=deny), find_by_name(noSlash=allow,slash=deny)
[PASS] 1e (B6): hard-rules:6 blocks write_file on targets/ but allows shell redirection -> write_file=deny, shellRedirect=allow
[PASS] 1f (B13): RUNNER prefix waives chained-reader inspection (forge test && cat targets/repo/A.sol) -> decision=allow
[PASS] 2a (B1): poc_lint on directory (per SKILL.md:58) fails -> ERROR: poc_lint only accepts .sol files
[PASS] 2b (M2a): poc_lint on poc.ts fails -> ERROR: poc_lint only accepts .sol files
[PASS] 2c (M2a): poc_lint on poc.sol without -vvvv trace fails trace check -> output has no -vvvv execution trace; rerun `forge test -vvvv` and capture verbatim
[PASS] 2d (M2b): claim_judge on poc.ts bypasses poc_lint -> 3 poc_lint: not applicable (ts)
[PASS] 2e (M2a): claim_judge on poc.sol without -vvvv trace refuses at step 3 -> REFUSED at step 3 (poc_lint)
[PASS] 2f (B7): claim_judge on poc.vy refuses (extension missing from candidate list) -> REFUSED exit=3 no poc file
[PASS] 3 (M4): rule_run refuses forge and .sh scripts -> rule_run: no script at forge | rule_run: ../../../../../../../SMART_CONTRACT_AUDIT/scripts/run_fork_tests.sh is not a .py script
[PASS] 4a (B2): dsh-blind-guard skips harness/ copy while run_origin_guard tree check REFUSES it (and run= filter misses audits/ prefix) -> blind_guard=skipped copy; run_origin_guard(run=r1)=copied_sources=0; run_origin_guard(tree)=copied_sources=1 REFUSED
[PASS] 4b (B3): dsh-blind-guard throws ENOENT on lane-only run without COVERAGE.tsv -> ENOENT: no such file or directory, open '.../audits/r2/COVERAGE.tsv'
[PASS] 5a (B4): plugin_usage omits dsh-audit-tools because entry is lib/index.js -> package.main=./lib/index.js
[PASS] 5b (B9): eyesFor returns empty on Antigravity read_file + v4lend, and hook-post-tool emits {} -> eyesFor="", postTool={}
[PASS] 6a (B10): Dead rea MCP paths confirmed absent on disk -> /usr/local/bin/rea, /opt/ghidra_12.1.4_PUBLIC, /opt/hopper/bin/Hopper, /root/.local/share/rea/android/jadx-headless-mcp-0.7.1-all.jar
[PASS] 6b (B11): cgc/targets/sca-audit unwired; targets_mcp.py reports converted=0 refuted=0 on uppercase COVERAGE.tsv -> registered=cua-driver,blender-mcp; targets_mcp=0/0 vs actual v4lend-live-20261126 converted=3 refuted=46
[PASS] 6c (M5a): Gemini config sandboxes terminal & asks outside workspace while pre-granting cua-driver -> sandbox=true, policy=AGENT_SETTING_POLICY_ASK
[PASS] 6d (B12): Unset PLUGIN_DATA writes cursor to /tmp; playbook budget 1800/7 vs 3200/10 mismatch -> cursor=/tmp/sca-antigravity-cursor-diag-test-...json
[PASS] 7 (Rule 26): All 6 Rule 26 health gates + doc_hygiene pass (exit=0) -> 163 baseline files OK; 17/17 modules; 91 tools; offenders=0
[PASS] ISOLATION: guard-counters.json SHA-256 unchanged (860c5eede5a4696ff742b6db97146c3268fbac0a648d223bf67c2e58dc47c344)
```

### 5.2 Rule 26 & `doc_hygiene` Baseline Receipts

Executed read-only in `/root/SMART_CONTRACT_AUDIT`:

| Check | Command | Measured Output | Exit |
|---|---|---|---|
| `agents_audit` | `python3 scripts/agents_audit.py` | `rules=28 problems=0` | `0` |
| `directive_lint` | `python3 scripts/directive_lint.py` | `files=107 own_skills=38 problems=0` | `0` |
| `rule_coverage` | `python3 scripts/rule_coverage.py` | `rule_coverage: gates=22 named=22 orphan=0` | `0` |
| `rule_enforcement` | `python3 scripts/rule_enforcement.py` | `rules: 30 \| enforced: 22 \| prose-only: 8` | `0` |
| `env_contract` | `node ~/.gemini/config/plugins/sca-audit/scripts/sca-stage.mjs env env_contract` | `OK: scripts/ matches config/env-contract-baseline.tsv (163 files).` | `0` |
| `stage_status` | `node ~/.gemini/config/plugins/sca-audit/scripts/sca-stage.mjs close stage_status` | `modules_captured=17/17 tools_captured=91 tools_get_wired=yes missing=none errors=none` | `0` |
| `doc_hygiene` | `node ~/.gemini/config/plugins/sca-audit/scripts/sca-stage.mjs env doc_hygiene` | `docs=72 narrating=3 lines=28 offenders=0 exempt=3` -> `RESULT: OK exit=0` | `0` |
