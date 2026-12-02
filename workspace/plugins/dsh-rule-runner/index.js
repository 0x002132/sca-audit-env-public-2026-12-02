/**
 * dsh-rule-runner — one governed surface over every scripts/*.py.
 *
 * The workspace enforces its rules with commands, not sentences: 120 scripts in
 * scripts/, 7 of them exposing --check, 28 named by AGENTS.md. Before this plugin
 * each one was reachable only by writing a bash line, which is why "the rule
 * exists" and "the rule ran" drifted apart.
 *
 *   rule_list   script inventory: --check support, size, the rule text naming it
 *   rule_map    write docs/scripts-to-rules.md and report the unmapped scripts
 *   rule_run    run one allowlisted script; exit code, stdout tail, stderr tail
 *
 * Runnable paths are resolved through realpath and must stay inside
 * <root>/scripts or <root>/audits, so neither ".." nor a symlink escapes.
 */
import { readdirSync, readFileSync, writeFileSync, existsSync, statSync, realpathSync } from "node:fs";
import { join, resolve, basename, relative } from "node:path";
import { spawnSync } from "node:child_process";
import z from "@deepseek-ai/schemastery";
import { defineTool } from "@deepseek-ai/dsh-tools";

export const name = "rule-runner";
export const inject = ["tools"];
export const Config = z.object({
    root: z.string().default("/root/SMART_CONTRACT_AUDIT"),
    python: z.string().default("/usr/bin/python3"),
    timeoutMs: z.number().default(300_000),
});

const MAX_TEXT = 24_000;
const RULE_SOURCES = ["AGENTS.md", "docs/audit-loop-v3.md", "docs/gates-are-filters.md", "docs/critical-to-skills.md"];
const text = (v) => (typeof v === "string" ? v : JSON.stringify(v, null, 2));
const cap = (s) => {
    const v = text(s);
    return v.length > MAX_TEXT ? `${v.slice(0, MAX_TEXT)}\n...[truncated]` : v;
};

function rootOf(config) {
    return process.env.DSH_AUDIT_ROOT ?? config?.root ?? "/root/SMART_CONTRACT_AUDIT";
}

/** Rule sentences that name a script, keyed by script basename. */
function ruleIndex(root) {
    const index = new Map();
    for (const rel of RULE_SOURCES) {
        const path = join(root, rel);
        if (!existsSync(path)) continue;
        let section = rel;
        const lines = readFileSync(path, "utf8").split(/\r?\n/);
        for (const line of lines) {
            const heading = /^#{1,4}\s+(.*)$/.exec(line);
            if (heading) section = heading[1].trim();
            const rule = /\b(?:rule\s+)?(\d{1,2})\.\s/.exec(line);
            for (const m of line.matchAll(/scripts\/([A-Za-z0-9_]+\.py)/g)) {
                const key = m[1];
                const entry = index.get(key) ?? { refs: [] };
                entry.refs.push({
                    file: rel,
                    section,
                    rule: rule ? Number(rule[1]) : null,
                    line: line.trim().slice(0, 160),
                });
                index.set(key, entry);
            }
        }
    }
    return index;
}

