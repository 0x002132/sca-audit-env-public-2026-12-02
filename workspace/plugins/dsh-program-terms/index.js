/**
 * dsh-program-terms — the program's own payout framework, and the sources that settle an ambiguity.
 *
 * Two failures this replaces:
 *   1. a band is decided by a class name or by our own severity opinion, while the venue publishes a
 *      matrix (severity x likelihood), modifiers, a rounding rule, a floor and a cap, plus resolution
 *      rules ("theft outranks freeze", "admin-only is the lowest tier"). config/program-terms/<slug>.json
 *      recorded that by hand, so a new target had none and no gate ever read it.
 *   2. a claim reaches a report while its uncertainty is prose: who holds the role, which area the
 *      signature covers, what the deployed parameter is. The environment could fetch a page, but it kept
 *      no quotable record, so the same question was re-argued instead of settled once.
 *
 * Tools:
 *   program_terms   scan a framework page into config/program-terms/<slug>.json | band a claim against it
 *                   | check every tier and cell is recorded | list what is recorded
 *   external_fact   fetch a page, verify a quote appears in it, and write the quotable record into
 *                   <run>/SOURCES/<id>.md — a settled unknown is a citation, not an opinion
 *
 * Deterministic: the scan is regex over the page, the band is arithmetic over the recorded matrix.
 */
import { readFileSync, writeFileSync, existsSync, mkdirSync, readdirSync } from "node:fs";
import { join, dirname } from "node:path";
import { createHash } from "node:crypto";
import z from "@deepseek-ai/schemastery";
import { defineTool } from "@deepseek-ai/dsh-tools";

export const name = "program-terms";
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
const readText = (p) => (existsSync(p) ? readFileSync(p, "utf8") : null);
const num = (s) => Number(String(s ?? "").replace(/[$,\s]/g, "")) || 0;
const sha = (s) => createHash("sha256").update(s).digest("hex");
const flat = (s) => String(s ?? "").replace(/\s+/g, " ").trim();

// A tier row is "S4 — Critical  <rule of thumb>  <definition>"; a matrix row is "S4 — Critical  100000 50000 20000".
const TIER = /^\s*([SL])(\d)\s*(?:[—–-]|:)\s*([A-Za-z][A-Za-z /-]{2,40})/;
const MONEY = /\$\s?([\d,]+)/g;

function tiers(lines, letter) {
    const out = {};
    for (const line of lines) {
        const m = line.match(TIER);
        if (!m || m[1] !== letter) continue;
        const key = `${m[1]}${m[2]}`;
        const label = flat(m[3]);
        const rest = flat(line.slice(line.indexOf(m[3]) + m[3].length));
        const cells = [...line.matchAll(MONEY)].map((x) => num(x[1]));
        if (cells.length >= 2) {
            out[key] = { ...(out[key] ?? {}), label: out[key]?.label ?? label, matrix: cells };
            continue;
        }
        out[key] = { ...(out[key] ?? {}), label, definition: rest || out[key]?.definition || "" };
    }
    return out;
}

