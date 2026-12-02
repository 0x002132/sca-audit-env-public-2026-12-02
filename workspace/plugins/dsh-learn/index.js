/**
 * dsh-learn — the session-native self-improvement loop.
 *
 * The failure this replaces: an environment whose knowledge arrives only when the model chooses to
 * call a tool. Measured 2026-11-25: plugin share 11.5% of logged calls, ad-hoc bash 48.6%, eyes 1.6%
 * of calls. A lesson that needs a tool call is a lesson that is skipped.
 *
 * This plugin needs no call. It has two automatic limbs and one curation tool:
 *   systemPrompt.section "learned-playbook"  text is a FUNCTION, re-evaluated at every assembly, so
 *                                           the next session starts from what the last one wrote
 *   tools/post-execute hook                 a GATE tool's refusal line appends a weight-0 candidate
 *   agent/created hook                      every session appends one line to the session ledger
 *   learn (tool)                            add | score | promote | prune | stats | playbook | assess | effect
 *
 * Data lives in <root>/.dsh/audit-env/learn/: ledger.jsonl (lessons), sessions.jsonl (sessions), both
 * append-only, both written through dsh-thinking/io.js so two agents cannot tear a line.
 */
import { existsSync, readFileSync, mkdirSync, readdirSync, copyFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { createHash } from "node:crypto";
import z from "@deepseek-ai/schemastery";
import { defineTool } from "@deepseek-ai/dsh-tools";
import { appendLine, atomicWrite, withLock } from "../dsh-thinking/io.js";

export const name = "learn";
export const inject = ["tools", "systemPrompt"];
export const Config = z.object({
    root: z.string().default(process.env.DSH_AUDIT_ROOT ?? "/root/SMART_CONTRACT_AUDIT"),
    max_chars: z.number().default(6000),
    top_n: z.number().default(12),
    auto_capture: z.boolean().default(true),
});

// A refusal is only a lesson when a gate produced it. Measured 2026-11-26: the old rule captured any
// output containing the word REFUSED or a nonzero exit, so 37 bash rows, 5 grep rows and 6 skill bodies
// entered the ledger as "gate-refusal" lessons (one was the plugin's own source text). The tool that
// answered decides, not the text it returned.
const GATE_TOOLS = new Set([
    "map", "eye", "think", "ax", "run", "claim", "close", "next", "env", "web",
    "eval_rows", "claim_judge", "severity_guard", "novelty_gate", "design_gate", "impact_check",
    "by_design_check", "blind_guard", "skip_guard", "close_guard", "run_check", "run_origin_guard",
    "map_gate", "unit_gate", "findings_tree_check", "gate_canary", "poc_lint", "sight_pack",
    "skill_gate", "skill_check", "env_contract", "rule_run", "rule_map", "knowledge_forge",
]);
const JUNK_AREAS = new Set(["bash", "read", "write", "edit", "glob", "grep", "web_search", "web_fetch", "skill", "learn", "compress", "todo_write"]);

/** The refusal line a gate result carries, or "" when the result is not a refusal. */
export function refusalLine(text) {
    const t = String(text ?? "");
    for (const line of t.split("\n")) {
        const s = line.trim();
        if (/^(?:[\w./-]+:\s*)?REFUSED\b/i.test(s)) return s.slice(0, 240);
        if (/^stop:\s*\S+/i.test(s)) return s.slice(0, 240);
        if (/^FAIL \d+ defect/i.test(s)) return s.slice(0, 240);
    }
    const m = t.match(/(?:^|:\s)REFUSED\b[^\n]{0,200}/m);
    return m ? m[0].trim().slice(0, 240) : "";
}

/** True when a ledger row is a lesson a later session can act on, not captured output. */
export function isLesson(r) {
    if (!r || !r.lesson || r.kind === "torn-line") return false;
    if (JUNK_AREAS.has(String(r.area ?? ""))) return false;
    const s = String(r.lesson);
    if (s.length < 12) return false;
    if (/^<skill_content|^=== |^const |^function |^import |^#!/.test(s)) return false;
    return true;
}

/** The code site a lesson names, used to attribute later rows to it. A run artefact
 *  (`audits/.../COVERAGE.tsv`) is evidence about a ledger, not a site: attributing a lesson to it matched
 *  24 unrelated rows on 2026-11-26, so only a source-tree path counts. */
export function siteOf(r) {
    const text = `${r?.evidence ?? ""} ${r?.lesson ?? ""}`;
    const hits = text.match(/(?:targets|src|packages|contracts|programs|crates|test)\/[\w./-]+\.(?:sol|rs|move|go|vy|py|cairo|sway|tsx?|js)\b(?::\d+(?:-\d+)?)?/g);
    if (hits?.length) return hits[0].replace(/:\d+(-\d+)?$/, "");
    const m = text.match(/([\w.-]+\.(?:sol|rs|move|go|vy|py|cairo|sway))\b(?::\d+(?:-\d+)?)?/);
    return m ? m[1] : "";
}

/** The mechanism id a lesson names, when it names one. */
export function mechOf(r) {
    const m = `${r?.evidence ?? ""} ${r?.lesson ?? ""}`.match(/\b(M\d{1,2})\b/);
    return m ? m[1] : "";
}

// Durable home: .dsh/ is the environment's own tree (evidence, skills, audit-data, audit-env); .state/ is
// disposable runtime scratch (logs, locks, probes, counters) that a prune may delete. A lesson is knowledge,
// so it lives beside .dsh/audit-env/profile.json and .dsh/audit-env/evolve-log.jsonl, not in .state/.
const dirOf = (root) => join(root, ".dsh", "audit-env", "learn");
const legacyDirOf = (root) => join(root, ".state", "learn");
const ledgerOf = (root) => join(dirOf(root), "ledger.jsonl");
const sessionsOf = (root) => join(dirOf(root), "sessions.jsonl");

function migrateLegacy(root) {
    const from = legacyDirOf(root);
    const to = dirOf(root);
    if (!existsSync(from) || from === to) return { moved: 0, kept: from };
    mkdirSync(to, { recursive: true });
    let moved = 0;
    for (const f of ["ledger.jsonl", "sessions.jsonl"]) {
        const src = join(from, f);
        const dst = join(to, f);
        if (existsSync(src) && !existsSync(dst)) {
            copyFileSync(src, dst);
            moved += 1;
        }
    }
    return { moved, kept: from };
}

function readJsonl(p) {
    if (!existsSync(p)) return [];
    const out = [];
    for (const line of readFileSync(p, "utf8").split("\n")) {
        if (!line.trim()) continue;
        try {
            out.push(JSON.parse(line));
        } catch {
            out.push({ id: "torn", kind: "torn-line", lesson: line.slice(0, 120), weight: 0, hits: 0 });
        }
    }
    return out;
}
const readText = (p) => (existsSync(p) ? readFileSync(p, "utf8") : "");

function lessonId(area, lesson) {
    return "L-" + createHash("sha1").update(`${area}\u0000${lesson}`).digest("hex").slice(0, 8);
}

function rank(rows) {
    return rows
        .filter(isLesson)
        .sort((a, b) => (b.weight ?? 0) - (a.weight ?? 0) || (b.hits ?? 0) - (a.hits ?? 0));
}

function yieldOf(root) {
    let rows = 0;
    let converted = 0;
    let extreme = 0;
    let criticalHidden = 0;
    let highHidden = 0;
    try {
        for (const d of readdirSync(join(root, "audits")).slice(0, 400)) {
            const f = join(root, "audits", d, "COVERAGE.tsv");
            if (!existsSync(f)) continue;
            for (const line of readText(f).split("\n").slice(1)) {
                if (!line.trim()) continue;
                const cols = line.split("\t");
                if (cols.length < 14) continue;
                rows += 1;
                if (cols[11].trim() !== "converted") continue;
                converted += 1;
                const claim = cols[13];
                const shape = (claim.match(/critical_shape\s*=\s*([a-z-]+)/i) ?? [])[1] ?? "";
                const band = (claim.match(/\bband\s*=\s*(CRITICAL|HIGH)/i) ?? [])[1] ?? "";
                if (["window", "finality", "composition"].includes(shape)) extreme += 1;
                else if (band === "HIGH" || /level\s*=\s*high-hidden/i.test(claim)) highHidden += 1;
                else if (shape) criticalHidden += 1;
            }
        }
    } catch {
        /* no audits tree yet */
    }
    const pct = (n) => (rows ? ((100 * n) / rows).toFixed(2) : "0.00");
    return { rows, converted, extreme, criticalHidden, highHidden, yield: pct(converted), extreme_pct: pct(extreme), critical_pct: pct(criticalHidden), high_pct: pct(highHidden) };
}


function runsOf(root) {
    const out = [];
    try {
        for (const d of readdirSync(join(root, "audits")).slice(0, 400)) {
            const f = join(root, "audits", d, "COVERAGE.tsv");
            if (!existsSync(f)) continue;
            let rows = 0;
            let converted = 0;
            const parsed = [];
            for (const line of readText(f).split("\n").slice(1)) {
                if (!line.trim()) continue;
                const cols = line.split("\t");
                if (cols.length < 14) continue;
                rows += 1;
                const verdict = cols[11].trim();
                if (verdict === "converted") converted += 1;
                if (parsed.length < 2000) parsed.push({ id: cols[0].trim(), surface: cols[1], verdict, claim: cols[13] });
            }
            if (!rows) continue;
            let at = "";
            let created = "";
            try {
                const st = statSync(f);
                at = st.mtime.toISOString();
                created = st.birthtimeMs > 0 ? st.birthtime.toISOString() : at;
            } catch {
                at = "";
            }
            try {
                const st = statSync(join(root, "audits", d));
                if (st.birthtimeMs > 0) created = st.birthtime.toISOString();
            } catch {
                /* keep the file clock */
            }
            out.push({ run: d, rows, converted, at, created, parsed });
        }
    } catch {
        /* no audits tree yet */
    }
    return out.sort((a, b) => (a.created < b.created ? -1 : a.created > b.created ? 1 : 0));
}

export function siteTail(site) {
    const seg = String(site || "").split("/").filter(Boolean);
    return seg.length <= 3 ? seg.join("/") : seg.slice(-3).join("/");
}

/** Rows in runs created after the lesson that sit on the lesson's own code site.
 *  Mechanism ids are too coarse to attribute (M12 names 24 unrelated relay rows), so they are reported
 *  beside the score, never counted in it. */
export function outcomeFor(runs, lesson) {
    const site = siteOf(lesson);
    if (!site) return { matched: 0, converted: 0, ids: [] };
    const tail = siteTail(site);
    let matched = 0;
    let converted = 0;
    const ids = [];
    for (const run of runs) {
        if (!run.created || !lesson.at || run.created <= lesson.at) continue;
        for (const row of run.parsed) {
            if (!`${row.surface}`.includes(tail)) continue;
            matched += 1;
            if (row.verdict === "converted") {
                converted += 1;
                if (ids.length < 5) ids.push(`${run.run}/${row.id}`);
            }
        }
    }
    return { matched, converted, ids };
}

export function effectTable(root, rows) {
    const runs = runsOf(root);
    const totalRows = runs.reduce((a, r) => a + r.rows, 0);
    const totalConverted = runs.reduce((a, r) => a + r.converted, 0);
    const basePct = totalRows ? (100 * totalConverted) / totalRows : 0;
    const out = rows.map((r) => {
        const after = runs.filter((x) => x.created && r.at && x.created > r.at);
        const o = outcomeFor(after, r);
        const yieldPct = o.matched ? (100 * o.converted) / o.matched : 0;
        return {
            id: r.id,
            at: r.at ?? "",
            area: r.area ?? "general",
            scope: r.scope ?? "gate",
            weight: r.weight ?? 0,
            site: siteOf(r),
            mech: mechOf(r),
            runs_after: after.length,
            matched: o.matched,
            converted: o.converted,
            ids: o.ids,
            yield: yieldPct,
            delta: o.matched >= 5 ? yieldPct - basePct : null,
        };
    });
    return { base: basePct, runs: runs.length, totalRows, totalConverted, rows: out };
}

export function playbook(root, cfg) {
    const all = readJsonl(ledgerOf(root));
    const raw = rank(all);
    if (!raw.length) return "";
    let eff = null;
    try {
        eff = effectTable(root, raw);
    } catch {
        eff = null;
    }
    const effOf = new Map((eff?.rows ?? []).map((r) => [r.id, r]));
    const rows = raw
        .map((r, i) => ({ r, i }))
        .sort((a, b) => {
            const sa = a.r.scope === "discovery" ? 0 : 1;
            const sb = b.r.scope === "discovery" ? 0 : 1;
            if (sa !== sb) return sa - sb;
            const wa = a.r.weight ?? 0;
            const wb = b.r.weight ?? 0;
            if (Math.abs(wa - wb) > 0.049) return wb - wa;
            const da = effOf.get(a.r.id)?.delta;
            const db = effOf.get(b.r.id)?.delta;
            const na = da == null ? -999 : da;
            const nb = db == null ? -999 : db;
            if (Math.abs(na - nb) > 0.049) return nb - na;
            return a.i - b.i;
        })
        .map((x) => x.r);
    const disc = rows.filter((r) => r.scope === "discovery").length;
    const y = yieldOf(root);
    const newest = rows.map((r) => r.at ?? "").sort().pop() ?? "";
    const head = [
        `## Learned playbook — ${rows.length} lesson(s): ${disc} discovery, ${rows.length - disc} gate; newest ${newest}`,
        `target: hidden critical-extreme / critical-hidden / high-hidden. d= rows on the lesson's own code site in runs created after it, minus baseline (n/a under 5 rows); p=converted/matched on that site. w=0 unconfirmed. Data, check the cited evidence. measured: rows=${y.rows} converted=${y.converted} (${y.yield}%) CE=${y.extreme} CH=${y.criticalHidden} HH=${y.highHidden}`,
    ].join("\n");
    const budget = Math.max(200, cfg.max_chars - Buffer.byteLength(head) - 8);
    const picked = [];
    const perArea = new Map();
    let used = 0;
    let skipped = 0;
    for (const r of rows) {
        const area = String(r.area ?? "general");
        if ((perArea.get(area) ?? 0) >= 3) {
            skipped += 1;
            continue;
        }
        const e = effOf.get(r.id);
        const d = e?.delta;
        const p = e ? ` p=${e.converted}/${e.matched}` : "";
        const line = `- ${r.id} [${r.scope ?? "gate"} ${r.level ?? "hidden"} ${area} w=${(r.weight ?? 0).toFixed(2)} d=${d == null ? "n/a" : `${d >= 0 ? "+" : ""}${d.toFixed(2)}`}${p} hits=${r.hits ?? 0}] ${r.lesson}${r.evidence ? ` (${r.evidence})` : ""}`;
        const w = Buffer.byteLength(line) + 1;
        if (used + w > budget) {
            skipped += 1;
            continue;
        }
        picked.push(line);
        used += w;
        perArea.set(area, (perArea.get(area) ?? 0) + 1);
        if (picked.length >= cfg.top_n) break;
    }
    if (!picked.length) return "";
    const tail = skipped > 0 ? `\n- (${skipped} more line(s) not shown; learn action=list)` : "";
    return `${head}\n${picked.join("\n")}${tail}`;
}

function stats(root) {
    const rows = readJsonl(ledgerOf(root));
    const usable = rows.filter(isLesson);
    const junk = rows.length - usable.length;
    const by = new Map();
    for (const r of usable) {
        const k = `${r.area ?? "general"}/${r.kind ?? "manual"}`;
        const b = by.get(k) ?? { k, n: 0, w: 0 };
        b.n += 1;
        b.w += r.weight ?? 0;
        by.set(k, b);
    }
    const top = rank(rows).slice(0, 10);
    const disc = usable.filter((r) => r.scope === "discovery").length;
    const y = yieldOf(root);
    const lines = [
        `lessons=${usable.length} discovery=${disc} gate=${usable.length - disc} discovery_share=${usable.length ? ((100 * disc) / usable.length).toFixed(1) : "0.0"}% junk=${junk} sessions=${readJsonl(sessionsOf(root)).length} ledger=${ledgerOf(root)}`,
        `yield: rows=${y.rows} converted=${y.converted} (${y.yield}%) critical-extreme=${y.extreme} (${y.extreme_pct}%) critical-hidden=${y.criticalHidden} (${y.critical_pct}%) high-hidden=${y.highHidden} (${y.high_pct}%)`,
        `top: ${top.map((r) => `${r.id}(w=${(r.weight ?? 0).toFixed(2)},hits=${r.hits ?? 0})`).join(" ") || "none"}`,
    ];
    for (const b of [...by.values()].sort((a, c) => c.n - a.n)) lines.push(`  ${b.k}: n=${b.n} weight_sum=${b.w.toFixed(2)}`);
    if (junk > 0) lines.push(`  junk: n=${junk} — captured output with no lesson in it (not rendered by playbook); learn action=prune drops it`);
    return lines.join("\n");
}

export function apply(ctx, config) {
    const cfg = {
        root: config.root ?? process.env.DSH_AUDIT_ROOT ?? "/root/SMART_CONTRACT_AUDIT",
        max_chars: typeof config.max_chars === "number" ? config.max_chars : 6000,
        top_n: typeof config.top_n === "number" ? config.top_n : 12,
        auto_capture: config.auto_capture !== false,
    };
    mkdirSync(dirOf(cfg.root), { recursive: true });
    const migrated = migrateLegacy(cfg.root);
    if (migrated.moved) {
        try {
            appendLine(sessionsOf(cfg.root), JSON.stringify({ at: new Date().toISOString(), kind: "migration", moved: migrated.moved, from: migrated.kept, to: dirOf(cfg.root) }));
        } catch {
            /* bookkeeping only */
        }
    }

    if (typeof ctx.systemPrompt?.section === "function") {
        ctx.systemPrompt.section({
            name: "learned-playbook",
            order: 300,
            interpolate: false,
            text: () => {
                try {
                    return playbook(cfg.root, cfg);
                } catch (e) {
                    return `## Learned playbook\nunreadable ledger ${ledgerOf(cfg.root)}: ${e.message}`;
                }
            },
        });
    }

    if (cfg.auto_capture && typeof ctx.on === "function") {
        ctx.on("tools/post-execute", async (exec, result, next) => {
            try {
                const tool = String(exec?.name ?? "");
                // Only a gate's refusal is a lesson: measured 2026-11-26, the old rule captured 37 bash rows,
                // 5 grep rows and 6 skill bodies because the word REFUSED appeared in their output.
                if (!GATE_TOOLS.has(tool)) return next();
                let body = typeof result?.content === "string" ? result.content : JSON.stringify(result?.content ?? result ?? "");
                try {
                    const j = JSON.parse(body);
                    if (Array.isArray(j)) body = j.map((x) => x?.text ?? "").join("\n");
                } catch {
                    /* plain text */
                }
                const line = refusalLine(body);
                if (!line) return next();
                const args = String(exec?.args ? JSON.stringify(exec.args) : "").slice(0, 160);
                const row = {
                    id: lessonId(tool, line),
                    at: new Date().toISOString(),
                    kind: "gate-refusal",
                    scope: "gate",
                    level: "hidden",
                    area: tool,
                    lesson: `gate ${tool} refused: ${line}`,
                    evidence: `tool:${tool}${args ? ` args=${args}` : ""}`,
                    weight: 0,
                    hits: 0,
                    session: exec.sessionId ?? exec.agentId ?? "unknown",
                };
                await withLock("learn.ledger", { root: cfg.root, agent: "dsh-learn" }, () => {
                    const seen = new Set(readJsonl(ledgerOf(cfg.root)).map((r) => r.id));
                    if (!seen.has(row.id)) appendLine(ledgerOf(cfg.root), JSON.stringify(row));
                    return JSON.stringify({ appended: !seen.has(row.id) });
                });
            } catch {
                /* a recorder that throws must not break the tool it records */
            }
            return next();
        });

        ctx.on("agent/created", (payload) => {
            try {
                const row = { at: new Date().toISOString(), kind: "session-start", session: payload?.agent?.id ?? payload?.id ?? "unknown", lessons: readJsonl(ledgerOf(cfg.root)).length };
                appendLine(sessionsOf(cfg.root), JSON.stringify(row));
            } catch {
                /* bookkeeping only */
            }
        });
    }

    ctx.tools.register(
        defineTool({
            name: "learn",
            description:
                "Carry what a session learned INTO the next one, aimed at the hunt (hidden critical-extreme, critical-hidden, high-hidden), never at gate compliance alone. The learned-playbook prompt section is re-read at every assembly, so a lesson added here appears in the next session without a restart. Actions: add (area, lesson, evidence, weight, scope, level, problem, source) | ingest_lessons (run: one discovery lesson per refuted row's defeat= site in <run>/LESSONS.md) | ingest_pairs (run: one discovery candidate per row of <run>/PAIRS.tsv) | list | score (id, weight) | promote (id, weight) | prune (min_weight, days: also drops captured output with no lesson in it) | stats (discovery share, junk count, measured yield per level) | playbook | assess (the no-human score: is a lesson cited) | effect (per-lesson rows at its own site or mechanism in runs created after it, and that yield minus the workspace baseline; n/a under 5 matched rows; write=true stores .dsh/audit-env/learn/effect.tsv). Automatic capture: only a GATE tool's own refusal line is appended as a weight-0 GATE candidate by a tools/post-execute hook — a bash/grep output that happens to contain REFUSED is not a lesson. A gate candidate never makes a finding easier to see, so the playbook sorts discovery lines first.",
            parameters: {
                action: { type: "string", description: "add | ingest_lessons | ingest_pairs | list | score | promote | prune | stats | playbook | assess | effect" },
                run: { type: "string", description: "run directory name under audits/ for ingest_lessons and ingest_pairs" },
                scope: { type: "string", description: "discovery (a candidate or kill rule from a real surface) or gate (how to pass a check); default discovery for add, gate for automatic capture" },
                level: { type: "string", description: "which level the lesson serves: critical-extreme | critical-hidden | high-hidden" },
                area: { type: "string", description: "code area the lesson belongs to (plugin, gate, map, claim, hook, vault, ...)" },
                lesson: { type: "string", description: "one sentence: what a later session must do or stop doing" },
                evidence: { type: "string", description: "file:line, command or measured number that supports the lesson" },
                problem: { type: "string", description: "the measured defect or the wrong judgement the lesson came from, in one sentence" },
                source: { type: "string", description: "where the problem was observed (audit run, plugin, session, quote)" },
                weight: { type: "number", description: "0..1 confidence; an automatically captured candidate starts at 0" },
                id: { type: "string", description: "lesson id (L-xxxxxxxx)" },
                min_weight: { type: "number", description: "prune threshold, default 0.05" },
                days: { type: "number", description: "prune lessons older than this many days, default 60" },
                limit: { type: "number", description: "list limit, default 20" },
            },
            output: {
                schema: { type: "string" },
                render: (_args, value) => [{ type: "text", text: String(value) }],
            },
            async execute(args) {
                const action = String(args.action ?? "stats");
                const ledger = ledgerOf(cfg.root);
                if (action === "add" || action === "score" || action === "promote") {
                    const rows = readJsonl(ledger);
                    if (action === "add") {
                        const area = String(args.area ?? "general");
                        const lesson = String(args.lesson ?? "").trim();
                        if (lesson.length < 12) return "learn add: lesson must be one sentence (>= 12 chars)";
                        const id = lessonId(area, lesson);
                        if (rows.some((r) => r.id === id)) return `learn add: ${id} already recorded`;
                        const row = { id, at: new Date().toISOString(), kind: "manual", scope: String(args.scope ?? "discovery"), level: String(args.level ?? "hidden"), area, lesson, evidence: String(args.evidence ?? ""), problem: String(args.problem ?? ""), source: String(args.source ?? ""), weight: typeof args.weight === "number" ? args.weight : 0.6, hits: 0, session: "manual" };
                        await withLock("learn.ledger", { root: cfg.root, agent: "dsh-learn" }, () => {
                            appendLine(ledger, JSON.stringify(row));
                            return "ok";
                        });
                        return `learn add: ${id} area=${area} weight=${row.weight}\nplaybook: ${playbook(cfg.root, cfg).split("\n").length} line(s) ready for the next assembly`;
                    }
                    const id = String(args.id ?? "");
                    const target = rows.find((r) => r.id === id);
                    if (!target) return `learn ${action}: no lesson ${id} in ${ledger}`;
                    const w = typeof args.weight === "number" ? args.weight : action === "promote" ? Math.min(1, (target.weight ?? 0) + 0.2) : target.weight ?? 0;
                    const next = rows.map((r) => (r.id === id ? { ...r, weight: w, hits: (r.hits ?? 0) + (action === "promote" ? 1 : 0), scored_at: new Date().toISOString() } : r));
                    atomicWrite(ledger, next.map((r) => JSON.stringify(r)).join("\n") + "\n");
                    const after = next.find((r) => r.id === id);
                    return `learn ${action}: ${id} weight=${after.weight} hits=${after.hits}`;
                }
                if (action === "prune") {
                    const rows = readJsonl(ledger);
                    const min = typeof args.min_weight === "number" ? args.min_weight : 0.05;
                    const days = typeof args.days === "number" ? args.days : 60;
                    const cut = Date.now() - days * 86400000;
                    const kept = rows.filter((r) => isLesson(r) && ((r.weight ?? 0) >= min || Date.parse(r.at ?? 0) > cut));
                    atomicWrite(ledger, kept.map((r) => JSON.stringify(r)).join("\n") + (kept.length ? "\n" : ""));
                    return `learn prune: removed=${rows.length - kept.length} kept=${kept.length} min_weight=${min} days=${days}`;
                }
                if (action === "effect") {
                    const rows = rank(readJsonl(ledger));
                    const eff = effectTable(cfg.root, rows);
                    const limit = typeof args.limit === "number" ? args.limit : 20;
                    const lines = [
                        "no human score: a lesson's effect is measured at its own code SITE (the source path in evidence/lesson) over rows of runs created after the lesson; matched is that cohort, converted/matched its yield, delta is that yield minus the workspace baseline (n/a under 5 matched rows — a lesson with no later row is unmeasured, not paid). A mechanism id is shown as context and never counted: M12 alone names 24 unrelated relay rows",
                        `baseline=${eff.base.toFixed(2)}% runs=${eff.runs} rows=${eff.totalRows} converted=${eff.totalConverted}`,
                        "read by kind: kill rule — matched=0 in a later run is the intended effect (the dead site was not re-hunted); matched>0 with converted=0 is the lesson failing to land. claim/pair — converted>0 is the lesson paying",
                        "id | runs_after | matched | converted | yield | delta | weight | site | ids",
                    ];
                    for (const r of eff.rows.slice(0, limit)) {
                        lines.push(`${r.id} | ${r.runs_after} | ${r.matched} | ${r.converted} | ${(r.yield ?? 0).toFixed(2)} | ${r.delta == null ? "n/a" : `${r.delta >= 0 ? "+" : ""}${r.delta.toFixed(2)}`} | ${(r.weight ?? 0).toFixed(2)} | ${r.site || r.mech || "-"} | ${(r.ids ?? []).join(",") || "-"}`);
                    }
                    if (args.write === true) {
                        const out = join(dirOf(cfg.root), "effect.tsv");
                        const head = "id\truns_after\tmatched\tconverted\tyield\tdelta\tweight\tsite\tmech\tids\n";
                        const body = eff.rows.map((r) => [r.id, r.runs_after, r.matched, r.converted, (r.yield ?? 0).toFixed(2), r.delta == null ? "n/a" : r.delta.toFixed(2), (r.weight ?? 0).toFixed(2), r.site, r.mech, (r.ids ?? []).join(",")].join("\t")).join("\n");
                        atomicWrite(out, head + body + "\n");
                        lines.push(`wrote ${out}`);
                    }
                    lines.push(`lessons=${rows.length} shown=${Math.min(rows.length, limit)}`);
                    return lines.join("\n");
                }
                if (action === "assess") {
                    const rows = rank(readJsonl(ledger));
                    const usage = readText(join(cfg.root, ".state", "plugin-usage.jsonl"));
                    let claimText = "";
                    try {
                        for (const d of readdirSync(join(cfg.root, "audits")).slice(0, 400)) {
                            const f = join(cfg.root, "audits", d, "COVERAGE.tsv");
                            if (existsSync(f)) claimText += readText(f) + "\n";
                        }
                    } catch {
                        claimText = "";
                    }
                    const sessionRows = readJsonl(sessionsOf(cfg.root));
                    const limit = typeof args.limit === "number" ? args.limit : 15;
                    const lines = [
                        "no human score: a lesson is SUPPORTED when a later artefact carries its evidence token (a tool call in .state/plugin-usage.jsonl) or a ledger row in audits/*/COVERAGE.tsv does; everything else is UNSUPPORTED and stays a candidate",
                        "id | verdict | uses | citations | sessions_after | area | problem | source",
                    ];
                    for (const r of rows.slice(0, limit)) {
                        const cand = `${r.evidence ?? ""} ${r.area ?? ""} ${r.lesson ?? ""}`
                            .split(/[^A-Za-z0-9_.:/-]+/)
                            .filter((w) => w.length >= 4 && !["this", "that", "true", "with", "from", "only", "when", "must", "never", "then", "than", "into", "before", "after", "without"].includes(w.toLowerCase()));
                        let best = { token: r.area ?? "general", uses: 0, citations: 0 };
                        for (const t of [...new Set(cand)].slice(0, 24)) {
                            const uses = usage.split("\n").filter((l) => l.includes(t)).length;
                            const citations = claimText.split("\n").filter((l) => l.includes(t)).length;
                            if (uses + citations > best.uses + best.citations) best = { token: t, uses, citations };
                        }
                        const after = sessionRows.filter((s) => (s.at ?? "") >= (r.at ?? "")).length;
                        const verdict = best.uses + best.citations > 0 ? "SUPPORTED" : "UNSUPPORTED";
                        lines.push(`${r.id} | ${verdict} | ${best.uses} | ${best.citations} | ${after} | ${r.area ?? "general"} | ${r.problem || r.kind || "manual"} | ${r.source || best.token}`);
                    }
                    lines.push(`assessed=${Math.min(rows.length, limit)} of lessons=${rows.length} usage_lines=${usage ? usage.trim().split("\n").length : 0} claim_lines=${claimText ? claimText.trim().split("\n").length : 0} sessions=${sessionRows.length}`);
                    return lines.join("\n");
                }
                if (action === "ingest_lessons" || action === "ingest_pairs") {
                    const run = String(args.run ?? "").replace(/^\.?\//, "").replace(/^audits\//, "");
                    if (!/^[A-Za-z0-9._-]+$/.test(run)) return `learn ${action}: run must be a directory name under audits/ (got "${run}")`;
                    const base = join(cfg.root, "audits", run);
                    const found = [];
                    if (action === "ingest_lessons") {
                        const f = join(base, "LESSONS.md");
                        if (!existsSync(f)) return `learn ingest_lessons: ${f} does not exist — technique_ledger action=lessons run=${run} writes it first`;
                        const claimOf = new Map();
                        const cov = join(base, "COVERAGE.tsv");
                        if (existsSync(cov)) {
                            for (const l of readText(cov).split("\n").slice(1)) {
                                const c = l.split("\t");
                                if (c.length >= 14) claimOf.set(c[0].trim(), c[13]);
                            }
                        }
                        for (const line of readText(f).split("\n")) {
                            const m = line.match(/^- `([^`]+)` defeat=`([^`]+)` - (.*)$/);
                            if (!m) continue;
                            const [, id, defeat, rest] = m;
                            const claim = claimOf.get(id) ?? rest;
                            const mech = (claim.match(/mechanism=(M\d+)/) ?? (rest.match(/mechanism=(M\d+)/) ?? []))[1] ?? "";
                            const why = (claim.match(/why=(.+?)(?=\s+[a-z_]+=|$)/) ?? [])[1] ?? rest.slice(0, 90);
                            found.push({
                                area: "kill-rule",
                                scope: "discovery",
                                level: "hidden",
                                weight: 0.45,
                                lesson: `kill rule: ${id} refuted at ${defeat}${mech ? ` (${mech})` : ""} — ${why.slice(0, 100)}`,
                                evidence: `audits/${run}/COVERAGE.tsv#${id}`,
                            });
                        }
                        if (!found.length) return `learn ingest_lessons: ${f} carries no "defeat=" line — nothing to ingest`;
                    } else {
                        const f = join(base, "PAIRS.tsv");
                        if (!existsSync(f)) return `learn ingest_pairs: ${f} does not exist — compose_pairs run=${run} writes it first`;
                        for (const line of readText(f).split("\n").slice(1)) {
                            const c = line.split("\t");
                            if (c.length < 8 || !/^P-\d+/.test(c[0])) continue;
                            found.push({
                                area: "pair",
                                scope: "discovery",
                                level: "critical-extreme",
                                weight: 0.25,
                                lesson: `candidate ${c[0]} (${c[1]}): ${c[2]} x ${c[3]} share ${c[4]} — order=${String(c[5]).slice(0, 80)}`,
                                evidence: `audits/${run}/PAIRS.tsv#${c[0]}`,
                            });
                        }
                        if (!found.length) return `learn ingest_pairs: ${f} carries no pair row — nothing to ingest`;
                    }
                    let added = 0;
                    await withLock("learn.ledger", { root: cfg.root, agent: "dsh-learn" }, () => {
                        const seen = new Set(readJsonl(ledger).map((r) => r.id));
                        for (const f of found) {
                            const id = lessonId(f.area, f.lesson);
                            if (seen.has(id)) continue;
                            seen.add(id);
                            appendLine(ledger, JSON.stringify({ id, at: new Date().toISOString(), kind: "ingested", hits: 0, session: "ingest", ...f }));
                            added += 1;
                        }
                        return String(added);
                    });
                    return `learn ${action}: run=${run} found=${found.length} appended=${added} skipped=${found.length - added}\nplaybook: ${playbook(cfg.root, cfg).split("\n").length} line(s)`;
                }
                if (action === "playbook") {
                    const p = playbook(cfg.root, cfg);
                    return `${p || "(empty — no lesson recorded yet)"}\n\nbytes=${Buffer.byteLength(p)} max_chars=${cfg.max_chars} top_n=${cfg.top_n}`;
                }
                if (action === "list") {
                    const rows = rank(readJsonl(ledger)).slice(0, typeof args.limit === "number" ? args.limit : 20);
                    return rows.length ? rows.map((r) => `${r.id} w=${(r.weight ?? 0).toFixed(2)} hits=${r.hits ?? 0} ${r.area ?? "general"}/${r.kind ?? "manual"}${r.problem ? ` problem=${r.problem}` : ""}${r.source ? ` source=${r.source}` : ""} :: ${r.lesson}`).join("\n") : "(empty)";
                }
                return stats(cfg.root);
            },
        }),
    );
}
