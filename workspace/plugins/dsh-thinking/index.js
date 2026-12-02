/**
 * dsh-thinking — the layer that decides where to think, and reuses the corpus instead of
 * re-deriving it.
 *
 * The failure this replaces: an arm opens a file, reads it, and says "maybe this is a problem";
 * then it tries to prove the class from scratch, or it drops the candidate because a tag or a
 * sibling fix looks like a closure. Three things were missing, and each is one tool here:
 *   think_reuse     a target shape -> the closest critical/high corpus rows, with the PoC shape,
 *                   the root-cause reasoning and the impact they already carry
 *   think_protocol  the P0-P7 protocol (plugin tier, document tier, prompt tier) as one text
 *   think_hard      the surfaces no arm has a row for, ranked by fault class and external calls
 *   think_check     refuse a stale document, a missing tier, or a reuse claim the corpus cannot support
 *
 * One implementation lives in scripts/thinking.py; this file is registration only and returns
 * the script's exit code verbatim, so a refusal cannot be smoothed into prose.
 */
import {
    appendFileSync,
    closeSync,
    existsSync,
    mkdirSync,
    openSync,
    readFileSync,
    readSync,
    readdirSync,
    renameSync,
    statSync,
    unlinkSync,
    writeFileSync,
    writeSync,
} from "node:fs";
import { atomicWrite } from "../dsh-thinking/io.js";
import { createHash } from "node:crypto";
import { join } from "node:path";
import { claimVocab } from "../dsh-audit-guard/index.js";
import { mapFacts } from "../dsh-target-map/index.js";
// Thinking owns the prompt sections, so it owns the markdown reader and the skill digest, and it
// EXPORTS them (operator 2026-11-24, m02660). rootOf/runScript are one line each and stay local: a
// shared module would make this plugin a mandatory dependency of every consumer.
const rootOf = (config) => process.env.DSH_AUDIT_ROOT ?? config?.root ?? "/root/SMART_CONTRACT_AUDIT";
const runScript = (scriptPath, argv = [], opts = {}) => spawnSync(process.env.DSH_PYTHON ?? "python3", [scriptPath, ...argv], {
    cwd: opts.cwd ?? rootOf(), encoding: "utf8", timeout: opts.timeout ?? 600_000,
});
export function readMd(relPath, root = rootOf(), limit = 9000) {
    const p = join(root, relPath);
    if (!existsSync(p)) return { text: `${relPath} is missing from the workspace root`, bytes: 0, sha: "missing" };
    const raw = readFileSync(p, "utf8");
    const text = raw.length > limit ? `${raw.slice(0, limit)}\n... truncated, read ${relPath} for the rest` : raw;
    return { text, bytes: Buffer.byteLength(text), sha: createHash("sha1").update(text).digest("hex") };
}
export function skillDigest(root = rootOf(), limit = 60) {
    const lines = [];
    for (const dir of [join(root, ".dsh", "skills"), join(root, ".agents", "skills")]) {
        if (!existsSync(dir)) continue;
        for (const e of readdirSync(dir, { withFileTypes: true })) {
            if (!e.isDirectory() && !e.isSymbolicLink()) continue;
            const f = join(dir, e.name, "SKILL.md");
            if (!existsSync(f)) continue;
            const raw = readFileSync(f, "utf8").slice(0, 2000);
            const name = (raw.match(/^name:\s*(.+)$/m) ?? [])[1];
            const desc = (raw.match(/^description:\s*(.+)$/m) ?? [])[1];
            const status = (raw.match(/^status:\s*(.+)$/m) ?? [])[1];
            if (name) lines.push(`- ${name.trim()} [${(status ?? "draft").trim()}]: ${(desc ?? "").trim().slice(0, 150)}`);
        }
    }
    return lines.slice(0, limit).join("\n");
}
export function subagentBriefing(root = rootOf(), run = "") {
    const vocab = claimVocab(root);
    const facts = run ? mapFacts(root, run) : null;
    return [
        `shapes: ${vocab.shape.join(" | ")}`,
        `problem_class: ${vocab.problem_class.join(" | ")}`,
        `direction: ${vocab.direction.join(" | ")}`,
        facts ? `facts: in_scope=${facts.in_scope} rows=${facts.rows} role_rows=${facts.role_rows}` : "facts: (no run)",
        facts && facts.by_dir && facts.in_scope ? `dirs: ${Object.entries(facts.by_dir).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k}=${v}`).join(" ")}` : "dirs: (no run)",
        facts && facts.surface ? `surface: ${facts.surface.sol_files} sol / ${facts.surface.ts_files} ts across ${facts.surface.folders_sol} folders; ${facts.surface.folders_closed} closed (audits/RELAY-SURFACE.tsv)` : "surface: (no ledger)",
        facts && facts.surface && facts.surface.ts_files > 0 ? "eyes note: .ts is consumer fact only, not an audit unit (m03244)" : null,
        run ? `run: audits/${run} (ARM-BRIEF.md, TARGET-TYPE.md, IN-SCOPE.txt, EYES.md)` : "run: (none)",
        run ? `eyes: map=audits/${run}/map (MAP.md/PATHS.tsv) book=codebook/targets surface=audits/RELAY-SURFACE.tsv; grep only locates a cited line` : "eyes: (none)",
    ].join("\n");
}
import { spawnSync } from "node:child_process";
import z from "@deepseek-ai/schemastery";
import { defineTool } from "@deepseek-ai/dsh-tools";

// Shared-write primitives live in ./io.js (no imports, so any plugin may use them without a cycle);
// re-exported here because plugins and probes import them from this module.
export { atomicWrite, appendLine, lockAcquire, lockRelease, listLocks, withLock } from "./io.js";

export const name = "thinking";
export const inject = ["tools", "systemPrompt"];
export const Config = z.object({
    root: z.string().default("/root/SMART_CONTRACT_AUDIT"),
    python: z.string().default("/usr/bin/python3"),
});

const MAX_TEXT = 24_000;
const text = (v) => (typeof v === "string" ? v : JSON.stringify(v, null, 2));
const cap = (s) => { const v = text(s); return v.length > MAX_TEXT ? `${v.slice(0, MAX_TEXT)}\n...[truncated]` : v; };
const rootOfCfg = rootOf;
const pythonOf = (c) => process.env.DSH_PYTHON ?? c?.python ?? "/usr/bin/python3";

function run(base, python, argv) {
    const path = join(base, "scripts", "thinking.py");
    if (!existsSync(path)) return { out: `REFUSED exit=3: ${path} is missing`, code: 3 };
    const r = spawnSync(python, [path, ...argv], { cwd: base, encoding: "utf8", timeout: 1_800_000 });
    const out = `${r.stdout ?? ""}${r.stderr ?? ""}`.trim();
    return { out, code: r.status ?? 1 };
}


// The habit's text lives at module scope so the same string is testable without the Host.
// How to think on a target. Not a report shape and not a label set — the questions that decide whether
// a candidate is worth a timeline. Written from what actually moved a row to converted in our own runs:
// a promise with a number in it, a reader that arrives while another step is mid-flight, two siblings
// where only one remembers the check, and one side of an equality written without the other.
const STANCES = [
    "## How to think on a target (the questions, not the report format)",
    "Write what the program promises as ONE sentence with a number in it: \"every share is worth exactly",
    "what the pool holds\", \"an order's input pays that order's resolver, once\". Then hunt the sentence,",
    "not the file — a file is where you look, the promise is what can break.",
    "",
    "Ask these in this order, and stop at the first one that gives you a number:",
    "1. A copy was made, then someone moved the original. Which value is the copy, which is re-read, and",
    "   what does the second reader believe the copy still guarantees? (measured: a popped id ran an action",
    "   whose trigger had already moved 50 ticks away while the copy said base-100, and the borrower's LP",
    "   was reminted early, 1,779.17 USDC against a matched control at the same block — the code that",
    "   recomputed the action never compared it to the copy it had just taken.)",
    "2. The code that runs second pays for the code that runs first. A try/catch returns control, never",
    "   gas: what did the first call already spend, and what does the guard still assume it has? (measured:",
    "   three dust exits in one swap each handed all remaining gas to a subscriber the position owner",
    "   chose, and the swap reverted at 500k, 2M, 30M and 36M gas alike — the catch caught the revert and",
    "   kept the bill.)",
    "3. Someone else is mid-flight. What has this function already done when the next reader looks? Hunt a",
    "   balance, rate or flag read that another path writes a moment later, and ask what the second read",
    "   believes that is no longer true. (measured: reserves were read while an asset leg sat in the vault",
    "   unpaid, the lend-rate write-down was skipped, and 4,557,864,373,894,176,946,512 wei of lender claims",
    "   ended unbacked; the same flow without the nesting left 0.)",
    "4. Two siblings do one job. Where is the careful version of this function? Diff them by hand: the",
    "   check the integrated path forgot is the finding, and the guard alone is never the bug. (measured:",
    "   the integrated exit redeemed every share and reverted the whole position on a vault that caps",
    "   redemption, while the standalone one redeemed min(maxRedeem, shares) and handed the rest back.)",
    "5. One side of a number was written, the other was not. What must equal what here, and which writer",
    "   moves the left side alone? Then name who ends up owing the difference.",
    "6. Something was opened and nobody closed it. Which side of the pair is written when the outer call",
    "   returns, and who is left holding the open side?",
    "",
    "Before you believe a candidate: who is hurt, and who moved first? If the mover is the one hurt, or the",
    "mover needed a role, drop it and go back to the promise. If you cannot say the sentence with a number,",
    "you have not found anything yet — keep reading, don't start writing.",
    "Do not collect suspects and do not re-label a shape you already know. The failure here is not a missing",
    "category; it is spending the round proving something nobody loses. A question that ends with no number",
    "and no named loser is not a lead, it is a paragraph.",
].join("\n");

const HABIT = [
    "## Audit discipline (always on — this is a habit, not a tool call)",
    "Every claim names its CLASS before its severity: `window` (value moves with no state write, then a",
    "call), `unbound recipient` (a value transfer to an address parameter no typed-data string binds),",
    "`persistence destination` (an account persisted from a parameter into a money table), `coupling`",
    "(one state, two writers, a reader that treats one as final). A row without a class is a file read.",
    "Name the actor NATURE, not privileged/unprivileged: any-user | user-unprivileged | owner-privilege |",
    "admin-trust-role | off-chain-signer | self-only | named-caller | internal (config/role-natures.tsv).",
    "A duplicate pays zero: a shape resembling a recorded one carries prior_shape=/novelty= with its marker.",
    "An arm is an instrument, not another reader: no two live arms share a mode (docs/ARM-MODES.md) —",
    "execution | differential | invariant | window | history | capability | quote, and one run staffs at least two.",
    "The eyes are the index, not the search: a site begins at codebook_find/slice_packet/atlas and a grep only locates the line to cite;",
    "a row whose surface came from a text search is whatever the search returned, which is why blind_guard refuses a run with rows and no index artefact.",
    "Two bands are paid: CRITICAL (critical-extreme, critical-hidden) and HIGH (high-hidden only — level=high-hidden plus precondition=, no window/finality/composition shape);",
    "a bounded loss below them is a PIECE, not a conclusion — an analysed row names compose_with= the second defect it must land with,",
    "and the shape is window | finality | composition | theft | freeze | accounting | insolvency (docs/TARGET-LEVEL.md). A problem is not a gap:",
    "A critical is not only theft. Measured on all 1,043 corpus criticals: 268 are report containers, and of the 775 finding-shaped rows accounting is 30%,",
    "freeze/DoS 15%, access control 14%, theft 13%, validation 7%, insolvency 3% — theft is one shape of five, and the near-duplicate titles disagree on root",
    "in 96% of pairs (docs/CRITICAL-CORPUS-READ.md). So ask the identity question before the actor question: which identity does the program maintain on one",
    "path (sum(balances)==balanceOf(pool), cap==consumed, rate*time==refill, totalVoting==sum(votes), reward_per_unit*balance==accrued), and which sibling path",
    "changes one side of it without the other? A harm described with a balance/rate/share/cap/budget word is an accounting claim even when its label says theft,",
    "and a value capture is the default shape, not the target: the hunt is for the problem a routine audit never writes. A converted claim carries",
    "problem_class= accounting-state-corruption | unreachable-state | wrong-outcome | insolvency | ordering | config | authority | value-capture",
    "(docs/TARGET-LEVEL.md); value-capture pays zero novelty here, so a row whose only harm is 'the attacker ends with value' is analysed, not converted,",
    "IMPACT DIRECTION (operator 2026-11-24, m02470/m02471): every claim carries direction= P->U (protocol -> any user) | U->U (any user -> any user) |",
    "U->P (any user -> protocol) | U->{U,P} (any user -> both) | A->U{impact U,P} (protocol code/function or authority -> any user, impact on user and protocol).",
    "A folder dispositions all five directions and a direction with no row CREATES the unit instead of staying silent; the direction the protocol cannot observe",
    "from its own state is the one that is impossible for the protocol to find, and that is the hunt (docs/IMPACT-DIRECTIONS.md).",
    "a gap quotes one line and says what is missing; a problem names two sites or one site and one step, the shared state, and the order that makes the program's own arithmetic wrong.",
    "Half the round is the contract and half is the web that sets what the contract treats as final: a roster where every arm sits on one half is a one-sided round.",
    "A gate claim quotes build=<sha1-12> from the tool result, equal to sha1sum plugins/<p>/index.js;",
    "a shell import is a unit test about the file, never evidence that the gate ran.",
    "No hedge: assert with file:line, or write unknown: <what settles it> plus the command that settles it.",
    "Before re-running a build, test or codegen for the same project, delete that project's previous",
    "artefacts first (`out`, `cache`, `dist`, `build`, `target`, `node_modules/.cache`, `_poc/**/output.txt`):",
    "a stale artefact reports the last run, not this one. Delete only inside the project or the run, never",
    "in `targets/` source, `audits/` evidence or `.state/`.",
    "Proof code is expert-plain: a PoC or a harness test carries no /// NatSpec, no // //, no internal",
    "tag (R01/C02/NAVI-*) and at most five // lines, because a generated-looking proof is what a triager refuses;",
    "blind_guard check 3h lints harness/test, harness/script and _poc/deliverables and refuses the run.",
].join("\n");

/** The procedure section is a HABIT, and a habit states the run it is in: the band this round hunts,
 *  the ledger's numbers, the pairs already derived. Re-evaluated at every prompt assembly so a stale
 *  paragraph cannot outlive its round. Measured 2026-11-26: the section was 5,714 bytes of static text
 *  while the active run's band had changed twice inside one session. */
function liveState(root) {
    const out = [];
    let run = "";
    try {
        run = readFileSync(join(root, ".state", "active-run"), "utf8").trim();
    } catch {
        run = "";
    }
    if (!run) return "- live: no .state/active-run pointer; write it before the first row (map -> eyes -> claim).";
    const rel = run.replace(/^\.?\//, "").replace(/^audits\//, "");
    const dir = join(root, "audits", rel);
    out.push("- live run: audits/" + rel);
    let band = "";
    try {
        const tt = readFileSync(join(dir, "TARGET-TYPE.md"), "utf8");
        const m = tt.match(/^\s*(?:band|level)\s*[:=]\s*(.+)$/im);
        if (m) band = m[1].trim();
    } catch {
        band = "";
    }
    out.push(band ? "- band this round: " + band : "- band this round: not stated in TARGET-TYPE.md — write band=HIGH level=high-hidden there before the first claim");
    try {
        const lines = readFileSync(join(dir, "COVERAGE.tsv"), "utf8").split("\n").slice(1).filter((l) => l.trim().length > 0);
        let converted = 0;
        for (const l of lines) {
            const c = l.split("\t");
            if (c.length >= 14 && c[11].trim() === "converted") converted += 1;
        }
        out.push("- ledger: rows=" + lines.length + " converted=" + converted);
    } catch {
        out.push("- ledger: no COVERAGE.tsv yet (the first row creates it)");
    }
    try {
        const pl = readFileSync(join(dir, "PAIRS.tsv"), "utf8").split("\n").slice(1).filter((l) => l.trim().length > 0);
        const open = pl.filter((l) => (l.split("\t")[6] ?? "").includes("<fill:"));
        out.push("- pairs: " + pl.length + " derived, " + open.length + " still carrying <fill: order|settles_with>");
    } catch {
        out.push("- pairs: none derived (compose_pairs run=<run> writes them from AXIOMS + rows)");
    }
    return out.join("\n");
}

export async function apply(ctxEnv, config) {
    const add = (tool) => ctxEnv.tools.register(defineTool(tool));
    const base = () => rootOf(config);
    const python = () => pythonOf(config);
    const reply = (r) => cap(`exit=${r.code}\n${r.out}`);

    add({
        name: "think_reuse",
        description:
            "Reuse the corpus instead of re-deriving it: give a target shape in words (or a fault class id such as F13) and get back the closest critical/high findings WITH their PoC code, root-cause reasoning and impact. Take the test shape and the assertion; the row's conclusion is prior art, never proof about the target. Measured: PoC code in 49.8% of the 11,645 critical/high rows, an executed output in 2.6%.",
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        parameters: {
            query: { type: "string", description: "The shape in words, e.g. 'caller-supplied hook data reaches a hook before accounting settles'." },
            class_id: { type: "string", description: "Fault class id from config/fault-implications.tsv (F01..F18) to build the query from, instead of query." },
            limit: { type: "number", description: "How many corpus rows to return (default 3)." },
            budget: { type: "number", description: "Character budget for the reply (default 6000)." },
            runtime: { type: "string", description: "evm, solana, move or any (default any)." },
        },
        async execute(args) {
            const argv = ["reuse"];
            if (args.query) argv.push("--query", String(args.query));
            if (args.class_id) argv.push("--class", String(args.class_id));
            if (args.limit) argv.push("--limit", String(args.limit));
            if (args.budget) argv.push("--budget", String(args.budget));
            if (args.runtime) argv.push("--runtime", String(args.runtime));
            return reply(run(base(), python(), argv));
        },
    });

    add({
        name: "think_protocol",
        description:
            "The reasoning protocol as one text: the three tiers (plugin, document, prompt) and steps P0-P7, including where hard findings hide (window classes F13-F18) and the honest-refutation contract. With write=true it regenerates docs/THINKING.md and prompts/THINK.md from scripts/thinking.py, so the tiers cannot drift.",
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        parameters: {
            write: { type: "boolean", description: "Regenerate docs/THINKING.md and prompts/THINK.md (default false: print only)." },
        },
        async execute(args) {
            const argv = ["protocol"];
            if (args.write) argv.push("--write");
            return reply(run(base(), python(), argv));
        },
    });

    add({
        name: "think_hard",
        description:
            "Rank the hard surfaces from the run's own artifacts: uncovered ROLE-MAP functions that match a fault class, scored by class count and external-call density. Use it before opening a lane, so the unit comes from rarity and value rather than from file order.",
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        parameters: {
            run: { type: "string", required: true, description: "Run directory under audits/, e.g. audits/v4lend-20261121." },
            target: { type: "string", description: "Target root the ROLE-MAP paths are relative to, e.g. targets/1inch (default: workspace targets/)." },
            top: { type: "number", description: "How many units to print (default 10)." },
        },
        async execute(args) {
            const argv = ["hard", "--run", String(args.run)];
            if (args.target) argv.push("--target", String(args.target));
            if (args.top) argv.push("--top", String(args.top));
            return reply(run(base(), python(), argv));
        },
    });

    add({
        name: "think_check",
        description:
            "Gate the thinking layer: refuse a stale or incomplete docs/THINKING.md, a missing tier, a corpus-reuse statistic that disagrees with the corpus, or a reuse claim with no bound. Exit 0 clean, 2 refused.",
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        parameters: {},
        async execute() {
            return reply(run(base(), python(), ["check"]));
        },
    });

    add({
        name: "think_era",
        description:
            "Era priors, measured per generation instead of remembered: reads config/era-classes.tsv (built from the DeFiLlama hack record and the Decurity public audit dataset, with source and measured_at on every row) and answers which classes are closing, stable or rising between the 2020-21 and 2026 generations, which techniques the current generation actually uses, and where audit findings concentrate per program type. A closing class is legacy: it pays only when the standard mitigation itself is bypassed, otherwise mark novelty=prior-art. A rate is prior art, never evidence about a target.",
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        parameters: {
            class: { type: "string", description: "Class name as spelled in the table, e.g. 'Reentrancy', 'Token & Share Accounting'." },
            target_type: { type: "string", description: "Optional program type filter for the audit-density table: lending, staking, bridge, dex, vault, nft, governance." },
            era: { type: "string", description: "Optional window filter: 2020-21, 2022-23, 2024-25, 2026." },
        },
        async execute(args) {
            const r = eraReport(base(), args ?? {});
            return reply(r);
        },
    });

    add({
        name: "env_contract",
        description:
            "The environment-change contract as a check, not advice: environment improvements are plugin code, data (config/) and markdown (docs/) only. Compares the sha256 of every file under scripts/ against config/env-contract-baseline.tsv and refuses an added, modified or deleted script, because a new script (or a new MCP server) is the shape the operator removed on 2026-11-22. With write_baseline=true it records the current tree as the baseline (do that only when the operator authorises a scripts/ change).",
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        parameters: {
            write_baseline: { type: "boolean", description: "Record the current scripts/ tree as the baseline instead of checking it." },
        },
        async execute(args) {
            const base = rootOf(config);
            const r = envContract(base, Boolean(args?.write_baseline));
            return reply(r);
        },
    });

    add({
        name: "submitted_marks",
        description:
            "The marker rule as a check: a row that sits on a site already submitted (or already judged Informative/Duplicate) must carry its marker in claim=. Reads config/operator-submissions.tsv for the venue verdicts and do_not_re_find strings, the run's SUBMITTED-MARKS.tsv for the site->marker map, and the run's ledger; refuses a row whose surface matches a mapped site while its claim= carries no novelty= marker. This is what stops the same shape being raised again under a new id.",
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        parameters: {
            run: { type: "string", description: "Run directory under audits/, e.g. nado-20261122." },
            target: { type: "string", description: "Optional registry target filter (default: the run's PROGRAM.txt)." },
        },
        async execute(args) {
            const r = submittedMarks(base(), args ?? {});
            return reply(r);
        },
    });

    add({
        name: "prior_shapes",
        description:
            "The marker rule across runs, mechanically: matches this run's IN-SCOPE surface against every earlier run's converted rows and lists the shapes already converted there, so a new arm cannot re-raise a site as novel without a marker. With check=true it reads the run's ledger and refuses a converted row on an already-converted site unless claim= carries novelty=prior-art:<run>-<id> or variant:<ref> (novelty=novel is refused). Target-agnostic: it needs only audits/<run>/IN-SCOPE.txt and the earlier runs' ledgers.",
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        parameters: {
            run: { type: "string", description: "Run directory under audits/, e.g. relay-20261122." },
            check: { type: "boolean", description: "Read the run's ledger and refuse a converted row that re-raises a prior converted site without a marker." },
            limit: { type: "number", description: "Maximum prior matches to print (default 20)." },
        },
        async execute(args) {
            const r = priorShapes(base(), args ?? {});
            return reply(r);
        },
    });

    add({
        name: "hunt_chain",
        description:
            "The valid self-triage, as a chain instead of an opinion: prints the links a finding must carry before it may be called valid (state-changing sink, missing or defeated guard, authority key, request binding, enabled second layer, mitigation inheritance) plus the two provenance links (generated source, patch lineage) and the victim half. Grounded in the OWASP CSRF triage logic: a claim survives only when every link is separately evidenced AND the mitigation that would save the single link is bypassed. Use it before writing a converted row; it also prints the era prior for the class so a closing class cannot be resurfaced as new.",
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        parameters: {
            class: { type: "string", description: "Class name as spelled in config/era-classes.tsv, e.g. 'Token & Share Accounting'." },
            actor: { type: "string", description: "Who performs the step, e.g. 'unprivileged holder', 'sequencer', 'owner'." },
            shape: { type: "string", description: "One line describing the claim being triaged." },
        },
        async execute(args) {
            const r = chainReport(base(), args ?? {});
            return reply(r);
        },
    });
    add({
        name: "compose_pairs",
        description:
            "The generative half of the critical-extreme level: a filter cannot invent a composition, so this derives candidate PAIRS of bounded defects from the run's own artefacts (AXIOMS.md sections 2/3/4/7 and the ledger rows) and writes PAIRS.tsv with shared_state, the order obligation and the test that would settle each pair. A pair is a candidate, never a claim: eval_rows refuses a converted row whose critical_shape is window|finality|composition without compose_with= naming the pair, the shared state and the ordering.",
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        parameters: {
            run: { type: "string", required: true, description: "Run directory under audits/, e.g. audits/relay-critical-20261125." },
            limit: { type: "number", description: "How many pairs to print and write (default 20)." },
            write: { type: "boolean", description: "Write <run>/PAIRS.tsv (default true; false prints only)." },
        },
        async execute(args) {
            const r = composePairs(base(), args ?? {});
            return reply(r);
        },
    });
    // A HABIT, not a tool (operator 2026-11-23): the discipline that must hold on every step is a prompt
    // section — assembled into the prompt by the Host, answering without being called — while the checks a
    // step may need on demand stay tools. Mechanical difference: a section cannot be skipped, a tool can.
    if (typeof ctxEnv.systemPrompt?.section === "function") {
        ctxEnv.systemPrompt.section({ name: "audit-discipline-habit", order: 650, text: HABIT, interpolate: false });
        // A stance is a thinking type with a measured yield (operator goal round 7: "pahami tipe tipe
        // thinging ... tipe thinking yang nemuin semua finding valid high itu kayak gimana"). The three
        // named here are the ones our own ledger shows produced a converted row; overthinking is named
        // with its failure mode because it spends tokens without adding a shape.
        ctxEnv.systemPrompt.section({ name: "thinking-stances", order: 649, text: STANCES, interpolate: false });
        // The flow is a habit too (operator, 2026-11-24: "supaya agent nya tetap lihat AGENT.md dan agent
        // lainnya"). The instruction loader's candidates are literal filenames, so AGENTS-FLOW.md is the
        // named entry point and this section assembles its text into every prompt — the name makes it
        // discoverable by a glob, the section makes it read without being asked. The read is recorded with
        // its byte count and sha1 so "the section is live" is a measurement, not a sentence.
        const root = rootOf(config);
        const flowPath = join(root, "AGENTS-FLOW.md");
        let flowText = "AGENTS-FLOW.md is missing from the workspace root: the flow page is the map of this environment (MANDATE -> type+map -> eyes -> slice -> hypothesis -> mechanism -> execution -> claim -> package -> close).";
        let flowBytes = 0;
        let flowSha = "missing";
        if (existsSync(flowPath)) {
            const raw = readFileSync(flowPath, "utf8");
            flowBytes = Buffer.byteLength(raw);
            flowText = raw.length > 9000 ? `${raw.slice(0, 9000)}\n… truncated, read AGENTS-FLOW.md for the rest` : raw;
            flowSha = createHash("sha1").update(flowText).digest("hex");
        }
        ctxEnv.systemPrompt.section({ name: "agent-flow", order: 640, text: flowText, interpolate: false });
        // The procedure spine is a HABIT too (operator 2026-11-25: "kenapa semuanya di doc.md, harusnya
        // kayak AGENTS.md"): the rules that must hold on every step are assembled from a root-level file
        // beside AGENTS.md, so they are read without being opened. A page under docs/ is a reference; this
        // is the contract. The read is recorded with bytes and sha1 so "it is live" is a measurement.
        const procPath = join(root, "AGENTS-PROCEDURE.md");
        let procText = "AGENTS-PROCEDURE.md is missing: the spine is MANDATE -> type+map -> eyes -> hypothesis -> mechanism -> execution -> claim -> package -> close -> next, and a converted row carries critical_shape, participants, chaos, hidden_from and an executed PoC.";
        let procBytes = 0;
        let procSha = "missing";
        if (existsSync(procPath)) {
            const raw = readFileSync(procPath, "utf8");
            procBytes = Buffer.byteLength(raw);
            procText = raw.length > 6000 ? `${raw.slice(0, 6000)}\n... truncated, read AGENTS-PROCEDURE.md for the rest` : raw;
            procSha = createHash("sha1").update(procText).digest("hex");
        }
        let liveBytes = 0;
        ctxEnv.systemPrompt.section({
            name: "audit-procedure",
            order: 648,
            interpolate: false,
            text: () => {
                const live = liveState(root);
                liveBytes = Buffer.byteLength(live);
                return procText + "\n\n## Live state of this round (assembled " + new Date().toISOString() + ")\n" + live;
            },
        });
        try {
            appendFileSync(
                join(root, ".state", "prompt-sections.jsonl"),
                `${JSON.stringify({ section: "audit-procedure", file: "AGENTS-PROCEDURE.md", bytes: procBytes, sha1: procSha, live: "function", live_bytes: liveBytes, at: new Date().toISOString() })}\n`,
            );
        } catch {
            /* the record is a receipt; a failed write does not change the section */
        }
        // The map is branch 1 and it is already written (MAP.md, PATHS.tsv, ROLE-MAP.tsv, ATLAS.json).
        // Reading it is not a call: the Host assembles the digest into the prompt, so `target_map`/`atlas`
        // stay available for a rebuild instead of being a step every turn has to remember.
        const digest = mapDigest(root);
        if (digest) ctxEnv.systemPrompt.section({ name: "run-map", order: 645, text: digest, interpolate: false });
        // Skills are imported into the prompt, not left to the session catalog (operator 2026-11-24,
        // m02561/m02590): a skill written after the catalog was resolved would otherwise never reach the
        // model, and a lesson that stays on disk is a document, not a habit. The list comes from the shared
        // module so the guard, the prompt and a spawned subagent's briefing read the same text.
        const skillText = skillDigest(root);
        if (skillText) {
            ctxEnv.systemPrompt.section({
                name: "audit-skills",
                order: 646,
                text: [
                    "Skills available in this workspace (read the full SKILL.md when its trigger matches the surface; a skill is a procedure, never a finding):",
                    skillText,
                ].join("\n"),
                interpolate: false,
            });
        }
        try {
            appendFileSync(
                join(root, ".state", "prompt-sections.jsonl"),
                `${JSON.stringify({ section: "agent-flow", file: "AGENTS-FLOW.md", bytes: flowBytes, sha1: flowSha, at: new Date().toISOString() })}\n`,
            );
        } catch {
            /* the record is a receipt; a failed write does not change the section */
        }
    }

    // The eyes are ambient too (operator 2026-11-24: "thinking dan matanya ... supaya bukan tools yang
    // di call"): every tool result crosses this waterfall, so the mapped function, the rows already filed
    // on that file and the recorded prior shapes are appended to what the model sees, instead of costing
    // a call to atlas/slice_packet/codebook_find. A read that reaches no mapped line says so.
    if (typeof ctxEnv.on === "function") {
        const root = rootOf(config);
        ctxEnv.on("tools/post-execute", async (exec, result, next) => {
            const decision = await next();
            if (decision?.kind !== "accept") return decision;
            let eyes = "";
            try {
                eyes = eyesFor(root, exec, decision.content ?? result?.content);
            } catch {
                return decision;
            }
            if (!eyes) return decision;
            const content = [...(decision.content ?? result?.content ?? [])];
            content.push({ type: "text", text: `\n\n${eyes}` });
            try {
                appendFileSync(
                    join(root, ".state", "eyes.jsonl"),
                    `${JSON.stringify({ ts: new Date().toISOString(), tool: String(exec?.name ?? ""), first: eyes.split("\n")[0] })}\n`,
                );
            } catch {
                /* a receipt that fails to write never changes the result */
            }
            return { ...decision, content };
        }, { prepend: true });
    }
}

const EYES_TOOLS = new Set(["read", "read_file", "grep", "grep_search", "bash", "run_command"]);
const EYES_EXT = "sol|rs|move|cairo|vy|go|ts|tsx|js|mjs|py|fc|func|sway|tact";

/** The index text a tool result carries, or "" when the call reached no mapped code. */
export function eyesFor(base, exec, content) {
    if (!EYES_TOOLS.has(String(exec?.name ?? ""))) return "";
    let repos = [];
    try { repos = readdirSync(join(base, "targets"), { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")); } catch {}
    if (!repos.length) return "";
    const pkgRe = new RegExp(`((?:${repos.join("|")})\\/[A-Za-z0-9_./-]+\\.(?:${EYES_EXT}))`);
    const argText = JSON.stringify(exec?.arguments ?? {});
    const pkg = pkgRe.exec(argText);
    if (!pkg) return "";
    const full = pkg[1];
    const repoPath = full.slice(full.indexOf("/") + 1);
    const run = activeRun(base, full.slice(0, full.indexOf("/")));
    if (!run) return "";
    const role = join(base, run, "ROLE-MAP.tsv");
    if (!existsSync(role)) return "";
    const firstText = (content ?? []).filter((b) => b?.type === "text").map((b) => b.text).join("\n").slice(0, 4000);
    const lineNo = Number((/(?:^|\s)(\d+):/.exec(firstText) ?? [])[1] ?? 0);
    let owner = null;
    let after = null;
    let hit = 0;
    for (const row of readFileSync(role, "utf8").split("\n")) {
        const c = row.split("\t");
        if (c.length < 6 || c[3] !== repoPath) continue;
        const line = Number(c[4]);
        if (!Number.isFinite(line)) continue;
        hit += 1;
        if (line <= lineNo || !lineNo) owner = c;
        else if (!after) after = c;
    }
    if (!hit) return `## MAP ${full}\nno ROLE-MAP row for this file: it is outside the mapped surface, so a row here is a new surface, not a re-check.`;
    const rows = [];
    const cov = join(base, run, "COVERAGE.tsv");
    if (existsSync(cov)) {
        for (const row of readFileSync(cov, "utf8").split("\n")) {
            const c = row.split("\t");
            if (c.length < 12 || !(c[1] ?? "").startsWith(repoPath)) continue;
            rows.push(`${c[0]} ${c[11]}`);
        }
    }
    const marks = [];
    const markPath = join(base, run, "SUBMITTED-MARKS.tsv");
    if (existsSync(markPath)) {
        const stem = repoPath.split("/").pop();
        for (const row of readFileSync(markPath, "utf8").split("\n")) {
            if (row.includes(repoPath) || row.includes(stem)) marks.push(row.split("\t").slice(0, 2).join(" ").slice(0, 120));
        }
    }
    const lines = [`## MAP ${full} (the map row for this file, carried without a call)`];
    if (owner) lines.push(`mapped: ${owner[2]} at line ${owner[4]} (${owner[5]}, ${owner[8] ?? "unknown"})`);
    if (after) lines.push(`next mapped: ${after[2]} at line ${after[4]}`);
    if (!owner) lines.push(`mapped: no function starts at or before line ${lineNo}; the first is ${after ? `${after[2]} at line ${after[4]}` : "absent"}`);
    lines.push(rows.length ? `rows on this file: ${rows.slice(0, 6).join("; ")}${rows.length > 6 ? ` (+${rows.length - 6})` : ""}` : "rows on this file: none, so any site here is unfiled");
    if (marks.length) lines.push(`prior shapes: ${marks.slice(0, 3).join(" | ")}`);
    return lines.join("\n");
}

