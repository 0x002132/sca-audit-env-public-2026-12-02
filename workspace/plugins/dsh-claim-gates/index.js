/**
 * dsh-claim-gates — the three gates AGENTS.md names by moment, and no tool owned.
 *
 * The operator's rule for this pass: give the scripts a plugin only where a plugin earns its
 * place ("sesuai fungsi", "jangan numpuk"). 46 scripts mention `.dsh`; 11 were already
 * reachable through a tool, and `rule_run` can execute every one of them with arguments. So the
 * only gap that matters is DISCOVERY at a moment: a rule that says "before a claim, run
 * design_gate" but no tool whose description carries that moment.
 *
 * Three qualify, one package, because they share the moment (a claim about to be filed, or an
 * environment change about to be made):
 *   design_gate    the claim must answer the venue's design questions (dampers, model-vs-defect,
 *                  structural-or-race, pair-in-bounds, beneficiary set)
 *   novelty_gate   the claim needs a novelty receipt, and a duplicate pays zero
 *   impact_check   what breaks before a destructive change (rule 26's research half)
 * Everything else stays a script: a batch build or a corpus migration promoted to a tool is the
 * menu the rules forbid.
 */
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { spawnSync } from "node:child_process";
import z from "@deepseek-ai/schemastery";
import { defineTool } from "@deepseek-ai/dsh-tools";
// Each plugin carries the one-line resolver and the gate runner it needs; a shared module would make
// one plugin a mandatory dependency of another (operator 2026-11-24, m02660).
const rootOf = (config) => process.env.DSH_AUDIT_ROOT ?? config?.root ?? "/root/SMART_CONTRACT_AUDIT";
const runScript = (scriptPath, argv = [], opts = {}) => spawnSync(process.env.DSH_PYTHON ?? "python3", [scriptPath, ...argv], {
    cwd: opts.cwd ?? rootOf(), encoding: "utf8", timeout: opts.timeout ?? 600_000,
});

export const name = "claim-gates";
export const inject = ["tools"];
export const Config = z.object({
    root: z.string().default("/root/SMART_CONTRACT_AUDIT"),
    python: z.string().default("/usr/bin/python3"),
});

const MAX_TEXT = 24_000;
const text = (v) => (typeof v === "string" ? v : JSON.stringify(v, null, 2));
const cap = (s) => { const v = text(s); return v.length > MAX_TEXT ? `${v.slice(0, MAX_TEXT)}\n...[truncated]` : v; };
const rootOfCfg = rootOf;
const pythonOf = (c) => process.env.DSH_PYTHON ?? c?.python ?? "/usr/bin/python3";

function run(base, python, script, argv) {
    const path = join(base, "scripts", script);
    if (!existsSync(path)) return { out: `REFUSED exit=3: ${path} is missing`, code: 3 };
    const r = spawnSync(python, [path, ...argv], { cwd: base, encoding: "utf8", timeout: 300_000 });
    const out = `${r.stdout ?? ""}${r.stderr ?? ""}`.trim();
    return { out, code: r.status ?? 1 };
}

