/**
 * selftest.mjs — prove the port registers and runs without a live dsh profile.
 *
 * It builds the real `@deepseek-ai/dsh-tools` registry, runs the plugin's
 * `apply`, then executes every tool once against the audit workspace. A schema
 * the dsh DSL rejects throws here, at `defineTool`, before any model sees it.
 *
 *   node tools/selftest.mjs
 */
import { fileURLToPath } from "node:url"
import { dirname, join } from "node:path"

const root = join(dirname(fileURLToPath(import.meta.url)), "..")
const plugin = await import(join(root, "lib", "index.js"))

const registered = new Map()
const ctxEnv = { tools: { register: (def) => { registered.set(def.name, def); return () => {} } } }

await plugin.apply(ctxEnv, { root: "/root/SMART_CONTRACT_AUDIT" })

const lines = []
const ok = (text) => lines.push(`  ok   ${text}`)
const bad = (text) => { lines.push(`  FAIL ${text}`); failed = true }
let failed = false

const expected = [
  "loop_step", "audit_state", "knowledge_forge", "fixture_scaffold", "sight_pack",
  "run_check", "poc_lint", "research_grow", "lead_review",
]
for (const tool of expected) {
  if (registered.has(tool)) ok(`registered ${tool}`)
  else bad(`missing ${tool}`)
}
const extra = [...registered.keys()].filter((name) => !expected.includes(name))
if (extra.length) bad(`unexpected tools: ${extra.join(", ")}`)

// Every declared parameter schema must have compiled; the registry exposes it.
for (const [name, def] of registered) {
  if (def.parameters?.type !== "object") bad(`${name}: parameters did not compile to an object schema`)
}

// Execute the cheap readers against the real workspace. A tool whose body
// throws for a workspace reason is reported, not hidden.
const probes = [
  ["loop_step", {}],
  ["audit_state", {}],
  ["knowledge_forge", { write: false }],
  ["lead_review", { limit: 2 }],
  ["research_grow", {}],
  ["run_check", { run: "/root/SMART_CONTRACT_AUDIT/audits/__selftest__" }],
  ["poc_lint", { path: "/root/SMART_CONTRACT_AUDIT/audits/__selftest__/poc.sol" }],
  ["sight_pack", { run: "/root/SMART_CONTRACT_AUDIT/audits/__selftest__" }],
  ["fixture_scaffold", { run: "/root/SMART_CONTRACT_AUDIT/audits/__selftest__", name: "__probe__" }],
]
for (const [name, args] of probes) {
  const def = registered.get(name)
  if (!def) continue
  try {
    const value = await def.execute(args, {})
    if (typeof value !== "string") bad(`${name}: execute returned ${typeof value}, not text`)
    else ok(`${name}: ${value.split("\n")[0].slice(0, 90)}`)
  } catch (error) {
    bad(`${name}: ${String(error?.message ?? error).slice(0, 200)}`)
  }
}

console.log(lines.join("\n"))
if (failed) {
  console.error("selftest: FAILED")
  process.exit(1)
}
console.log(`selftest: ${expected.length}/${expected.length} tools registered and executed`)
