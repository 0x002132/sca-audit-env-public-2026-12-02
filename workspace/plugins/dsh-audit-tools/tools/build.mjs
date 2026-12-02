/**
 * build.mjs — regenerate lib/index.js from the OpenCode harness-v2 plugin.
 *
 * The nine audit tools are the part of harness-v2 that dsh does not ship, so
 * they are lifted verbatim from `.dsh/plugins/harness-v2/index.ts` and
 * re-registered on dsh's `@deepseek-ai/dsh-tools` registry. Nothing is rewritten
 * by hand except the adapter (`toParameters`, `adapt`) and the `apply` harness,
 * which live in `tools/harness.js`.
 *
 * The tool bodies are TypeScript, so the build strips the annotations with the
 * TypeScript compiler from the audit workspace's own node_modules.
 *
 *   node tools/build.mjs [--check]
 *
 * --check exits 1 when lib/index.js would change, so the port stays verifiable
 * after every edit of the source plugin.
 */
import { readFileSync, writeFileSync, mkdirSync, existsSync } from "node:fs"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"
import { execFileSync } from "node:child_process"

const here = dirname(fileURLToPath(import.meta.url))
const root = join(here, "..")
const SRC = process.env.HARNESS_V2_SOURCE ?? "/root/SMART_CONTRACT_AUDIT/.dsh/plugins/harness-v2/index.ts"
const TSC = process.env.TSC ?? "/root/SMART_CONTRACT_AUDIT/node_modules/.bin/tsc"
const OUT = join(root, "lib", "index.js")

/* The OpenCode harness-v2 plugin is retired and `lib/index.js` is the source of
   truth. `--check` then verifies the shipped port instead of diffing against a
   source that is gone, and a build attempt says so rather than failing on ENOENT. */
const RETIRED = ["loop_step", "audit_state", "knowledge_forge", "fixture_scaffold", "sight_pack",
  "run_check", "poc_lint", "research_grow", "lead_review"]
if (!existsSync(SRC) || !existsSync(TSC)) {
  const check = process.argv.includes("--check")
  const lib = existsSync(OUT) ? readFileSync(OUT, "utf8") : ""
  const missing = RETIRED.filter((name) => !new RegExp(`"${name}"`).test(lib))
  const imports = [...lib.matchAll(/^import .* from "([^"]+)"/gm)].map((m) => m[1])
  const badImports = imports.filter((p) => p.startsWith("/") || p.includes("harness-v2"))
  if (!check) {
    console.error(`upstream retired: ${SRC} and ${TSC} are not part of the DSH runtime.`)
    console.error(`lib/index.js is the source of truth (${lib.length} bytes); edit it, then run --check.`)
    process.exit(2)
  }
  if (missing.length || badImports.length) {
    console.error(`FAIL lib/index.js missing tool(s): ${missing.join(", ") || "none"}`)
    console.error(`FAIL lib/index.js imports a retired path: ${badImports.join(", ") || "none"}`)
    process.exit(1)
  }
  console.log(`OK shipped port: ${RETIRED.length}/${RETIRED.length} tools present, ${imports.length} import(s), ${lib.length} bytes, no retired path`)
  process.exit(0)
}

/* harness-v2 tools dsh already ships natively, so an upgrade of index.ts that
   keeps them is expected and not a porting decision. */
const DSH_NATIVE = [
  "team_spawn", "team_send", "team_list", "team_wait", "team_interrupt", "team_remove",
  "team_task_create", "team_task_list", "team_task_get", "team_task_update",
  "session_search", "session_read", "session_trace",
  "ralph",
  "terminal_open", "terminal_send", "terminal_read", "terminal_list", "terminal_close",
]

/* The nine tools harness-v2 has and dsh does not: the port set. */
const WANTED = [
  "loop_step",
  "audit_state",
  "knowledge_forge",
  "fixture_scaffold",
  "sight_pack",
  "run_check",
  "poc_lint",
  "research_grow",
  "lead_review",
]

