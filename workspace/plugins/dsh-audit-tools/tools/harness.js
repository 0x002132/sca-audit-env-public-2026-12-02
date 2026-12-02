/**
 * harness.js — the adapter that lets the harness-v2 tool bodies run unchanged
 * on the DeepSeek Harness.
 *
 * Only three things are dsh-specific:
 *   - `parameters` is dsh's DSL (a per-property map with `required: true`),
 *     while harness-v2 declared an OpenCode JSON Schema (`properties` + a
 *     `required` array). `toParameters` converts one into the other.
 *   - every harness-v2 body returns `ok(...)` / `fail(...)`, i.e. a string in
 *     `{ content }`; dsh tools return a declared value and render it, so the
 *     adapter unwraps it to text.
 *   - `baseDir()` replaces `ctx.location?.directory ?? process.cwd()`: dsh boots
 *     from its own directory, so the audit root is configured, not inferred.
 */
import { createRequire } from "node:module"
import z from "@deepseek-ai/schemastery"
import { defineTool } from "@deepseek-ai/dsh-tools"

export const name = "audit-tools"
export const inject = ["tools"]
export const Config = z.object({
  root: z.string().default("/root/SMART_CONTRACT_AUDIT"),
})

const MAX_TEXT = 24_000

function unwrap(value) {
  if (value && typeof value === "object" && "data" in value) return value.data
  return value
}

function ok(value, max = MAX_TEXT) {
  const text = typeof value === "string" ? value : JSON.stringify(value, null, 2)
  return { content: text.length > max ? text.slice(0, max) + "\n...[truncated]" : text }
}

function fail(message) {
  return { content: `ERROR: ${message}` }
}

function now() {
  return Date.now()
}

/** OpenCode JSON Schema -> dsh parameters DSL, property by property. */
function toParameters(input) {
  const properties = input?.properties ?? {}
  const required = new Set(input?.required ?? [])
  const out = {}
  for (const [key, spec] of Object.entries(properties)) {
    const entry = { ...spec }
    if (required.has(key)) entry.required = true
    out[key] = entry
  }
  return out
}

/** One harness-v2 tool definition -> one dsh ToolDefinition. */
function adapt(tool) {
  return {
    name: tool.name,
    description: tool.description,
    parameters: toParameters(tool.input),
    output: {
      schema: { type: "string" },
      render: (_args, value) => [{ type: "text", text: typeof value === "string" ? value : JSON.stringify(value) }],
    },
    async execute(args, exec) {
      const result = await tool.execute(args ?? {}, { sessionID: exec?.agent?.session?.id, agent: exec?.agent, signal: exec?.signal })
      if (result && typeof result === "object" && typeof result.content === "string") return result.content
      return typeof result === "string" ? result : JSON.stringify(result, null, 2)
    },
  }
}

export async function apply(ctxEnv, config) {
  const require = createRequire(import.meta.url)
  const baseDir = () => process.env.DSH_AUDIT_ROOT ?? config?.root ?? "/root/SMART_CONTRACT_AUDIT"
  const ctx = {}
  const add = (tool) => ctxEnv.tools.register(defineTool(adapt(tool)))
