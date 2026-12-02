# Non-Intrusive `/learn` Proposal (F10)

**Status:** Review-ready proposal — **ZERO DIRECT EDITS APPLIED**.  
**Companion Diagnosis:** [`docs/RULE_HOOK_DIAGNOSIS.md`](./RULE_HOOK_DIAGNOSIS.md) (F9), [`tests/diagnosis/repro_diagnosis.mjs`](../tests/diagnosis/repro_diagnosis.mjs), and [`tests/diagnosis/verify_learn_proposal.mjs`](../tests/diagnosis/verify_learn_proposal.mjs).

---

## 1. Zero Direct Edits Guarantee & Rule 26 / Rule 28 Compliance Summary

- **Zero Protected Files Modified:** No files were edited inside `/root/.gemini/config/plugins/sca-audit/{rules,skills,scripts}`, `/root/SMART_CONTRACT_AUDIT/**`, `/root/.gemini/{settings.json,config/config.json,config/mcp_config.json,trustedFolders.json}`, `/root/SMART_CONTRACT_AUDIT/targets/**`, or `/root/.gemini/antigravity/scratch/aurora-audit/**`.
- **Rule 28 Governance (`plugin/data/markdown-first`):**
  - **Tier 1 (Markdown / Skill / Docs)** requires **zero** `env-contract-baseline.tsv` re-baselining and resolves the primary behavioral contradiction (`M1`, `M4`, `B1`, `B14`).
  - **Tier 2 (Hook & Plugin JS)** touches `~/.gemini/config/plugins/sca-audit/scripts/` and `/root/SMART_CONTRACT_AUDIT/plugins/` (all outside `scripts/`, so `env_contract` stays green without re-baselining).
  - **Tier 3 (Gemini Configs & Optional `scripts/` Fix)** separates user-level JSON config cleanup from the **one optional baseline-tracked Python edit** (`scripts/targets_mcp.py:21, 39`, row 152 of `config/env-contract-baseline.tsv`), which requires explicit Rule 26 `impact_check.py`, `env/ENV-ASSESSMENT.md` receipt, and Rule 28 `env_contract --write_baseline true` if approved.
- **Static Lint & Cap Verification of Proposed Tier 1 Markdown:**
  - `/root/SMART_CONTRACT_AUDIT/AGENTS.md` current size: `17,285` B (`24,000` B Antigravity cap -> `6,715` B headroom). Patch 1C adds `+144` B (`17,429` B total -> `6,571` B headroom).
  - Checked against `scripts/agents_audit.py:32-55` (rules `1..28` untouched, `stop:` preserved, zero hidden unicode), `scripts/directive_lint.py:25-83` (zero `BANNED` phrases), and `doc_hygiene` (`plugins/dsh-audit-guard/index.js:2074` `SELF` regex — zero change-narration phrases; all proposed doc text states current truth only).
- **Programmatic Diff Verification:** All 14 unified diffs below were generated via `git diff` against exact disk files and verified in an isolated temp repository copy via both `git apply --check` and `patch --dry-run -p1 --no-backup-if-mismatch` (`14/14` `exit=0`, zero fuzz).

---

## 2. Tier 1 — Markdown, Skill & Doc-First Patches (Preferred under Rule 28)

### Patch 1A: `/root/.gemini/config/plugins/sca-audit/skills/sca-eyes-and-gates/SKILL.md`
**Addresses:** `B1` (`:58` passing a directory to `.sol`-only `poc_lint`) and `M1a` (`:65` blanket `"strictly NO PoC scripts"` ban contradicting `AGENTS.md:45-53`, `claim_judge`, and `eval_rows`). Models the defensive boundary used in `/root/.agents/skills/blind-llm-agents/SKILL.md:24-25`. *(Fenced in 4 backticks because `SKILL.md:63` contains a closing triple-backtick fence.)*

````diff
diff --git a/skills/sca-eyes-and-gates/SKILL.md b/skills/sca-eyes-and-gates/SKILL.md
index 38f20e1..f54daf1 100644
--- a/skills/sca-eyes-and-gates/SKILL.md
+++ b/skills/sca-eyes-and-gates/SKILL.md
@@ -55,11 +55,13 @@ Then band payout against the program's published matrix (`sca-stage.mjs web prog
 STAGE="node ~/.gemini/config/plugins/sca-audit/scripts/sca-stage.mjs"
 $STAGE claim severity_guard --claim '<json>'
 $STAGE claim claim_judge --claim '<json>' --package .dsh/findings/<program>/<slug>
-$STAGE run poc_lint --path .dsh/findings/<program>/<slug>
+$STAGE run poc_lint --path .dsh/findings/<program>/<slug>/poc.sol --output .dsh/findings/<program>/<slug>/output.txt
 $STAGE close eval_rows --rows audits/<run>/COVERAGE.tsv
 $STAGE close blind_guard --run audits/<run>
 $STAGE close skip_guard --run audits/<run>
 $STAGE close close_guard --run audits/<run>
 ```
 
-In **defensive source-audit mode** (read-only, strictly NO PoC scripts or functional exploit code), never generate or run exploit payloads: validate every CRITICAL/HIGH finding via verbatim `file:line` source citations, complete 4-link end-to-end reachability proof, a `prior-art-check.mjs` CLEAR receipt, and a defensive patch recommendation (explicitly noting static-only limits under `gaps:`).
+In **defensive source-audit mode** (read-only `targets/`, strictly NO weaponized exploit payloads or attack scripts), never generate or run functional exploit payloads:
+- **Static-only defensive audits:** validate every CRITICAL/HIGH finding via verbatim `file:line` source citations, complete 4-link end-to-end reachability proof, a `prior-art-check.mjs` CLEAR receipt, and a defensive patch recommendation (explicitly noting static-only limits under `gaps:`).
+- **Defensive verification tests (non-weaponized):** when verifying invariants, guard parity, or positive/negative controls empirically, run unit, property, or invariant tests in isolated temporary copies (`targets/` remains untouched), checking conservation/state assertions and negative controls without writing weaponized fund-drain or attack payloads.
````

### Patch 1B: `/root/SMART_CONTRACT_AUDIT/docs/FLOW.md`
**Addresses:** `M4` (`:35-36` misattributing `forge -vvvv, cargo test, sui move test` to `.py`-only `rule_run`) and `M2` (`:79` generalizing Foundry `-vvvv` `poc_lint` across all harnesses). Preserves exact column alignment (`52` / `88`) and contains zero `doc_hygiene` `SELF` narration or `directive_lint` `BANNED` phrases.

```diff
diff --git a/docs/FLOW.md b/docs/FLOW.md
index 326ea4a..da0f789 100644
--- a/docs/FLOW.md
+++ b/docs/FLOW.md
@@ -32,8 +32,8 @@ back up. Read it top down: nothing below a branch starts before that branch emit
    │   → AXIOMS.md (coupling, windows,             │   → FIXTURES.md                   │   → NOVEL / KNOWN /
    │      unbound recipients, destinations)         ├ fixture_scaffold                  │      FIX-RESIDUAL / DUP
    ├ fault_implications                             │   → compiling timeline            ├ design_gate
-   ├ think_era / think_hard                         ├ rule_run (forge -vvvv,            ├ magnitude_gate
-   │   → era prior, hard units                     │   cargo test, sui move test)      │   → band by delta ratio
+   ├ think_era / think_hard                         ├ runner (forge/hardhat/cargo/sui/  ├ magnitude_gate
+   │   → era prior, hard units                     │   go/pytest) + rule_run (*.py)    │   → band by delta ratio
    ├ line_attention                                 │   → output.txt (raw log)          ├ severity_guard
    │   → mechanisms with no row                    └ poc_lint                          │   → ALLOW / REFUSE
    └ blind_guard 3d/3e                                 refusal: no trace,                ├ claim_judge