function parseFramework(raw, slug, source) {
    const lines = raw.split(/\r?\n/);
    const sev = tiers(lines, "S");
    const lik = tiers(lines, "L");
    const low = raw.toLowerCase();
    const rounding = {
        nearest: num((raw.match(/nearest\s+\$?\s*([\d,]+)/i) ?? [])[1] ?? 0),
        ties: /ties?\s+round\s+up/i.test(raw) ? "up" : /ties?\s+round\s+down/i.test(raw) ? "down" : "up",
        floor: num((raw.match(/floor\s*:?\s*\$?\s*([\d,]+)/i) ?? [])[1] ?? 0),
        cap: num((raw.match(/cap\s*:?\s*\$?\s*([\d,]+)/i) ?? [])[1] ?? 0),
    };
    // The matrix columns are ordered by the page, not by our sort: read the header row
    // ("L3 — High  L2 — Medium  L1 — Low") so a 100000 in the first column is L3, not L1.
    const wantL = Object.keys(lik).length;
    const header = lines.find((l) => wantL > 0 && (l.match(/L[0-9]/g) ?? []).length === wantL && !/S[0-9]/.test(l) && !l.includes("("));
    const colOrder = header ? [...header.matchAll(/L([0-9])/g)].map((m) => `L${m[1]}`) : Object.keys(lik).sort();
    const matrix = {};
    for (const [sKey, sVal] of Object.entries(sev)) {
        if (!sVal.matrix) continue;
        if (sVal.matrix.length === colOrder.length) {
            matrix[sKey] = Object.fromEntries(colOrder.map((k, i) => [k, sVal.matrix[i]]));
        }
    }
    const rules = [];
    // A competition page often publishes impact x likelihood -> severity words instead of money:
    // "| Likelihood: High | High | High | Medium |". Read that table so a contest with a shared
    // prize pool still bands a claim by the venue's own matrix instead of our opinion.
    const impactHeader = lines.find((l) => (l.match(/Impact:\s*(High|Medium|Low)/gi) ?? []).length === 3);
    const impactOrder = impactHeader
        ? [...impactHeader.matchAll(/Impact:\s*(High|Medium|Low)/gi)].map((m) => m[1].toLowerCase())
        : ["high", "medium", "low"];
    const severityMatrix = {};
    for (const line of lines) {
        const lm = line.match(/Likelihood:\s*(High|Medium|Low)/i);
        if (!lm) continue;
        const rest = line.slice(line.indexOf(lm[0]) + lm[0].length);
        const cells = [...rest.matchAll(/\b(High|Medium|Low|Informational)\b/gi)].map((m) => m[1].toLowerCase());
        if (cells.length !== impactOrder.length) continue;
        severityMatrix[lm[1].toLowerCase()] = Object.fromEntries(impactOrder.map((impact, i) => [impact, cells[i]]));
    }
    const mode = Object.keys(matrix).length ? "amount" : Object.keys(severityMatrix).length ? "scoring" : "none";
    if (/theft outranks freeze/i.test(raw)) rules.push("theft outranks freeze");
    if (/instant outranks slow/i.test(raw)) rules.push("instant outranks slow");
    if (/damage is capped/i.test(raw)) rules.push("if damage is capped, severity follows the cap, not TVL");
    if (/admin-only/i.test(raw) && /S1|lowest tier/i.test(raw)) rules.push("an admin-only bug is the lowest tier and is eligible only when an external path reaches the role");
    const modRange = raw.match(/modifiers?\s*\(([^)]*)\)/i);
    const factors = modRange ? [...modRange[1].matchAll(/([\d.]+)/g)].map((m) => Number(m[1])) : [];
    const freezeDrop = /reduce likelihood by one tier/i.test(raw) ? 1 : 0;
    const friction = [];
    if (mode === "none") friction.push("no severity x likelihood matrix found (either one row per severity with one amount per likelihood, or a Likelihood x Impact table of severity words)");
    if (mode === "amount") {
        if (!rounding.nearest) friction.push("rounding step not stated (e.g. 'Round to the nearest $500')");
        if (!rounding.floor) friction.push("floor not stated (e.g. 'Floor: $500')");
        if (!rounding.cap) friction.push("cap not stated (e.g. 'Cap: $100,000')");
    }
    const severity = {};
    const likelihood = {};
    for (const [k, v] of Object.entries(sev)) severity[k] = `${v.label}${v.definition ? " — " + v.definition : ""}`;
    for (const [k, v] of Object.entries(lik)) likelihood[k] = `${v.label}${v.definition ? " — " + v.definition : ""}`;
    const doc = {
        program: slug,
        display_name: slug,
        source,
        mode,
        currency: mode === "amount" ? "USD" : "pool-share",
        severity_matrix: severityMatrix,
        rounding,
        severity,
        likelihood,
        matrix,
        modifiers: [],
        modifier_range: factors.length === 2 ? { min: Math.min(...factors), max: Math.max(...factors) } : null,
        classification_rules: rules,
        freeze_likelihood_drop: freezeDrop,
        parsed_from: { sha256: sha(raw), bytes: raw.length, read_at: new Date().toISOString().slice(0, 10) },
    };
    return { doc, friction, severe: Object.keys(severity).length, likely: Object.keys(likelihood).length };
}