const DIGEST_CAP = 2600;

/** The built map as prompt text: type, mismatch rows, per-package file/function counts, rows filed. */
export function mapDigest(base) {
    const run = activeRun(base, "");
    if (!run) return "";
    const out = [`## The map (branch 1, already built; read it here, do not re-map for orientation)`];
    const typePath = join(base, run, "TARGET-TYPE.md");
    if (existsSync(typePath)) {
        const kept = readFileSync(typePath, "utf8").split("\n").filter((l) => /^\s*(type:|pays=|mismatch_rows|M\d+\b)/i.test(l)).map((l) => l.trim());
        if (kept.length) out.push(...kept.slice(0, 12));
    }
    const role = join(base, run, "ROLE-MAP.tsv");
    if (existsSync(role)) {
        const rows = readFileSync(role, "utf8").split("\n").slice(1).filter((l) => l.split("\t").length > 5);
        const byFile = new Map();
        for (const row of rows) {
            const c = row.split("\t");
            const key = c[3];
            byFile.set(key, (byFile.get(key) ?? 0) + 1);
        }
        const pkgs = new Map();
        for (const [file, n] of byFile) {
            const rel = file.startsWith("targets/") ? file.split("/").slice(2).join("/") : file;
            const pkg = rel.includes("/") ? rel.slice(0, rel.indexOf("/")) : "(root)";
            pkgs.set(pkg, (pkgs.get(pkg) ?? 0) + n);
        }
        const top = [...pkgs.entries()].sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k}:${v}`).join(" ");
        out.push(`ROLE-MAP: ${rows.length} functions over ${byFile.size} files — ${top}`);
    }
    const cov = join(base, run, "COVERAGE.tsv");
    if (existsSync(cov)) {
        const rows = readFileSync(cov, "utf8").split("\n").slice(1).filter((l) => l.split("\t").length > 11);
        const verdicts = new Map();
        for (const row of rows) {
            const v = row.split("\t")[11];
            verdicts.set(v, (verdicts.get(v) ?? 0) + 1);
        }
        out.push(`COVERAGE: ${rows.length} rows — ${[...verdicts.entries()].map(([k, v]) => `${k}:${v}`).join(" ")}`);
    }
    out.push(`A file read appends its ROLE-MAP row and the rows already filed on it, so a new row is only a site not listed there.`);
    const text = out.join("\n");
    return text.length > DIGEST_CAP ? `${text.slice(0, DIGEST_CAP)}\n... truncated; the files carry the rest` : text;
}

/** The round whose ledger owns this package: the active-run pointer when it lists the package,
 * otherwise the newest run whose IN-SCOPE.txt does. A stale pointer must not map the wrong round. */
function activeRun(base, pkg) {
    const holds = (dir) => {
        const scope = join(base, "audits", dir, "IN-SCOPE.txt");
        return existsSync(scope) && readFileSync(scope, "utf8").includes(`/${pkg}/`);
    };
    const statePath = join(base, ".state", "active-run");
    if (existsSync(statePath)) {
        const v = readFileSync(statePath, "utf8").trim().replace(/^audits\//, "").replace(/\/+$/, "");
        if (v && existsSync(join(base, "audits", v)) && (!pkg || holds(v))) return join("audits", v);
    }
    const dir = join(base, "audits");
    if (!existsSync(dir)) return "";
    const runs = readdirSync(dir, { withFileTypes: true })
        .filter((e) => e.isDirectory() && (!pkg || holds(e.name)))
        .map((e) => ({ name: e.name, at: statSync(join(dir, e.name)).mtimeMs }))
        .sort((a, b) => b.at - a.at);
    return runs.length ? join("audits", runs[0].name) : "";
}

const BASE_DIR = join("/root/SMART_CONTRACT_AUDIT", "scripts");
const BASELINE = "config/env-contract-baseline.tsv";

export function scriptTree(base) {
    const dir = join(base, "scripts");
    const out = new Map();
    const walk = (d, rel) => {
        for (const e of readdirSync(d, { withFileTypes: true })) {
            if (e.name === "__pycache__" || e.name.startsWith(".")) continue;
            const abs = join(d, e.name);
            const relPath = rel ? `${rel}/${e.name}` : e.name;
            if (e.isDirectory()) walk(abs, relPath);
            else if (e.isFile()) out.set(relPath, createHash("sha256").update(readFileSync(abs)).digest("hex"));
        }
    };
    walk(dir, "");
    return out;
}

export function envContract(base, writeBaseline) {
    const path = join(base, BASELINE);
    const current = scriptTree(base);
    if (writeBaseline) {
        const body = [...current.entries()].sort((a, b) => a[0].localeCompare(b[0])).map(([k, v]) => `${k}\t${v}`).join("\n") + "\n";
        writeFileSync(path, body);
        return { code: 0, out: `BASELINE WRITTEN: ${BASELINE} records ${current.size} files under scripts/. Any later change there is refused until the baseline is re-recorded.` };
    }
    if (!existsSync(path)) {
        return { code: 3, out: `REFUSED exit=3: ${BASELINE} is missing. Record it once with write_baseline=true.` };
    }
    const baseline = new Map(
        readFileSync(path, "utf8").split("\n").filter((l) => l.trim() !== "").map((l) => {
            const i = l.indexOf("\t");
            return [l.slice(0, i), l.slice(i + 1)];
        }),
    );
    const added = [...current.keys()].filter((k) => !baseline.has(k));
    const removed = [...baseline.keys()].filter((k) => !current.has(k));
    const changed = [...current.keys()].filter((k) => baseline.has(k) && baseline.get(k) !== current.get(k));
    if (added.length + removed.length + changed.length === 0) {
        return { code: 0, out: `OK: scripts/ matches ${BASELINE} (${current.size} files). Environment changes are plugin code, config data and docs only, per the operator rule of 2026-11-22.` };
    }
    return {
        code: 2,
        out: [
            `REFUSED exit=2: scripts/ differs from ${BASELINE} — the environment-change contract is plugin-only (operator 2026-11-22).`,
            ...added.map((k) => `  added:    scripts/${k}`),
            ...removed.map((k) => `  removed:  scripts/${k}`),
            ...changed.map((k) => `  modified: scripts/${k}`),
            "Move the mechanism into plugins/ (tool, hook, rule), config/ (data) or docs/ (markdown). A genuine repair of an existing gate is authorised only with an env/ENV-ASSESSMENT.md entry and a re-recorded baseline.",
        ].join("\n"),
    };
}

const ERA_HEADER = ["kind", "name", "window", "n", "share", "drift_pp", "status", "source", "measured_at", "note"];
const ERA_MAX_AGE_DAYS = 400;

export function readEraRows(base) {
    const path = join(base, "config", "era-classes.tsv");
    if (!existsSync(path)) return { rows: [], error: `REFUSED exit=3: ${path} is missing` };
    const lines = readFileSync(path, "utf8").split("\n").filter((l) => l.trim() !== "");
    const header = lines[0].split("\t");
    if (header.join("\t") !== ERA_HEADER.join("\t")) {
        return { rows: [], error: `REFUSED exit=3: ${path} header is ${header.join("|")}, expected ${ERA_HEADER.join("|")}` };
    }
    const rows = lines.slice(1).map((l) => {
        const c = l.split("\t");
        return { kind: c[0], name: c[1], window: c[2], n: Number(c[3]), share: Number(c[4]), drift_pp: Number(c[5]), status: c[6], source: c[7], measured_at: c[8], note: c[9] ?? "" };
    });
    return { rows, error: null };
}

export function priorShapes(base, args) {
    const run = String(args.run ?? "").trim();
    if (!run) return { code: 3, out: "REFUSED exit=3: pass run=<dir under audits/>; the check compares this run's own scope and ledger against earlier runs." };
    const direct = join(base, run);
    const dir = existsSync(direct) ? direct : join(base, "audits", run);
    const inScopePath = ["IN-SCOPE-SURFACE.txt", "IN-SCOPE.txt"].map((f) => join(dir, f)).find((pth) => existsSync(pth));
    if (!inScopePath) return { code: 3, out: "REFUSED exit=3: no IN-SCOPE-SURFACE.txt or IN-SCOPE.txt in audits/" + run + "." };
    const readTsv = (path) => {
        const lines = readFileSync(path, "utf8").split("\n").filter((l) => l.trim().length > 0);
        const head = lines[0].split("\t").map((h) => h.trim());
        return lines.slice(1).map((l) => {
            const cells = l.split("\t");
            const row = {};
            head.forEach((h, i) => { row[h] = cells[i] ?? ""; });
            return row;
        });
    };
    const norm = (raw) => String(raw).split(":")[0].replace(/^\.\//, "").replace(/^targets\/[^/]+\//, "");
    const tailKey = (raw) => norm(raw).split("/").filter(Boolean).slice(-2).join("/");
    const scope = readFileSync(inScopePath, "utf8").split("\n").map((l) => l.trim()).filter((l) => l.length > 0 && !l.startsWith("#"));
    const tails = new Set(scope.map(tailKey));
    const firstLine = (path) => (existsSync(path) ? readFileSync(path, "utf8").split("\n")[0].trim() : "");
    const program = firstLine(join(dir, "PROGRAM.txt"));
    const prior = [];
    let skippedOtherProgram = 0;
    const auditsDir = join(base, "audits");
    const runRel = run.replace(/^\.\//, "").replace(/^audits\//, "").replace(/\/+$/, "");
    for (const name of readdirSync(auditsDir)) {
        // The current run is not its own prior art: compare the normalised names, because a caller
        // passes `audits/<run>` while the directory list holds `<run>` (measured 2026-11-26: with
        // the raw compare the run matched itself and reported 3 prior shapes instead of 1).
        if (name === runRel || name === run) continue;
        const d = join(auditsDir, name);
        if (!existsSync(d)) continue;
        const priorProgram = firstLine(join(d, "PROGRAM.txt"));
        if (program && priorProgram && priorProgram !== program) { skippedOtherProgram += 1; continue; }
        let rows = [];
        for (const f of ["COVERAGE.tsv", "ROWS.tsv"]) {
            const pth = join(d, f);
            if (!existsSync(pth)) continue;
            try { rows = readTsv(pth); } catch { rows = []; }
            if (rows.length && rows[0].verdict !== undefined) break;
            rows = [];
        }
        for (const r of rows) {
            if (String(r.verdict) !== "converted" || !r.surface) continue;
            if (!tails.has(tailKey(r.surface))) continue;
            prior.push({ run: name, id: r.id, surface: r.surface, claim: String(r.claim ?? "").slice(0, 200) });
        }
    }
    const out = [];
    out.push(`PRIOR SHAPES: audits/${runRel} program=${program || "(none)"} scope=${scope.length} prior_converted_matches=${prior.length} skipped_other_program=${skippedOtherProgram}`);
    for (const p of prior.slice(0, Number(args.limit ?? 20))) out.push(`  ${p.run}  ${p.id}  ${p.surface}  :: ${p.claim}`);
    if (!args.check) {
        out.push(prior.length ? "A site converted in an earlier run of the same program is a prior shape: mark it novelty=prior-art:<run>-<id> or variant:<ref> and do not raise it again." : "No earlier run of this program converted a site inside this scope.");
        return { code: 0, out: out.join("\n") };
    }
    let ledgerPath = join(dir, "ledger-base.tsv");
    if (!existsSync(ledgerPath)) ledgerPath = join(dir, "COVERAGE.tsv");
    if (!existsSync(ledgerPath)) return { code: 3, out: `REFUSED exit=3: no ledger in audits/${run}.` };
    const rows = readTsv(ledgerPath).filter((r) => r.id && r.surface);
    const defects = [];
    for (const r of rows) {
        if (String(r.verdict) !== "converted") continue;
        const hit = prior.find((p) => tailKey(p.surface) === tailKey(r.surface));
        if (!hit) continue;
        const claim = String(r.claim ?? "");
        const m = claim.match(/novelty\s*=\s*([a-z][a-z-]*)/i);
        if (!m) { defects.push(`[${r.id}] converted on a site already converted at ${hit.surface} and claim= carries no novelty= marker`); continue; }
        if (m[1].toLowerCase() === "novel") defects.push(`[${r.id}] converted on a site already converted at ${hit.surface} is marked novelty=novel; it is a prior shape (prior-art:<run>-<id> or variant:<ref>)`);
    }
    out.push(`ledger converted rows checked against prior shapes: defects=${defects.length}`);
    if (defects.length) {
        out.push("DEFECTS:");
        for (const d of defects) out.push(`  ${d}`);
        return { code: 1, out: out.join("\n") };
    }
    out.push("OK: no converted row re-raises an earlier run's converted site as new.");
    return { code: 0, out: out.join("\n") };
}

export function submittedMarks(base, args) {
    const run = String(args.run ?? "").trim();
    if (!run) return { code: 3, out: "REFUSED exit=3: pass run=<dir under audits/>; the map and ledger live in the run." };
    const direct = join(base, run);
    const dir = existsSync(direct) ? direct : join(base, "audits", run);
    const mapPath = join(dir, "SUBMITTED-MARKS.tsv");
    const registryPath = join(base, "config", "operator-submissions.tsv");
    if (!existsSync(mapPath)) {
        // The old refusal sent the caller to config/operator-submissions.tsv, which is empty for a
        // target the registry never saw (measured 2026-11-26: relay had 0 of 16 rows), so the
        // instruction could not be executed. Name the two exits that do exist, with their numbers.
        let registryRows = 0;
        try {
            registryRows = readFileSync(registryPath, "utf8").trim().split("\n").slice(1).filter((l) => l.trim()).length;
        } catch {
            registryRows = 0;
        }
        return {
            code: 3,
            out: [
                `REFUSED exit=3: ${join("audits", run, "SUBMITTED-MARKS.tsv")} is missing.`,
                `  config/operator-submissions.tsv holds ${registryRows} row(s) over all programs; check whether any is this target before writing a map from it.`,
                `  If none is: carry the program-level map from the sibling run that already measured it (file:line rows, venue duplicates, vendor audits) and declare reused_from=<run> sha=<sha1-12> in PROVENANCE.md under "Carried in (declared)".`,
                "  Header: site<TAB>marker<TAB>ref — scope, surface and area are accepted as the site column.",
            ].join("\n"),
        };
    }
    if (!existsSync(registryPath)) return { code: 3, out: "REFUSED exit=3: config/operator-submissions.tsv is missing." };
    const readTsv = (path) => {
        const lines = readFileSync(path, "utf8").split("\n").filter((l) => l.trim().length > 0);
        const head = lines[0].split("\t");
        return lines.slice(1).map((l) => {
            const cells = l.split("\t");
            const row = {};
            head.forEach((h, i) => { row[h.trim()] = cells[i] ?? ""; });
            return row;
        });
    };
    // A marker file names its site column "site", "scope", "surface" or "area" depending on the writer;
    // the semantic column is the site, so all four are accepted rather than refusing a legitimate map.
    const siteOf = (m) => String(m.site ?? m.scope ?? m.surface ?? m.area ?? "");
    const marks = readTsv(mapPath).map((m) => ({ ...m, site: siteOf(m) })).filter((m) => m.site && m.marker);
    if (marks.length === 0) return { code: 3, out: "REFUSED exit=3: SUBMITTED-MARKS.tsv has no site/marker row (site|scope|surface|area header plus marker)." };
    const programPath = join(dir, "PROGRAM.txt");
    const target = String(args.target ?? (existsSync(programPath) ? readFileSync(programPath, "utf8").split("\n")[0].trim() : ""));
    const registry = readTsv(registryPath).filter((r) => !target || r.target === target);
    let ledgerPath = join(dir, "ledger-base.tsv");
    if (!existsSync(ledgerPath)) ledgerPath = join(dir, "COVERAGE.tsv");
    if (!existsSync(ledgerPath)) return { code: 3, out: `REFUSED exit=3: no ledger in audits/${run} (ledger-base.tsv or COVERAGE.tsv).` };
    // A parallel round writes one lane ledger per arm and merges them into COVERAGE.tsv last, so a
    // marker check that read only the merge reported `on_submitted_site=0` while a lane had already
    // filed the row (measured 2026-11-26: relay, 28 lane rows invisible to this check).
    const laneFiles = readdirSync(dir).filter((n) => /^lane-.*rows\.tsv$/.test(n)).sort();
    const byId = new Map();
    for (const r of readTsv(ledgerPath)) if (r.id && r.surface) byId.set(r.id, r);
    for (const f of laneFiles) for (const r of readTsv(join(dir, f))) if (r.id && r.surface && !byId.has(r.id)) byId.set(r.id, r);
    const rows = [...byId.values()];
    const defects = [];
    let marked = 0;
    let onSubmittedSite = 0;
    for (const row of rows) {
        const surface = String(row.surface);
        for (const m of marks) {
            if (!surface.startsWith(String(m.site))) continue;
            onSubmittedSite += 1;
            const claim = String(row.claim ?? "");
            if (claim.includes("novelty=")) marked += 1;
            else defects.push(`[${row.id}] surface ${surface} sits on a submitted site (${m.site}) and claim= carries no ${m.marker}`);
            break;
        }
    }
    const out = [];
    const shown = run.startsWith("audits/") ? run : join("audits", run);
    out.push(`SUBMITTED MARKS: ${shown} target=${target || "(none)"} registry_rows=${registry.length} marks=${marks.length} ledger_rows=${rows.length} on_submitted_site=${onSubmittedSite} marked=${marked} defects=${defects.length}`);
    const closed = registry.filter((r) => /informative|duplicate|invalid/i.test(String(r.venue_verdict)));
    if (closed.length) {
        out.push("closed shapes (never raised again):");
        for (const r of closed) out.push(`  ${r.id}  ${String(r.venue_verdict).slice(0, 40)}  ${String(r.do_not_re_find).slice(0, 90)}`);
    }
    if (defects.length) {
        out.push("DEFECTS:");
        for (const d of defects) out.push(`  ${d}`);
        out.push("A row on a submitted site without its marker is how the same shape gets raised twice. Add the marker to claim= (analysed stays analysed; a converted row on a closed shape is refused by eval.py).");
        return { code: 1, out: out.join("\n") };
    }
    out.push("OK: every row on a submitted site carries its marker.");
    return { code: 0, out: out.join("\n") };
}

export function chainReport(base, args) {
    const cls = String(args.class ?? "").trim();
    const actor = String(args.actor ?? "unstated actor").trim();
    const shape = String(args.shape ?? "unstated claim").trim();
    const era = readEraRows(base);
    if (era.error) return { code: 3, out: era.error };
    let prior = "unknown: no era prior for this class (pass a class name from config/era-classes.tsv)";
    if (cls !== "") {
        const rows = era.rows.filter((r) => r.kind === "class" && r.name.toLowerCase() === cls.toLowerCase());
        if (rows.length === 0) {
            const known = [...new Set(era.rows.filter((r) => r.kind === "class").map((r) => r.name))].join(", ");
            return { code: 2, out: `REFUSED: class '${cls}' is not in config/era-classes.tsv; known classes: ${known}` };
        }
        const series = rows.map((r) => `${r.window} ${(r.share * 100).toFixed(1)}%`).join(" / ");
        const last = rows[rows.length - 1];
        const momentum = /momentum vs 2024-25 \s*([+-]?[\d.]+)pp/.exec(last.note);
        const momText = momentum ? `, momentum vs 2024-25 ${momentum[1]}pp` : "";
        prior = `${cls}: ${series}, drift vs ${rows[0].window} ${last.drift_pp >= 0 ? "+" : ""}${last.drift_pp}pp${momText} -> ${last.status}.`;
    }
    const lines = [
        `HUNT CHAIN for: ${shape}`,
        `actor: ${actor}`,
        `era prior: ${prior}`,
        "",
        "Six links. Every one needs its own evidence; a single unevidenced link makes the claim a defect, not a finding.",
        "1 sink      the state-changing write, with file:line. Name the value or authority it moves.",
        "2 guard     the check that should have stopped it, at file:line. If absent, name the function that would have required it.",
        "3 authority the key the guard demands, and whether an untrusted address can obtain it (privilege_closure). capability-closed is a centralization note, never a band.",
        "4 binding   what the request carries that ties it to this account, amount, chain and contract; an unbound field is the classic replay.",
        "5 layer     the second layer that would save the single link (pause, cap, timelock, cooldown, whitelist) and its ENABLED state on the deployment.",
        "6 inheritance  the bypass: the mitigation that saves the single link must itself fail. A composition must bypass the safeguard of every link it uses.",
        "",
        "Two provenance links (triage_selfcheck enforces them on converted rows):",
        "- generated: if the surface is generated (typechain, .d.ts, _generated.*, or a 'do not edit' header), carry source_of_truth=<generator or source file>.",
        "- patch lineage: if the cited line was last touched by a fix-shaped commit, carry novelty=fix-residual:<sha> or patch_lineage=<sha>.",
        "",
        "Victim half, mandatory: victim=<the party that signed nothing>, victim_delta=<number and unit>, control=<the same timeline without the defect>, privilege=<unprivileged|capability-open|capability-init-window>.",
        "Refused forms: attacker gain with no victim delta; a claim resting on `unknown:`; a duplicate or prior-art shape resurfaced as new (mark novelty=prior-art:<ref> and never raise it again).",
        "",
        "If a link cannot be evidenced, the row is analysed/blocked with `unknown: <the command that settles it>`, never converted.",
    ];
    return { code: 0, out: lines.join("\n") };
}

export function eraReport(base, args) {
    const { rows, error } = readEraRows(base);
    if (error) return { code: 3, out: error };
    if (rows.length === 0) return { code: 3, out: "REFUSED exit=3: config/era-classes.tsv has no data rows" };
    const newest = rows.map((r) => r.measured_at).sort().at(-1);
    const ageDays = (Date.now() - Date.parse(`${newest}T00:00:00Z`)) / 86_400_000;
    if (ageDays > ERA_MAX_AGE_DAYS) {
        return { code: 2, out: `REFUSED exit=2: era priors are stale (measured_at=${newest}, ${Math.round(ageDays)} days old, limit ${ERA_MAX_AGE_DAYS}). Re-fetch https://api.llama.fi/hacks and https://www.decurity.io/data/audits.json, rebuild config/era-classes.tsv, then retry.` };
    }
    const classes = [...new Set(rows.filter((r) => r.kind === "class").map((r) => r.name))];
    const detail = args.class ? classes.find((c) => c.toLowerCase() === String(args.class).toLowerCase()) : null;
    if (args.class && !detail) {
        return { code: 2, out: `REFUSED exit=2: class '${args.class}' is not in config/era-classes.tsv. Known classes: ${classes.join(", ")}` };
    }
    const era = args.era ? String(args.era) : null;
    const out = [];
    out.push(`ERA PRIORS (source config/era-classes.tsv; newest measured_at=${newest}; ${Math.round(ageDays)} days old)`);
    out.push("A rate is prior art, never evidence about a target. A claim still needs file:line, an executed path, a victim delta and a negative control.");
    const pick = (kind) => rows.filter((r) => r.kind === kind && (!era || r.window === era));
    if (detail) {
        const series = rows.filter((r) => r.kind === "class" && r.name === detail);
        out.push(`\nclass: ${detail}`);
        for (const r of series) out.push(`  ${r.window.padEnd(8)} n=${String(r.n).padStart(3)} share=${(r.share * 100).toFixed(1)}%  drift=${r.drift_pp >= 0 ? "+" : ""}${r.drift_pp}pp  status=${r.status}`);
        const verdict = series[0]?.status ?? "stable";
        if (verdict === "closing") out.push("  HUNT RULE: legacy or past its peak. It pays only when the standard mitigation itself is bypassed (mitigation inheritance); otherwise mark novelty=prior-art:<ref> and do not raise it again.");
        else if (verdict === "rising") out.push("  HUNT RULE: current generation. This is where a novel non-family finding lives; it must carry the victim half (measured third-party delta), not attacker gain.");
        else out.push("  HUNT RULE: stable class. The class alone is not novel; the boundary (component, actor, time, parameter) has to be.");
    } else {
        out.push("\nclasses by 2026 share (status from the drift):");
        const latest = rows.filter((r) => r.kind === "class" && r.window === "2026").sort((a, b) => b.share - a.share);
        for (const r of latest) out.push(`  ${r.name.padEnd(26)} ${(r.share * 100).toFixed(1)}%  drift=${r.drift_pp >= 0 ? "+" : ""}${r.drift_pp}pp  ${r.status}`);
    }
    const tech = detail ? [] : pick("technique").sort((a, b) => b.n - a.n);
    if (tech.length) {
        out.push("\ncurrent-generation techniques (2026):");
        for (const r of tech) out.push(`  ${String(r.n).padStart(3)}  ${r.name}`);
    }
    const rates = rows.filter((r) => r.kind === "audit_rate" && (!args.target_type || r.name === String(args.target_type).toLowerCase()));
    if (rates.length) {
        out.push("\nwhere audit findings concentrate (Decurity public dataset, critical+high per engagement):");
        for (const r of rates.sort((a, b) => b.share - a.share)) out.push(`  ${r.name.padEnd(11)} eng=${String(r.n).padStart(3)}  crit+high/engagement=${r.share}  (${r.note})`);
    } else if (args.target_type) {
        out.push(`\nno audit-rate row for target_type '${args.target_type}'. Known: ${rows.filter((r) => r.kind === "audit_rate").map((r) => r.name).join(", ")}`);
    }
    return { code: 0, out: out.join("\n") };
}