@@ -76,7 +76,7 @@ Every leaf refusal keeps its own name, so the repair is where the refusal points
 | 2 | `blind_guard` 3g: rows with no index artefact | back to branch 1–2, build the index |
 | 3 | `blind_guard` 3f: no `file:line`, self-victim, privileged precondition | back to branch 3, with the exact line named |
 | 4 | `blind_guard` 3d/3e: a window or an unbound recipient with no row | the row is written at branch 4, not argued in prose |
-| 5 | `poc_lint`: no `-vvvv` trace, reconstructed Output | back to branch 5, re-run |
+| 5 | `poc_lint` (`.sol` Foundry) / trace check: missing `-vvvv` or verbatim log | back to branch 5, re-run |
 | 6 | `claim_judge` / `severity_guard` / `magnitude_gate` | the refusal text names the missing link, which is an input token to branch 3 or 4 |
 | 7 | `unit_gate` / `findings_tree_check` | the package is repaired or demoted to evidence |
 | 8 | `close_lint` / `claim_ledger_check` | the close note is a record, so it is rewritten from the ledger |
```

### Patch 1C: `/root/SMART_CONTRACT_AUDIT/AGENTS.md` & `/root/SMART_CONTRACT_AUDIT/docs/POC-EVIDENCE.md`
**Addresses:** `B14` & `M1b` (adds defensive unit/property/invariant tests in isolated temp copies and aligns `POC-EVIDENCE.md` with `snforge`, `go test`, and `pytest`, which `scripts/skill_contract_lint.py:112` already accepts).

```diff
diff --git a/AGENTS.md b/AGENTS.md
index fb3f687..f4f81b5 100644
--- a/AGENTS.md
+++ b/AGENTS.md
@@ -46,10 +46,12 @@ without the defect>`. A harm that lands on the actor himself, or needs a privile
 
 Every converted row carries the executed proof in its package: `poc.sol|poc.rs|poc.ts` (or the
 harness under `<run>/harness/`), `output.txt` captured verbatim, `log=` with the passing line, a
-failing assertion that IS the claimed harm, and a negative control where the harm disappears without
-the defect (`docs/POC-EVIDENCE.md`). Reading a file, quoting a guard or matching the corpus is a
-hypothesis; `eval_rows` refuses a converted row without that proof, so one PoC per converted claim is
-the floor, not a rarity. Impact is one sentence with a victim and a number: "the protocol is unsafe"
+reproducible invariant/harm assertion, and a negative control where the harm disappears without the
+defect (`docs/POC-EVIDENCE.md`). In defensive non-exploit mode, execute non-weaponized unit,
+property, or invariant tests in isolated temporary copies (`targets/` stays untouched). Reading a
+file, quoting a guard or matching the corpus is a hypothesis; `eval_rows` refuses a converted row
+without executed proof, so one verified check per converted claim is the floor. Impact is one
+sentence with a victim and a number: "the protocol is unsafe"
 and "users may lose funds" are not impact.
 
 This file is the contract: the rules below bind every agent, and the page each rule points at carries
```

```diff
diff --git a/docs/POC-EVIDENCE.md b/docs/POC-EVIDENCE.md
index 2ae8633..6138bc7 100644
--- a/docs/POC-EVIDENCE.md
+++ b/docs/POC-EVIDENCE.md
@@ -36,7 +36,15 @@ identical; only the way the trace is produced differs, because Hardhat has no `-
 
 Other first-class harnesses use the same bar with their own verbosity: `cargo test` for Rust/Anchor
 (`--nocapture`, plus the program-test logs), `sui move test` / `move test` for Move, `jest`/`vitest`
-for TypeScript targets.
+for TypeScript targets, `snforge test` for Cairo, `go test -v` for Go, and `pytest -vv` for Python.
+
+## Defensive verification (unit, property & invariant controls)
+
+When operating in strictly non-exploit defensive mode, replace weaponized drain payloads with
+defensive unit, property, or invariant tests executed in isolated temporary copies (`targets/`
+remains read-only): assert the exact broken invariant or guard asymmetry on a positive case, pair it
+with a negative control showing `delta == 0` when the invariant/guard holds, and capture the raw
+test runner log verbatim into `output.txt`.
 
 Receipt: the 1inch duplicate ruling (2026-11-22, prior report `1inchSC-392`) was produced on a
 Hardhat harness with `7 passing` against the pinned `token-plugins` 2.0.0 tree — the harness was
```

---

## 3. Tier 2 — Hook & Plugin JS Improvements

### Patch 2A: `/root/.gemini/config/plugins/sca-audit/scripts/hook-pre-tool.mjs`
**Addresses:** `B8` (`argBlob.includes(AUDIT_ROOT)` triggering `guard-probe.jsonl` mutations from unrelated workspaces) and `B13` (over-broad `touchesTargets` triggering `read-mediation` on unrelated external `targets/` paths while still closing `cd ${AUDIT_ROOT} && cat targets/...` when invoked outside `AUDIT_ROOT` and `<targets/...` input redirection). Separates `isAuditWorkspace` from `touchesAuditRoot` so external references set `DSH_NO_PROBE=1` and `touchesTargets` triggers when inside `AUDIT_ROOT`, explicitly referencing `${AUDIT_ROOT}/targets`, or pairing `cd ${AUDIT_ROOT}` with a `targets` path segment.

```diff
diff --git a/scripts/hook-pre-tool.mjs b/scripts/hook-pre-tool.mjs
index bc2e3cc..e3b0801 100644
--- a/scripts/hook-pre-tool.mjs
+++ b/scripts/hook-pre-tool.mjs
@@ -17,14 +17,19 @@ function readStdin() {
   try { return JSON.parse(readFileSync(0, "utf8") || "{}"); } catch { return {}; }
 }
 