function band(doc, claim) {
    const steps = [];
    if (doc.mode === "scoring") {
        const lik = String(claim.likelihood ?? "High").toLowerCase();
        const impact = String(claim.impact ?? "High").toLowerCase();
        const row = doc.severity_matrix?.[lik];
        if (!row) return { ok: false, why: `likelihood ${lik} is not recorded (recorded: ${Object.keys(doc.severity_matrix ?? {}).join(", ")})` };
        let sev = row[impact];
        if (!sev) return { ok: false, why: `impact ${impact} is not recorded (recorded: ${Object.keys(row).join(", ")})` };
        steps.push(`matrix: likelihood=${lik} x impact=${impact} -> ${sev}`);
        const adminOnly = claim.admin_only === true || claim.admin_only === "true";
        const external = claim.external_path_to_role === true || claim.external_path_to_role === "true";
        if (adminOnly && !external && sev !== "informational" && sev !== "low") {
            sev = "low";
            steps.push("rule (admin access): at most low unless the protocol was designed to be resilient to it -> low");
        }
        if (claim.freeze === true && claim.theft !== true && sev === "high") {
            steps.push("rule (freeze): a freeze is not reduced here because this venue states no likelihood drop; the impact column decides");
        }
        return { ok: true, steps, payout: 0, severity: sev.toUpperCase(), likelihood: lik, mode: "scoring" };
    }
    const sKeys = Object.keys(doc.matrix ?? {}).sort().reverse();
    const lKeys = Object.keys(doc.likelihood ?? {}).sort().reverse();
    if (!sKeys.length) return { ok: false, why: `no matrix recorded for program ${doc.program}` };
    let sev = String(claim.severity ?? "S3").toUpperCase();
    let lik = String(claim.likelihood ?? "L2").toUpperCase();
    if (!doc.matrix[sev]) return { ok: false, why: `severity ${sev} is not recorded (recorded: ${sKeys.join(", ")})` };
    if (!doc.likelihood[lik]) return { ok: false, why: `likelihood ${lik} is not recorded (recorded: ${lKeys.join(", ")})` };
    steps.push(`base: ${sev} x ${lik} = $${doc.matrix[sev][lik]}`);
    const adminOnly = claim.admin_only === true || claim.admin_only === "true";
    if (adminOnly && claim.external_path_to_role !== true && claim.external_path_to_role !== "true") {
        sev = "S1";
        steps.push(`rule (admin-only): the only path needs a role and no external path reaches it -> ${sev}`);
    }
    if (adminOnly && (claim.external_path_to_role === true || claim.external_path_to_role === "true")) {
        steps.push("rule (admin-only): an external path reaches the role, so the tier is not capped by the role");
    }
    const freeze = claim.freeze === true || claim.freeze === "true";
    const theft = claim.theft === true || claim.theft === "true";
    if (freeze && !theft && doc.freeze_likelihood_drop) {
        const idx = lKeys.indexOf(lik);
        lik = lKeys[Math.min(lKeys.length - 1, idx + doc.freeze_likelihood_drop)];
        steps.push(`rule (freeze): likelihood drops one tier -> ${lik}`);
    }
    let payout = doc.matrix[sev]?.[lik];
    steps.push(`matrix: ${sev} x ${lik} = $${payout}`);
    const mods = Array.isArray(claim.modifiers) ? claim.modifiers : [];
    let factor = 1;
    for (const m of mods) {
        const f = Number(doc.modifiers?.find((x) => x.key === m || x.label === m)?.factor ?? Number(m));
        if (!Number.isFinite(f) || f <= 0) continue;
        factor *= f;
        steps.push(`modifier ${m}: x${f}`);
    }
    if (mods.length) steps.push(`adjusted: $${Math.round(payout * factor)} (factor x${factor.toFixed(4)})`);
    payout = payout * factor;
    const nearest = Number(doc.rounding?.nearest ?? 0);
    if (nearest > 0) {
        const q = payout / nearest;
        const r = Math.round(doc.rounding?.ties === "down" ? Math.floor(q) : Math.ceil(q));
        payout = r * nearest;
        steps.push(`round to nearest $${nearest} (ties ${doc.rounding?.ties ?? "up"}) -> $${payout}`);
    }
    const floor = Number(doc.rounding?.floor ?? 0);
    const ceil = Number(doc.rounding?.cap ?? 0);
    if (floor && payout < floor) {
        payout = floor;
        steps.push(`floor $${floor} -> $${payout}`);
    }
    if (ceil && payout > ceil) {
        payout = ceil;
        steps.push(`cap $${ceil} -> $${payout}`);
    }
    return { ok: true, steps, payout, severity: sev, likelihood: lik };
}