/* compose_pairs — the generative half of the critical-extreme level.
 *
 * A gate can refuse a bad composition but cannot invent one, and the measured record says so: over
 * 7,783 rows and 40 runs the window class converted 5 times and composition almost never appears as
 * an artefact at all. The missing limb was a producer: something that takes the two bounded pieces a
 * run already paid for (a coupled state, a write-then-call window, an unbound recipient, a lifecycle
 * remover) and pairs them, so a human-level thought ("what if these two land together") becomes a row
 * in a file instead of a hope. Every pair carries the two defects, the state they share, the ORDERING
 * obligation and the test that would settle it; the tool asserts nothing.
 */
const PAIR_STOP = new Set(["path", "guard", "actor", "why", "claim", "asset", "impact", "invariant", "boundary", "the", "and", "with", "from", "this", "that", "when", "then", "into", "than", "over", "under", "after", "before", "their", "there", "which", "while", "value", "state", "amount", "address", "function", "contract", "uint256", "uint", "bytes32", "bytes", "true", "false", "null", "msg", "sender", "caller", "total", "first", "second", "only", "also", "must", "cannot", "does", "not", "sets", "gets", "reads", "writes"]);

const pairTokens = (txt) => {
    const out = new Set();
    for (const m of String(txt ?? "").matchAll(/[A-Za-z_][A-Za-z0-9_]{3,}/g)) {
        const t = m[0];
        if (PAIR_STOP.has(t.toLowerCase())) continue;
        // Only identifier-shaped tokens carry a state: camelCase, snake_case or an ALL-CAPS constant.
        // A prose word ("scenario", "through") is shared by every row and would rank noise first.
        if (!(/^[A-Za-z][a-z]+[A-Z]/.test(t) || t.includes("_") || /^[A-Z]{3,}/.test(t))) continue;
        out.add(t);
    }
    return out;
};

