/**
 * dsh-skill-forge — read, validate and register audit skills immediately.
 *
 * The session's skill catalog is rebuilt on its own schedule, so a skill whose
 * files were just written cannot be loaded by the `skill` tool until then. These
 * four tools read the same files straight from disk, which makes the gap
 * inspectable instead of invisible:
 *
 *   skill_list   enumerate skills in the workspace roots with row counts
 *   skill_read   SKILL.md (plus optional CORPUS.tsv rows) by name
 *   skill_check  frontmatter, corpus and registry gates in one call
 *   skill_link   add or remove the registry symlink that makes a skill visible
 *
 * A skill is found by its directory name or by its frontmatter `name`, in
 * `<root>/.dsh/skills/*` and `<root>/.agents/skills/*`.
 */
import { readdirSync, readFileSync, lstatSync, symlinkSync, unlinkSync, existsSync, statSync } from "node:fs";
import { join, resolve, basename } from "node:path";
import z from "@deepseek-ai/schemastery";
import { defineTool } from "@deepseek-ai/dsh-tools";

export const name = "skill-forge";
export const inject = ["tools"];
export const Config = z.object({
    root: z.string().default("/root/SMART_CONTRACT_AUDIT"),
});

const MAX_TEXT = 24_000;
const REPORT_ROW = /^(report cli|cantina )/i;
const MIN_ROWS = 3;
const REQUIRED_FIELDS = ["name", "description", "status"];

function roots(config) {
    const root = process.env.DSH_SKILL_ROOT ?? config?.root ?? "/root/SMART_CONTRACT_AUDIT";
    return [`${root}/.dsh/skills`, `${root}/.agents/skills`].filter((p) => existsSync(p));
}

/** Registry the harness reads skill directories from. */
function registry() {
    const home = process.env.DSH_HOME ?? join(process.env.HOME ?? "/root", ".dsh");
    return join(home, "skills");
}

