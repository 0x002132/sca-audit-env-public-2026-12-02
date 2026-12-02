/**
 * dsh-skill-author — the meta layer: author a skill against the contract its lints enforce.
 *
 * Why this exists: the workspace could generate 34 crit-* skills and hand-write others,
 * but the authoring rules lived in three lints with two incompatible contracts, so a new
 * skill was written first and discovered non-conforming afterwards. These three tools move
 * that knowledge in front of the write, and encode the two rules that decide whether a row
 * is a finding at all:
 *
 *   - a row must break an invariant (asset + actor + a must/cannot statement), and
 *   - a harm that is only a revert, a failed assert or a blocked sequence is a
 *     precondition, not a finding (AGENTS.md rule 23).
 *
 *   skill_scaffold        write SKILL.md in contract order + INVARIANTS.tsv
 *   skill_invariant_check validate invariant rows and refuse precondition harms
 *   skill_gate            run every skill lint and return one verdict
 */
import { existsSync, readFileSync, writeFileSync, mkdirSync, readdirSync } from "node:fs";
import { join, resolve, basename } from "node:path";
import { spawnSync } from "node:child_process";
import z from "@deepseek-ai/schemastery";
import { defineTool } from "@deepseek-ai/dsh-tools";

export const name = "skill-author";
export const inject = ["tools"];
export const Config = z.object({
    root: z.string().default("/root/SMART_CONTRACT_AUDIT"),
    python: z.string().default("/usr/bin/python3"),
});

/** The authoring contract, in the order skill_contract_lint.py checks. */
const SECTIONS = [
    "When this fires",
    "Mechanism",
    "Procedure",
    "Detection in a new repo",
    "Proof",
    "Refusals",
    "Sources",
];
const INVARIANT_VERB = /\b(must|cannot|can not|never|only|equal|monoton|no .* may)\b/i;
const PRECONDITION_ONLY = /^(revert|reverts|reverting|fails|failing|blocked|rejected|errors?)\b/i;
const MAX_TEXT = 24_000;
const text = (v) => (typeof v === "string" ? v : JSON.stringify(v, null, 2));
const cap = (s) => {
    const v = text(s);
    return v.length > MAX_TEXT ? `${v.slice(0, MAX_TEXT)}\n...[truncated]` : v;
};

/**
 * Skills this workspace authors: a `status:` of draft|proven|recipe|reference.
 * Generator-owned skills (critical-corpus, generated) quote corpus row titles, and
 * imported skills (no status) are pinned upstream; hedging in either is not a defect
 * in text this workspace wrote, so a tree-wide hedge run must not include them.
 */
function skillFiles(root) {
    const dir = join(root, ".dsh", "skills");
    if (!existsSync(dir)) return [];
    const authored = new Set(["draft", "proven", "recipe", "reference"]);
    return readdirSync(dir, { withFileTypes: true })
        .filter((e) => e.isDirectory())
        .map((e) => join(dir, e.name, "SKILL.md"))
        .filter((f) => {
            if (!existsSync(f)) return false;
            const m = /^status:\s*(\S+)/m.exec(readFileSync(f, "utf8"));
            return m !== null && authored.has(m[1]);
        });
}

const rootOf = (config) => process.env.DSH_AUDIT_ROOT ?? config?.root ?? "/root/SMART_CONTRACT_AUDIT";
const pythonOf = (config) => process.env.DSH_PYTHON ?? config?.python ?? "/usr/bin/python3";

function skillDir(root, wanted) {
    const raw = String(wanted ?? "").trim();
    if (raw.includes("/")) {
        const dir = resolve(root, raw);
        return existsSync(join(dir, "SKILL.md")) ? dir : null;
    }
    const dir = join(root, ".dsh", "skills", raw);
    return existsSync(join(dir, "SKILL.md")) ? dir : null;
}

function frontmatter(file) {
    const body = readFileSync(file, "utf8");
    const m = /^---\r?\n([\s\S]*?)\r?\n---/.exec(body);
    const fields = {};
    if (m) {
        for (const line of m[1].split(/\r?\n/)) {
            const at = line.indexOf(":");
            if (at > 0 && !/^\s/.test(line)) fields[line.slice(0, at).trim()] = line.slice(at + 1).trim();
        }
    }
    return { body, fields };
}

