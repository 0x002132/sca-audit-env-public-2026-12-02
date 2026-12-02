/**
 * dsh-codebook — the book a model consults instead of recalling.
 *
 * The failure this replaces: asked "what does this function do, and what can go wrong here",
 * an agent answers from memory ("maybe it is a vault share conversion"). A call graph answers
 * direction (`relation`); the codebook answers PURPOSE and WEAKNESS.
 *
 * One implementation lives in scripts/codebook.py; this file is registration only, and it
 * returns the script's exit code verbatim so a refusal cannot be smoothed into prose:
 *   codebook_build    index a tree (all languages) into BOOK.md + index.json + index.html
 *   codebook_label    attach config/codebook-labels.tsv labels; leftovers become GAPS.tsv
 *   codebook_find     search the book by name/signature/doc/file, filter by language/kind/label
 *   codebook_explain  one definition: signature, calls, callers, label, invariants, weaknesses
 *   codebook_stats    coverage per language, and which languages still have unlabelled code
 *   codebook_areas    per-target, per-area coverage matrix
 *   codebook_ingest   one reference URL into <out>/reference/ with provenance
 */
import { existsSync } from "node:fs";
import { join } from "node:path";
import { spawnSync } from "node:child_process";
import z from "@deepseek-ai/schemastery";
import { defineTool } from "@deepseek-ai/dsh-tools";

export const name = "codebook";
export const inject = ["tools"];
export const Config = z.object({
    root: z.string().default("/root/SMART_CONTRACT_AUDIT"),
    python: z.string().default("/usr/bin/python3"),
});

const MAX_TEXT = 24_000;
const text = (v) => (typeof v === "string" ? v : JSON.stringify(v, null, 2));
const cap = (s) => { const v = text(s); return v.length > MAX_TEXT ? `${v.slice(0, MAX_TEXT)}\n...[truncated]` : v; };
const rootOf = (c) => process.env.DSH_AUDIT_ROOT ?? c?.root ?? "/root/SMART_CONTRACT_AUDIT";
const pythonOf = (c) => process.env.DSH_PYTHON ?? c?.python ?? "/usr/bin/python3";

function run(base, python, argv, script = "codebook.py") {
    const path = join(base, "scripts", script);
    if (!existsSync(path)) return { out: `REFUSED exit=3: ${path} is missing`, code: 3 };
    const r = spawnSync(python, [path, ...argv], { cwd: base, encoding: "utf8", timeout: 600_000 });
    const out = `${r.stdout ?? ""}${r.stderr ?? ""}`.trim();
    return { out, code: r.status ?? 1 };
}