/* Helper block: runFromFile .. lastPromise. Bounded by the source's own markers
   so a line-number shift in index.ts cannot silently move it. */
const HELPERS_FROM = "    const runFromFile = (): string | null => {"
const HELPERS_TO = "    const seen = new Map<string, number>()"

const lines = readFileSync(SRC, "utf8").split("\n")

/** Locate every `await add({ name: "..." })` block and return its line span. */
function toolBlocks() {
  const starts = []
  for (let i = 0; i < lines.length; i++) {
    if (lines[i].trim() !== "await add({") continue
    const name = (lines[i + 1] ?? "").match(/name:\s*"([^"]+)"/)
    if (name) starts.push({ name: name[1], start: i + 1 })
  }
  return starts.map((entry, index) => ({
    name: entry.name,
    start: entry.start,
    end: (starts[index + 1]?.start ?? lines.length + 1) - 1,
  }))
}

function helperSpan() {
  const from = lines.findIndex((line) => line === HELPERS_FROM)
  const to = lines.findIndex((line) => line === HELPERS_TO)
  if (from < 0 || to < 0 || to <= from) throw new Error(`helper markers missing in ${SRC}`)
  return { start: from + 1, end: to - 1 }
}

const blocks = toolBlocks()
const missing = WANTED.filter((name) => !blocks.some((block) => block.name === name))
if (missing.length) throw new Error(`tools not found in ${SRC}: ${missing.join(", ")}`)
const unclassified = blocks.filter((block) => !WANTED.includes(block.name) && !DSH_NATIVE.includes(block.name))
if (unclassified.length) {
  throw new Error(
    `harness-v2 declares ${unclassified.length} tool(s) this port has not classified:\n` +
      unclassified.map((block) => `  ${block.name} (${block.start}-${block.end})`).join("\n") +
      `\nDecide for each whether dsh already ships it (add to DSH_NATIVE) or port it (add to WANTED).`,
  )
}
const exported = blocks.filter((block) => WANTED.includes(block.name))
const native = blocks.filter((block) => DSH_NATIVE.includes(block.name))

const helpers = helperSpan()
const span = (a, b) => lines.slice(a - 1, b)

const head = `/**
 * dsh-audit-tools — the nine harness-v2 audit tools on the DeepSeek Harness.
 *
 * GENERATED by tools/build.mjs from ${SRC}. Do not edit by hand: run the builder.
 * The tool bodies are the harness-v2 bodies, unchanged; only the registration,
 * the parameters DSL and the base directory differ.
 */`

const preamble = readFileSync(join(root, "tools", "harness.js"), "utf8")
const body = [
  ...span(helpers.start, helpers.end),
  ...exported.flatMap((block) => span(block.start, block.end)),
]
  .join("\n")
  .replaceAll("ctx.location?.directory ?? process.cwd()", "baseDir()")

const source = `${head}\n${preamble}\n${body}\n}\n`

const scratch = join(root, ".build")
mkdirSync(scratch, { recursive: true })
const tsFile = join(scratch, "index.ts")
writeFileSync(tsFile, source)

execFileSync(TSC, [
  "--noCheck",
  "--target", "es2022",
  "--module", "esnext",
  "--moduleResolution", "bundler",
  "--outDir", scratch,
  tsFile,
], { stdio: ["ignore", "ignore", "inherit"] })

const file = readFileSync(join(scratch, "index.js"), "utf8")
mkdirSync(dirname(OUT), { recursive: true })
const previous = (() => { try { return readFileSync(OUT, "utf8") } catch { return null } })()

if (process.argv.includes("--check")) {
  if (previous === file) { console.log(`unchanged: ${OUT}`); process.exit(0) }
  console.error(`stale: ${OUT} differs from ${SRC}; run: node tools/build.mjs`)
  process.exit(1)
}
writeFileSync(OUT, file)
console.log(`wrote ${OUT} (${file.split("\n").length} lines) from ${SRC}`)
console.log(`ported:  ${exported.map((block) => block.name).join(", ")}`)
console.log(`native:  ${native.map((block) => block.name).join(", ")}`)