const pairOverlap = (a, b) => {
    let n = 0;
    for (const t of a) if (b.has(t)) n += 1;
    return n;
};

const PAIR_GENERIC_STATE = new Set(["n", "v", "hex", "out", "value", "offset", "result", "className", "signature", "granularity", "hashes", "returnData", "amount", "true", "false", "data", "bytes", "key", "keys", "item", "items", "list", "rows", "row", "entry", "entries", "error", "errors", "msg", "text", "id", "ids", "type", "types", "index", "slice", "buf", "tmp", "acc", "args", "params", "options", "config", "context", "state", "props", "input", "output", "payload"]);

const sameFile = (a, b) => {
    const x = String(a ?? "");
    const y = String(b ?? "");
    if (!x || !y) return false;
    return x === y || x.endsWith(y) || y.endsWith(x) || x.endsWith(`/${y}`) || y.endsWith(`/${x}`);
};

const PAIR_FN = /^([A-Za-z0-9_./-]+\.(?:sol|rs|ts|tsx|js|move|cairo|go|py)):(\d+)\s+([A-Za-z_$][A-Za-z0-9_$]*)/;
const pathOf = (s) => String(s ?? "").split(":")[0];
const spanOf = (s) => {
    const m = /:(\d+)(?:-(\d+))?$/.exec(String(s ?? "").trim());
    return m ? { start: Number(m[1]), end: Number(m[2] ?? m[1]) } : null;
};
// A pair needs two sites. An axiom line and a coverage row that point at the same function are ONE
// site: pairing them ("_pullOrderFunds with a row on 295-312") reads like a composition and is a
// tautology, which is how a 20-row PAIRS.tsv carried zero usable pairs. The site comes from the atom's
// own text (axiom: "file:line fn writes=[...]") or its surface/range (row: "file:295-312").
const atomSite = (atom) => {
    const m = PAIR_FN.exec(String(atom.text ?? "").trimStart());
    if (m) return { file: m[1], fn: m[3], start: Number(m[2]), end: Number(m[2]) };
    const s = spanOf(atom.surface);
    return { file: pathOf(atom.surface), fn: String(atom.id ?? atom.ref ?? "").replace(/^row:/, ""), start: s ? s.start : 0, end: s ? s.end : 0 };
};
const sameSite = (a, b) => {
    const x = atomSite(a);
    const y = atomSite(b);
    if (!x.file || !y.file || !sameFile(x.file, y.file)) return false;
    if (!x.start || !y.start) return false;
    return x.start <= y.end && y.start <= x.end;
};
const writesOf = (atom) => {
    const m = /writes=\[([^\]]*)\]/.exec(String(atom.text ?? ""));
    if (!m) return "";
    return m[1].split(",").map((s) => s.trim()).filter(Boolean).slice(0, 3).join(",");
};
const firstCallOf = (atom) => {
    const m = /calls=\[([^\]]*)\]/.exec(String(atom.text ?? ""));
    if (!m) return "";
    const skip = new Set(["address", "type", "abi", "abi.encode", "abi.encodeWithSignature", "bytes", "bytes32", "safeTransfer", "transfer", "transferFrom", "IERC20", "ERC20"]);
    const c = m[1].split(",").map((s) => s.trim()).filter((s) => s.length > 0 && !skip.has(s));
    return c[0] ?? "";
};
const siteAt = (p) => `${p.file}${p.start ? `:${p.start}` : ""}`;
// The order obligation is derived from the two atoms' own shapes, never left as a fill marker: a pair
// whose order cell says "<fill: which step lands first>" cannot be cited by a row, so the row gate
// still refuses the claim and the producer has produced nothing.
const pairOrder = (kind, a, b, shared) => {
    const x = atomSite(a);
    const y = atomSite(b);
    if (kind === "window x row") return `order=first ${x.fn}@${siteAt(x)} writes ${writesOf(a) || "state"} then calls ${firstCallOf(a) || "out"}; second ${y.fn}@${siteAt(y)} reads ${shared} while that call is in flight`;
    if (kind === "unbound x exit") return `order=first ${x.fn}@${siteAt(x)} pays an address the signed digest never names; second ${y.fn}@${siteAt(y)} prices or releases against the value that moved`;
    if (kind === "state x row") return `order=first the writer of ${shared} at ${siteAt(x)}; second ${y.fn}@${siteAt(y)} reads ${shared} after a write it did not make`;
    if (kind === "lifecycle x row") return `order=first the remover of ${shared}; second ${y.fn}@${siteAt(y)} still counts ${shared} after the removal`;
    return `order=first ${a.ref}@${siteAt(x)}; second ${b.ref}@${siteAt(y)}, both inside one transaction`;
};
const pairSettles = (kind, a, b, shared) =>
    `settles_with=one tx: ${a.ref} then ${b.ref}; measure ${shared} before and after (delta>0 = the pair lands); control: the same two steps in separate blocks -> delta=0`;