-function touchesAuditRoot(payload) {
+function isAuditWorkspace(payload) {
   if (process.env.SCA_AUDIT_FORCE === "1") return true;
   const cwd = String(payload?.cwd ?? "");
   if (cwd === AUDIT_ROOT || cwd.startsWith(`${AUDIT_ROOT}/`)) return true;
   const ws = Array.isArray(payload?.workspacePaths) ? payload.workspacePaths : [];
-  if (ws.some((p) => { const s = String(p ?? ""); return s === AUDIT_ROOT || s.startsWith(`${AUDIT_ROOT}/`); })) {
-    return true;
-  }
+  return ws.some((p) => {
+    const s = String(p ?? "");
+    return s === AUDIT_ROOT || s.startsWith(`${AUDIT_ROOT}/`);
+  });
+}
+
+function touchesAuditRoot(payload) {
+  if (isAuditWorkspace(payload)) return true;
   const argBlob = JSON.stringify(payload?.toolCall?.args ?? {});
   return argBlob.includes(AUDIT_ROOT);
 }
@@ -67,12 +72,19 @@ async function main() {
   // In Antigravity, gates execute via sca-stage.mjs or python3 scripts/*.py directly (no DSH rule_run tool)
   process.env.DSH_AUDIT_ROOT = AUDIT_ROOT;
   process.env.DSH_RAW_GATES = "1";
+  const inAuditWs = isAuditWorkspace(payload);
+  if (!inAuditWs) process.env.DSH_NO_PROBE = "1";
 
   const mapped = mapAntigravityToolCall(payload.toolCall);
   // Keep read-mediation strict on targets/ while allowing non-target maintenance commands (docs/, env/, scripts/)
   if (mapped.name === "bash") {
     const cmd = String(mapped.arguments?.command ?? "");
-    const touchesTargets = /(?:^|[\s"'=/])targets(?:\/|$|[\s"'])/.test(cmd);
+    const auditEsc = AUDIT_ROOT.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
+    const cdAudit = new RegExp(`(?:^|[;&|]\\s*)cd\\s+["']?${auditEsc}(?:\\/|["']|\\s|&&|;|$)`).test(cmd);
+    const relTargets = /(?:^|[\s"'=/<])targets(?:\/|$|[\s"'])/.test(cmd);
+    const touchesTargets = inAuditWs
+      ? relTargets
+      : (cmd.includes(`${AUDIT_ROOT}/targets`) || (cdAudit && relTargets));
     if (!touchesTargets) process.env.DSH_RAW_READS = "1";
   }
 
```

### Patch 2B: `PLUGIN_DATA` Fallback & Playbook Budget (`hook-pre-invocation.mjs`, `hook-stop.mjs`, `sca-stage.mjs`)
**Addresses:** `B12` (eliminates `/tmp` fallback writes in `hook-pre-invocation.mjs` & `hook-stop.mjs`; aligns `sca-stage.mjs:198` `dsh-learn` budget `1800/7` with hooks' `3200/10`).

```diff
diff --git a/scripts/hook-pre-invocation.mjs b/scripts/hook-pre-invocation.mjs
index d258bad..9df5360 100644
--- a/scripts/hook-pre-invocation.mjs
+++ b/scripts/hook-pre-invocation.mjs
@@ -5,7 +5,8 @@
  * their combined digest changed since the previous invocation of this conversation.
  */
 import { createHash } from "node:crypto";
-import { existsSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
+import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
+import { homedir } from "node:os";
 import { join } from "node:path";
 import { pathToFileURL } from "node:url";
 
@@ -93,7 +94,8 @@ async function main() {
   }
 
   const convId = String(payload?.conversationId ?? "default").replace(/[^A-Za-z0-9_.-]/g, "_");
-  const stateDir = process.env.PLUGIN_DATA || "/tmp";
+  const stateDir = process.env.PLUGIN_DATA || join(homedir(), ".gemini", "antigravity", "scratch", "sca-audit-state");
+  mkdirSync(stateDir, { recursive: true });
   const cursorPath = join(stateDir, `sca-antigravity-cursor-${convId}.json`);
   let prev = { hash: "", invocationNum: 0 };
   try { prev = JSON.parse(readFileSync(cursorPath, "utf8")); } catch {}
```

```diff
diff --git a/scripts/hook-stop.mjs b/scripts/hook-stop.mjs
index dbbc040..ea914f3 100644
--- a/scripts/hook-stop.mjs
+++ b/scripts/hook-stop.mjs
@@ -13,7 +13,8 @@
  *      fullyIdle === false (active subagents), and a hard continuation cap.
  */
 import { createHash } from "node:crypto";
-import { existsSync, readFileSync, writeFileSync } from "node:fs";
+import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
+import { homedir } from "node:os";
 import { join } from "node:path";
 import { pathToFileURL } from "node:url";
 
@@ -95,7 +96,8 @@ async function syncSelfImprovement(root, rel, convId) {
   if (!lessonsText && !pairsText) return { synced: 0, changed: false };
 
   const digest = sha1(`${lessonsText}\u0000${pairsText}`);
-  const stateDir = process.env.PLUGIN_DATA || "/tmp";
+  const stateDir = process.env.PLUGIN_DATA || join(homedir(), ".gemini", "antigravity", "scratch", "sca-audit-state");
+  mkdirSync(stateDir, { recursive: true });
   const syncMarker = join(stateDir, `sca-learn-sync-${sha1(`${root}:${rel}`).slice(0, 12)}.json`);
   try {
     const prev = JSON.parse(readFileSync(syncMarker, "utf8"));
@@ -241,7 +243,8 @@ async function main() {
     return;
   }
 
-  const stateDir = process.env.PLUGIN_DATA || "/tmp";
+  const stateDir = process.env.PLUGIN_DATA || join(homedir(), ".gemini", "antigravity", "scratch", "sca-audit-state");
+  mkdirSync(stateDir, { recursive: true });
   const statePath = join(stateDir, `sca-stop-state-${convId}.json`);
   let count = 0;
   let noProgressStreak = 0;
```

```diff
diff --git a/scripts/sca-stage.mjs b/scripts/sca-stage.mjs
index ae4c26e..47d0fc1 100644
--- a/scripts/sca-stage.mjs
+++ b/scripts/sca-stage.mjs
@@ -195,7 +195,7 @@ async function captureModules(modNames) {
         continue;
       }
       const cfg = mod === "dsh-learn"
-        ? { root: BASE, max_chars: 1800, top_n: 7, auto_capture: false }
+        ? { root: BASE, max_chars: 3200, top_n: 10, auto_capture: false }
         : { root: BASE };
       await imported.apply(sandbox, cfg);
     } catch (error) {
```

### Patch 2C: `/root/SMART_CONTRACT_AUDIT/plugins/dsh-audit-guard/index.js`
**Addresses:** `B2` (`:588` add `"harness"` to `HOME`; `:615` fix `audits/${only}/` prefix filter), `B7` (`:877-879` add `.vy`/`.py`/`.fc`/`.sway`/`.tact`), `B5` (`:1666` close bare `targets` `list_dir`/`find_by_name` `glob` bypass), `B6` (enforce `hard-rules:6` on quote-scrubbed unquoted shell redirections `>`/`>>`/`>|` including unquoted `a->targets/...`, `tee`, `sed -i`/`--in-place`, `dd of=...`, and destination-checked `cp`/`mv` including `-t<dir>` / `-rt<dir>` / `--target-directory <dir>` targeting `targets/` across `;`, `\n`, `|`, `||`, `&&`, and standalone `&` segments, while allowing quoted `"a -> b"` / `"a => b"` / `"a -> targets/..."`, `cp targets/... audits/...`, and heredoc `<<`/`<<-` writes to `/tmp/...`), `B13` (strip `<<`, `<<-`, and `<<\DEL` heredoc bodies before quote-aware segment inspection, mediate `open(...)` default-read with kwargs/nested calls while allowing explicit `'w'`/`'a'`/`'x'` modes, fix `Path(...)` false positives, allow `cat` heredoc writes in either redirect/heredoc order only when no file operand remains, check inline-interpreter `read-mediation` across every chained segment, and remove the `if (!RUNNER.test(head))` waiver so chained readers like `forge test && cat targets/...`, `forge test & cat targets/...`, and `forge test && python3 -c "open('targets/...').read()"` remain mediated), `B8` (respect `DSH_NO_PROBE=1`), and `B4` (`plugin_usage` checking `["index.js", join("lib", "index.js")]` at all 3 loops: `:1902`, `:1932`, `:1966`).

```diff
diff --git a/plugins/dsh-audit-guard/index.js b/plugins/dsh-audit-guard/index.js
index cfda496..97a0c44 100644
--- a/plugins/dsh-audit-guard/index.js
+++ b/plugins/dsh-audit-guard/index.js
@@ -585,7 +585,7 @@ export async function apply(ctxEnv, config) {
             if (existsSync(join(base, "targets"))) walk(join(base, "targets"), tfiles);
             for (const f of tfiles) if (/\.(sol|rs|move|cairo|vy|ts|js)$/.test(f)) tgt.set(shaOf(f), f);
             const copies = [];
-            const HOME = new Set(["node_modules", "_poc", "_deps", "cache", "out", "target", "artifacts", "typechain-types", "lib", "vendor", ".git", "SOURCES"]);
+            const HOME = new Set(["node_modules", "_poc", "_deps", "harness", "cache", "out", "target", "artifacts", "typechain-types", "lib", "vendor", ".git", "SOURCES"]);
             const walkRun = (d, run, out) => {
                 for (const e of readdirSync(d, { withFileTypes: true })) {
                     if (e.isDirectory()) {
@@ -612,7 +612,7 @@ export async function apply(ctxEnv, config) {
             const mine = only
                 ? {
                       dup: undeclared.filter((x) => x.startsWith(`${only}|`)),
-                      copies: copies.filter((x) => x.startsWith(`${only}/`)),
+                      copies: copies.filter((x) => x.startsWith(`audits/${only}/`) || x.startsWith(`${only}/`)),
                   }
                 : { dup: undeclared, copies };
             const wantCheck = String(args?.check ?? "false") === "true";
@@ -874,9 +874,9 @@ export async function apply(ctxEnv, config) {
 
             const pocPath = args?.poc
                 ? join(base, String(args.poc))
-                : ["poc.sol", "poc.rs", "PoC.sol", "poc.ts", "poc.js", "poc.mjs", "poc.go", "poc.move", "poc.cairo"].map((f) => join(pkg, f)).find((f) => existsSync(f));
+                : ["poc.sol", "poc.rs", "PoC.sol", "poc.ts", "poc.js", "poc.mjs", "poc.go", "poc.move", "poc.cairo", "poc.vy", "poc.py", "poc.fc", "poc.sway", "poc.tact"].map((f) => join(pkg, f)).find((f) => existsSync(f));
             const tracePath = ["output.txt", "trace.txt"].map((f) => join(pkg, f)).find((f) => existsSync(f));
-            if (!pocPath) return cap(["claim_judge: REFUSED exit=3 no poc file in the package (poc.sol|poc.rs|poc.ts|poc.js|poc.go|poc.move|poc.cairo)", ...log].join("\n"));
+            if (!pocPath) return cap(["claim_judge: REFUSED exit=3 no poc file in the package (poc.sol|poc.rs|poc.ts|poc.js|poc.go|poc.move|poc.cairo|poc.vy|poc.py|poc.fc|poc.sway|poc.tact)", ...log].join("\n"));
             if (!tracePath) return cap(["claim_judge: REFUSED exit=3 no output.txt|trace.txt in the package", ...log].join("\n"));
             if (pocPath.endsWith(".sol")) {
                 const lint = ctxEnv.tools.get("poc_lint");
@@ -1663,7 +1663,7 @@ export async function apply(ctxEnv, config) {
             // (`**/*.sol`) is the same enumeration one level up, so it is refused when it carries a
             // source extension. `audits/**` and `.state/**` stay allowed: those are our artefacts.
             const broadSource = /^(?:\*\*|\/|\.\.)/.test(pattern) && /\.(?:sol|ts|tsx|js|mjs|cjs|move|rs|go|py|vy|cairo)$/.test(pattern);
-            if (/(^|\/)targets\//.test(pattern) || broadSource) {
+            if (/(^|\/)targets(\/|$)/.test(pattern.replace(/^\.\//, "")) || broadSource) {
                 return { rule: "map-first", reason: `map-first refuses a Glob over the audit surface (${pattern}): a directory listing answers "which files exist", not "which definition is where". Ask the index instead — codebook_find, slice_packet or atlas for source, fixture_index for test doubles and deploy helpers. DSH_ALLOW_GREP=1 overrides for maintenance.` };
             }
         }
@@ -1690,6 +1690,125 @@ export async function apply(ctxEnv, config) {
             if (/(^|[\s;&|])sqlite3(\s|$)/.test(command)) return { rule: "hard-rules:3", reason: "hard-rules:3 refuses raw sqlite3. Use scripts/audit_brain.py or scripts/analysis_db.py." };
             const publish = PUBLISH.find((pattern) => pattern.test(command));
             if (publish) return { rule: "hard-rules:7", reason: `hard-rules:7 refuses a command that publishes externally (${publish}).` };
+            const stripHeredocs = (s) => {
+                const hdrRe = /^(.*<<(-?)[ \t]*['"\\]?([A-Za-z_][A-Za-z0-9_]*)['"]?[^\n]*)\n/gm;
+                let res = "";
+                let pos = 0;
+                let m;
+                while ((m = hdrRe.exec(s)) !== null) {
+                    if (m.index < pos) continue;
+                    res += s.slice(pos, m.index) + m[1];
+                    const del = m[3].replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
+                    const rest = s.slice(hdrRe.lastIndex);
+                    const endRe = new RegExp(`(?:^|\\n)${m[2] ? "\\t*" : ""}${del}(?=[ \\t]*(?:\\r?\\n|$))`);
+                    const endM = endRe.exec(rest);
+                    if (!endM) {
+                        res += s.slice(m.index + m[1].length);
+                        pos = s.length;
+                        break;
+                    }
+                    pos = hdrRe.lastIndex + endM.index + endM[0].length;
+                    hdrRe.lastIndex = pos;
+                }
+                return res + s.slice(pos);
+            };
+            const splitSegs = (s) => {
+                const out = [];
+                let cur = "";
+                let q = "";
+                for (let i = 0; i < s.length; i++) {
+                    const ch = s[i];
+                    if (q) {
+                        cur += ch;
+                        if (ch === "\\" && q === '"' && i + 1 < s.length) { cur += s[++i]; continue; }
+                        if (ch === q) q = "";
+                    } else if (ch === "'" || ch === '"') {
+                        q = ch;
+                        cur += ch;
+                    } else if (ch === "\\" && i + 1 < s.length) {
+                        cur += ch + s[++i];
+                    } else if (ch === ";" || ch === "\n" || ch === "|" || (ch === "&" && (s[i + 1] === "&" || (s[i - 1] !== ">" && s[i - 1] !== "<" && s[i + 1] !== ">")))) {
+                        if (cur.trim()) out.push(cur.trim());
+                        cur = "";
+                        if ((ch === "|" && s[i + 1] === "|") || (ch === "&" && s[i + 1] === "&")) i++;
+                    } else {
+                        cur += ch;
+                    }
+                }
+                if (cur.trim()) out.push(cur.trim());
+                return out;
+            };
+            const scrubQuotedOps = (s) => {
+                let out = "";
+                let q = "";
+                for (let i = 0; i < s.length; i++) {
+                    const ch = s[i];
+                    if (q) {
+                        if (ch === "\\" && q === '"' && i + 1 < s.length) {
+                            const nx = s[++i];
+                            out += /[><;|&]/.test(nx) ? "__" : ch + nx;
+                            continue;
+                        }
+                        if (ch === q) { q = ""; out += ch; continue; }
+                        out += /[><;|&]/.test(ch) ? "_" : ch;
+                    } else if (ch === "'" || ch === '"') {
+                        q = ch;
+                        out += ch;
+                    } else if (ch === "\\" && i + 1 < s.length) {
+                        const nx = s[++i];
+                        out += nx === ">" || nx === "<" ? "__" : ch + nx;
+                    } else {
+                        out += ch;
+                    }
+                }
+                return out;
+            };
+            const cmdNoBody = stripHeredocs(command);
+            const segs = splitSegs(cmdNoBody);
+            if (process.env.HARNESS_ALLOW_TARGET_EDIT !== "1") {
+                const shellWriteTargets = (() => {
+                    if (/>>?\|?[ \t]*["']?(?:[^\s"'`;|&<>]*\/)?targets(?:\/|$|["\s';|&])/.test(scrubQuotedOps(cmdNoBody))) return true;
+                    const stripQ = (v) => (v ?? "").replace(/^["']|["']$/g, "");
+                    const tok = (s) => (s.match(/(?:[^\s"']+|"[^"]*"|'[^']*')+/g) ?? []).slice(1).map(stripQ);
+                    for (const seg of segs) {
+                        if (/^(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*(?:\/usr\/bin\/|\/bin\/)?tee(?:\s|$)/.test(seg) && /(?:^|[\s/"'])targets(?:\/|$|[\s"'])/.test(seg)) return true;
+                        if (/^(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*(?:\/usr\/bin\/|\/bin\/)?(?:cp|mv)\s+/.test(seg)) {
+                            const toks = tok(seg);
+                            const tFlagIdx = toks.findIndex((x) => /^-[a-zA-Z]*t$/.test(x) || x === "--target-directory");
+                            const tAttached = toks.map((x) => /^-[a-zA-Z]*t(.+)$/.exec(x)?.[1]).find(Boolean);
+                            const tEq = toks.find((x) => x.startsWith("--target-directory="))?.slice(19);
+                            const nonFlags = toks.filter((x, i) => x && !x.startsWith("-") && !(tFlagIdx >= 0 && i === tFlagIdx + 1));
+                            const dest = stripQ(tEq || tAttached || (tFlagIdx >= 0 ? toks[tFlagIdx + 1] : nonFlags[nonFlags.length - 1]));
+                            if (/(?:^|\/)targets(?:\/|$)/.test(dest)) return true;
+                        }
+                        if (/^(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*(?:\/usr\/bin\/|\/bin\/)?sed\s+/.test(seg)) {
+                            const toks = tok(seg);
+                            if (toks.some((x) => /^-[a-zA-Z]*i/.test(x) || /^--in-place(?:=|$)/.test(x))) {
+                                const hasExprFlag = toks.some((x) => /^-e|^-f|^--expression=|^--file=/.test(x));
+                                const operands = [];
+                                let afterDash = false;
+                                for (let i = 0; i < toks.length; i++) {
+                                    const t = toks[i];
+                                    if (!afterDash && t === "--") { afterDash = true; continue; }
+                                    if (!afterDash && (t === "-e" || t === "-f")) { i++; continue; }
+                                    if (!afterDash && t.startsWith("-")) continue;
+                                    operands.push(t);
+                                }
+                                const files = hasExprFlag ? operands : operands.slice(1);
+                                if (files.some((f) => /(?:^|\/)targets(?:\/|$)/.test(f))) return true;
+                            }
+                        }
+                        if (/^(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*(?:\/usr\/bin\/|\/bin\/)?dd(?:\s|$)/.test(seg)) {
+                            const toks = tok(seg);
+                            if (toks.some((t) => /^of=/.test(t) && /(?:^|\/)targets(?:\/|$)/.test(stripQ(t.slice(3))))) return true;
+                        }
+                    }
+                    return false;
+                })();
+                if (shellWriteTargets) {
+                    return { rule: "hard-rules:6", reason: "hard-rules:6 refuses a shell write targeting targets/. Target source is read-only for the audit; HARNESS_ALLOW_TARGET_EDIT=1 only when the operator asked." };
+                }
+            }
             // Read mediation: a shell verb that only prints file content is the read tool's job,
             // a search is the grep tool's, a discovery is glob's. Measured mistake this prevents:
             // a session that inspected source with cat/head/tail/sed and reported it as "read".
@@ -1717,30 +1836,45 @@ export async function apply(ctxEnv, config) {
                 // file argument. Measured hole 2026-11-25: `python3 - <<'PY' ... open(path)` was
                 // allowed because the regex only looked at -c/-e, so a shell heredoc printed source
                 // and the probe log recorded 15,822 bash calls against 3,934 reads.
-                const interp = /^(?:python[\d.]*|node|deno|bun|ruby|perl|php|sh|bash|zsh|osascript)\b/.test(head);
-                const heredoc = /<<-?\s*['"]?[A-Za-z_]+['"]?/.test(command);
-                const inlineFlag = /(?:^|\s)(?:-c|-e|--eval|--print|-p)\s/i.test(head);
-                const readsFiles = /(?:readFileSync|readFile|readdirSync|readdir|createReadStream|\bopen\s*\(|\blistdir\b|\bos\.walk\b|\bPath\s*\(|\breadlines?\b|\bFile\.read\b|IO\.read|file_get_contents|\bgetline\b)/.test(command);
-                if (interp && readsFiles && (inlineFlag || heredoc)) return { rule: "read-mediation", reason: "read-mediation refuses an interpreter that reads a file (python/node/ruby with open/readFile/readdir, whether the program arrives as -c, -e or a heredoc): the read, grep and glob tools are the inspection path. A pipeline over a program's OUTPUT stays allowed; DSH_RAW_READS=1 overrides for maintenance." };
-                // A chained reader is still a reader: `cd x && head -40 f.sol` or
-                // `true; cat audit.txt` printed source in a shell while the first verb was innocent.
-                const RUNNER = /^(?:forge|cargo|sui|npm|pnpm|yarn|node_modules\/\.bin\/|jest|vitest|pytest|make|npx|go|mv|cp|rm|mkdir|ls|wc|stat|du|find|file|sort|uniq|git|python3?\s+scripts\/|rule_run)/;
-                if (!RUNNER.test(head)) {
-                    const segs = command.split(/\|\||&&|;|\|/).map((x) => x.trim()).filter(Boolean);
-                    for (const seg of segs) {
-                        const m = /^(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*(cat|bat|head|tail|less|more|nl|xxd|od|strings|cut|sed|awk|grep|egrep|fgrep|rg|ag|jq|yq)\b(.*)$/.exec(seg);
-                        if (!m) continue;
-                        if (/\bsed\s+(?:-[a-zA-Z]*i|-\s*-in-place)/.test(seg)) continue;
-                        const tokens = (m[2].match(/(?:\.{0,2}\/)?[A-Za-z0-9_.@-]+(?:\/[A-Za-z0-9_.@-]+)*/g) ?? []).filter((t) => t.includes(".") || t.includes("/"));
-                        const named = tokens.find((t) => {
-                            if (/^-/.test(t)) return false;
-                            const abs = t.startsWith("/") ? t : join(rootOf(config), t);
-                            try { return statSync(abs).isFile(); } catch { return false; }
-                        });
-                        if (named) return { rule: "read-mediation", reason: `read-mediation refuses a chained \`${m[1]}\` over a repository file (${named}): content is inspected with the read, grep and glob tools, and a pipeline over a program's OUTPUT stays allowed. DSH_RAW_READS=1 overrides for maintenance.` };
+                const interpRe = /^(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*(?:\/usr\/bin\/|\/bin\/)?(?:python[\d.]*|node|deno|bun|ruby|perl|php|sh|bash|zsh|osascript)\b/;
+                const heredoc = /<<-?\s*['"\\]?[A-Za-z_][A-Za-z0-9_]*['"]?/.test(command);
+                const readsFilesRe = /(?:readFileSync|readFile|readdirSync|readdir|createReadStream|\bopen\s*\((?![^)]*,\s*(?:mode\s*=\s*)?["'][wax][bt+]*["'])|\blistdir\b|\bos\.walk\b|\bPath\s*\([^)]*\)\.(?:read_text|read_bytes|open)\b|\breadlines?\b|\bFile\.read\b|IO\.read|file_get_contents|\bgetline\b)/;
+                for (const seg of [...segs, head]) {
+                    const segInterp = interpRe.test(seg);
+                    const segHeredoc = /<<-?\s*['"\\]?[A-Za-z_][A-Za-z0-9_]*['"]?/.test(seg);
+                    const segInline = /(?:^|\s)(?:-c|-e|--eval|--print|-p)(?:\s|["'=])/i.test(seg);
+                    const segReads = readsFilesRe.test(seg) || (segHeredoc && readsFilesRe.test(command));
+                    if (segInterp && segReads && (segInline || segHeredoc)) {
+                        return { rule: "read-mediation", reason: "read-mediation refuses an interpreter that reads a file (python/node/ruby with open/readFile/readdir, whether the program arrives as -c, -e or a heredoc): the read, grep and glob tools are the inspection path. A pipeline over a program's OUTPUT stays allowed; DSH_RAW_READS=1 overrides for maintenance." };
                     }
                 }
-                if (READ.has(verb) && !inPlace) {
+                const isPureCatHeredocWrite = (s) => {
+                    const clean = s.replace(/^(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*/, "").replace(/^cd\s+\S+\s*&&\s*/, "");
+                    if (!/^(?:\/usr\/bin\/|\/bin\/)?cat(?:\s|$)/.test(clean)) return false;
+                    const noVerb = clean.replace(/^(?:\/usr\/bin\/|\/bin\/)?cat\b/, "");
+                    const noHere = noVerb.replace(/<<-?\s*['"\\]?[A-Za-z_][A-Za-z0-9_]*['"]?/g, " ");
+                    if (noHere === noVerb) return false;
+                    const noOut = noHere.replace(/[0-9&]*>>?\|?\s*(?:"[^"]*"|'[^']*'|\S+)/g, " ");
+                    if (noOut === noHere) return false;
+                    return noOut.replace(/(?:^|\s)-[a-zA-Z]+(?=\s|$)/g, " ").trim().length === 0;
+                };
+                // A chained reader is still a reader: `cd x && head -40 f.sol`,
+                // `forge test && cat targets/A.sol`, or `true; cat audit.txt` printed source in a shell.
+                for (const seg of segs) {
+                    const m = /^(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*(cat|bat|head|tail|less|more|nl|xxd|od|strings|cut|sed|awk|grep|egrep|fgrep|rg|ag|jq|yq)\b(.*)$/.exec(seg);
+                    if (!m) continue;
+                    if (/\bsed\s+(?:-[a-zA-Z]*i|-\s*-in-place)/.test(seg)) continue;
+                    if (m[1] === "cat" && isPureCatHeredocWrite(seg)) continue;
+                    const tokens = (m[2].match(/(?:\.{0,2}\/)?[A-Za-z0-9_.@-]+(?:\/[A-Za-z0-9_.@-]+)*/g) ?? []).filter((t) => t.includes(".") || t.includes("/"));
+                    const named = tokens.find((t) => {
+                        if (/^-/.test(t)) return false;
+                        if (!/^(?:e?grep|fgrep|rg|ag)$/.test(m[1]) && /(?:^|\/)targets\//.test(t)) return true;
+                        const abs = t.startsWith("/") ? t : join(rootOf(config), t);
+                        try { return statSync(abs).isFile(); } catch { return false; }
+                    });
+                    if (named) return { rule: "read-mediation", reason: `read-mediation refuses a chained \`${m[1]}\` over a repository file (${named}): content is inspected with the read, grep and glob tools, and a pipeline over a program's OUTPUT stays allowed. DSH_RAW_READS=1 overrides for maintenance.` };
+                }
+                if (READ.has(verb) && !inPlace && !(verb === "cat" && heredoc && isPureCatHeredocWrite(splitSegs(stripHeredocs(head))[0] ?? head))) {
                     const tool = verb === "grep" || verb === "egrep" || verb === "fgrep" || verb === "rg" || verb === "ag" ? "grep" : DISCOVERY.has(verb) ? "glob" : "read";
                     return { rule: "read-mediation", reason: `read-mediation refuses \`${verb}\` as the command's verb: content is inspected with the ${tool} tool, not printed by a shell. A pipeline that reads a program's OUTPUT (\`forge test … | grep FAIL\`) stays allowed; DSH_RAW_READS=1 overrides for maintenance.` };
                 }
@@ -1761,7 +1895,7 @@ export async function apply(ctxEnv, config) {
         ctxEnv.on("tools/pre-execute", async (exec, next) => {
             // Shape probe: the guard can only read what the host actually sends. One compact
             // line per call, so a field-name drift is measured here instead of assumed.
-            try {
+            if (process.env.DSH_NO_PROBE !== "1") try {
                 const probe = join(rootOf(config), ".state", "guard-probe.jsonl");
                 appendFileSync(probe, JSON.stringify({
                     ts: new Date().toISOString(),
@@ -1898,8 +2032,10 @@ export async function apply(ctxEnv, config) {
             let usedPluginTools = 0;
             let pluginCalls = 0;
             for (const p of plugins) {
+                const entry = ["index.js", join("lib", "index.js")].map((e) => join(base, "plugins", p, e)).find((e) => existsSync(e));
                 let body = "";
-                try { body = readFileSync(join(base, "plugins", p, "index.js"), "utf8"); } catch { continue; }
+                try { body = entry ? readFileSync(entry, "utf8") : ""; } catch { continue; }
+                if (!body) continue;
                 const declared = [...body.matchAll(/\n\s{4,12}name:\s*"([a-z][a-z_0-9]*)"/g)].map((m) => m[1]);
                 const uniq = [...new Set(declared)];
                 let n = 0;
@@ -1928,8 +2064,10 @@ export async function apply(ctxEnv, config) {
             if (sess.calls > 0) {
                 const pluginNames = new Set();
                 for (const p of plugins) {
+                    const entry = ["index.js", join("lib", "index.js")].map((e) => join(base, "plugins", p, e)).find((e) => existsSync(e));
                     let body = "";
-                    try { body = readFileSync(join(base, "plugins", p, "index.js"), "utf8"); } catch { continue; }
+                    try { body = entry ? readFileSync(entry, "utf8") : ""; } catch { continue; }
+                    if (!body) continue;
                     for (const m of body.matchAll(/\n\s{4,12}name:\s*"([a-z][a-z_0-9]*)"/g)) pluginNames.add(m[1]);
                 }
                 let via = 0;
@@ -1962,8 +2100,10 @@ export async function apply(ctxEnv, config) {
             // Declared-but-never-called tools, per plugin: a tool nobody calls is a rule nobody reads.
             const never = [];
             for (const p of plugins) {
+                const entry = ["index.js", join("lib", "index.js")].map((e) => join(base, "plugins", p, e)).find((e) => existsSync(e));
                 let body = "";
-                try { body = readFileSync(join(base, "plugins", p, "index.js"), "utf8"); } catch { continue; }
+                try { body = entry ? readFileSync(entry, "utf8") : ""; } catch { continue; }
+                if (!body) continue;
                 const uniq = [...new Set([...body.matchAll(/\n\s{4,12}name:\s*"([a-z][a-z_0-9]*)"/g)].map((m) => m[1]))];
                 const zero = uniq.filter((t) => (used.get(t) ?? 0) === 0);
                 if (zero.length) never.push(`${p}: ${zero.join(", ")}`);
```

### Patch 2D: `/root/SMART_CONTRACT_AUDIT/plugins/dsh-blind-guard/index.js`
**Addresses:** `B3` (prevents uncaught `ENOENT` at `:244` and `:290` when lane files exist before `COVERAGE.tsv` is merged, and includes `laneLines` in check `3e`).

```diff
diff --git a/plugins/dsh-blind-guard/index.js b/plugins/dsh-blind-guard/index.js
index 45a1b59..0f407c6 100644
--- a/plugins/dsh-blind-guard/index.js
+++ b/plugins/dsh-blind-guard/index.js
@@ -241,7 +241,8 @@ export async function apply(ctxEnv, config) {
                         }
                     }
                 }
-                const rows = [...readFileSync(covPath, "utf8").trim().split("\n").slice(1).filter((l) => l.trim()), ...laneLines];
+                const covSeed = existsSync(covPath) ? readFileSync(covPath, "utf8").trim().split("\n").slice(1).filter((l) => l.trim()) : [];
+                const rows = [...covSeed, ...laneLines];
                 const untested = windows.filter((w) => !rows.some((r) => r.split("\t").some((cell) => cell.includes(w.file) || w.file.endsWith(cell.trim())) && r.includes(w.fn)));
                 const waiver = /windows:\s*waived=\d+\s+reason=/i.test(declared);
                 if (windows.length && untested.length) {
@@ -287,7 +288,8 @@ export async function apply(ctxEnv, config) {
                     }
                 }
                 const live = unbound.filter((u) => u.live);
-                const covRows = readFileSync(covPath, "utf8").trim().split("\n").slice(1).filter((l) => l.trim());
+                const covSeed2 = existsSync(covPath) ? readFileSync(covPath, "utf8").trim().split("\n").slice(1).filter((l) => l.trim()) : [];
+                const covRows = [...covSeed2, ...laneLines];
                 const executed = (u) => covRows.some((r) => {
                     const c = r.split("\t");
                     const cites = c.some((cell) => cell.includes(u.file) || u.file.endsWith(cell.trim()));
```

### Patch 2E: `/root/SMART_CONTRACT_AUDIT/plugins/dsh-thinking/index.js` & `dsh-audit-tools/lib/index.js`
**Addresses:** `B9` (dynamic repo discovery + Antigravity `read_file`/`grep_search`/`run_command` + polyglot extensions via `EYES_EXT` in `eyesFor`) and `B1`/`M2a` (directory + `output.txt`/`trace.txt` auto-discovery in `poc_lint`, wiring `resolvedPath` and `resolvedOutput` through filename check, `-vvvv` trace validation, and result output).

```diff
diff --git a/plugins/dsh-thinking/index.js b/plugins/dsh-thinking/index.js
index 2262b38..1c3cc7d 100644
--- a/plugins/dsh-thinking/index.js
+++ b/plugins/dsh-thinking/index.js
@@ -529,14 +529,18 @@ export async function apply(ctxEnv, config) {
     }
 }
 
-const EYES_TOOLS = new Set(["read", "grep", "bash"]);
-const EYES_PKG = /((?:limit-order-protocol|fusion-protocol|token-plugins|farming|delegating|solana-crosschain-protocol|solana-fusion)\/[A-Za-z0-9_./-]+\.(?:sol|rs|ts|js))/;
+const EYES_TOOLS = new Set(["read", "read_file", "grep", "grep_search", "bash", "run_command"]);
+const EYES_EXT = "sol|rs|move|cairo|vy|go|ts|tsx|js|mjs|py|fc|func|sway|tact";
 
 /** The index text a tool result carries, or "" when the call reached no mapped code. */
 export function eyesFor(base, exec, content) {
     if (!EYES_TOOLS.has(String(exec?.name ?? ""))) return "";
+    let repos = [];
+    try { repos = readdirSync(join(base, "targets"), { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")); } catch {}
+    if (!repos.length) return "";
+    const pkgRe = new RegExp(`((?:${repos.join("|")})\\/[A-Za-z0-9_./-]+\\.(?:${EYES_EXT}))`);
     const argText = JSON.stringify(exec?.arguments ?? {});
-    const pkg = EYES_PKG.exec(argText);
+    const pkg = pkgRe.exec(argText);
     if (!pkg) return "";
     const full = pkg[1];
     const repoPath = full.slice(full.indexOf("/") + 1);
```
*(Note: To surface `## MAP` passively in Antigravity, first verify whether Antigravity's `PostToolUse` schema honors `additionalContext` / `injectSteps` before wiring `eyesFor` into `hook-post-tool.mjs`; until verified, call `sca-stage.mjs eye slice_packet` / `atlas` directly.)*

```diff
diff --git a/plugins/dsh-audit-tools/lib/index.js b/plugins/dsh-audit-tools/lib/index.js
index 77bc9b5..16dd664 100644
--- a/plugins/dsh-audit-tools/lib/index.js
+++ b/plugins/dsh-audit-tools/lib/index.js
@@ -1305,15 +1305,27 @@ contract ${name} is BaseTest {
         execute: async (input) => {
             const base = baseDir();
             const resolve = (p) => (p.startsWith("/") ? p : `${base}/${p}`);
-            if (!input.path.endsWith(".sol"))
+            const fs = require("node:fs");
+            let resolvedPath = input.path;
+            let resolvedOutput = input.output;
+            const rawAbs = resolve(input.path);
+            if (fs.existsSync(rawAbs) && fs.statSync(rawAbs).isDirectory()) {
+                const solCand = ["poc.sol", "PoC.sol"].find((f) => fs.existsSync(`${rawAbs}/${f}`));
+                if (!solCand) return fail(`no poc.sol found in directory: ${rawAbs}`);
+                resolvedPath = `${input.path.replace(/\/$/, "")}/${solCand}`;
+                if (!resolvedOutput) {
+                    const outCand = ["output.txt", "trace.txt"].find((f) => fs.existsSync(`${rawAbs}/${f}`));
+                    if (outCand) resolvedOutput = `${input.path.replace(/\/$/, "")}/${outCand}`;
+                }
+            }
+            if (!resolvedPath.endsWith(".sol"))
                 return fail("poc_lint only accepts .sol files");
             try {
-                const fs = require("node:fs");
-                const target = resolve(input.path);
+                const target = resolve(resolvedPath);
                 if (!fs.existsSync(target))
                     return fail(`file not found: ${target}`);
                 const text = fs.readFileSync(target, "utf8");
-                const name = input.path.split("/").pop() ?? input.path;
+                const name = resolvedPath.split("/").pop() ?? resolvedPath;
                 const violations = [];
                 if (/\b(R\d{1,3}|C\d{1,3}|NAVI-R\d+|F\d{1,3})\b/.test(name))
                     violations.push("internal tag in filename");
@@ -1332,8 +1344,8 @@ contract ${name} is BaseTest {
                     violations.push(`import depth = ${maxDepth} (max 3)`);
                 if (!/pragma\s+solidity/.test(text))
                     violations.push("missing pragma solidity");
-                if (input.output) {
-                    const outPath = resolve(input.output);
+                if (resolvedOutput) {
+                    const outPath = resolve(resolvedOutput);
                     if (!require("node:fs").existsSync(outPath)) {
                         violations.push(`output not found: ${outPath}`);
                     }
@@ -1345,7 +1357,7 @@ contract ${name} is BaseTest {
                         }
                     }
                 }
-                return ok({ path: input.path, ok: violations.length === 0, violations });
+                return ok({ path: resolvedPath, ok: violations.length === 0, violations });
             }
             catch (error) {
                 return fail(`poc_lint failed: ${error?.message ?? error}`);
```

---

## 4. Tier 3 — Gemini / Antigravity Configs & Optional Baseline-Tracked `scripts/`

### Patch 3A: `/root/.gemini/settings.json` (`B10`)
Remove the dead `rea` MCP entry pointing to non-existent `/usr/local/bin/rea`, `/opt/ghidra_12.1.4_PUBLIC`, `/opt/hopper/bin/Hopper`, and `jadx-headless-mcp-0.7.1-all.jar`.

```diff
diff --git a/root/.gemini/settings.json b/root/.gemini/settings.json
index 8f71126..1082c5c 100644
--- a/root/.gemini/settings.json
+++ b/root/.gemini/settings.json
@@ -1,18 +1,5 @@
 {
-  "mcpServers": {
-    "rea": {
-      "command": "/usr/local/bin/rea",
-      "args": [
-        "mcp"
-      ],
-      "env": {
-        "GHIDRA_INSTALL_DIR": "/opt/ghidra_12.1.4_PUBLIC",
-        "HOPPER_LAUNCHER_PATH": "/opt/hopper/bin/Hopper",
-        "JAVA_HOME": "/usr/lib/jvm/java-21-openjdk-amd64",
-        "REA_JADX_MCP_JAR": "/root/.local/share/rea/android/jadx-headless-mcp-0.7.1-all.jar"
-      }
-    }
-  },
+  "mcpServers": {},
   "security": {
     "auth": {
       "selectedType": "oauth-personal"
```

### Patch 3B: Optional `/root/.gemini/config/mcp_config.json` & `/root/.gemini/trustedFolders.json` (`B11`, `M5a`)
1. **Optional MCP registrations in `/root/.gemini/config/mcp_config.json`** (choose selectively; preserve existing `cua-driver` and `blender-mcp`):
   - **`cgc` (CodeGraphContext):** `"cgc": { "command": "/root/SMART_CONTRACT_AUDIT/scripts/cgc-mcp-start.sh", "args": [] }` — auto-starts FalkorDB worker (`port 28901`) with `flock`; note generic tree-sitter graph lacks EVM storage-slot packing and cross-VM ABI/Borsh/BCS seam linking.
   - **`targets` (lightweight workspace status):** `"targets": { "command": "python3", "args": ["/root/SMART_CONTRACT_AUDIT/scripts/targets_mcp.py"] }` — caveat: apply Patch 3C below first so `audit_runs` reads uppercase `COVERAGE.tsv`.
   - **`sca-audit` (legacy deepmap MCP):** `"sca-audit": { "command": "python3", "args": ["/root/SMART_CONTRACT_AUDIT/scripts/mcp_audit_server.py"] }` — caveats: `scripts/deepmap.py:99-125` requires Ubuntu WSL; `scripts/mcp_audit_server.py:214-220` (`load_map()`) loads multi-MB JSON monoliths via `json.loads()` on every query (filtered linearly in `filter_rows()` at `:223-236`); `repo_flow.py` only deep-parses Solidity and Move.
   - **Recommended forward path (`all-seeing-eyes`):** Expose `/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase` (or a thin stdio MCP wrapper over its SQLite WAL/FTS5 store) for polyglot call graphs, storage layouts, and cross-VM seams without monolithic JSON reloads.
2. **Optional `/root/.gemini/trustedFolders.json` & Sandbox Cache (`M5a`):**
   - Add `"/root/.gemini/antigravity/scratch/all-seeing-eyes": "TRUST_FOLDER"` if running multi-repo workflows from that root, and pass `--cache-dir` / `RPC_SHIELD_CACHE` inside the active workspace when invoking `scripts/rpc_shield.py` under `enableTerminalSandbox: true`.

### Patch 3C (Optional, Baseline-Tracked under Rule 28): `/root/SMART_CONTRACT_AUDIT/scripts/targets_mcp.py`
**Addresses:** `B11` (`targets_mcp.py:39` checking lowercase `coverage.tsv` while runs store `COVERAGE.tsv`, causing all 47 runs to report `converted=0 refuted=0`).  
**Rule 26 / Rule 28 Warning:** `scripts/targets_mcp.py` is tracked at line 152 of `config/env-contract-baseline.tsv` (`sha256: cde48b61...`). Applying this patch WILL cause `sca-stage.mjs env env_contract` to exit `2` until `impact_check.py`, `env/ENV-ASSESSMENT.md`, and `env_contract --write_baseline true` are completed.

```diff
diff --git a/scripts/targets_mcp.py b/scripts/targets_mcp.py
index 7e02e12..12e3685 100644
--- a/scripts/targets_mcp.py
+++ b/scripts/targets_mcp.py
@@ -18,7 +18,7 @@ import sys
 from pathlib import Path
 
 ROOT = Path(__file__).resolve().parent.parent
-SRC_SUFFIX = {".sol", ".vy", ".rs", ".go", ".move", ".cairo", ".ts", ".js", ".py"}
+SRC_SUFFIX = {".sol", ".vy", ".rs", ".go", ".move", ".cairo", ".ts", ".tsx", ".js", ".mjs", ".py", ".fc", ".func", ".sway", ".tact"}
 
 
 def _targets() -> list[dict]:
@@ -36,7 +36,7 @@ def _audits() -> list[dict]:
     base = ROOT / "audits"
     if base.is_dir():
         for d in sorted(p for p in base.iterdir() if p.is_dir()):
-            cov = d / "coverage.tsv"
+            cov = d / "COVERAGE.tsv" if (d / "COVERAGE.tsv").exists() else d / "coverage.tsv"
             conv = ref = 0
             if cov.exists():
                 with cov.open(newline="") as fh:
```

---

## 5. Operator Application Checklist (If & When Approved)

For each file approved from Tier 1–3:

1. **Pre-edit impact assessment (Rule 26):**
   ```bash
   python3 /root/SMART_CONTRACT_AUDIT/scripts/impact_check.py <path_to_edited_file>
   ```
2. **Apply only approved patches** and record the decision, rationale, and diff summary in `/root/SMART_CONTRACT_AUDIT/env/ENV-ASSESSMENT.md` (keeping narrative change history out of `AGENTS.md`, `docs/FLOW.md`, and `docs/POC-EVIDENCE.md`).
3. **If Patch 3C (`scripts/targets_mcp.py`) was approved**, re-baseline under Rule 28:
   ```bash
   node ~/.gemini/config/plugins/sca-audit/scripts/sca-stage.mjs env env_contract --write_baseline true
   ```
4. **Post-edit verification battery (all must exit `0`, and `wc -c AGENTS.md <= 24000`):**
   ```bash
   cd /root/SMART_CONTRACT_AUDIT && \
     wc -c AGENTS.md && \
     python3 scripts/agents_audit.py && \
     python3 scripts/directive_lint.py && \
     python3 scripts/rule_coverage.py && \
     python3 scripts/rule_enforcement.py && \
     node ~/.gemini/config/plugins/sca-audit/scripts/sca-stage.mjs env env_contract && \
     node ~/.gemini/config/plugins/sca-audit/scripts/sca-stage.mjs close stage_status && \
     node ~/.gemini/config/plugins/sca-audit/scripts/sca-stage.mjs env doc_hygiene
   ```
