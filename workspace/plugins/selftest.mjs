import { readdirSync, existsSync, readFileSync } from "node:fs";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";
const BASE = dirname(fileURLToPath(import.meta.url));
import { join } from "node:path";

const MIN_ARGS = {
  design_gate: { package: ".dsh/findings/nado" },
  novelty_gate: { package: ".dsh/findings/nado" },
  impact_check: { path: "scripts/relation.py" },
  by_design_check: { path: ".tmp/bdc-ctl/ok.md" },
    fixture_index: { root: ".tmp/v4lend-blind/repo", out: ".tmp/fixtures-selftest.md" },
  relation: { a: "quoteExactIn", b: "_getInAndOut", index: "maps/aqua/callflow.json" },
  rule_enforcement: {},
  guard_status: {},
  skill_read: { name: "eoa-boundary" }, skill_check: { name: "eoa-boundary" },
  skill_link: { name: "__selftest_missing__", unlink: true }, skill_scaffold: { name: "__selftest__", sources: "a,b" },
  skill_invariant_check: { name: "eoa-boundary" }, skill_gate: { path: ".dsh/skills/eoa-boundary/SKILL.md" },
  severity_guard: { claim: '{"band":"HIGH"}' }, prose_guard: { text: "maybe this works" },
  skill_factory: {}, env_prune: {}, skip_guard: { run: "cetus-sui-20261113" },
  target_map: { source: "targets/ember" }, role_map: { source: "targets/cetus-contracts", areas: "cetus_clmm,cetus_clmm_math" },
  privilege_closure: { root: "targets/ember", out: ".tmp/priv-selftest", site: "EmberETHVault.sol:1150" },
  upgrade_diff: { old: "targets/ember/contracts/EmberVault.sol", new: "targets/ember/contracts/EmberETHVault.sol" },
  patch_archaeology: { repo: "targets/relay-periphery", max: 6, out: ".tmp/pa-selftest" },
  blind_guard: { run: "cetus-sui-20261113" }, actor_census: { run: "cetus-sui-20261113" },
  skill_research: { run: "cetus-sui-20261113", write: false },
  rule_run: { script: "agents_audit.py" },
  close_guard: { run: "cetus-sui-20261113" },
  lane_plan: { source: "targets/ember" },
  findings_logic: { command: "find", query: "reward per share not updated before balance change", budget: 2000 },
  fault_implications: { command: "match", root: "targets/1inch", files: "audits/1inch-20261121/IN-SCOPE.txt", fault: "F01", max_sites: 3 },
  corpus_digest: { command: "show", fault: "F01", limit: 2 },
  think_reuse: { query: "reentrancy against half-updated state", limit: 1, budget: 1500 },
  think_protocol: {},
  think_hard: { run: "audits/1inch-20261121", target: "targets/1inch", top: 3 },
  think_check: {},
  codebook_stats: { out: "codebook/harness" },
  codebook_areas: { out: "codebook/targets", target: "ember" },
  codebook_find: { out: "codebook/harness", query: "relation", limit: 3 },
  codebook_explain: { out: "codebook/harness", symbol: "relation" },
  codebook_label: { out: ".tmp/cb-selftest" },
  codebook_build: { root: "targets/aqua", out: ".tmp/cb-selftest", only: "src" },
  codebook_ingest: { out: ".tmp/cb-selftest", url: "https://eips.ethereum.org/EIPS/eip-4626", label: "V01", slug: "eip-4626" },
  atlas: { run: "relay-blind-20261123", write: false },
  slice: { run: "relay-blind-20261123", file: "smart-contracts/contracts/RelayExecutor.sol", start: 269, end: 290 },
  slice_packet: { run: "relay-blind-20261123", file: "smart-contracts/contracts/RelayExecutor.sol", line: 276, write: false },
  axiom_report: { run: "relay-blind-20261123", write: false },
  team_status: { run: ".state/tmp/teamtest" },
  team_board: { run: ".state/tmp/teamtest", action: "read" },
  team_inbox: { run: ".state/tmp/teamtest", agent: "arm-a", action: "read" },
};

// Static guard for the defect that bit twice: a node builtin used but never imported
// (writeFileSync) shipped as "application: applied" and only failed at call time.
const BUILTINS = ["readFileSync","writeFileSync","existsSync","mkdirSync","readdirSync","statSync","lstatSync","unlinkSync","symlinkSync","renameSync","realpathSync","copyFileSync"];
let importIssues = 0;
for (const dir of readdirSync(BASE, { withFileTypes: true }).filter((e) => e.isDirectory() && e.name.startsWith("dsh-")).map((e) => e.name)) {
  const file = join(BASE, dir, "index.js");
  if (!existsSync(file)) continue;
  const src = readFileSync(file, "utf8");
  const imported = /import \{([^}]*)\} from "node:fs"/.exec(src)?.[1] ?? "";
  for (const fn of BUILTINS) {
    const used = new RegExp(`\\b${fn}\\(`).test(src);
    if (used && !imported.includes(fn)) { console.log(`IMPORT ${dir}: uses ${fn}() without importing it`); importIssues += 1; }
  }
}
if (importIssues) { console.log(`import check: ${importIssues} issue(s)`); }
else console.log("import check: ok");

let tools = 0, failed = 0;
for (const dir of readdirSync(BASE, { withFileTypes: true }).filter((e) => e.isDirectory() && e.name.startsWith("dsh-")).map((e) => e.name)) {
  const entry = join(BASE, dir, "index.js");
  if (!existsSync(entry)) continue;
  const registered = new Map();
  const ctx = { tools: { register: (t) => { const n = t?.name ?? t?.definition?.name; if (n) registered.set(n, t); } } };
  try {
    const mod = await import(entry);
    await mod.apply(ctx, { root: "/root/SMART_CONTRACT_AUDIT", python: "/usr/bin/python3" });
    if (registered.size === 0) continue;
    for (const [name, tool] of registered) {
      tools += 1;
      const exec = tool.execute ?? tool.definition?.execute;
      if (typeof exec !== "function") { console.log(`FAIL ${dir}/${name}: no execute`); failed += 1; continue; }
      try {
        const out = await exec.call(tool, MIN_ARGS[name] ?? {}, {});
        const text = typeof out === "string" ? out : JSON.stringify(out);
        if (/is not defined|is not a function|Cannot read prop/i.test(text)) { console.log(`FAIL ${dir}/${name}: ${text.slice(0, 90)}`); failed += 1; }
        else console.log(`ok   ${dir}/${name}`);
      } catch (e) {
        // A tool that refuses its own missing arguments is validating correctly, not failing.
        if (/ToolArgsError|missing required property|invalid arguments/i.test(String(e))) console.log(`ok-args ${dir}/${name}`);
        else { console.log(`FAIL ${dir}/${name}: threw ${String(e).slice(0, 90)}`); failed += 1; }
      }
    }
  } catch (e) { console.log(`FAIL ${dir}: load ${String(e).slice(0, 120)}`); failed += 1; }
}
console.log(`\nselftest: ${tools} tool(s) exercised, ${failed} failure(s)`);
process.exit(failed === 0 && importIssues === 0 ? 0 : 1);
