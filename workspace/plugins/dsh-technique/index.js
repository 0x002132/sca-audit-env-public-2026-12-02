/**
 * dsh-technique — the environment measures which technique pays, from its own ledgers.
 *
 * The stagnation the operator named ("lingkungan nggak berkembang") has a measurable shape: the
 * workspace has 40 runs and 7,783 rows, and no artefact says which audit technique converted. The
 * `archetype` column is free text ("window", "F04 digest-vs-payload field binding", "file-disposition"),
 * so a round can repeat an instrument that has never paid and no gate notices. This tool maps every row
 * onto one controlled technique vocabulary, measures yield per technique over the whole history, names
 * the techniques that are dead weight (many rows, zero conversions) and the next technique a run should
 * staff, and turns the 2,004 refuted rows that carry `defeat=` into a per-run LESSONS.md so the next arm
 * inherits the kill rules instead of re-deriving them.
 *
 * Deterministic: regex classification over ledger cells, arithmetic over counts. No model, no corpus.
 *
 * Tools:
 *   technique_ledger  build   measure every audit row into config/technique-ledger.{json,tsv}
 *                     show    the measured table, dead techniques and the unclassified share
 *                     next    the technique the run should staff next, with the exact team_register line
 *                     lessons write <run>/LESSONS.md from the refuted rows' defeat= lines
 */
import { existsSync, readdirSync, readFileSync, statSync, writeFileSync, mkdirSync } from "node:fs";
import { atomicWrite } from "../dsh-thinking/io.js";
import { join } from "node:path";
import z from "@deepseek-ai/schemastery";
import { defineTool } from "@deepseek-ai/dsh-tools";

export const name = "technique";
export const inject = ["tools"];
export const Config = z.object({
    root: z.string().default("/root/SMART_CONTRACT_AUDIT"),
});

const MAX_TEXT = 16000;
const text = (v) => (typeof v === "string" ? v : JSON.stringify(v, null, 2));
const cap = (s) => {
    const v = text(s);
    return v.length > MAX_TEXT ? v.slice(0, MAX_TEXT) + "\n...[truncated]" : v;
};

// One controlled vocabulary, derived from the instruments the workspace already declares
// (docs/ARM-MODES.md) and the thinking stages (docs/THINKING.md). Order matters: the first family that
// matches names the technique, so a specific shape ("digest field binding") is not swallowed by a
// generic word ("state").
const TECHNIQUES = [
    ["window", [/window/i, /interleav/i, /cross-step/i, /between two/i, /two steps/i, /ordering of/i, /timing/i]],
    ["differential", [/differential/i, /digest/i, /payload/i, /field binding/i, /binding/i, /diverg/i, /sibling/i, /announc/i, /measured/i]],
    ["capability", [/capabilit/i, /privilege/i, /access[- ]control/i, /authorit/i, /role/i, /permission/i]],
    ["quote", [/quote/i, /oracle/i, /price/i, /rate/i, /slippage/i, /attest/i]],
    ["history", [/history/i, /patch/i, /fix/i, /commit/i, /upgrade/i, /version/i]],
    ["execution", [/execut/i, /\bpoc\b/i, /forge/i, /\btest\b/i, /harness/i, /reproduc/i]],
    ["invariant", [/invariant/i, /account/i, /identity/i, /\bsum\b/i, /balance/i, /ledger/i, /coupling/i, /desync/i, /\bstate\b/i]],
];
// Text that names no hunt. Counted separately, never averaged into a yield: a scope row or a getter
// listing is a disposition, not a technique, and 2,899 such rows would otherwise dominate the table.
const NON_HUNT = [/^scope$/i, /declaration/i, /file-disposition/i, /^getter$/i, /interface/i, /deps-sweep/i, /^none$/i, /^contract$/i, /^library$/i, /^module$/i, /off-chain helper/i];