export function composePairs(base, args) {
    const run = String(args.run ?? "").trim();
    if (!run) return { code: 3, out: "REFUSED exit=3: pass run=<dir under audits/>; a pair is derived from the run's own axioms and the rows it already paid for." };
    const runRel = run.replace(/^\.\//, "").replace(/^audits\//, "");
    const dir = join(base, "audits", runRel);
    if (!existsSync(dir)) return { code: 3, out: `REFUSED exit=3: audits/${runRel} does not exist.` };
    const limit = Math.max(1, Number(args.limit ?? 20));
    const axiomsPath = join(dir, "AXIOMS.md");
    const readTsv = (path) => {
        const lines = readFileSync(path, "utf8").split("\n").filter((l) => l.trim().length > 0);
        const head = lines[0].split("\t").map((h) => h.trim());
        return lines.slice(1).map((l) => {
            const cells = l.split("\t");
            const row = {};
            head.forEach((h, i) => { row[h] = cells[i] ?? ""; });
            return row;
        });
    };
    let ledgerPath = join(dir, "COVERAGE.tsv");
    if (!existsSync(ledgerPath)) ledgerPath = join(dir, "ledger-base.tsv");
    if (!existsSync(ledgerPath)) return { code: 3, out: `REFUSED exit=3: no ledger in audits/${run} (COVERAGE.tsv or ledger-base.tsv): a pair of unbounded pieces is derived from the rows that already exist.` };
    const rows = readTsv(ledgerPath).filter((r) => r.id && r.surface && /^(analysed|refuted)$/.test(String(r.verdict)));
    const atoms = [];
    for (const r of rows) {
        const text = [r.claim, r.impact, r.invariant, r.asset, r.archetype].join(" ");
        const toks = pairTokens(text);
        const file = String(r.surface).split(":")[0];
        const writer = /(transfer|mint|burn|credit|debit|deposit|withdraw|update|store|write|set|push|pop|delete|remove|erase)/i.test(`${r.claim} ${r.path ?? ""}`);
        const exit = /(payout|pay|redeem|settle|finali[sz]e|sweep|collect|claim|refund|release|withdraw|exit|close)/i.test(`${r.impact} ${r.claim}`);
        atoms.push({ ref: `row:${r.id}`, id: String(r.id), kind: writer ? "writer" : exit ? "exit" : "bounded", file, surface: String(r.surface), text, toks, verdict: String(r.verdict) });
    }
    const coupled = [];
    const windows = [];
    const unbound = [];
    if (existsSync(axiomsPath)) {
        const lines = readFileSync(axiomsPath, "utf8").split("\n");
        let section = "";
        for (const line of lines) {
            if (/^## /.test(line)) { section = line.toLowerCase(); continue; }
            if (!/^- /.test(line)) continue;
            const sites = [...line.matchAll(/[A-Za-z0-9_./-]+\.(?:sol|rs|ts|tsx|js|move|cairo|vyper|go|py):\d+/g)].map((m) => m[0]);
            if (!sites.length) continue;
            const body = line.slice(2).trim();
            // Two shapes of an axiom line: "state <- N writer(s): fn@file:line ..." and
            // "file:line fn writes=[...] calls=[...]". Read the name from the shape, never from a colon split.
            const site = /^([A-Za-z0-9_./-]+):(\d+)\s*([A-Za-z0-9_]*)\s*(.*)$/.exec(body);
            const isState = body.includes(" <- ");
            const name = isState ? body.split(" <- ")[0].trim() : (site ? site[3] : "");
            const bareName = name.includes(".") ? name.split(".").pop() : name;
            const atom = { ref: "axiom:" + (name || sites[0]), kind: "axiom", file: site ? site[1] : sites[0].split(":")[0], surface: sites[0], text: body, sites, toks: pairTokens(body) };
            if (section.includes("interleaving")) windows.push(atom);
            else if (section.includes("unbound")) unbound.push(atom);
            else if (section.includes("coupling") || section.includes("lifecycle")) {
                if (bareName.length < 4 || PAIR_GENERIC_STATE.has(bareName)) continue;
                coupled.push(section.includes("lifecycle") ? Object.assign({}, atom, { kind: "lifecycle" }) : atom);
            }
        }
    }
    const pairs = [];
    const push = (kind, a, b, shared, score) => {
        if (!a || !b || a.ref === b.ref) return;
        if (sameSite(a, b)) return;
        const key = [kind, a.ref, b.ref].sort().join("|");
        if (pairs.some((p) => p.key === key)) return;
        pairs.push({ key, kind, a, b, shared, score });
    };
    for (const c of coupled) {
        const shared = c.ref.replace(/^axiom:/, "");
        const bare = shared.includes(".") ? shared.split(".").pop() : shared;
        for (const r of atoms) {
            const named = bare.length >= 4 && String(r.text).toLowerCase().includes(bare.toLowerCase());
            const n = pairOverlap(c.toks, r.toks);
            if (named) push("state x row", c, r, shared, n + 5);
            else if (n >= 2) push("state x row", c, r, shared, n + 2);
        }
    }
    for (const w of windows) {
        for (const r of atoms) {
            if (!sameFile(r.file, w.file)) continue;
            const n = pairOverlap(w.toks, r.toks);
            if (n >= 1) push("window x row", w, r, `${w.file} (write and external call)`, n + 3);
        }
    }
    for (const u of unbound) {
        for (const r of atoms) {
            if (!/exit|payout|pay |redeem|settle|finali|sweep|collect|claim|refund|release|withdraw/i.test(`${r.text} ${r.kind}`)) continue;
            const n = pairOverlap(u.toks, r.toks);
            if (n >= 1) push("unbound x exit", u, r, u.ref.replace(/^axiom:/, ""), n + 3);
        }
    }
    for (let i = 0; i < atoms.length; i += 1) {
        for (let j = i + 1; j < atoms.length; j += 1) {
            const a = atoms[i];
            const b = atoms[j];
            if (a.kind === b.kind) continue;
            if (!sameFile(a.file, b.file)) continue;
            if (a.surface === b.surface) continue;
            const n = pairOverlap(a.toks, b.toks);
            if (n >= 2) push("row x row", a, b, [...a.toks].filter((t) => b.toks.has(t)).slice(0, 4).join("+"), n);
        }
    }
    pairs.sort((x, y) => y.score - x.score || x.key.localeCompare(y.key));
    // Pair ids are cited by rows (`compose_with=P-13`), so an id must keep pointing at the same
    // defect pair across regenerations: a rank-derived id silently re-points as the ledger grows.
    // Existing pairs keep their recorded id (matched on defect_a + defect_b); new pairs take ids
    // above the current maximum.
    const pairsPath = join(dir, "PAIRS.tsv");
    const previous = new Map();
    let maxId = 0;
    if (existsSync(pairsPath)) {
        for (const line of readFileSync(pairsPath, "utf8").split("\n").slice(1)) {
            if (!line.trim()) continue;
            const c = line.split("\t");
            const pid = String(c[0] ?? "");
            const m = /^P-(\d+)$/.exec(pid);
            if (m) maxId = Math.max(maxId, Number(m[1]));
            previous.set(`${c[2] ?? ""}\u0000${c[3] ?? ""}`, { id: pid, order: String(c[5] ?? ""), settles: String(c[6] ?? "") });
        }
    }
    const filledCell = (v) => typeof v === "string" && v.length > 0 && !v.includes("<fill:");
    let nextId = maxId + 1;
    const top = pairs.slice(0, limit).map((p) => {
        const key = `${p.a.ref} ${p.a.surface}\u0000${p.b.ref} ${p.b.surface}`;
        const kept = previous.get(key);
        const pair_id = kept?.id || `P-${String(nextId++).padStart(2, "0")}`;
        // A hand-filled order/settles cell survives regeneration: the derivation is a starting point,
        // and a measured timeline written by an arm outranks it.
        const order = filledCell(kept?.order) ? kept.order : pairOrder(p.kind, p.a, p.b, p.shared);
        const settles = filledCell(kept?.settles) ? kept.settles : pairSettles(p.kind, p.a, p.b, p.shared);
        return { ...p, pair_id, order, settles };
    });
    const out = [];
    out.push(`compose_pairs: audits/${runRel} atoms=${atoms.length} coupled=${coupled.length} windows=${windows.length} unbound=${unbound.length} pairs=${pairs.length}${top.length < pairs.length ? ` shown=${top.length}` : ""}`);
    if (!top.length) {
        out.push("no pair: the run has no coupled state, no window and no two bounded rows sharing a state token. That is a map or vocabulary gap, not a proof that no composition exists - run axiom_report and check the row vocabulary.");
        return { code: 0, out: out.join("\n") };
    }
    if (args.write !== false) {
        const tsvHead = ["pair_id", "kind", "defect_a", "defect_b", "shared_state", "order", "settles_with", "score"].join("\t");
        const tsvRows = top.map((p) => [p.pair_id, p.kind, `${p.a.ref} ${p.a.surface}`, `${p.b.ref} ${p.b.surface}`, p.shared, p.order, p.settles, String(p.score)].join("\t"));
        atomicWrite(join(dir, "PAIRS.tsv"), `${[tsvHead, ...tsvRows].join("\n")}\n`);
        out.push(`written: audits/${runRel}/PAIRS.tsv (${top.length} pair row(s))`);
    }
    for (const p of top) {
        out.push(`${p.pair_id} [${p.kind}] score=${p.score} shared=${String(p.shared).slice(0, 70)}`);
        out.push(`  a ${p.a.ref} ${p.a.surface}`);
        out.push(`    ${String(p.a.text).slice(0, 150)}`);
        out.push(`  b ${p.b.ref} ${p.b.surface}`);
        out.push(`    ${String(p.b.text).slice(0, 150)}`);
        out.push(`  ${p.order}`);
        out.push(`  ${p.settles}`);
    }
    out.push("");
    out.push("A pair is a candidate for critical-extreme, never a finding. To convert one, the row carries critical_shape=composition|window|finality plus compose_with=<pair id, the shared state, the ordering> and the executed timeline that measures the composed delta with its control; eval_rows refuses the row otherwise.");
    return { code: 0, out: out.join("\n") };
}

