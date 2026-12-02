/**
 * dsh-directive — the two doors the operator asked for and only ever got as shell scripts.
 *
 * The operator asked for a plugin that reads their own untidy sentences instead of
 * treating them as prose (directive_normalize), and for the question of why an audit
 * glances at a mechanism instead of thinking about it (line_attention). Both exist as
 * scripts under scripts/ and both are named in AGENTS.md; what was missing is a tool
 * the agent can call at the moment the operator speaks, without reaching for bash.
 *
 * One implementation only: each tool runs the reference script and returns its exit
 * code verbatim, so the plugin can never disagree with the gate it wraps.
 *
 *   directive_normalize  one sentence -> clauses, intents, constraints, contradictions
 *   line_attention       one run -> mechanisms with no row, rows with no scenario
 */
import { spawnSync } from "node:child_process";
import { join } from "node:path";
import z from "@deepseek-ai/schemastery";
import { defineTool } from "@deepseek-ai/dsh-tools";

export const name = "directive";
export const inject = ["tools"];
export const Config = z.object({
    root: z.string().default("/root/SMART_CONTRACT_AUDIT"),
    python: z.string().default("/usr/bin/python3"),
});

const MAX_TEXT = 24_000;
const cap = (s) => (String(s).length > MAX_TEXT ? String(s).slice(0, MAX_TEXT) + "\n...[truncated]" : String(s));
const rootOf = (c) => process.env.DSH_AUDIT_ROOT ?? c?.root ?? "/root/SMART_CONTRACT_AUDIT";
const pythonOf = (c) => process.env.DSH_PYTHON ?? c?.python ?? "/usr/bin/python3";

function run(base, python, script, argv) {
    const r = spawnSync(python, [join(base, "scripts", script), ...argv], {
        cwd: base,
        encoding: "utf8",
        timeout: 60_000,
    });
    return { out: `${r.stdout ?? ""}${r.stderr ?? ""}`, code: r.status ?? 1 };
}

export async function apply(ctxEnv, config) {
    const add = (tool) => ctxEnv.tools.register(defineTool(tool));

    add({
        name: "directive_normalize",
        description:
            "At the start of any round where the operator speaks: read the untidy sentence as a task contract instead of prose. It splits the sentence into clauses, labels the intents (hunt, mapping, tooling, process, terms, verify, report, coverage), extracts the constraints (focus languages, exclusions, solo or team) and names every contradiction. Exits 2 when no intent is recognisable and 3 when the constraints contradict. Refuses to read an untidy sentence as prose.",
        parameters: {
            text: { type: "string", description: "The operator's sentence, verbatim." },
            json: { type: "boolean", description: "Return the machine-readable contract only." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: String(v) }] },
        execute: async (args) => {
            const base = rootOf(config);
            const python = pythonOf(config);
            if (!args?.text) return "directive_normalize: text is required (the operator sentence, verbatim)";
            const argv = ["--text", String(args.text)];
            if (args?.json) argv.push("--json");
            const r = run(base, python, "directive_normalize.py", argv);
            return cap(`directive_normalize: exit=${r.code}\n${r.out}`);
        },
    });

    add({
        name: "line_attention",
        description:
            "Before a close and whenever a claim feels thin: the mechanisms from config/defi-mechanisms.tsv that no row names, the rows that cite a guard but carry no scenario, test or unknown:, and the mapped functions no row names. Exits 0 only when every mechanism is dispositioned (a row names it, or MECHANISMS.tsv marks it attended or not-applicable) and every row carries a scenario or structural=1. A row that was only glanced at is named here instead of hidden in a coverage ratio.",
        parameters: {
            run: { type: "string", description: "Run directory under audits/, e.g. audits/relay-20261115." },
            limit: { type: "number", description: "Max rows per list (default 10)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: String(v) }] },
        execute: async (args) => {
            const base = rootOf(config);
            const python = pythonOf(config);
            const raw = String(args?.run ?? "").trim();
            if (!raw) return "line_attention: run is required (a directory under audits/)";
            const runDir = raw.startsWith("/") ? raw : (raw.startsWith("audits/") ? raw : join("audits", raw));
            const argv = ["--run", runDir];
            if (args?.limit) argv.push("--limit", String(args.limit));
            const r = run(base, python, "line_attention.py", argv);
            return cap(`line_attention: exit=${r.code}\n${r.out}`);
        },
    });
}