function classify(value) {
    const t = String(value ?? "");
    if (NON_HUNT.some((p) => p.test(t))) return "non-hunt";
    for (const [name, pats] of TECHNIQUES) if (pats.some((p) => p.test(t))) return name;
    return "unclassified";
}

function readLedgers(base) {
    const dir = join(base, "audits");
    if (!existsSync(dir)) return { runs: 0, rows: [] };
    const rows = [];
    let runs = 0;
    for (const r of readdirSync(dir)) {
        const d = join(dir, r);
        if (!statSync(d).isDirectory()) continue;
        const files = readdirSync(d).filter((f) => /^COVERAGE.*\.tsv$/.test(f));
        if (!files.length) continue;
        runs++;
        const seen = new Set();
        for (const f of files) {
            const lines = readFileSync(join(d, f), "utf8").split("\n").filter((l) => l.trim());
            const head = lines[0].split("\t");
            const at = (n) => (head.indexOf(n) >= 0 ? head.indexOf(n) : null);
            const get = (c, i) => (i === null ? "" : (c[i] ?? ""));
            const ii = at("id"), ai = at("archetype"), vi = at("verdict"), cli = at("claim"), ei = at("evidence"), mi = at("mechanism"), si = at("surface");
            for (const line of lines.slice(1)) {
                const c = line.split("\t");
                const id = get(c, ii) || line.slice(0, 24);
                if (see(seen, `${r}|${id}`)) continue;
                const verdict = String(get(c, vi)).trim();
                rows.push({
                    run: r,
                    id,
                    technique: classify(c[ai]),
                    archetype: String(get(c, ai)).trim().slice(0, 80),
                    verdict,
                    converted: verdict === "converted",
                    refuted: verdict === "refuted",
                    evidence: (() => { const v = Number(get(c, ei)); return Number.isFinite(v) && v >= 0 && v <= 4 ? v : null; })(),
                    mechanism: String(get(c, mi)).trim(),
                    claim: String(get(c, cli)).trim(),
                    surface: String(get(c, si)).trim(),
                });
            }
        }
    }
    return { runs, rows };
}
function see(set, k) {
    if (set.has(k)) return true;
    set.add(k);
    return false;
}

/** A technique's lifetime yield hides the generation it belongs to: a class that paid in an older
 *  generation and has converted nothing since is not evidence for the next arm. `window_days` splits
 *  the ledger by the mtime of each run's COVERAGE.tsv, so 'dead weight' is measured against the recent
 *  window rather than against all history. */
function recentRuns(base, days) {
    const set = new Set();
    const cut = Date.now() - days * 86400000;
    let dirs = [];
    try {
        dirs = readdirSync(join(base, "audits"));
    } catch {
        return set;
    }
    for (const d of dirs.slice(0, 400)) {
        const f = join(base, "audits", d, "COVERAGE.tsv");
        try {
            if (statSync(f).mtimeMs >= cut) set.add(d);
        } catch {
            /* a run without a ledger is not in the window */
        }
    }
    return set;
}

function summarise(rows) {
    const by = new Map();
    for (const r of rows) {
        if (!by.has(r.technique)) by.set(r.technique, { rows: 0, converted: 0, refuted: 0, runs: new Set(), mechanisms: new Set(), ev: 0, evn: 0 });
        const s = by.get(r.technique);
        s.rows++;
        if (r.evidence !== null) { s.ev += r.evidence; s.evn++; }
        if (r.converted) s.converted++;
        if (r.refuted) s.refuted++;
        s.runs.add(r.run);
        if (r.mechanism) s.mechanisms.add(r.mechanism);
    }
    const rec = new Map();
    for (const r of rows) {
        if (!r.recent) continue;
        const c = rec.get(r.technique) ?? { rows: 0, converted: 0 };
        c.rows += 1;
        if (r.converted) c.converted += 1;
        rec.set(r.technique, c);
    }
    return [...by.entries()]
        .map(([technique, s]) => ({
            technique,
            rows: s.rows,
            converted: s.converted,
            refuted: s.refuted,
            runs: s.runs.size,
            mean_evidence: s.evn ? Number((s.ev / s.evn).toFixed(2)) : 0,
            yield: Number((s.converted / s.rows).toFixed(4)),
            mechanisms: [...s.mechanisms].slice(0, 6),
            recent_rows: rec.get(technique)?.rows ?? 0,
            recent_converted: rec.get(technique)?.converted ?? 0,
            recent_yield: Number(((rec.get(technique)?.converted ?? 0) / Math.max(1, rec.get(technique)?.rows ?? 0)).toFixed(4)),
        }))
        .sort((a, b) => b.yield - a.yield || b.rows - a.rows);
}