function scriptInventory(root) {
    const dir = join(root, "scripts");
    if (!existsSync(dir)) return [];
    return readdirSync(dir)
        .filter((n) => n.endsWith(".py"))
        .map((n) => {
            const path = join(dir, n);
            const body = readFileSync(path, "utf8");
            const line = body.split(/\r?\n/).find((l) => /^\s*(?:#!|"""|''')/.test(l)) ?? "";
            const doc = /"""(.*?)"""/s.exec(body);
            return {
                name: n,
                path,
                bytes: statSync(path).size,
                hasCheck: /add_argument\(\s*"--check"/.test(body),
                summary: (doc ? doc[1] : line).replace(/\s+/g, " ").trim().slice(0, 150),
            };
        })
        .sort((a, b) => a.name.localeCompare(b.name));
}

/** Resolve an allowlisted script, refusing anything outside scripts/ or audits/. */
function resolveScript(root, wanted) {
    const raw = String(wanted ?? "").trim();
    if (!raw) return { error: "script is required (a scripts/*.py basename or a path under scripts/ or audits/)" };
    const candidates = raw.includes("/")
        ? [resolve(root, raw), resolve(raw)]
        : [join(root, "scripts", raw), join(root, "scripts", `${raw}.py`)];
    for (const candidate of candidates) {
        if (!existsSync(candidate)) continue;
        let real;
        try {
            real = realpathSync(candidate);
        } catch {
            continue;
        }
        const allowed = ["scripts", "audits"].some((dir) => {
            const base = realpathSync(join(root, dir));
            return real === base || real.startsWith(`${base}/`);
        });
        if (!allowed) return { error: `${relative(root, real)} is outside scripts/ and audits/; refused` };
        if (!real.endsWith(".py")) return { error: `${relative(root, real)} is not a .py script` };
        return { path: real, rel: relative(root, real) };
    }
    return { error: `no script at ${raw}` };
}

export async function apply(ctxEnv, config) {
    const add = (tool) => ctxEnv.tools.register(defineTool(tool));
    const root = () => rootOf(config);
    const python = () => process.env.DSH_PYTHON ?? config?.python ?? "/usr/bin/python3";
    const timeoutMs = () => Number(process.env.DSH_RULE_TIMEOUT_MS ?? config?.timeoutMs ?? 300_000);

    add({
        name: "rule_list",
        description:
            "Inventory every scripts/*.py in the audit workspace: whether it exposes --check (a gate rather than a report), its size, its one-line purpose, and the AGENTS.md / docs section and rule number that name it. Scripts no rule names are the unmapped set. Use before claiming a rule is enforced.",
        parameters: {
            filter: { type: "string", description: "Only scripts whose name or purpose contains this substring." },
            checks_only: { type: "boolean", description: "Only scripts that take --check." },
            limit: { type: "number", description: "Maximum rows (default 200)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const rules = ruleIndex(root());
            let rows = scriptInventory(root());
            const needle = String(args?.filter ?? "").toLowerCase();
            if (needle) {
                rows = rows.filter((r) => r.name.toLowerCase().includes(needle) || r.summary.toLowerCase().includes(needle));
            }
            if (args?.checks_only) rows = rows.filter((r) => r.hasCheck);
            const limit = Number(args?.limit ?? 200);
            const lines = [
                `root: ${root()}`,
                `scripts: ${scriptInventory(root()).length} | gates (--check): ${scriptInventory(root()).filter((r) => r.hasCheck).length}`,
                "",
                "script\tgate\tbytes\trule\trule_source\tpurpose",
            ];
            for (const row of rows.slice(0, limit)) {
                const ref = rules.get(row.name)?.refs?.[0];
                lines.push(
                    [
                        row.name,
                        row.hasCheck ? "yes" : "-",
                        row.bytes,
                        ref?.rule ?? "-",
                        ref ? `${ref.file} · ${ref.section}` : "UNMAPPED",
                        row.summary,
                    ].join("\t"),
                );
            }
            lines.push("", `shown: ${Math.min(rows.length, limit)} of ${rows.length}`);
            return cap(lines.join("\n"));
        },
    });

    add({
        name: "rule_map",
        description:
            "Write docs/scripts-to-rules.md: one row per script with its gate status and the rule text that names it, plus the scripts no rule names and the rule sentences that name a script which does not exist. This is the index that makes 'a rule is enforced' checkable instead of stated.",
        parameters: {
            write: { type: "boolean", description: "Write the file (default true); false returns the content only." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = root();
            const rules = ruleIndex(base);
            const scripts = scriptInventory(base);
            const onDisk = new Set(scripts.map((s) => s.name));
            const dangling = [...rules.keys()].filter((k) => !onDisk.has(k)).sort();
            const unmapped = scripts.filter((s) => !rules.has(s.name));
            const lines = [
                "# Scripts to rules",
                "",
                `Generated by the \`dsh-rule-runner\` plugin's \`rule_map\`. Sources: ${RULE_SOURCES.join(", ")}.`,
                "",
                `Scripts: **${scripts.length}**. Gates (take \`--check\`): **${scripts.filter((s) => s.hasCheck).length}**.`,
                `Named by a rule: **${scripts.length - unmapped.length}**. Unmapped: **${unmapped.length}**.`,
                "",
                "| script | gate | rule | source | purpose |",
                "|---|---|---|---|---|",
            ];
            for (const s of scripts) {
                const ref = rules.get(s.name)?.refs?.[0];
                const rule = ref?.rule === null || ref?.rule === undefined ? "-" : String(ref.rule);
                const where = ref ? `${ref.file} · ${ref.section}` : "**UNMAPPED**";
                lines.push(`| \`${s.name}\` | ${s.hasCheck ? "yes" : "-"} | ${rule} | ${where} | ${s.summary.replace(/\|/g, "/")} |`);
            }
            lines.push("", "## Unmapped (no rule names them)", "");
            for (const s of unmapped) lines.push(`- \`${s.name}\` — ${s.summary}`);
            lines.push("", "## Dangling (a rule names a script that does not exist)", "");
            if (dangling.length === 0) lines.push("- none");
            for (const name of dangling) {
                for (const ref of rules.get(name).refs) lines.push(`- \`${name}\` — named in ${ref.file} · ${ref.section}`);
            }
            lines.push("");
            const content = lines.join("\n");
            const target = join(base, "docs", "scripts-to-rules.md");
            if (args?.write !== false) writeFileSync(target, content, "utf8");
            return cap(
                [
                    `scripts: ${scripts.length} | gates: ${scripts.filter((s) => s.hasCheck).length} | ` +
                        `mapped: ${scripts.length - unmapped.length} | unmapped: ${unmapped.length} | dangling: ${dangling.length}`,
                    args?.write === false ? "(not written)" : `wrote ${relative(base, target)}`,
                    "",
                    content,
                ].join("\n"),
            );
        },
    });

    add({
        name: "rule_run",
        description:
            "Run one allowlisted audit script and return its exit code with the stdout and stderr tails. Parameters are passed as an argument array, so a gate such as critical_skills.py --check or map_gate.py --maps <dir> --root <repo> is one call. Only files under scripts/ and audits/ are runnable; anything else is refused before spawn.",
        parameters: {
            script: { type: "string", required: true, description: "scripts/*.py basename (with or without .py) or a path under scripts/ or audits/." },
            args: { type: "string", description: "Space-separated arguments, split shell-style; no quoting needed for simple flags." },
            timeout_ms: { type: "number", description: "Kill the script after this many milliseconds." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const found = resolveScript(root(), args?.script);
            if (found.error) return `rule_run: ${found.error}`;
            const argv = String(args?.args ?? "")
                .match(/(?:[^\s"']+|"[^"]*"|'[^']*')+/g)
                ?.map((a) => a.replace(/^["']|["']$/g, "")) ?? [];
            const started = Date.now();
            const result = spawnSync(python(), [found.path, ...argv], {
                cwd: root(),
                encoding: "utf8",
                timeout: Number(args?.timeout_ms ?? timeoutMs()),
                maxBuffer: 32 * 1024 * 1024,
                env: { ...process.env, PYTHONPATH: join(root(), "scripts") },
            });
            const seconds = ((Date.now() - started) / 1000).toFixed(1);
            const tail = (s, n = 6000) => {
                const v = (s ?? "").trim();
                return v.length > n ? `…${v.slice(-n)}` : v;
            };
            const exit = result.status === null ? `signal:${result.signal}` : String(result.status);
            return cap(
                [
                    `rule_run: ${found.rel} ${argv.join(" ")}`.trim(),
                    `exit: ${exit}   (${seconds}s)`,
                    "",
                    "## stdout",
                    tail(result.stdout) || "(empty)",
                    "",
                    "## stderr",
                    tail(result.stderr, 3000) || "(empty)",
                ].join("\n"),
            );
        },
    });

    /* rule_enforcement — which AGENTS.md rules are enforced, and which are only prose.
       The script owns the measurement; this tool refuses to let the answer be a memory. */
    add({
        name: "rule_enforcement",
        description:
            "Cross every numbered AGENTS.md rule against the surface that enforces it (a script it names, a tool that refuses the violation, or a runtime hook) and report rules / enforced / prose-only. With must set, exit 1 when any listed rule has no enforcement. Use it before claiming a rule is enforced.",
        parameters: {
            must: { type: "string", description: "Comma-separated section-scoped rule ids that must be enforced, e.g. hard-rules:6,hard-rules:3." },
            json: { type: "boolean", description: "Print the machine-readable rows." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = root();
            const argv = [join(base, "scripts", "rule_enforcement.py")];
            if (args?.must) argv.push("--must", String(args.must));
            if (args?.json === true) argv.push("--json");
            const result = spawnSync(python(), argv, { cwd: base, encoding: "utf8", timeout: 120_000 });
            const out = `${result.stdout ?? ""}${result.stderr ?? ""}`.trim();
            return cap(`exit=${result.status ?? 1}\n${out}`);
        },
    });
}