/** Rows of INVARIANTS.tsv, or the Mechanism table of SKILL.md when the file is absent. */
function invariantRows(dir) {
    const file = join(dir, "INVARIANTS.tsv");
    if (existsSync(file)) {
        const lines = readFileSync(file, "utf8").split(/\r?\n/).filter(Boolean);
        const header = (lines[0] ?? "").split("\t");
        return {
            source: file,
            header,
            rows: lines.slice(1).map((l) => {
                const cells = l.split("\t");
                return Object.fromEntries(header.map((k, i) => [k, cells[i] ?? ""]));
            }),
        };
    }
    const { body } = frontmatter(join(dir, "SKILL.md"));
    const block = /##\s+Mechanism\s*([\s\S]*?)(?=\n##\s|$)/.exec(body);
    if (!block) return { source: null, header: [], rows: [] };
    const rows = block[1]
        .split(/\r?\n/)
        .filter((l) => l.trim().startsWith("|") && !/^\|\s*-/.test(l))
        .slice(1)
        .map((l) => {
            const cells = l.split("|").slice(1, -1).map((c) => c.trim());
            return { id: cells[0] ?? "", invariant: cells[1] ?? "", why_false: cells[2] ?? "" };
        });
    return { source: "SKILL.md#Mechanism", header: ["id", "invariant", "why_false"], rows };
}

function checkInvariants(dir) {
    const problems = [];
    const { source, rows } = invariantRows(dir);
    const label = basename(dir);
    if (!source) return { problems: [`${label}: no INVARIANTS.tsv and no ## Mechanism table`], count: 0 };
    if (rows.length === 0) problems.push(`${label}: ${source} has no rows`);
    for (const [i, row] of rows.entries()) {
        const id = row.invariant_id ?? row.id ?? `row${i + 1}`;
        const statement = `${row.invariant ?? ""} ${row.breaks_when ?? ""} ${row.why_false ?? ""}`.trim();
        const asset = row.asset ?? "";
        const actor = row.actor ?? "";
        if (!statement) problems.push(`${label}/${id}: empty invariant statement`);
        if (source.endsWith(".tsv") && !asset) problems.push(`${label}/${id}: no asset`);
        if (source.endsWith(".tsv") && !actor) problems.push(`${label}/${id}: no actor`);
        if (statement && !INVARIANT_VERB.test(statement)) {
            problems.push(`${label}/${id}: statement is not an invariant (no must/cannot/never/only)`);
        }
        const harm = String(row.harm ?? row.breaks_when ?? "");
        if (harm && PRECONDITION_ONLY.test(harm.trim())) {
            problems.push(`${label}/${id}: harm "${harm.trim().slice(0, 40)}" is a precondition, not a finding`);
        }
        if (harm && /^(revert|fails|blocked)$/i.test(harm.trim())) {
            problems.push(`${label}/${id}: revert-only impact is refused by rule 23`);
        }
    }
    return { problems, count: rows.length, source };
}