async function fetchPage(url) {
    const tries = [url, `https://r.jina.ai/${url}`];
    let last = "";
    for (const u of tries) {
        try {
            const res = await fetch(u, { headers: { "user-agent": "Mozilla/5.0 (audit workspace; program-terms scan)" }, redirect: "follow" });
            const body = await res.text();
            if (!res.ok) {
                last = `HTTP ${res.status} from ${u}`;
                continue;
            }
            return { ok: true, url: u, body };
        } catch (e) {
            last = `${u}: ${e?.message ?? e}`;
        }
    }
    return { ok: false, why: last };
}

export async function apply(ctxEnv, config) {
    const base = config?.root ?? "/root/SMART_CONTRACT_AUDIT";
    const termsDir = join(base, "config", "program-terms");
    const out = { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] };
    const add = (tool) => ctxEnv.tools.register(defineTool(tool));

    add({
        name: "program_terms",
        description:
            "The program's own payout framework as data, and a claim banded by it. action=scan reads a framework " +
            "page (text, url or file) and writes config/program-terms/<slug>.json with severity tiers, likelihood " +
            "tiers, the severity x likelihood matrix, modifiers, rounding (step/ties/floor/cap) and the venue's " +
            "resolution rules; it refuses a page where a tier, a matrix cell, the rounding step, the floor or the " +
            "cap is missing. action=band applies that framework to a claim (severity, likelihood, modifiers, " +
            "freeze, admin_only, external_path_to_role) and returns the payout with every step. action=check " +
            "validates a recorded file; action=list shows what is recorded.",
        parameters: {
            action: { type: "string", description: "scan | band | check | list (default list)." },
            slug: { type: "string", description: "Program slug, e.g. relay. scan/band/check need it." },
            text: { type: "string", description: "action=scan: the framework page as text (pasted)." },
            url: { type: "string", description: "action=scan: the framework page URL to fetch." },
            file: { type: "string", description: "action=scan: a file holding the framework page." },
            write: { type: "string", description: "action=scan: write the terms file (default true)." },
            severity: { type: "string", description: "action=band: S1..S4 (default S3)." },
            likelihood: { type: "string", description: "action=band: L1..L3 (default L2)." },
            modifiers: { type: "string", description: "action=band: comma-separated modifier keys or numeric factors." },
            theft: { type: "string", description: "action=band: true when the harm steals rather than freezes." },
            freeze: { type: "string", description: "action=band: true when the harm is a freeze/lock." },
            admin_only: { type: "string", description: "action=band: true when the only path needs a privileged role." },
            external_path_to_role: { type: "string", description: "action=band: true when an unprivileged path reaches the role." },
        },
        output: out,
        async execute(args) {
            const action = String(args?.action ?? "list").toLowerCase();
            const slug = String(args?.slug ?? "").toLowerCase().replace(/[^a-z0-9._-]+/g, "-").replace(/^-|-$/g, "");
            if (action === "list") {
                if (!existsSync(termsDir)) return "program_terms: no program-terms directory";
                const files = readdirSync(termsDir).filter((f) => f.endsWith(".json")).sort();
                const rows = files.map((f) => {
                    try {
                        const d = JSON.parse(readFileSync(join(termsDir, f), "utf8"));
                        const cells = Object.values(d.matrix ?? {}).reduce((n, r) => n + Object.keys(r).length, 0);
                        return `${d.program}  severity=${Object.keys(d.severity ?? {}).length} likelihood=${Object.keys(d.likelihood ?? {}).length} matrix_cells=${cells} floor=${d.rounding?.floor} cap=${d.rounding?.cap} step=${d.rounding?.nearest} source=${String(d.source ?? "").slice(0, 60)}`;
                    } catch {
                        return `${f}  BROKEN JSON`;
                    }
                });
                return cap(`program_terms: ${files.length} recorded\n${rows.join("\n")}`);
            }
            if (!slug) return "program_terms: REFUSED — slug is required";
            const file = join(termsDir, `${slug}.json`);
            if (action === "check") {
                if (!existsSync(file)) return `program_terms: REFUSED — ${slug} is not recorded (config/program-terms/${slug}.json)`;
                const d = JSON.parse(readFileSync(file, "utf8"));
                const def = [];
                for (const s of Object.keys(d.matrix ?? {})) for (const l of Object.keys(d.likelihood ?? {})) {
                    if (!(l in d.matrix[s])) def.push(`matrix[${s}][${l}] missing`);
                }
                if (!Object.keys(d.matrix ?? {}).length) def.push("no matrix");
                if (!d.rounding?.nearest) def.push("rounding.nearest missing");
                if (!d.rounding?.floor) def.push("rounding.floor missing");
                if (!d.rounding?.cap) def.push("rounding.cap missing");
                return def.length
                    ? `program_terms: REFUSED — ${slug} incomplete\n${def.join("\n")}`
                    : `program_terms: ${slug} complete — ${Object.keys(d.severity ?? {}).length} severity x ${Object.keys(d.likelihood ?? {}).length} likelihood, floor=$${d.rounding.floor} cap=$${d.rounding.cap} step=$${d.rounding.nearest}`;
            }
            if (action === "scan") {
                let raw = String(args?.text ?? "");
                let source = "pasted text";
                if (!raw && args?.file) {
                    const p = String(args.file);
                    const s = readText(p.startsWith("/") ? p : join(base, p));
                    if (!s) return `program_terms: REFUSED — file not found: ${args.file}`;
                    raw = s;
                    source = p;
                }
                if (!raw && args?.url) {
                    const got = await fetchPage(String(args.url));
                    if (!got.ok) return `program_terms: REFUSED — could not fetch ${args.url}: ${got.why}`;
                    raw = got.body.replace(/<script[\s\S]*?<\/script>/gi, " ").replace(/<style[\s\S]*?<\/style>/gi, " ").replace(/<[^>]+>/g, "\n").replace(/&nbsp;/g, " ").replace(/&amp;/g, "&");
                    source = got.url;
                }
                if (!raw.trim()) return "program_terms: REFUSED — scan needs text, file or url";
                const parsed = parseFramework(raw, slug, source);
                if (parsed.friction.length) {
                    return `program_terms: REFUSED — the page does not state the framework completely\n${parsed.friction.join("\n")}\nseverity_tiers=${parsed.severe} likelihood_tiers=${parsed.likely} matrix_rows=${Object.keys(parsed.doc.matrix).length}`;
                }
                if (String(args?.write ?? "true") !== "false") {
                    if (!existsSync(termsDir)) mkdirSync(termsDir, { recursive: true });
                    writeFileSync(file, JSON.stringify(parsed.doc, null, 2) + "\n");
                }
                return cap(
                    `program_terms: scanned ${slug} from ${source}\nmode=${parsed.doc.mode}` +
                    (parsed.doc.mode === "scoring"
                        ? `\nseverity_matrix:\n${Object.entries(parsed.doc.severity_matrix).map(([l, r]) => `  likelihood=${l}: ${Object.entries(r).map(([i, v]) => `${i}->${v}`).join(" ")}`).join("\n")}\npayout: the prize pool is shared by score, so no floor/cap/rounding applies`
                        : `\nseverity=${Object.keys(parsed.doc.severity).join(",")} likelihood=${Object.keys(parsed.doc.likelihood).join(",")}\n` +
                          `matrix:\n${Object.entries(parsed.doc.matrix).map(([s, r]) => `  ${s}: ${Object.entries(r).map(([l, v]) => `${l}=$${v}`).join(" ")}`).join("\n")}\n` +
                          `rounding: nearest=$${parsed.doc.rounding.nearest} ties=${parsed.doc.rounding.ties} floor=$${parsed.doc.rounding.floor} cap=$${parsed.doc.rounding.cap}`) +
                    `\nrules: ${parsed.doc.classification_rules.join(" | ") || "none detected"}\nfreeze_likelihood_drop=${parsed.doc.freeze_likelihood_drop} modifier_range=${JSON.stringify(parsed.doc.modifier_range)}\nwritten=${file}`,
                );
            }
            if (action === "band") {
                if (!existsSync(file)) return `program_terms: REFUSED — no recorded framework for ${slug}; scan it first (config/program-terms/${slug}.json)`;
                const d = JSON.parse(readFileSync(file, "utf8"));
                const claim = {
                    severity: args?.severity,
                    likelihood: args?.likelihood,
                    impact: args?.impact,
                    modifiers: String(args?.modifiers ?? "").split(",").map((x) => x.trim()).filter(Boolean),
                    theft: args?.theft,
                    freeze: args?.freeze,
                    admin_only: args?.admin_only,
                    external_path_to_role: args?.external_path_to_role,
                };
                const r = band(d, claim);
                if (!r.ok) return `program_terms: REFUSED — ${r.why}`;
                if (r.mode === "scoring") {
                    return cap(`program_terms: ${slug} band (scoring competition: the prize pool is shared by score, so no fixed amount)\n${r.steps.map((s, i) => `${i + 1}. ${s}`).join("\n")}\nseverity=${r.severity} likelihood=${r.likelihood} payout=pool-share`);
                }
                return cap(`program_terms: ${slug} band\n${r.steps.map((s, i) => `${i + 1}. ${s}`).join("\n")}\npayout=$${r.payout} severity=${r.severity} likelihood=${r.likelihood}`);
            }
            return `program_terms: REFUSED — unknown action ${action} (scan | band | check | list)`;
        },
    });

    add({
        name: "external_fact",
        description:
            "Settle an uncertainty with a quotable source instead of prose. Fetch a page (direct, then via " +
            "r.jina.ai), require that the quote you cite actually appears in the fetched text, and write the " +
            "record (url, bytes, sha256, fetched_at, question, quote, verdict) to <run>/SOURCES/<id>.md so a " +
            "later reader can re-open it. A verdict of settled without a verified quote is refused. Use it for " +
            "what the code cannot answer: who holds a role, which area a signature covers, what a deployed " +
            "parameter is, what the program's own docs call intended. action=list shows the run's sources.",
        parameters: {
            run: { type: "string", description: "Run directory under audits/, e.g. audits/relay-critical-20261125." },
            action: { type: "string", description: "fetch | list (default fetch)." },
            id: { type: "string", description: "Slug for the record, e.g. owner-signature-area." },
            question: { type: "string", description: "The exact unknown being settled." },
            url: { type: "string", description: "Page URL to fetch." },
            quote: { type: "string", description: "The sentence from the page that settles the question." },
            verdict: { type: "string", description: "settled | unsettled (settled needs a verified quote)." },
        },
        output: out,
        async execute(args) {
            const runRel = String(args?.run ?? "").replace(/^\/+/, "").replace(/\/+$/, "");
            if (!runRel) return "external_fact: REFUSED — run is required (audits/<run>)";
            const runAbs = join(base, runRel);
            if (!existsSync(runAbs)) return `external_fact: REFUSED — run does not exist: ${runRel}`;
            const srcDir = join(runAbs, "SOURCES");
            const action = String(args?.action ?? "fetch").toLowerCase();
            if (action === "list") {
                if (!existsSync(srcDir)) return `external_fact: ${runRel} has no SOURCES yet`;
                const files = readdirSync(srcDir).filter((f) => f.endsWith(".md")).sort();
                const rows = files.map((f) => {
                    const s = readFileSync(join(srcDir, f), "utf8");
                    const meta = Object.fromEntries(s.split("\n").filter((l) => /^[a-z_]+:/.test(l)).map((l) => [l.slice(0, l.indexOf(":")), l.slice(l.indexOf(":") + 1).trim()]));
                    return `${f.replace(/\.md$/, "")}  verdict=${meta.verdict ?? "?"} url=${(meta.url ?? "").slice(0, 70)} question=${(meta.question ?? "").slice(0, 60)}`;
                });
                return cap(`external_fact: ${runRel} SOURCES=${files.length}\n${rows.join("\n")}`);
            }
            const id = String(args?.id ?? "").toLowerCase().replace(/[^a-z0-9._-]+/g, "-").replace(/^-|-$/g, "");
            if (!id) return "external_fact: REFUSED — id is required";
            const url = String(args?.url ?? "");
            const quote = flat(args?.quote);
            const wantSettled = String(args?.verdict ?? "settled").toLowerCase() === "settled";
            if (!/^https?:\/\//i.test(url)) return "external_fact: REFUSED — url must be http(s)";
            if (wantSettled && !quote) return "external_fact: REFUSED — a settled verdict needs the quote that settles it";
            const got = await fetchPage(url);
            if (!got.ok) return `external_fact: REFUSED — could not fetch ${url}: ${got.why}`;
            const page = flat(got.body.replace(/<script[\s\S]*?<\/script>/gi, " ").replace(/<style[\s\S]*?<\/style>/gi, " ").replace(/<[^>]+>/g, " ").replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">"));
            const found = quote ? page.includes(quote) : false;
            if (wantSettled && !found) {
                return `external_fact: REFUSED — the quote is not in the fetched page, so nothing is settled\nurl=${got.url}\nquote=${quote}\npage_bytes=${got.body.length}\nWrite the exact sentence you read, or mark verdict=unsettled.`;
            }
            const verdict = wantSettled && found ? "settled" : "unsettled";
            if (!existsSync(srcDir)) mkdirSync(srcDir, { recursive: true });
            const p = join(srcDir, `${id}.md`);
            writeFileSync(
                p,
                `---\nid: ${id}\nrun: ${runRel}\nquestion: ${flat(args?.question)}\nverdict: ${verdict}\nurl: ${got.url}\nfetched_at: ${new Date().toISOString()}\nbytes: ${got.body.length}\nsha256: ${sha(got.body)}\n---\n\n## quote\n\n${quote ? `> ${quote}` : "(none)"}\n\n## quote_found_in_page\n\n${found}\n`,
            );
            return `external_fact: ${verdict} ${runRel}/SOURCES/${id}.md\nurl=${got.url}\nbytes=${got.body.length}\nsha256=${sha(got.body).slice(0, 16)}…\nquote_found=${found}`;
        },
    });
}
