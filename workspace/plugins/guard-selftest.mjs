/**
 * guard-selftest — prove the DSH pre-execute refusals without booting DSH.
 *
 * `plugins/selftest.mjs` registers tools against a stub context, so it cannot see a
 * `tools/pre-execute` hook. This file supplies the one thing that harness lacks: a fake
 * context that captures the hook, then feeds it the three calls that must be refused and one
 * that must pass. Exit 0 only when every expectation holds, so it is a gate, not a report.
 */
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const BASE = dirname(fileURLToPath(import.meta.url));
const ROOT = dirname(BASE);

const mod = await import(join(BASE, "dsh-audit-guard", "index.js"));
const tools = new Map();
let hook = null;
const ctx = {
  tools: { register: (tool) => { const name = tool?.name ?? tool?.definition?.name; if (name) tools.set(name, tool); } },
  on: (event, handler) => { if (event === "tools/pre-execute") hook = handler; },
};

await mod.apply(ctx, { root: ROOT, python: process.env.DSH_PYTHON ?? "python3" });

if (!hook) {
  console.log("FAIL: the plugin registered no tools/pre-execute hook");
  process.exit(1);
}

const allow = async () => ({ kind: "allow" });
const cases = [
  { name: "write", arguments: { path: "targets/ember/src/Vault.sol" }, expect: "hard-rules:6" },
  { name: "edit", arguments: { file: join(ROOT, "targets/x.sol") }, expect: "hard-rules:6" },
  { name: "bash", arguments: { command: "sqlite3 solodit.db 'select 1'" }, expect: "hard-rules:3" },
  { name: "bash", arguments: { command: "git push origin main" }, expect: "hard-rules:7" },
  { name: "bash", arguments: { command: "gh pr create --fill" }, expect: "hard-rules:7" },
  { name: "bash", arguments: { command: "python3 scripts/relation.py --help" }, expect: "env-mediation" },
  { name: "bash", arguments: { command: "python3 scripts/relation.py --help | head -3" }, expect: null },
  { name: "write", arguments: { path: ".state/notes.md" }, expect: null },
  { name: "grep", arguments: { path: "targets/1inch/limit-order-protocol", pattern: "rescueFunds" }, expect: "map-first" },
  { name: "search", arguments: { query: "rescueFunds" }, expect: "map-first" },
];

let failures = 0;
for (const test of cases) {
  const decision = await hook({ name: test.name, arguments: test.arguments }, allow);
  const kind = decision?.kind ?? "none";
  const rule = test.expect;
  const ok = rule ? kind === "deny" && String(decision.reason ?? "").includes(rule) : kind !== "deny";
  if (!ok) {
    failures += 1;
    console.log(`FAIL ${test.name} ${JSON.stringify(test.arguments).slice(0, 60)} → ${kind} ${decision?.reason ?? ""}`);
  } else {
    console.log(`ok   ${test.name} ${rule ? `denied ${rule}` : "allowed"}`);
  }
}

process.env.DSH_ALLOW_GREP = "1";
const override = await hook({ name: "grep", arguments: { pattern: "rescueFunds" } }, allow);
delete process.env.DSH_ALLOW_GREP;
if ((override?.kind ?? "none") === "deny") {
  console.log(`FAIL grep DSH_ALLOW_GREP=1 → ${override?.kind} ${override?.reason ?? ""}`);
  failures += 1;
} else {
  console.log("ok   grep allowed under DSH_ALLOW_GREP=1");
}

const status = tools.get("guard_status");
if (!status) {
  console.log("FAIL: guard_status was not registered");
  failures += 1;
} else {
  const out = typeof status.execute === "function" ? await status.execute({}) : "(no execute)";
  const text = typeof out === "string" ? out : out?.content ?? JSON.stringify(out);
  console.log("guard_status:", text.replace(/\n/g, " | "));
  if (!/hard-rules:6\t[1-9]/.test(text)) {
    console.log("FAIL: guard_status does not show a non-zero counter for hard-rules:6");
    failures += 1;
  }
}

console.log(failures === 0 ? `selftest ok: ${cases.length} hook cases + guard_status` : `selftest failed: ${failures}`);
process.exit(failures === 0 ? 0 : 1);