export async function apply(ctxEnv, config) {
    const add = (tool) => ctxEnv.tools.register(defineTool(tool));
    const base = () => rootOf(config);
    const python = () => pythonOf(config);

    add({
        name: "design_gate",
        description:
            "Refuse a claim that does not answer the venue's design questions: (a) structural window or race-dependent, (b) does the measured pair sit inside the configured change limits, (c) is the trigger inside the design's intended beneficiary set, plus dampers-and-enabled and model-vs-defect. Run it before a claim is filed, and read its exit code, not its prose.",
        parameters: {
            package: { type: "string", required: true, description: "Finding package directory, e.g. .dsh/findings/<program>/<finding> (or .dsh/findings/...)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const r = run(base(), python(), "design_gate.py", ["--package", String(args?.package ?? "")]);
            return cap(`exit=${r.code}\n${r.out}`);
        },
    });

    add({
        name: "novelty_gate",
        description:
            "Refuse a claim without a novelty receipt: verdict NOVEL / KNOWN / FIX-RESIDUAL / DUP plus the sources checked. A duplicate pays zero however exact the arithmetic, so this runs before the write-up, not after.",
        parameters: {
            package: { type: "string", required: true, description: "Finding package directory." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const r = run(base(), python(), "novelty_gate.py", ["--package", String(args?.package ?? "")]);
            return cap(`exit=${r.code}\n${r.out}`);
        },
    });

    add({
        name: "impact_check",
        description:
            "Rule 26's research half: before a delete, archive or rewrite, put the data on the table — who calls the path, who references it, when it was last used, what breaks without it. It reports and does not decide; the verdict belongs in env/ENV-ASSESSMENT.md.",
        parameters: {
            path: { type: "string", required: true, description: "One path, or several separated by spaces." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const raw = String(args?.path ?? "").trim();
            if (!raw) return "REFUSED exit=2: pass at least one path";
            const r = run(base(), python(), "impact_check.py", raw.split(/\s+/));
            return cap(`exit=${r.code}\n${r.out}`);
        },
    });

    add({
        name: "by_design_check",
        description:
            "Refuse a dropped candidate that cites a documented or AUDIT-ACCEPTED risk without testing its premise: inside a dropped/refuted/parked section, every tagged drop needs premise=<text> + fails|holds + file:line. Measured on the 2026-11-21 v4lend blind run, where three arms recovered 0 of 15 confirmed findings and closed their nearest misses with the tag instead of testing it.",
        parameters: {
            path: { type: "string", required: true, description: "Findings/notes file or directory of .md files." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const p = String(args?.path ?? "").trim();
            if (!p) return "REFUSED exit=2: pass a findings file or directory";
            const r = run(base(), python(), "by_design_check.py", [p]);
            return cap(`exit=${r.code}\n${r.out}`);
        },
    });

    /* fixture_index — the repo's own harnesses, indexed before an arm writes a double. Measured
       2026-11-21: the v4lend blind arms could not build (empty submodules) and every later PoC that
       wanted a fork, a warp or a mock oracle had to rebuild one by hand; the repo already carried 139
       fixture contracts and 9 doubles, including a settable-TWAP-capable mock oracle. */
    add({
        name: "fixture_index",
        description:
            "Index a target's test fixtures before writing a PoC harness: the base contracts and their deploy helpers, the mock doubles and their setters, the fork-RPC tests, and the time/snapshot controls already in use. A double that stands in for a damper must reproduce the damper's data source, so start from the repo's own mock and add a setter only when the class needs one.",
        parameters: {
            root: { type: "string", required: true, description: "Target repo root (must contain test/)." },
            out: { type: "string", description: "Optional markdown output path, e.g. audits/<run>/FIXTURES.md." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf(config);
            const target = String(args?.root ?? "").trim();
            if (!target) return "REFUSED exit=2: pass the target repo root";
            const argv = ["--root", join(base, target)];
            const out = String(args?.out ?? "").trim();
            // An absolute path is used as given: joining it to the workspace produced
            // <ws>/root/<ws>/audits/<run>/codebook, a stray tree (measured 2026-11-26).
            if (out) argv.push("--out", out.startsWith("/") ? out : join(base, out));
            const r = run(base, python(), "fixture_index.py", argv);
            return cap(`exit=${r.code}\n${r.out}`);
        },
    });

    /* impact_chain — the impact sentence as a checked object, not a phrase.
       Operator 2026-11-25 (m02176): "ada yang kurang ... yang memberikan impact itu user ke bla bla
       ... masalah apa, pelaku pertama user, kemudian mekanisme dan aturan fungsi kode dan logikanya,
       dan impactnya aset dan ... user and protocol". A sentence that says "user -> protocol" names a
       direction and nothing else. This refuses it until all five parts are present: the problem, the
       first actor and the hop chain, the mechanism (function + the rule it enforces + the logic that
       breaks it), the asset, and the harm on the user AND on the protocol separately. Pure validation:
       no script, no new surface (rule 28). */
    const NATURES = new Set(["any-user", "user-unprivileged", "owner-privilege", "admin-trust-role", "off-chain-signer", "self-only", "named-caller", "internal"]);
    const DIRECTIONS = new Set(["P->U", "U->U", "U->P", "U->{U,P}", "A->U"]);
    const HEDGE = /\b(maybe|possibly|might|seems|probably|potentially|unclear|various|etc|bla|somehow|presumably)\b/i;
    const PLACEHOLDER = /<\s*[^>]{0,40}>/;
    const CITE = /([A-Za-z0-9_./-]+\.(?:sol|rs|move|cairo|ts|js|go|py|vy|sway|md)):(\d+)/;
    const readFirstColumn = (rel) => {
        const path = join(rootOf(config), rel);
        if (!existsSync(path)) return null;
        try {
            return new Set(readFileSync(path, "utf8").split("\n").slice(1)
                .map((line) => line.split("\t")[0].trim()).filter(Boolean));
        } catch { return null; }
    };
    const checkFileCite = (site) => {
        const m = CITE.exec(site ?? "");
        if (!m) return `no file:line in "${String(site ?? "").slice(0, 60)}"`;
        const base = rootOf(config);
        const candidates = [m[1], join("targets/1inch", m[1]), join("targets", m[1])];
        const hit = candidates.map((p) => (p.startsWith("/") ? p : join(base, p))).find((p) => existsSync(p));
        if (!hit) return `${m[1]} does not exist under the workspace, under targets/1inch or under targets/`;
        const line = Number(m[2]);
        const total = readFileSync(hit, "utf8").split("\n").length;
        if (line < 1 || line > total) return `${m[1]}:${line} is past the end of the file (${total} lines)`;
        return null;
    };

    add({
        name: "impact_chain",
        description:
            "The impact sentence, enforced as five parts: (1) problem — which identity the program maintains is broken; (2) first actor and hop chain — the actor's nature and every hop user -> function -> state -> payout -> victim; (3) mechanism — the function file:line, the rule that function enforces, and the logic that breaks it; (4) asset — what value or authority moves; (5) harm on the user AND on the protocol, each with a number or an explicit 'none because ...'. It refuses a vague recipient ('user -> bla bla'), a hedge, a placeholder, a fabricated or past-EOF citation, an unknown actor nature or direction, and a one-sided impact. A direction alone is not an impact.",
        parameters: {
            problem: { type: "string", required: true, description: "Which identity the program maintains is broken, e.g. 'sum(hook balances) no longer describes the account that was erased'." },
            first_actor: { type: "string", required: true, description: "Who moves first, in words, e.g. 'the token holder who calls removeAllHooks'." },
            actor: { type: "string", required: true, description: "Actor nature from config/role-natures.tsv (any-user, user-unprivileged, owner-privilege, admin-trust-role, off-chain-signer, self-only, named-caller, internal)." },
            chain: { type: "string", required: true, description: "The hops, at least three, e.g. 'holder -> removeAllHooks (ERC20Hooks.sol:106) -> _removeAllHooks erase (ERC20Hooks.sol:134) -> hook notified with the erased set (ERC20Hooks.sol:141) -> delegating hook mints unbacked shares to the delegatee'." },
            mechanism: { type: "string", required: true, description: "Mechanism id from config/defi-mechanisms.tsv, e.g. M24." },
            fn: { type: "string", required: true, description: "Function name the chain turns on, e.g. _removeAllHooks." },
            function_site: { type: "string", required: true, description: "file:line of that function, e.g. ERC20Hooks.sol:133." },
            rule: { type: "string", required: true, description: "The rule the function must enforce, e.g. 'a balance is credited only while the hook still exists'." },
            logic: { type: "string", required: true, description: "Why the code's logic breaks that rule: the two sites or the one site plus the step, e.g. 'erase() at :134 precedes the notification loop at :137-143'." },
            asset: { type: "string", required: true, description: "What moves: the asset or authority, e.g. 'delegated share balance and the farming reward it claims'." },
            direction: { type: "string", required: true, description: "One of P->U, U->U, U->P, U->{U,P}, A->U." },
            impact_user: { type: "string", required: true, description: "The harm to a user with a number, or 'none because ...'." },
            impact_protocol: { type: "string", required: true, description: "The harm to the protocol with a number, or 'none because ...'." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const a = args ?? {};
            const get = (k) => String(a[k] ?? "").trim();
            const defects = [];
            const required = ["problem", "first_actor", "actor", "chain", "mechanism", "fn", "function_site", "rule", "logic", "asset", "direction", "impact_user", "impact_protocol"];
            for (const key of required) if (!get(key)) defects.push(`${key}= is missing`);
            const hedges = required.filter((k) => HEDGE.test(get(k)));
            if (hedges.length) defects.push(`hedge wording in ${hedges.join(", ")} — assert it or write unknown: <what settles it>`);
            const placeholders = required.filter((k) => PLACEHOLDER.test(get(k)));
            if (placeholders.length) defects.push(`placeholder in ${placeholders.join(", ")}`);
            const actor = get("actor");
            if (actor && !NATURES.has(actor)) defects.push(`actor=${actor} is not a nature in config/role-natures.tsv (${[...NATURES].join(", ")})`);
            const direction = get("direction");
            if (direction && !DIRECTIONS.has(direction)) defects.push(`direction=${direction} is not one of ${[...DIRECTIONS].join(" ")}`);
            const mechanism = get("mechanism");
            if (mechanism) {
                if (!/^M\d+$/.test(mechanism)) defects.push(`mechanism=${mechanism} is not M<n>`);
                else {
                    const known = readFirstColumn("config/defi-mechanisms.tsv");
                    if (known && !known.has(mechanism)) defects.push(`mechanism=${mechanism} is not in config/defi-mechanisms.tsv`);
                }
            }
            const chain = get("chain");
            if (chain) {
                const hops = (chain.match(/(?:->|→)/g) ?? []).length;
                if (hops < 2) defects.push("chain has fewer than three hops (need user -> function/state -> payout -> victim)");
                const fnName = get("fn");
                if (fnName && !new RegExp(`\\b${fnName.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`).test(chain)) defects.push(`chain never names fn=${fnName}: the sentence must pass through the function it turns on`);
            }
            const citeDefect = checkFileCite(get("function_site"));
            if (citeDefect) defects.push(`function_site: ${citeDefect}`);
            const fn = get("fn");
            if (fn && get("logic") && !new RegExp(`\\b${fn.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`).test(get("logic")) && !CITE.test(get("logic"))) {
                defects.push("logic names neither the function nor a file:line — the broken rule must be located");
            }
            const user = get("impact_user");
            const protocol = get("impact_protocol");
            const quantified = (value) => /\d/.test(value) || /^none\b[\s\S]*\bbecause\b/i.test(value) || /^unmeasured\b[\s\S]*[:—-]\s*\S/i.test(value);
            if (user && !quantified(user)) defects.push("impact_user carries no number, is not 'none because ...', and is not 'unmeasured: <what settles it>'");
            if (protocol && !quantified(protocol)) defects.push("impact_protocol carries no number, is not 'none because ...', and is not 'unmeasured: <what settles it>'");
            if (user && protocol && user.toLowerCase() === protocol.toLowerCase()) defects.push("impact_user and impact_protocol are the same sentence: the two books lose different things, name both");
            if (defects.length) {
                return cap(`REFUSED exit=2: ${defects.length} defect(s)\n${defects.map((d) => `- ${d}`).join("\n")}`);
            }
            return cap([
                "ALLOW exit=0: the five parts are present and located.",
                `problem: ${get("problem")}`,
                `first actor: ${get("first_actor")} (${actor})`,
                `chain: ${chain}`,
                `mechanism: ${mechanism} in ${get("fn")} at ${get("function_site")} — rule: ${get("rule")} — broken by: ${get("logic")}`,
                `asset: ${get("asset")}`,
                `direction: ${direction}`,
                `user harm: ${user}`,
                `protocol harm: ${protocol}`,
            ].join("\n"));
        },
    });

    /* upgrade_diff — an upgrade reviewed as a diff, not re-read as a file. The script is the
       implementation; this is the registration. A storage-layout or authorization change that
       survives the diff is the only thing worth a report on an upgrade. */
    add({
        name: "upgrade_diff",
        description:
            "Review an upgrade as an AST-level diff between two source trees (Solidity, Move, Rust): storage compatibility and authorization changes are the findings, a cosmetic rename is not. Use before reporting anything about an upgrade, proxy implementation or new version.",
        parameters: {
            old: { type: "string", required: true, description: "Path to the old version (file or directory)." },
            new: { type: "string", required: true, description: "Path to the new version (file or directory)." },
            out: { type: "string", description: "Optional markdown output path." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf(config);
            const argv = [join(base, "scripts", "upgrade_diff.py"),
                "--old", join(base, String(args?.old ?? "")),
                "--new", join(base, String(args?.new ?? ""))];
            if (args?.out) argv.push("--out", join(base, String(args.out)));
            const python = process.env.DSH_PYTHON ?? config?.python ?? "/usr/bin/python3";
            const result = spawnSync(python, argv, { cwd: base, encoding: "utf8", timeout: 180_000 });
            return `exit=${result.status ?? 1}\n${`${result.stdout ?? ""}${result.stderr ?? ""}`.trim()}`;
        },
    });

    /* patch_archaeology — a fix is a patch, and a patch is new logic. This reads the fix commits
       of a target and reports what the patch did, what state it touched, and which writers of that
       state did NOT receive it. One implementation: scripts/patch_archaeology.py. */
    add({
        name: "patch_archaeology",
        description:
            "Read a target's fix commits as patches and hunt what each patch left open: the patch kind (check / guard / bounds / signature binding / reorder), the state it touched, the sibling writers of that state that did NOT get the patch, and the new surface the patch introduced (storage, entry, callback, low-level call). Use when asking 'what was the previous logic, what was missing, what was patched, and what is still missing' — and before trusting a fix commit as a closure.",
        parameters: {
            repo: { type: "string", required: true, description: "Target git checkout, e.g. targets/relay-periphery." },
            pattern: { type: "string", description: "Commit-subject regex (default: fix/security/patch/guard/... )" },
            since: { type: "string", description: "git --since value, e.g. 2025-01-01." },
            max: { type: "number", description: "Max commits scanned (default 25)." },
            commit: { type: "string", description: "Analyse one commit sha instead of a range." },
            out: { type: "string", description: "Directory receiving PATCHES.tsv + PATCHES.json." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf(config);
            const repo = join(base, String(args?.repo ?? ""));
            if (!existsSync(repo)) return `patch_archaeology: no directory ${repo}`;
            const argv = [join(base, "scripts", "patch_archaeology.py"), "--repo", repo];
            if (args?.pattern) argv.push("--pattern", String(args.pattern));
            if (args?.since) argv.push("--since", String(args.since));
            if (args?.max) argv.push("--max", String(args.max));
            if (args?.commit) argv.push("--commit", String(args.commit));
            if (args?.out) argv.push("--out", join(base, String(args.out)));
            const python = process.env.DSH_PYTHON ?? config?.python ?? "/usr/bin/python3";
            const result = spawnSync(python, argv, { cwd: base, encoding: "utf8", timeout: 180_000 });
            return `exit=${result.status ?? 1}\n${`${result.stdout ?? ""}${result.stderr ?? ""}`.trim()}`;
        },
    });
}