export async function apply(ctxEnv, config) {
    const add = (tool) => ctxEnv.tools.register(defineTool(tool));
    const root = () => rootOf(config);
    const python = () => pythonOf(config);

    add({
        name: "skill_scaffold",
        description:
            "Write a new audit skill in the authoring contract's order, plus an INVARIANTS.tsv header, so the write is conforming before any lint runs. Refuses an existing directory unless force is set. Use at the start of skill-creator work in this workspace instead of hand-writing frontmatter and section names.",
        parameters: {
            name: { type: "string", required: true, description: "Skill directory and frontmatter name, lower-kebab-case." },
            language: { type: "string", description: "solidity | rust-anchor | move | any (default any)." },
            area: { type: "string", description: "Lane: vault, dex, lending, auth, governance, oracle, bridge, any (default any)." },
            sources: { type: "string", description: "Comma-separated finding ids or docs; at least two are required by the lint." },
            title: { type: "string", description: "Human title; defaults to the name." },
            force: { type: "boolean", description: "Overwrite an existing skill directory." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const name = String(args?.name ?? "").trim();
            if (!/^[a-z0-9][a-z0-9._-]{2,40}$/.test(name)) return `skill_scaffold: bad name ${JSON.stringify(name)}`;
            const dir = join(root(), ".dsh", "skills", name);
            if (existsSync(dir) && !args?.force) return `skill_scaffold: ${dir} exists (pass force to overwrite)`;
            const sources = String(args?.sources ?? "")
                .split(",")
                .map((s) => s.trim())
                .filter(Boolean);
            if (sources.length < 2) {
                return "skill_scaffold: sources needs at least two entries (a single report is a case, not a mechanism)";
            }
            const language = String(args?.language ?? "any");
            const area = String(args?.area ?? "any");
            const title = String(args?.title ?? name);
            const fm = [
                "---",
                `name: ${name}`,
                `description: 'Use when auditing ${language === "any" ? "any language" : language} ${area} code for ${title.toLowerCase()}: state the invariant, the actor who can break it, and the asset at risk. Triggers: "${name}".'`,
                `language: ${language}`,
                `area: ${area}`,
                "status: draft",
                `sources: [${sources.join(", ")}]`,
                "---",
                "",
                `# ${title}`,
                "",
                "One sentence: the belief the code holds that the EVM does not guarantee.",
                "",
            ];
            for (const section of SECTIONS) {
                fm.push(`## ${section}`, "", `- (${section}: fill in with file:line, not prose)`, "");
            }
            fm.push("## Directive", "", "No menu. No permission loop. No deferral sentence. One action per reply, and the", "reply ends on a tool call. A hard stop is not a choice: when a gate fails, write", "`stop: <gate> exit=<code>` and repair the cause.", "");
            mkdirSync(dir, { recursive: true });
            writeFileSync(join(dir, "SKILL.md"), fm.join("\n"), "utf8");
            writeFileSync(
                join(dir, "INVARIANTS.tsv"),
                "invariant_id\tasset\tactor\tinvariant\tbreaks_when\tharm\tproof\n",
                "utf8",
            );
            return cap(
                [
                    `skill_scaffold: wrote ${join(dir, "SKILL.md")}`,
                    `skill_scaffold: wrote ${join(dir, "INVARIANTS.tsv")} (header only: fill one row per invariant)`,
                    "",
                    "next: python3 scripts/skill_contract_lint.py .dsh/skills/" + name + "/SKILL.md",
                    "then: skill_invariant_check and skill_gate",
                ].join("\n"),
            );
        },
    });

    add({
        name: "skill_invariant_check",
        description:
            "Validate a skill's invariant rows: each names an asset, an actor and a must/cannot statement, and a harm that is only a revert, a failed assert or a blocked sequence is refused as a precondition (AGENTS.md rule 23). Reads INVARIANTS.tsv when present, otherwise the ## Mechanism table.",
        parameters: {
            name: { type: "string", required: true, description: "Skill name or directory." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const dir = skillDir(root(), args?.name);
            if (!dir) return `skill_invariant_check: no such skill ${args?.name}`;
            const { problems, count, source } = checkInvariants(dir);
            if (problems.length === 0) {
                return `skill_invariant_check: ok — ${basename(dir)} has ${count} invariant row(s) from ${source}`;
            }
            return cap(
                [`skill_invariant_check: ${basename(dir)} — ${problems.length} problem(s)`, "", ...problems.map((p) => `- ${p}`), "", "VERDICT: not invariant-clean"].join("\n"),
            );
        },
    });

    add({
        name: "skill_gate",
        description:
            "Run every skill lint in one verdict: hedge_lint, directive_lint, skill_frontmatter --check and skill_contract_lint, each with its exit code. Use after writing or editing any skill, so a non-conforming write is caught before it is claimed as done.",
        parameters: {
            path: { type: "string", description: "One skill file to lint; omit to lint the whole .dsh/skills tree." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const target = String(args?.path ?? "").trim();
            const base = root();
            const runs = [
                // hedge_lint needs at least one path, and the tree-wide run must scope to
                // SKILL.md files: a skill's references/ doc may quote any word, and flagging
                // it is a false positive on a document that makes no claim.
                ["hedge_lint.py", target ? [target] : skillFiles(root())],
                ["directive_lint.py", target ? [target] : skillFiles(root())],
                ["skill_frontmatter.py", ["--check"]],
                ["skill_contract_lint.py", target ? [target] : []],
            ];
            const lines = [`skill_gate: root=${base} targets=${target || ".dsh/skills"}`];
            const only = target ? basename(target.endsWith("SKILL.md") ? join(target, "..") : target) : null;
            let failed = 0;
            for (const [script, argv] of runs) {
                const r = spawnSync(python(), [join(base, "scripts", script), ...argv], {
                    cwd: base,
                    encoding: "utf8",
                    timeout: 180_000,
                });
                const out = (r.stdout ?? "").split(/\r?\n/);
                // skill_contract_lint walks the whole tree even when given one path, so a
                // single-skill run is judged on the lines that name that skill.
                const relevant = only ? out.filter((l) => l.includes(only)) : out;
                const bad = only ? relevant.some((l) => l.trim().startsWith("FAIL")) : r.status !== 0;
                const tail = (relevant.length ? relevant : out)
                    .map((l) => l.trim())
                    .filter((l) => l && !l.startsWith("{"))
                    .slice(-2)
                    .join(" | ");
                lines.push(`${bad ? "FAIL" : "PASS"} ${script} exit=${r.status} :: ${tail.slice(0, 160)}`);
                if (bad) failed += 1;
            }
            lines.push("", failed === 0 ? "VERDICT: all skill lints pass" : `VERDICT: ${failed} lint(s) failing`);
            return cap(lines.join("\n"));
        },
    });
}