function lessonsOf(rows, limit) {
    const out = [];
    for (const r of rows) {
        if (!r.refuted) continue;
        const m = r.claim.match(/defeat=([^\s;]+)/);
        if (!m) continue;
        out.push({ run: r.run, id: r.id, technique: r.technique, defeat: m[1], mechanism: r.mechanism, claim: r.claim.replace(/\s+/g, " ").slice(0, 160) });
    }
    return out.slice(0, limit ?? 400);
}

const MODE_OF = {
    window: "window",
    differential: "differential",
    capability: "capability",
    quote: "quote",
    history: "history",
    execution: "execution",
    invariant: "invariant",
};

/** pays-recent beats pays-stale: a technique whose conversions all predate the recent window is a
 *  historical instrument, and the next arm should know that before it repeats it. */
function statusOf(t, dead) {
    if (t.technique === "non-hunt") return "not-a-hunt";
    if (dead.some((d) => d.technique === t.technique)) return "dead-weight";
    if (t.recent_converted > 0) return "pays-recent";
    if (t.converted > 0) return "pays-stale";
    return "unproven";
}

export function apply(ctx, config) {
    const cfg = Object.assign({}, Config(), config ?? {});
    const base = () => String(cfg.root ?? process.cwd());

    ctx.tools.register(
        defineTool({
            name: "technique_ledger",
            description:
                "Measure which audit technique actually converted, from the workspace's own ledgers, instead of " +
                "remembering it. Actions: build (classify every row of every run onto one controlled technique " +
                "vocabulary and write config/technique-ledger.{json,tsv}); show (the measured table, the dead " +
                "techniques that carry many rows and zero conversions, and the unclassified share); next (the " +
                "technique a run should staff next, with the exact team_register line and the eyes to read, chosen " +
                "from measured yield and what this run has not used yet); lessons (write <run>/LESSONS.md from the " +
                "refuted rows' defeat= lines, so the next arm inherits the kill rules). A technique with many rows " +
                "and no conversion is dead weight, not a habit.",
            parameters: {
                action: { type: "string", description: "build | show | next | lessons" },
                run: { type: "string", description: "Run directory under audits/ (next, lessons)." },
                program: { type: "string", description: "Optional program/type filter for show and lessons." },
                limit: { type: "string", description: "Max rows (default 40)." },
            },
            output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: cap(v) }] },
            async execute(args) {
                const action = String(args?.action ?? "show").toLowerCase();
                const limit = Number(args?.limit ?? 40);
                if (action === "build" || action === "show") {
                    const { runs, rows } = readLedgers(base());
                    if (!rows.length) return "technique_ledger: no COVERAGE ledger found under audits/";
                    const days = Number(args?.window_days ?? 7);
                    const recent = recentRuns(base(), days);
                    for (const r of rows) r.recent = recent.has(r.run);
                    const table = summarise(rows);
                    const dead = table.filter((t) => t.technique !== "non-hunt" && t.rows >= 60 && t.converted === 0 && t.recent_converted === 0);
                    const hunts = table.filter((t) => t.technique !== "non-hunt");
                    const unclassified = table.find((t) => t.technique === "unclassified");
                    const total = rows.length;
                    const conv = rows.filter((r) => r.converted).length;
                    if (action === "build") {
                        const outDir = join(base(), "config");
                        const payload = {
                            generated_from: "audits/*/COVERAGE*.tsv",
                            runs,
                            rows_total: total,
                            converted_total: conv,
                            techniques: table,
                            dead: dead.map((d) => d.technique),
                            unclassified_rows: unclassified?.rows ?? 0,
                            vocabulary: TECHNIQUES.map(([n]) => n),
                        };
                        atomicWrite(join(outDir, "technique-ledger.json"), JSON.stringify(payload, null, 2) + "\n");
                        atomicWrite(
                            join(outDir, "technique-ledger.tsv"),
                            ["technique\trows\tconverted\tyield\truns\tmean_evidence\trecent_rows\trecent_converted\trecent_yield\tmechanisms\tstatus"]
                                .concat(
                                    table.map((t) =>
                                        [
                                            t.technique,
                                            t.rows,
                                            t.converted,
                                            t.yield,
                                            t.runs,
                                            t.mean_evidence,
                                            t.recent_rows,
                                            t.recent_converted,
                                            t.recent_yield,
                                            t.mechanisms.join(","),
                                            statusOf(t, dead),
                                        ].join("\t"),
                                    ),
                                )
                                .join("\n") + "\n",
                        );
                    }
                    return cap(
                        [
                            `technique_ledger: runs=${runs} rows=${total} converted=${conv} (${((conv / total) * 100).toFixed(2)}%) ${action === "build" ? "-> config/technique-ledger.{json,tsv}" : ""}`,
                            "technique            rows  conv  yield  runs  ev   recent  status",
                            ...table.map((t) =>
                                `${t.technique.padEnd(18)} ${String(t.rows).padStart(5)} ${String(t.converted).padStart(5)}  ${t.yield.toFixed(3)} ${String(t.runs).padStart(5)}  ${t.mean_evidence.toFixed(1)}  ${String(t.recent_converted).padStart(4)}/${String(t.recent_rows).padEnd(4)} ${statusOf(t, dead)}`,
                            ),
                            dead.length
                                ? `dead weight: ${dead.map((d) => `${d.technique} (${d.rows} rows, 0 converted)`).join("; ")} - a technique that never converted on our own ledgers is replaced or re-instrumented, not repeated`
                                : "dead weight: none",
                            `unclassified rows: ${unclassified?.rows ?? 0} of ${total} (${(((unclassified?.rows ?? 0) / total) * 100).toFixed(1)}%) - free-text archetypes the vocabulary does not cover; the fix is to name the technique in the row, not to widen the vocabulary`,
                            `positive techniques: ${hunts.filter((t) => t.converted).map((t) => `${t.technique} ${t.converted}/${t.rows}`).join(", ") || "none"}`,
                        ].join("\n"),
                    );
                }

                const runRel = String(args?.run ?? "").replace(/^\/+/, "").replace(/^audits\//, "").replace(/\/+$/, "");
                const runDir = join(base(), "audits", runRel);
                if (!runRel || !existsSync(runDir)) return `technique_ledger: REFUSED - run '${args?.run ?? ""}' is not a directory under audits/`;
                const { rows } = readLedgers(base());
                const inRun = rows.filter((r) => r.run === runRel);
                if (!inRun.length) return `technique_ledger: REFUSED - ${runRel} has no COVERAGE rows to reason from`;
                const usedByRun = new Map();
                for (const r of inRun) usedByRun.set(r.technique, (usedByRun.get(r.technique) ?? 0) + 1);
                const table = summarise(rows);
                const positive = table.filter((t) => t.technique !== "non-hunt" && t.technique !== "unclassified" && t.converted > 0);
                const call = (t) => {
                    const mode = MODE_OF[t.technique] ?? "invariant";
                    return `team_register run=${runRel} agent=<arm> lane=<lane> mode=${mode} files=<GROUPS.tsv surface>`;
                };

                if (action === "lessons") {
                    const all = lessonsOf(inRun, limit * 20);
                    if (!all.length) return `technique_ledger: ${runRel} has no refuted row with defeat= - nothing to inherit`;
                    const byTech = new Map();
                    for (const l of all) {
                        if (!byTech.has(l.technique)) byTech.set(l.technique, []);
                        byTech.get(l.technique).push(l);
                    }
                    const p = join(runDir, "LESSONS.md");
                    const lines = [
                        `# LESSONS — ${runRel}`,
                        "",
                        "The kill rules this run already paid for. An arm reads these before writing a hypothesis: each",
                        "line is a site and the `defeat=` that ends that shape, so the next hypothesis starts past it.",
                        "",
                        `rows: ${inRun.length}; refuted with defeat=: ${all.length}`,
                        "",
                    ];
                    for (const [tech, items] of [...byTech.entries()].sort((a, b) => b[1].length - a[1].length)) {
                        lines.push(`## ${tech} (${items.length})`, "");
                        for (const i of items.slice(0, limit)) {
                            lines.push(`- \`${i.id}\` defeat=\`${i.defeat}\`${i.mechanism ? ` ${i.mechanism}` : ""} - ${i.claim}`);
                        }
                        lines.push("");
                    }
                    atomicWrite(p, lines.join("\n"));
                    return cap(
                        [
                            `technique_ledger lessons: ${runRel}/LESSONS.md`,
                            `rows=${inRun.length} lessons=${all.length} techniques=${byTech.size}`,
                            ...[...byTech.entries()].sort((a, b) => b[1].length - a[1].length).map(([t, v]) => `- ${t}: ${v.length} kill rule(s)`),
                        ].join("\n"),
                    );
                }

                // next: the technique this run has not staffed yet, ranked by measured yield.
                const { rows: allRows } = readLedgers(base());
                const days2 = Number(args?.window_days ?? 7);
                const recent2 = recentRuns(base(), days2);
                for (const r of allRows) r.recent = recent2.has(r.run);
                const table2 = summarise(allRows);
                const positive2 = table2
                    .filter((t) => t.technique !== "non-hunt" && t.technique !== "unclassified" && t.converted > 0)
                    .sort((a, b) => b.recent_yield - a.recent_yield || b.recent_converted - a.recent_converted || b.yield - a.yield);
                const unstaffed = positive2.filter((t) => !usedByRun.has(t.technique));
                const quietStaffed = positive2.filter((t) => usedByRun.has(t.technique) && t.recent_converted === 0);
                const staffed = [...usedByRun.keys()].filter((t) => t !== "non-hunt" && t !== "unclassified");
                return cap(
                    [
                        `technique_ledger next: ${runRel} rows=${inRun.length} techniques_used=${staffed.join(",") || "none"}`,
                        unstaffed.length
                            ? `next technique: ${unstaffed[0].technique} (measured ${unstaffed[0].converted}/${unstaffed[0].rows} converted on our ledgers)`
                            : `next technique: none unstaffed - every technique that has ever converted is already in this run, so the gap is a GROUP or an unread component, not another instrument${quietStaffed.length ? `; staffed but quiet in the last ${Number(args?.window_days ?? 7)}d: ${quietStaffed.map((t) => `${t.technique} (0/${t.recent_rows})`).join(", ")}` : ""}`,
                        unstaffed.length ? call(unstaffed[0]) : `group_next run=${runRel}`,
                        unstaffed.length
                            ? `read through the eyes: atlas run=${runRel}; slice_packet run=${runRel} file=<surface>`
                            : `read through the eyes: group_next run=${runRel} ledger=audits/${runRel}/COVERAGE.tsv, then slice_packet on the group surface`,
                        `instrument rule: a round staffs at least two instruments (docs/ARM-MODES.md) and two live arms never share a mode; this run has ${staffed.length}`,
                    ].join("\n"),
                );
            },
        }),
    );
}