/** Frontmatter of a SKILL.md, as the small YAML subset the house format uses. */
function parseFrontmatter(text) {
    const m = /^---\r?\n([\s\S]*?)\r?\n---/.exec(text);
    if (!m) return { fields: {}, error: "no frontmatter block" };
    const fields = {};
    for (const line of m[1].split(/\r?\n/)) {
        if (!line.trim() || /^\s/.test(line) || line.trim().startsWith("#")) continue;
        const at = line.indexOf(":");
        if (at < 0) continue;
        const key = line.slice(0, at).trim();
        let value = line.slice(at + 1).trim();
        if (value.startsWith("[") && value.endsWith("]")) {
            value = value.slice(1, -1).split(",").map((v) => v.trim()).filter(Boolean);
        } else if (
            (value.startsWith("'") && value.endsWith("'")) ||
            (value.startsWith('"') && value.endsWith('"'))
        ) {
            value = value.slice(1, -1);
        }
        fields[key] = value;
    }
    const raw = m[1];
    const hazard = REQUIRED_FIELDS.some((key) => {
        const line = raw.split(/\r?\n/).find((l) => l.startsWith(`${key}:`));
        return line !== undefined && /: /.test(line.slice(key.length + 1)) && /: [^'"]/.test(line.slice(key.length + 1).replace(/:\s\S*$/, ""));
    });
    return { fields, error: null, descriptionUnquotedWithColon: looksUnquoted(raw, "description") };
}

/** True when a `key:` value contains ": " and is not quoted, which is invalid YAML. */
function looksUnquoted(raw, key) {
    const line = raw.split(/\r?\n/).find((l) => l.startsWith(`${key}:`));
    if (line === undefined) return false;
    const value = line.slice(key.length + 1).trim();
    if (value.startsWith("'") || value.startsWith('"') || value.startsWith("[") || value.startsWith("{")) return false;
    return value.includes(": ");
}

function corpusRows(skillDir) {
    const path = join(skillDir, "CORPUS.tsv");
    if (!existsSync(path)) return null;
    const lines = readFileSync(path, "utf8").split(/\r?\n/).filter(Boolean);
    const header = (lines[0] ?? "").split("\t");
    const rows = lines.slice(1).map((line) => {
        const cells = line.split("\t");
        const row = {};
        header.forEach((key, i) => {
            row[key] = cells[i] ?? "";
        });
        return row;
    });
    return { path, header, rows };
}

function readSkill(dir) {
    const file = join(dir, "SKILL.md");
    if (!existsSync(file)) return null;
    const text = readFileSync(file, "utf8");
    const { fields, error } = parseFrontmatter(text);
    const corpus = corpusRows(dir);
    return {
        dir,
        dirName: basename(dir),
        file,
        text,
        fields,
        frontmatterError: error,
        rows: corpus?.rows.length ?? null,
        reportRows: corpus?.rows.filter((r) => REPORT_ROW.test(r.title ?? "")).length ?? 0,
        corpusPath: corpus?.path ?? null,
    };
}

function allSkills(config) {
    // .agents/skills (installed by `npx skills`, pinned in skills-lock.json) mirrors
    // .dsh/skills (house-owned and generated), so the same frontmatter name arrives
    // twice. Report one row per name: the house copy wins, and a mirror that differs is
    // reported as a conflict instead of as two unrelated skills.
    const byName = new Map();
    for (const root of roots(config)) {
        const houseOwned = root.endsWith("/.dsh/skills");
        let entries = [];
        try {
            entries = readdirSync(root, { withFileTypes: true });
        } catch {
            continue;
        }
        for (const entry of entries) {
            if (!entry.isDirectory() && !entry.isSymbolicLink()) continue;
            const skill = readSkill(join(root, entry.name));
            if (!skill) continue;
            skill.houseOwned = houseOwned;
            const key = String(skill.fields.name ?? skill.dirName);
            const prior = byName.get(key);
            if (!prior) {
                byName.set(key, skill);
                continue;
            }
            const keeper = houseOwned && !prior.houseOwned ? skill : prior;
            const other = keeper === skill ? prior : skill;
            keeper.mirrors = [...(keeper.mirrors ?? []), other.dir];
            keeper.mirrorIdentical = keeper.text === other.text;
            byName.set(key, keeper);
        }
    }
    return [...byName.values()];
}

function findOne(config, wanted) {
    const target = String(wanted ?? "").trim();
    if (!target) return { error: "name is required" };
    const direct = resolve(target);
    if (existsSync(join(direct, "SKILL.md"))) {
        const skill = readSkill(direct);
        if (skill) return { skill };
    }
    const matches = allSkills(config).filter(
        (s) => s.dirName === target || String(s.fields.name ?? "") === target,
    );
    if (matches.length === 1) return { skill: matches[0] };
    if (matches.length > 1) return { error: `${target} is ambiguous: ${matches.map((m) => m.dir).join(", ")}` };
    return { error: `no skill named ${target} in ${roots(config).join(" or ")}` };
}

const text = (value) => (typeof value === "string" ? value : JSON.stringify(value, null, 2));
const cap = (value) => {
    const s = text(value);
    return s.length > MAX_TEXT ? `${s.slice(0, MAX_TEXT)}\n...[truncated]` : s;
};

export async function apply(ctxEnv, config) {
    const add = (tool) => ctxEnv.tools.register(defineTool(tool));

    add({
        name: "skill_list",
        description:
            "List every skill under the workspace skill roots (.dsh/skills, .agents/skills) with its frontmatter name, status, findings, CORPUS row count and registry state. Use right after writing or generating a skill, because it reads the files on disk instead of the session catalog.",
        parameters: {
            filter: { type: "string", description: "Only skills whose name or description contains this substring." },
            limit: { type: "number", description: "Maximum rows to print (default 200)." },
        },
        output: {
            schema: { type: "string" },
            render: (_a, v) => [{ type: "text", text: text(v) }],
        },
        async execute(args) {
            const skills = allSkills(config);
            const needle = String(args?.filter ?? "").toLowerCase();
            const kept = needle
                ? skills.filter(
                      (s) =>
                          s.dirName.toLowerCase().includes(needle) ||
                          String(s.fields.description ?? "").toLowerCase().includes(needle),
                  )
                : skills;
            const linked = new Set(
                existsSync(registry())
                    ? readdirSync(registry()).filter((n) => lstatSync(join(registry(), n)).isSymbolicLink())
                    : [],
            );
            const limit = Number(args?.limit ?? 200);
            const lines = [`root(s): ${roots(config).join(", ")}`, `registry: ${registry()}`, ""];
            lines.push("name\tstatus\tfindings\trows\treport\tlinked\tlanguage\tarea\tdir");
            for (const s of kept.slice(0, limit)) {
                lines.push(
                    [
                        s.fields.name ?? s.dirName,
                        s.fields.status ?? "-",
                        s.fields.findings ?? "-",
                        s.rows ?? "-",
                        s.reportRows,
                        linked.has(s.dirName) ? "yes" : "no",
                        s.fields.language ?? "-",
                        s.fields.area ?? "-",
                        s.dir,
                    ].join("\t"),
                );
            }
            lines.push("", `skills: ${kept.length}${kept.length > limit ? ` (printed ${limit})` : ""}`);
            return cap(lines.join("\n"));
        },
    });

    add({
        name: "skill_read",
        description:
            "Return a skill's SKILL.md verbatim (and optionally its first CORPUS.tsv rows) by name or directory, read straight from disk. Use to verify a skill you just wrote, or to load one the session catalog does not offer yet.",
        parameters: {
            name: { type: "string", required: true, description: "Skill directory name, frontmatter name, or absolute directory." },
            rows: { type: "number", description: "How many CORPUS.tsv rows to append (default 0)." },
        },
        output: {
            schema: { type: "string" },
            render: (_a, v) => [{ type: "text", text: text(v) }],
        },
        async execute(args) {
            const found = findOne(config, args?.name);
            if (found.error) return `skill_read: ${found.error}`;
            const s = found.skill;
            const parts = [
                `# ${s.fields.name ?? s.dirName} (${s.dir})`,
                "",
                s.text,
            ];
            const want = Number(args?.rows ?? 0);
            if (want > 0) {
                const corpus = corpusRows(s.dir);
                parts.push("", "## CORPUS.tsv", "", (corpus?.header ?? []).join("\t"));
                for (const row of (corpus?.rows ?? []).slice(0, want)) {
                    parts.push((corpus?.header ?? []).map((h) => row[h] ?? "").join("\t"));
                }
            }
            return cap(parts.join("\n"));
        },
    });

    add({
        name: "skill_check",
        description:
            "Validate skills in one call: frontmatter parses and carries name/description/status, findings matches the CORPUS.tsv row count, whole-report rows are absent from crit-* corpora, a generator-owned family is not below the three-finding floor, names are unique, and registry symlinks are neither broken nor missing. Returns one line per problem and a VERDICT.",
        parameters: {
            name: { type: "string", description: "Check one skill by name or directory; omit for every skill." },
        },
        output: {
            schema: { type: "string" },
            render: (_a, v) => [{ type: "text", text: text(v) }],
        },
        async execute(args) {
            const problems = [];
            const skills = args?.name
                ? [findOne(config, args.name)].map((f) => f.skill ?? null).filter(Boolean)
                : allSkills(config);
            if (skills.length === 0) return `skill_check: nothing to check (${args?.name ?? "all"})`;

            const seen = new Map();
            for (const s of skills) {
                const label = s.fields.name ?? s.dirName;
                if (s.frontmatterError) problems.push(`${label}: ${s.frontmatterError}`);
                for (const key of s.houseOwned ? REQUIRED_FIELDS : REQUIRED_FIELDS.filter((k) => k !== "status")) {
                    if (!s.fields[key]) problems.push(`${label}: frontmatter missing ${key}`);
                }
                if (s.fields.description && looksUnquoted(s.text.split("---")[1] ?? "", "description")) {
                    problems.push(`${label}: description holds ': ' but is not quoted (invalid YAML)`);
                }
                if (s.fields.findings !== undefined && s.rows !== null && Number(s.fields.findings) !== s.rows) {
                    problems.push(`${label}: findings=${s.fields.findings} but CORPUS.tsv has ${s.rows} rows`);
                }
                if (s.mirrors?.length && s.mirrorIdentical === false) {
                    problems.push(`${label}: mirror differs from the house copy (${s.mirrors.join(", ")})`);
                }
                if (seen.has(label)) problems.push(`${label}: name used by ${seen.get(label)} and ${s.dir}`);
                seen.set(label, s.dir);
                if (s.reportRows > 0 && s.dirName.startsWith("crit-")) {
                    problems.push(`${label}: ${s.reportRows} whole-report row(s) in a crit-* corpus`);
                }
                if (s.dirName.startsWith("crit-") && s.rows !== null && s.rows < MIN_ROWS) {
                    problems.push(`${label}: ${s.rows} row(s) is below the ${MIN_ROWS}-finding floor`);
                }
                const link = join(registry(), s.dirName);
                if (!existsSync(link)) problems.push(`${label}: not registered (skill_link ${label})`);
                else if (!existsSync(join(link, "SKILL.md"))) problems.push(`${label}: registry link is broken`);
            }

            if (existsSync(registry())) {
                for (const entry of readdirSync(registry())) {
                    const path = join(registry(), entry);
                    if (!lstatSync(path).isSymbolicLink()) continue;
                    if (!existsSync(path)) problems.push(`registry: broken symlink ${entry}`);
                }
            }

            const head = `checked ${skills.length} skill(s) in ${roots(config).length} root(s)`;
            if (problems.length === 0) return `skill_check: ok — ${head}`;
            return cap([`${head}`, "", ...problems.map((p) => `- ${p}`), "", `VERDICT: ${problems.length} problem(s)`].join("\n"));
        },
    });

    add({
        name: "skill_link",
        description:
            "Create or remove the registry symlink that makes a skill visible to the harness, replacing a stale link. Use after writing or generating a skill so the next session loads it, and with unlink for a skill that fell below the finding floor.",
        parameters: {
            name: { type: "string", required: true, description: "Skill directory name, frontmatter name, or absolute directory." },
            unlink: { type: "boolean", description: "Remove the link instead of creating it." },
        },
        output: {
            schema: { type: "string" },
            render: (_a, v) => [{ type: "text", text: text(v) }],
        },
        async execute(args) {
            const target = String(args?.name ?? "").trim();
            const reg = registry();
            const link = join(reg, target);
            if (args?.unlink) {
                if (!existsSync(link) && !statSafe(link)) return `skill_link: ${target} is not linked`;
                unlinkSync(link);
                return `skill_link: removed ${link}`;
            }
            const found = findOne(config, target);
            if (found.error) return `skill_link: ${found.error}`;
            const dir = found.skill.dir;
            if (!existsSync(reg)) return `skill_link: registry ${reg} does not exist`;
            if (existsSync(link) || statSafe(link)) unlinkSync(link);
            symlinkSync(dir, link, "dir");
            return `skill_link: ${link} -> ${dir}`;
        },
    });
}

function statSafe(path) {
    try {
        lstatSync(path);
        return true;
    } catch {
        return false;
    }
}