export async function apply(ctxEnv, config) {
    const add = (tool) => ctxEnv.tools.register(defineTool(tool));
    const base = () => rootOf(config);
    const python = () => pythonOf(config);
    const reply = (r) => cap(`exit=${r.code}\n${r.out}`);

    add({
        name: "codebook_build",
        description:
            "Build a code book over a tree: every definition in every supported language (solidity, vyper, rust, move, cairo, sway, func, tact, go, typescript, javascript, python, bash, daml, clarity, circom, yul, huff) with file:line, signature, doc, calls, and its label from config/codebook-labels.tsv. Writes BOOK.md, index.json, index.html, LABELS.tsv and GAPS.tsv. A definition with no label is a gap, never a pass.",
        parameters: {
            root: { type: "string", required: true, description: "Tree to index, absolute or workspace-relative (e.g. targets or .)." },
            out: { type: "string", required: true, description: "Output book directory, e.g. codebook/targets." },
            title: { type: "string", description: "Human title for the book." },
            only: { type: "string", description: "Comma-separated subdirectories to walk, so a data warehouse root is not traversed (e.g. scripts,plugins,bin)." },
            max_bytes: { type: "number", description: "Skip files larger than this (default 1000000)." },
            labels: { type: "string", description: "Catalogue path, or several separated by commas (default config/codebook-labels.tsv; add config/codebook-labels-harness.tsv for this workspace's own code)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const argv = ["build", "--root", String(args?.root ?? "."), "--out", String(args?.out ?? "codebook/book")];
            if (args?.title) argv.push("--title", String(args.title));
            if (args?.only) argv.push("--only", String(args.only));
            if (args?.max_bytes) argv.push("--max-bytes", String(args.max_bytes));
            if (args?.labels) argv.push("--labels", String(args.labels));
            return reply(run(base(), python(), argv));
        },
    });

    add({
        name: "codebook_label",
        description:
            "Attach the label catalogue to an existing book and rewrite BOOK.md/index.html/LABELS.tsv/GAPS.tsv. A label carries the area (vault, staking, dex, lending, oracle, bridge, governance, access-control, accounting, token, math), the invariants that must hold, and the mechanism ids (config/defi-mechanisms.tsv) whose known failure modes apply — so 'this is a share conversion' arrives with what to check.",
        parameters: {
            out: { type: "string", required: true, description: "Book directory produced by codebook_build." },
            labels: { type: "string", description: "Catalogue path (default config/codebook-labels.tsv)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const argv = ["classify", "--out", String(args?.out ?? "")];
            if (args?.labels) argv.push("--labels", String(args.labels));
            return reply(run(base(), python(), argv));
        },
    });

    add({
        name: "codebook_find",
        description:
            "Search a built book for definitions by name, signature, doc or path; filter by language, kind or label id. Use it before answering 'what does this do' or 'where is the vault logic', and before claiming a function does not exist — the answer is scoped to the book, so an empty result is a bounded negative, not proof of absence.",
        parameters: {
            out: { type: "string", required: true, description: "Book directory, e.g. codebook/targets." },
            query: { type: "string", required: true, description: "Substring over name, signature, doc and file path." },
            language: { type: "string", description: "Filter: solidity, move, rust, typescript, python, ..." },
            kind: { type: "string", description: "Filter: function, contract, struct, tool, const, ..." },
            label: { type: "string", description: "Filter: a label id such as V01 or L04." },
            limit: { type: "number", description: "Max rows (default 40)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const argv = ["find", "--out", String(args?.out ?? ""), "--query", String(args?.query ?? "")];
            for (const key of ["language", "kind", "label"]) if (args?.[key]) argv.push(`--${key}`, String(args[key]));
            if (args?.limit) argv.push("--limit", String(args.limit));
            return reply(run(base(), python(), argv));
        },
    });

    add({
        name: "codebook_explain",
        description:
            "Explain one definition from the book: kind, signature, container, doc, args, calls, callers, and every label with its purpose, invariants and known weaknesses. Run it before writing a sentence about what a function is for; if the definition carries no label it prints GAP, which means the catalogue is incomplete there, not that the function is safe.",
        parameters: {
            out: { type: "string", required: true, description: "Book directory." },
            symbol: { type: "string", required: true, description: "Definition name (fn, tool name, contract, ...)." },
            file: { type: "string", description: "Disambiguator: a path fragment when the name is defined several times." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const argv = ["explain", "--out", String(args?.out ?? ""), "--symbol", String(args?.symbol ?? "")];
            if (args?.file) argv.push("--file", String(args.file));
            return reply(run(base(), python(), argv));
        },
    });

    add({
        name: "codebook_areas",
        description:
            "Per-target, per-area coverage matrix: for each checkout under the book (relay-periphery, 1inch, ember, cetus-bounty, ...) it prints definitions, checkable labelled definitions, and the areas covered (vault, staking, dex, lending, oracle, bridge, governance, access-control, accounting, token, math, authority). A target with no area label prints GAP, so 'the book covers this repo' is a number, not an impression.",
        parameters: {
            out: { type: "string", required: true, description: "Book directory, e.g. codebook/targets." },
            target: { type: "string", description: "Only this target directory (first path segment)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const argv = ["areas", "--out", String(args?.out ?? "")];
            if (args?.target) argv.push("--target", String(args.target));
            const r = run(base(), python(), argv);
            // A missing book is a producer mismatch, not a target with no areas: name the command that
            // writes it, with the root, because the caller cannot infer it from "index.json is missing"
            // (measured 2026-11-26: relay lane got exit 2 and no next step).
            if (r.code !== 0 && /index\.json is missing/i.test(r.out)) {
                return reply({
                    out: `${r.out}\nnext: map action=codebook_build root=<target checkout> out=${args?.out || "<run>/codebook"} (stage named param) or pass args={"root":...,"out":...} directly`,
                    code: r.code,
                });
            }
            return reply(r);
        },
    });

    add({
        name: "codebook_ingest",
        description:
            "Fetch ONE reference page (a standard, an EIP, a vendor doc) into <out>/reference/ with its URL, fetch time, byte count and sha256 so a label row can cite it. Bounded to one URL at a time and never a crawl; a reference page is context, not evidence.",
        parameters: {
            out: { type: "string", required: true, description: "Book directory that receives reference/." },
            url: { type: "string", required: true, description: "Absolute http(s) URL of the reference page." },
            label: { type: "string", description: "Label id this reference supports (e.g. V01)." },
            slug: { type: "string", description: "File stem to write (default derived from the URL)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const argv = ["ingest", "--out", String(args?.out ?? ""), "--url", String(args?.url ?? "")];
            if (args?.label) argv.push("--label", String(args.label));
            if (args?.slug) argv.push("--slug", String(args.slug));
            return reply(run(base(), python(), argv));
        },
    });

    add({
        name: "findings_logic",
        description:
            "The corpus half of the book: why a critical/high finding pays, per family, without reading 11,645 bodies (~27M tokens). command=find ranks the 34 crit-* families by the shape of a target site and returns only the matching family's invariant, exploit shape, control, kill rule and exemplars inside --budget chars (about 3-6KB instead of ~116K tokens); command=stats gives the corpus numbers; command=build regenerates docs/FINDINGS-LOGIC.md; command=check refuses a stale document or an unreviewed family mapping.",
        parameters: {
            command: { type: "string", required: true, description: "find | stats | build | check" },
            query: { type: "string", description: "When command=find: the target site's words (symbols, state, verbs), e.g. 'reward per share not updated before balance change'." },
            budget: { type: "number", description: "When command=find: maximum characters returned (default 6000)." },
            limit: { type: "number", description: "When command=find: maximum families returned (default 3)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const cmd = String(args?.command ?? "find");
            const argv = [cmd];
            if (cmd === "find") {
                argv.push("--query", String(args?.query ?? ""));
                if (args?.budget) argv.push("--budget", String(args.budget));
                if (args?.limit) argv.push("--limit", String(args.limit));
            }
            return reply(run(base(), python(), argv, "findings_logic.py"));
        },
    });

    add({
        name: "corpus_digest",
        description:
            "Every critical/high corpus body processed into one greppable logic line, without claiming to read 75.2 MB. Measured 2026-11-21: 11,645 bodies = 75,221,628 chars = ~23.5M tokens = 22.4 full contexts. command=build streams all 739 pages through audit_brain.py corpus-batch and writes docs/CORPUS-DIGEST.tsv (id, impact, language, fault classes of config/fault-implications.tsv the write-up describes, mechanism ids, the impact line, title); command=check refuses a digest that does not cover all 11,645 rows; command=show prints rows by id, fault class or regex. The digest is the index; the body is opened by id when a decision needs it.",
        parameters: {
            command: { type: "string", required: true, description: "build | check | show" },
            id: { type: "number", description: "When command=show: one finding id." },
            fault: { type: "string", description: "When command=show: a fault class id, e.g. F01." },
            match: { type: "string", description: "When command=show: regex over the whole digest row." },
            limit: { type: "number", description: "When command=show: maximum rows (default 10)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const cmd = String(args?.command ?? "check");
            const argv = [cmd];
            if (cmd === "show") {
                if (args?.id) argv.push("--id", String(args.id));
                if (args?.fault) argv.push("--fault", String(args.fault));
                if (args?.match) argv.push("--match", String(args.match));
                if (args?.limit) argv.push("--limit", String(args.limit));
            }
            return reply(run(base(), python(), argv, "corpus_digest.py"));
        },
    });

    add({
        name: "fault_implications",
        description:
            "The code-shape half of the book, with the corpus prior attached. Each of the 12 fault classes is one code shape (unvalidated collection length indexed later, finalization loop with no per-item escape, share price read from a live balance, rounding in the caller direction, stale oracle answer, price movable in one transaction, ignored transfer return, reentrancy against half-updated state, signature without nonce/chain, missing access control, unbounded loop, fee-on-transfer accounting). command=match scans a target's in-scope files for those shapes and prints each site with the class's measured prior (the share of corpus rows matching the class that were priced critical or high); command=build remeasures the priors and rewrites docs/FAULT-IMPLICATIONS.md; command=check refuses a stale doc. A match is a candidate, never a finding: the class's test column is the obligation.",
        parameters: {
            command: { type: "string", required: true, description: "match | build | check" },
            root: { type: "string", description: "When command=match: target root, e.g. targets/1inch." },
            files: { type: "string", description: "When command=match: in-scope file list, e.g. audits/<run>/IN-SCOPE.txt." },
            fault: { type: "string", description: "When command=match: comma-separated class ids, e.g. F01,F02." },
            max_sites: { type: "number", description: "When command=match: maximum sites printed (default 200)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const cmd = String(args?.command ?? "match");
            if (cmd === "build" || cmd === "check") {
                return reply(run(base(), python(), [cmd], "fault_implication.py"));
            }
            const argv = ["match", "--root", String(args?.root ?? "")];
            if (args?.files) argv.push("--files", String(args.files));
            if (args?.fault) argv.push("--fault", String(args.fault));
            if (args?.max_sites) argv.push("--max-sites", String(args.max_sites));
            return reply(run(base(), python(), argv, "fault_implication.py"));
        },
    });

    add({
        name: "codebook_stats",
        description:
            "Report a book's coverage: files and definitions per language, label coverage, catalogue size, and which languages still carry unlabelled definitions. Use it to see the gap before claiming a book 'covers' a language.",
        parameters: {
            out: { type: "string", required: true, description: "Book directory." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            return reply(run(base(), python(), ["stats", "--out", String(args?.out ?? "")]));
        },
    });
}
