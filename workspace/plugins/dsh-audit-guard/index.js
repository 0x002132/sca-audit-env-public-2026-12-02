/**
 * dsh-audit-guard — the two guards an audit loop keeps losing.
 *
 * 1. severity_guard. AGENTS.md rule 23 and rule 24 are the two places an AI audit goes
 *    wrong on the band it cares about: it calls a revert a finding, or it writes a
 *    CRITICAL/HIGH claim that names no mechanism. Both are checkable from the claim
 *    text alone, so they are checked here instead of remembered.
 *
 * 2. skill_factory and env_prune. The per-target skill plan is composed from the run's
 *    own environment (language, target type, packages); the environment itself drifts
 *    and fills with regenerable junk. Compose from artifacts, prune only what can be
 *    rebuilt, and never archive what is deleted.
 *
 *   severity_guard  ALLOW | REFUSE a claim against the critical/high requirements
 *   skill_factory   compose the plan for one run, or list the generator of each family
 *   env_prune       stack_doctor report, or prune the regenerable allowlist
 */
import { existsSync, readFileSync, readdirSync, writeFileSync, appendFileSync, mkdirSync, statSync, lstatSync, readlinkSync } from "node:fs";
import { atomicWrite } from "../dsh-thinking/io.js";
import { createHash } from "node:crypto";
import { join, resolve, relative } from "node:path";
// This plugin is the one that refuses a claim, so it OWNS the vocabulary and exports the loader
// (operator 2026-11-24, m02660): config/claim-vocab.tsv is the data, and no sibling imports this
// plugin's internals. A shared lib in another plugin would make that plugin a mandatory dependency.
const rootOf = (config) => process.env.DSH_AUDIT_ROOT ?? config?.root ?? "/root/SMART_CONTRACT_AUDIT";
// The loaded code is not the file on disk: a gate claim quotes the hash of the file the running
// host imported. So the hash is taken ONCE, when this module is imported, and cached: reading the
// file at call time reports whatever is on disk now, which is the code a restart would load, not the
// code that is answering.
const MODULE_BUILD = (() => {
    try {
        return createHash("sha1").update(readFileSync(new URL(import.meta.url))).digest("hex").slice(0, 12);
    } catch { return "unknown"; }
})();
const buildTag = () => MODULE_BUILD;
export function claimVocab(root = rootOf()) {
    const p = join(root, "config", "claim-vocab.tsv");
    if (!existsSync(p)) return { shape: [], problem_class: [], direction: [], alias: {} };
    const out = { shape: [], problem_class: [], direction: [], alias: {} };
    for (const line of readFileSync(p, "utf8").split("\n")) {
        const t = line.replace(/\r$/, "");
        if (!t.trim() || t.startsWith("#")) continue;
        const cells = t.split("\t");
        const section = cells[0];
        const id = cells[1];
        if (!out[section] || !id) continue;
        out[section].push(id);
        if (section === "direction") for (const a of String(cells[3] ?? "").trim().split(/\s+/)) if (a) out.alias[a.toLowerCase()] = id;
    }
    return out;
}
const CLAIM_VOCAB = claimVocab();
import { spawn } from "node:child_process";
import { homedir } from "node:os";
import { spawnSync } from "node:child_process";
import z from "@deepseek-ai/schemastery";
import { defineTool } from "@deepseek-ai/dsh-tools";

export const name = "audit-guard";
export const inject = ["tools"];
export const Config = z.object({
    root: z.string().default("/root/SMART_CONTRACT_AUDIT"),
    python: z.string().default("/usr/bin/python3"),
});

const MAX_TEXT = 24_000;
const text = (v) => (typeof v === "string" ? v : JSON.stringify(v, null, 2));
const cap = (s) => {
    const v = text(s);
    return v.length > MAX_TEXT ? `${v.slice(0, MAX_TEXT)}\n...[truncated]` : v;
};
const baseOf = (c) => rootOf(c);
const pythonOf = (c) => process.env.DSH_PYTHON ?? c?.python ?? "/usr/bin/python3";

/* Actual use, not declared use. The DSH session log records every tool call as `tool/call`;
 * it is compressed with zstd, so it is streamed and only counted, never held whole in memory. */
const sessionUsage = async (limit) => {
    const home = join(process.env.HOME ?? homedir(), ".dsh", "sessions");
    const found = [];
    if (existsSync(home)) {
        const walk = (base, depth) => {
            let entries = [];
            try { entries = readdirSync(base); } catch { return; }
            for (const dir of entries) {
                const p = join(base, dir);
                let st;
                try { st = statSync(p); } catch { continue; }
                if (st.isDirectory() && depth < 2) { walk(p, depth + 1); continue; }
                if (st.isFile() && dir === "session.v4.jsonl.zstd" && st.size > 0) found.push({ f: p, mtime: st.mtimeMs });
            }
        };
        walk(home, 0);
    }
    found.sort((a, b) => b.mtime - a.mtime);
    const files = found.slice(0, Math.max(1, limit));
    const counts = new Map();
    const gates = new Map();
    let calls = 0;
    let bytes = 0;
    let bashGate = 0;
    const scan = (file) => new Promise((done) => {
        const p = spawn("/usr/bin/zstd", ["-dc", file], { stdio: ["ignore", "pipe", "ignore"] });
        let rest = "";
        p.stdout.on("data", (chunk) => {
            bytes += chunk.length;
            const lines = `${rest}${chunk.toString("utf8")}`.split("\n");
            rest = lines.pop() ?? "";
            for (const line of lines) {
                if (!line.includes('"tool/call"')) continue;
                const m = /"name"\s*:\s*"([a-z][a-z_0-9]*)"/.exec(line);
                if (!m) continue;
                counts.set(m[1], (counts.get(m[1]) ?? 0) + 1);
                calls += 1;
                const gm = [...line.matchAll(/scripts\/([a-z_0-9]+\.py)/g)].map((x) => x[1]);
                for (const g of gm) gates.set(g, (gates.get(g) ?? 0) + 1);
                if (m[1] === "bash" && gm.length) bashGate += 1;
            }
        });
        p.on("error", () => done());
        p.on("close", () => done());
    });
    for (const f of files) await scan(f.f);
    return { files: files.length, counts, calls, bytes, gates, bashGate };
};

/** A harm that is only the failure of a call is a precondition, not a delta. */
/* Rule 23's mechanical form, and it must not be anchor-bound: an impact phrased mid-sentence
 * ("the call reverts with a custom error for the honest user") is the same precondition as one
 * that starts with the word. A revert that also names a value movement is not a revert-only harm. */
const REVERT_ONLY = /\b(revert(s|ed|ing)?|fails?|failing|blocked sequence|denial of service|dos)\b/i;
const VALUE_MOVED = /\b(transfer(s|red)?|mint(s|ed)?|burn(s|ed)?|loss|lost|stolen|steal|drain(s|ed)?|paid out|withdrawn|swept)\b/i;
/** Mechanisms this workspace recognises, read from its own registry. */
function mechanismIds(root) {
    const file = join(root, "config", "defi-mechanisms.tsv");
    if (!existsSync(file)) return new Set();
    return new Set(
        readFileSync(file, "utf8")
            .split(/\r?\n/)
            .slice(1)
            .map((l) => l.split("\t")[0])
            .filter(Boolean),
    );
}

// A magnitude gate measures how much moved; the ontology asks whether the moving value was the
// victim's before the step. Two shapes are refused without a measured reference: a delta
// denominated in the token the victim handed over in that same step, and a delta that sits inside
// the bound the victim itself signed. Both are what turned R-083's 80.2% into a zero at triage.
const sameAsset = (a, b) => {
    const n = (x) => String(x ?? "").trim().toLowerCase().replace(/^0x0+/, "0x");
    const x = n(a);
    const y = n(b);
    return Boolean(x && y && x === y);
};
const ontologyCheck = (claim) => {
    const reasons = [];
    const dTok = claim?.victim_delta_token;
    const sTok = claim?.spent_token;
    const ref = String(claim?.fair_value_reference ?? "").trim();
    if (sameAsset(dTok, sTok) && ref.length < 20) {
        reasons.push(
            `victim_delta_token=${String(dTok)} is the token the victim spent in the same step, so the number is a spend and not a loss: name a measured fair_value_reference (>=20 chars: the delivered-versus-fair-value comparison that makes the delta a property loss), or state the delta in the asset the victim was owed`
        );
    }
    const delta = Number(claim?.victim_delta);
    const bound = Number(claim?.signed_bound);
    if (Number.isFinite(delta) && Number.isFinite(bound) && bound > 0 && delta <= bound) {
        reasons.push(
            `victim_delta=${delta} sits inside the bound the victim signed (signed_bound=${bound}), so the harm is inside that party's own protection: measure the value that never reached the receiver above the bound, or re-band as a consent case in CLAIMS.parked.tsv`
        );
    }
    return { ok: reasons.length === 0, reasons };
};

// The participants table is data (config/participants.tsv) checked against the role taxonomy
// (config/role-natures.tsv): the three who must be in the room are the attacker, the ordinary other
// user, and the protocol's trusted roles.
function roleNatures(root) {
    const out = new Map();
    try {
        const rows = readFileSync(join(root, "config", "role-natures.tsv"), "utf8").split("\n").filter((l) => l.trim() && !l.startsWith("#"));
        const head = rows[0].split("\t").map((h) => h.trim());
        const iN = head.indexOf("nature");
        const iT = head.indexOf("trust");
        for (const line of rows.slice(1)) {
            const c = line.split("\t");
            if (iN < 0 || !c[iN]) continue;
            out.set(c[iN].trim().toLowerCase(), (c[iT] ?? "").trim().toLowerCase());
        }
    } catch { /* a missing table is reported by the caller */ }
    return out;
}

function parseParticipants(v) {
    if (!v) return null;
    const out = {};
    if (typeof v === "object" && !Array.isArray(v)) {
        for (const k of ["attacker", "other", "trust"]) if (v[k] !== undefined && v[k] !== null) out[k] = String(v[k]).trim().toLowerCase();
        return Object.keys(out).length ? out : null;
    }
    for (const part of String(v).split(/[;,]/)) {
        const m = /^\s*([a-z]+)\s*[=:]\s*([a-z-]+)\s*$/i.exec(part);
        if (m) out[m[1].toLowerCase()] = m[2].toLowerCase();
    }
    return Object.keys(out).length ? out : null;
}

function judge(claim, root) {
    const reasons = [];
    const band = String(claim.band ?? claim.severity ?? "").toUpperCase();
    if (band !== "CRITICAL" && band !== "HIGH") {
        return {
            ok: false,
            reasons: [
                `band ${band || "(none)"} is below the paid floor: this hunt carries CRITICAL (critical-extreme, critical-hidden) and HIGH (high-hidden) only. A bounded loss below them is a PIECE, not a conclusion — the row is analysed with band_ceiling=${band || "bounded"} and the second defect it would have to land with (docs/TARGET-LEVEL.md)`,
            ],
        };
    }
    // HIGH is a legitimate band (operator 2026-11-25), but only as its hidden form: the loss is priced
    // by the precondition that unlocks it, and a window/finality/composition shape belongs to the
    // critical-extreme level by definition, so a HIGH cannot carry it.
    if (band === "HIGH") {
        const level = String(claim.level ?? claim.band_level ?? "").trim().toLowerCase();
        if (level !== "high-hidden") {
            reasons.push(
                "band=HIGH needs level=high-hidden: HIGH pays only as the hidden form — a loss up to 100% of the affected position reachable behind a precondition the default audit never enumerates (docs/TARGET-LEVEL.md)",
            );
        }
        const pre = String(claim.precondition ?? claim.requires ?? "").trim();
        if (!pre) {
            reasons.push(
                "band=HIGH needs precondition=<the state, registration or step that must already hold>: HIGH is priced by the precondition that unlocks it, never by the loss it would cause",
            );
        } else if (/\b(owner|admin|operator|signer|relayer|role|trusted|privileged|onlyOwner|onlyRole)\b/i.test(pre)) {
            reasons.push(
                `band=HIGH precondition names a role or a trusted party ("${pre.slice(0, 80)}"): a loss that needs a role to act is a centralization note, not a HIGH — name an unprivileged state or demote to analysed`,
            );
        }
    }
    // Three shapes pay and each names itself: an extreme-hidden critical (a window, a finality
    // disagreement, or a composition of two bounded defects), a primary one (theft, permanent
    // freeze), or accounting corruption (a rate/percentage/index/cap/credit identity that stops
    // describing the system, up to insolvency and bad debt - operator 2026-11-24). A claim that
    // names none of them is not yet a critical.
    const shape = String(claim.critical_shape ?? claim.harm_shape ?? "").trim().toLowerCase();
    const SHAPES = CLAIM_VOCAB.shape.length ? CLAIM_VOCAB.shape : ["window", "finality", "composition", "theft", "freeze", "accounting", "insolvency"];
    if (!shape) {
        reasons.push("no critical_shape: name window|finality|composition|theft|freeze|accounting|insolvency");
    } else if (!SHAPES.includes(shape)) {
        reasons.push(`critical_shape "${shape}" is not one of window|finality|composition|theft|freeze|accounting|insolvency`);
    } else if (band === "HIGH" && ["window", "finality", "composition"].includes(shape)) {
        reasons.push(
            `critical_shape=${shape} is a critical-extreme shape (a window, a finality disagreement, a composition), so the claim cannot be band=HIGH: either measure the composition to CRITICAL or name the hidden loss with shape=theft|freeze|accounting|insolvency`,
        );
    } else if (["window", "finality", "composition"].includes(shape) && !String(claim.compose_with ?? "").trim()) {
        reasons.push(
            `critical_shape=${shape} needs compose_with=<the pair>: which two steps or two components, which shared state, and the ordering that turns two bounded pieces into one unbounded delta`,
        );
    } else if (["accounting", "insolvency"].includes(shape) && !String(claim.identity ?? claim.invariant_identity ?? "").trim()) {
        reasons.push(
            `critical_shape=${shape} needs identity=<the accounting identity that stops holding, e.g. sum(balances)==balanceOf(pool), cap==consumed, rate*time==refill>: a wrong percentage is a value delta only when the identity it breaks is named and measured`,
        );
    }
    // Shape is what the claim CALLS itself; vocabulary is what it MEASURES. Measured 2026-11-24 on
    // the 1,043 corpus criticals: of the 775 finding-shaped rows accounting is 30% and theft 13%, and
    // near-duplicate titles disagree on root in 96% of pairs (docs/CRITICAL-CORPUS-READ.md). A harm
    // described with a balance/rate/share/cap/budget word is an accounting claim whatever label it
    // carries, and it must name the identity that stops holding.
    const accountingWords = /\b(balances?|totalSupply|supply|exchange.?rate|rate|index|accrued?|reward|shares?|capacit\w*|cap|budget|debt|fee|percent\w*|bps|decimals?|precision|rounding|checkpoint|solvenc\w*|insolven\w*)\b/i;
    const harmText = [claim.harm, claim.impact, claim.victim_delta, claim.why, claim.consequence].filter(Boolean).join(" ");
    if (!["accounting", "insolvency"].includes(shape) && accountingWords.test(harmText) && !String(claim.identity ?? claim.invariant_identity ?? "").trim()) {
        reasons.push(
            "accounting vocabulary without identity=: the harm is described with a balance/rate/share/cap/budget/solvency word, so this is an accounting claim whatever critical_shape it carries - name the identity that stops holding (sum(balances)==balanceOf(pool), cap==consumed, rate*time==refill, totalVoting==sum(votes)) and measure both sides",
        );
    }
    // A value capture is the family default and the easiest shape to find; what this program hunts is
    // the problem a routine audit never writes (operator 2026-11-24, docs/TARGET-LEVEL.md "The hunt is
    // not a thief hunt"). The class is required so the harm is written in problem terms, and
    // value-capture is refused as a claim: it pays zero novelty here.
    const PROBLEM_CLASSES = CLAIM_VOCAB.problem_class.length ? CLAIM_VOCAB.problem_class : ["accounting-state-corruption", "unreachable-state", "wrong-outcome", "insolvency", "ordering", "config", "authority", "value-capture"];
    const problemClass = String(claim.problem_class ?? "").trim().toLowerCase();
    if (!problemClass) {
        reasons.push(
            "no problem_class: name what is wrong in problem terms - accounting-state-corruption | unreachable-state | wrong-outcome | insolvency | ordering | config | authority | value-capture (a value capture is the default shape and pays zero novelty)",
        );
    } else if (!PROBLEM_CLASSES.includes(problemClass)) {
        reasons.push(`problem_class "${problemClass}" is not one of ${PROBLEM_CLASSES.join("|")}`);
    } else if (problemClass === "value-capture") {
        reasons.push(
            "problem_class=value-capture: a claim whose harm is only that an address ends with value another party paid is the family default, not a finding here - reframe as the state identity that stops holding, the state no function can move, the legitimate flow that completes wrong, or the exit that can no longer be paid, or demote the row to analysed with the measured numbers kept",
        );
    }
    // A band is a statement about a DEPLOYMENT, not about a repository. Measured 2026-11-23: the
    // ember AtomicLiquidity gross-vs-net swap was real in source and absent from the deployed
    // implementation (swapEmberShares reverts), and the only fee the deployment charges is a 5-10 bp
    // permanent one, so the repository mechanism could never carry a HIGH. The claim states which
    // system it is about; a latent path ceils at MEDIUM.
    const deployment = String(claim.deployment ?? "").trim().toLowerCase();
    if (!deployment) {
        reasons.push("band needs deployment=live|not-applicable|latent: a HIGH/CRITICAL claim is a statement about the deployed system, and a deployed implementation can omit the repository's path");
    } else if (deployment === "latent") {
        reasons.push("deployment=latent: a path that is not reachable on the deployment the program scopes ceils at MEDIUM - park the row with band_ceiling=MEDIUM and its re-open trigger");
    } else if (!["live", "not-applicable"].includes(deployment)) {
        reasons.push(`deployment "${deployment}" is not one of live|not-applicable|latent`);
    }
    const asset = String(claim.asset ?? "").trim();
    const actor = String(claim.actor ?? "").trim();
    const harm = String(claim.harm ?? claim.impact ?? "").trim();
    const path = String(claim.path ?? claim.permissionless ?? "").trim();
    const evidence = String(claim.evidence ?? claim.file_line ?? "").trim();
    const mechanism = String(claim.mechanism ?? "").trim();
    const control = String(claim.control ?? claim.negative_control ?? "").trim();

    if (!asset) reasons.push("no asset at risk: name the funds, share, role or nonce and whose it is");
    if (!actor) reasons.push("no actor: name who can trigger it and who is harmed");
    if (!path) reasons.push("no permissionless path: name the entry point and the one transaction that reaches it");
    if (!harm) reasons.push("no harm stated");
    else if (REVERT_ONLY.test(harm) && !VALUE_MOVED.test(harm)) {
        reasons.push(`harm "${harm.slice(0, 48)}" is a revert/blocked sequence: rule 23 refuses a precondition as a finding`);
    }
    if (!evidence) reasons.push("no evidence pointer: a file:line or executed test reference");
    else if (!/[A-Za-z0-9_./-]+\.(sol|move|rs|go|ts|js|py|cairo)\s*:\s*\d+/.test(evidence) && !/exit=/.test(evidence)) {
        reasons.push("evidence is not a file:line or an executed command with its exit code");
    }
    const ids = mechanismIds(root);
    if (!mechanism) reasons.push("no mechanism: rule 24 requires mechanism=M<n> from config/defi-mechanisms.tsv");
    else if (ids.size && !ids.has(mechanism)) reasons.push(`mechanism ${mechanism} is not in config/defi-mechanisms.tsv`);
    if (!control) reasons.push("no negative control: the same harness with the defect removed must lose the harm");
    // The three participants (operator 2026-11-25, config/participants.tsv): an attacker that holds no
    // role, an ordinary other user doing what the flow documents, and the protocol's trusted roles
    // behaving as documented. A claim that needs any of them to be something else is a configuration
    // requirement, not a finding — the direction is only real when the heat lands on a party who signed
    // nothing and misbehaved in no way.
    const parties = parseParticipants(claim.participants);
    const natures = roleNatures(root);
    const unpriv = (n) => natures.get(n) === "unprivileged";
    const priv = (n) => natures.has(n) && natures.get(n) !== "unprivileged";
    if (!parties) {
        reasons.push(
            "no participants: name the three who must be in the room - participants=attacker=<nature>;other=<nature>;trust=<nature|none>, natures from config/role-natures.tsv (the attacker is a user with no role, the other user is doing what the flow documents, the trusted roles are honest)",
        );
    } else {
        const atk = parties.attacker ?? "";
        const oth = parties.other ?? "";
        const trs = parties.trust ?? "";
        if (!atk) reasons.push("participants has no attacker: name the unprivileged address that moves first");
        else if (!natures.size) reasons.push("no natures table: config/role-natures.tsv is missing, so participant natures cannot be judged");
        else if (!natures.has(atk)) reasons.push(`participants.attacker=${atk} is not a nature in config/role-natures.tsv`);
        else if (!unpriv(atk)) reasons.push(`participants.attacker=${atk} is ${natures.get(atk)}: an attacker holds no role, so a trigger that needs it is a configuration requirement (if the capability is actually open, set privilege_required + role_obtainable_permissionless)`);
        if (!oth) reasons.push("participants has no other user: name the ordinary party that behaves as the flow documents and carries the harm");
        else if (natures.size && !natures.has(oth)) reasons.push(`participants.other=${oth} is not a nature in config/role-natures.tsv`);
        else if (natures.size && !unpriv(oth)) reasons.push(`participants.other=${oth} is a role: the second participant is a user doing what the flow documents, not a trusted role`);
        else if (atk && oth === atk) reasons.push("participants.other equals participants.attacker: the second participant is another party's user, never the attacker under another name");
        if (trs && trs !== "none") {
            if (!natures.has(trs)) reasons.push(`participants.trust=${trs} is not a nature in config/role-natures.tsv (use none when no trusted role takes part)`);
            else if (!priv(trs)) reasons.push(`participants.trust=${trs} is unprivileged: the third participant is the protocol's trusted-role set, or none`);
            else if (trs === atk || trs === oth) reasons.push("participants.trust repeats one of the other participants: the trusted role is a different party");
        }
    }
    const chaos = String(claim.chaos ?? "").trim();
    const CHAOS_VIS = { user: "protocol", protocol: "user", neither: "both", both: "none" };
    let chaosRow = null;
    if (!chaos) {
        reasons.push("no chaos: name the rule the attacker makes the program break in one sentence - what it makes the program do that the program's own arithmetic or authorization no longer describes");
    } else {
        const chaosId = (chaos.match(/\bCH\d{2}\b/i) || [])[0];
        const table = join(root, "config", "chaos.tsv");
        const rows = existsSync(table)
            ? readFileSync(table, "utf8").split("\n").filter((l) => l && !l.startsWith("#") && !l.startsWith("chaos_id")).map((l) => l.split("\t"))
            : [];
        if (!chaosId) {
            reasons.push(`chaos "${chaos.slice(0, 60)}" names no class: every claim starts from a chaos_id in config/chaos.tsv (CH01..CH15), then says what it makes the program do`);
        } else {
            chaosRow = rows.find((r) => (r[0] || "").toUpperCase() === chaosId.toUpperCase()) || null;
            if (!chaosRow) reasons.push(`chaos=${chaosId} is not a row of config/chaos.tsv`);
            else {
                const allowed = String(chaosRow[7] || "").split("|").filter(Boolean);
                const pc = String(claim.problem_class ?? "").trim();
                if (pc && allowed.length && !allowed.includes(pc)) {
                    reasons.push(`chaos=${chaosId} (${chaosRow[1]}) breaks ${allowed.join("|")}, not problem_class=${pc}: the class and the chaos must describe one identity`);
                }
                const vis = String(chaosRow[5] || "").trim();
                const expect = CHAOS_VIS[vis];
                const claimed = String(claim.hidden_from ?? "").trim().toLowerCase();
                if (expect && claimed && claimed !== expect) {
                    reasons.push(`hidden_from=${claimed} contradicts chaos=${chaosId}: its state is visible to ${vis} only, so the party that cannot see it is ${expect}`);
                }
            }
        }
    }
    const hiddenFrom = String(claim.hidden_from ?? "").trim().toLowerCase();
    if (!hiddenFrom) reasons.push("no hidden_from: name who cannot see the problem - protocol|user|both|none");
    else if (!["protocol", "user", "both", "none"].includes(hiddenFrom)) reasons.push(`hidden_from "${hiddenFrom}" is not one of protocol|user|both|none`);
    // A trigger that needs a role is a configuration requirement, not a finding, unless the
    // role itself is obtainable permissionlessly. AGENTS.md: the harm must survive every
    // documented, permissioned next step, and the actor must be an unprivileged one.
    const PRIVILEGED = /\b(owner|admin|administrator|operator|guardian|governance|timelock|multisig|keeper|relayer|manager|curator|strategist|role holder|privileged)\b/i;
    const actorPath = `${actor} ${path}`;
    const hit = actorPath.match(PRIVILEGED);
    if (hit && claim.privilege_required !== true) {
        reasons.push(
            `actor or path names a privileged role ("${hit[0]}"): a trigger that needs it is a configuration requirement. ` +
                "Set privilege_required=true and name role_obtainable_permissionless or role_compromise, or state the unprivileged actor that reaches the same state",
        );
    }
    if (claim.privilege_required === true && !String(claim.role_obtainable_permissionless ?? claim.role_compromise ?? "").trim()) {
        reasons.push("privilege_required=true but neither role_obtainable_permissionless nor role_compromise is stated");
    }
    // The precondition list, mechanically (rule 23). A claim that only lands after a role, an honest
    // party or the victim has already acted is a precondition, whatever the harm text says. Measured
    // 2026-11-23: the two blind rounds wrote precondition-shaped candidates into the parked list and
    // the guard let them through because it only inspected the harm sentence.
    if (claim.precondition_only === true) {
        reasons.push("precondition_only=true: a trigger that needs an earlier state is a precondition, not a band (rule 23)");
    }
    const reqRaw = claim.requires ?? claim.precondition ?? [];
    const requires = Array.isArray(reqRaw)
        ? reqRaw.map(String)
        : String(reqRaw || "").split(/[;]/).map((x) => x.trim()).filter(Boolean);
    const SELFSIDE = /\b(owner|admin|administrator|operator|guardian|governance|timelock|multisig|keeper|relayer|manager|curator|strategist|victim|the caller|signer)\b/i;
    const selfHit = requires.find((r) => SELFSIDE.test(r));
    if (selfHit) {
        reasons.push(`requires= names a privileged or self-side step ("${selfHit.slice(0, 60)}"): a role, an honest party or the victim's own call is a precondition, not a finding - name the permissionless step that creates it, or re-band to a centralization note`);
    }
    // A freeze/lock claim must name every remover and run the documented recovery (rule 23), because
    // the strongest refutation of a lock claim is the recovery the protocol itself documents.
    const FREEZE = /\b(freeze|freezes|frozen|lock|locks|locked|stuck|stranded|permanent)\b/i;
    if (FREEZE.test(harm)) {
        if (!String(claim.removers ?? "").trim()) {
            reasons.push("freeze/lock harm without removers=: name every function that can empty the state, with generic type arguments instantiated at the claim's type");
        }
        const rec = String(claim.recovery ?? "").trim();
        if (!rec) reasons.push("freeze/lock harm without recovery=<call> exit=<code>: run the documented recovery once and record its exit");
        else if (!/exit\s*=\s*-?\d+/.test(rec)) reasons.push("recovery names no exit code: run it and record exit=<code>");
    }
    // Who is harmed, and is it measured? A victim that is the attacker is not a victim; a
    // third party (another user, an LP, an integrator, a referrer, the treasury) has to be
    // measured in the PoC, because its delta is the only thing that proves the harm landed
    // outside the caller.
    const victim = String(claim.victim ?? "").trim();
    // Two parties, always (operator 2026-11-24): the attacker is ANY user, and the victim is a user of
    // the protocol, the protocol's code, or the protocol's own assets. The rare inverse — the protocol
    // itself acting on any user with an outsized impact — is legal only when it names that user.
    const victimNature = String(claim.victim_nature ?? "").trim().toLowerCase();
    const direction = String(claim.direction ?? "any-user-to-protocol").trim().toLowerCase();
    const NATURES = ["protocol-user", "protocol-code", "protocol-asset"];
    if (!victimNature) {
        reasons.push(
            "no victim_nature: a valid impact has TWO parties - an any-user attacker, and a victim who is a protocol user (victim_nature=protocol-user), the protocol's code (protocol-code) or the protocol's own assets (protocol-asset); the rare inverse sets direction=protocol-to-user and names the affected user",
        );
    } else if (!NATURES.includes(victimNature) && direction !== "protocol-to-user") {
        reasons.push(`victim_nature "${victimNature}" is not one of protocol-user|protocol-code|protocol-asset (only direction=protocol-to-user may harm a party outside the protocol)`);
    } else if (direction === "protocol-to-user" && victimNature !== "protocol-user") {
        reasons.push("direction=protocol-to-user is the protocol harming one of its own users: set victim_nature=protocol-user and name that user");
    }
    // The direction is one of five (operator 2026-11-24, m02470/m02471; docs/IMPACT-DIRECTIONS.md):
    // who acts and who loses, in the same token every later gate uses. Legacy long names are accepted
    // as aliases so older rows do not have to be rewritten to be read.
    const DIRECTION_IDS = CLAIM_VOCAB.direction.length ? CLAIM_VOCAB.direction : ["P->U", "U->U", "U->P", "U->{U,P}", "A->U{impact U,P}"];
    const IMPACT_DIRECTIONS = Object.fromEntries([
        ...DIRECTION_IDS.map((d) => [d.toLowerCase(), d]),
        ...Object.entries(CLAIM_VOCAB.alias),
    ]);
    if (!IMPACT_DIRECTIONS[direction]) {
        reasons.push(
            "direction is not one of the five impact directions: P->U (protocol to any user) | U->U (any user to any user) | U->P (any user to protocol) | U->{U,P} (any user to both) | A->U{impact U,P} (protocol code/function or authority to any user, impact on user and protocol); the direction the protocol's own books cannot see (U->U, U->{U,P}) is the one this hunt targets",
        );
    }
    const THIRD = /third[- ]?party|other users?|other lps?|other holders?|integrator|downstream|referrer|treasury|protocol itself|other borrowers?/i;
    if (!victim) {
        reasons.push("no victim: name whether the harm lands on the attacker, the protocol, or a third party");
    } else if (/^(attacker|self|the caller)$/i.test(victim)) {
        reasons.push(`victim "${victim}" is the actor who triggers it: self-harm is not a finding`);
    } else if (/\b(outsider|non-?user|never used|random address|stranger|unrelated address)\b/i.test(victim)) {
        reasons.push(`victim "${victim.slice(0, 40)}" is not a user of the protocol: damage to an address that never used the system is not an impact`);
    } else if (THIRD.test(victim)) {
        const delta = String(claim.victim_delta ?? "").trim();
        if (!delta) {
            reasons.push(`third-party victim ("${victim.slice(0, 40)}") needs victim_delta: the measured before/after of that party in the PoC, not an inference`);
        } else if (!/before|after|\d/.test(delta)) {
            reasons.push("victim_delta names no measurement: give the before/after values or the executed assertion that reads them");
        }
    }
    if (claim.only_victim_signed === true) {
        reasons.push("the only victim signed the parameter: a configuration requirement, not a protocol bug");
    }
    return { ok: reasons.length === 0, reasons };
}

export async function apply(ctxEnv, config) {
    const add = (tool) => ctxEnv.tools.register(defineTool(tool));
    const root = () => rootOf(config);
    const python = () => pythonOf(config);

    add({
        name: "severity_guard",
        description:
            "Decide whether a CRITICAL or HIGH claim is allowed to stand, from the claim itself. Both bands are legal: CRITICAL is critical-extreme (a window, a finality disagreement, a composition of two bounded defects) or critical-hidden (theft of principal, permissionless permanent freeze); HIGH is high-hidden only and must carry level=high-hidden plus precondition= naming the state that must already hold, and may not carry a window/finality/composition shape. Either band needs deployment=live|not-applicable (a latent path ceils below HIGH), an asset at risk and its owner, an actor, a permissionless path in one transaction, a harm that is a value or authority delta (not a revert or a blocked sequence and not a precondition), a requires= list that names no role, honest party or victim self-step, participants= (attacker/other/trust from config/role-natures.tsv), chaos=CHnn from config/chaos.tsv with its problem_class and hidden_from, a file:line or executed command as evidence, mechanism=M<n> from the registry, a negative control, and for a freeze/lock harm the removers= list and a recovery= with its exit code. MEDIUM and below are refused and park. Returns ALLOW or REFUSE with one line per missing requirement.",
        parameters: {
            claim: { type: "string", required: true, description: "The claim as JSON: band=CRITICAL|HIGH, level (high-hidden for HIGH), critical_shape, compose_with, identity, problem_class, deployment, asset, actor, path, harm, evidence, mechanism, control, requires, precondition (for HIGH), precondition_only, removers, recovery, only_victim_signed, participants, chaos, hidden_from." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            let claim;
            try {
                claim = typeof args?.claim === "string" ? JSON.parse(args.claim) : args?.claim;
            } catch (err) {
                return `severity_guard: claim is not JSON (${String(err).slice(0, 80)})`;
            }
            if (!claim || typeof claim !== "object") return "severity_guard: claim must be a JSON object";
            const { ok, reasons } = judge(claim, root());
            const head = `severity_guard: ${String(claim.band ?? claim.severity ?? "?").toUpperCase()} — ${ok ? "ALLOW" : "REFUSE"}`;
            if (ok) return [head, ...reasons.map((r) => `note: ${r}`)].join("\n");
            return cap([head, "", ...reasons.map((r) => `- ${r}`), "", "Refused claims stay `analysed` or park in CLAIMS.parked.tsv; they are never written as CRITICAL or HIGH."].join("\n"));
        },
    });

    /* run_origin_guard — the environment must derive its own artefacts, not copy another run's.
       Operator 2026-11-25: "kenapa ketika agent lain audit repo-nya di copy terus ... banyak kok di
       lingkungan lo yang copy kayak relay tanggal hari ini". The direction is one run per target
       family continued from its own ledger; a second run that reuses a derived artefact states it
       (reused_from=<run> sha=<12>) so a later reader knows which surface was measured and where. */
    add({
        name: "run_origin_guard",
        description:
            "Refuse a run that copies another run's artefacts instead of deriving them. Reports (a) derived " +
            "artefacts (TARGET-TYPE.md, map/PATHS.tsv, IN-SCOPE.txt, PROGRAM-TERMS.md) whose bytes are identical " +
            "across runs - each duplicate must be declared reused_from=<run> sha=<sha1-12> in the run's " +
            "PROVENANCE.md, otherwise the run's map and type were never derived from its own roots; (b) files " +
            "inside a run that are byte-identical copies of a target's source outside _poc/_deps/node_modules - a " +
            "row cites targets/<file>:line, it does not carry a copy; (c) target families with several runs, " +
            "which is fragmentation: the surface is continued in one ledger. With run= the verdict is for that " +
            "run (check=true returns REFUSED on an undeclared duplicate or a carried source file).",
        parameters: {
            run: { type: "string", description: "Run directory under audits/ to judge (optional: without it the whole audits/ tree is reported)." },
            check: { type: "string", description: "true to return REFUSED when this run carries an undeclared duplicate or a copied source file." },
            limit: { type: "string", description: "Max rows per list (default 8)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = root();
            const audits = join(base, "audits");
            if (!existsSync(audits)) return "run_origin_guard: REFUSED - no audits/ directory";
            const limit = Number(args?.limit ?? 8);
            const runDirs = readdirSync(audits, { withFileTypes: true })
                .filter((d) => d.isDirectory() && !d.name.startsWith("."))
                .map((d) => d.name)
                .sort();
            const shaOf = (p) => createHash("sha1").update(readFileSync(p)).digest("hex").slice(0, 12);
            const DERIVED = ["TARGET-TYPE.md", "IN-SCOPE.txt", join("map", "PATHS.tsv"), "PROGRAM-TERMS.md"];
            const bySha = new Map();
            for (const r of runDirs) {
                for (const rel of DERIVED) {
                    const p = join(audits, r, rel);
                    if (!existsSync(p) || statSync(p).size < 24) continue;
                    const h = shaOf(p);
                    if (!bySha.has(h)) bySha.set(h, []);
                    bySha.get(h).push({ run: r, rel: rel.replace(/\\/g, "/") });
                }
            }
            const dupSets = [...bySha.entries()].filter(([, v]) => v.length > 1);
            const declared = (run) => {
                const p = join(audits, run, "PROVENANCE.md");
                return existsSync(p) ? readFileSync(p, "utf8") : "";
            };
            const undeclared = [];
            for (const [h, v] of dupSets) {
                for (const item of v) {
                    const prov = declared(item.run);
                    if (!new RegExp(`reused_from=\\S+\\s+sha=${h}|sha=${h}\\s+reused_from=\\S+`).test(prov)) {
                        undeclared.push(`${item.run}|${item.rel} sha=${h} shared with ${v.filter((x) => x.run !== item.run).map((x) => x.run).join(", ")}`);
                    }
                }
            }
            const tgt = new Map();
            const walk = (d, out) => {
                for (const e of readdirSync(d, { withFileTypes: true })) {
                    if (e.isDirectory()) {
                        if (["node_modules", ".git", "cache", "out", "target", "artifacts", "typechain-types", "lib", "vendor"].includes(e.name)) continue;
                        walk(join(d, e.name), out);
                    } else out.push(join(d, e.name));
                }
            };
            const tfiles = [];
            if (existsSync(join(base, "targets"))) walk(join(base, "targets"), tfiles);
            for (const f of tfiles) if (/\.(sol|rs|move|cairo|vy|ts|js)$/.test(f)) tgt.set(shaOf(f), f);
            const copies = [];
            const HOME = new Set(["node_modules", "_poc", "_deps", "harness", "cache", "out", "target", "artifacts", "typechain-types", "lib", "vendor", ".git", "SOURCES"]);
            const walkRun = (d, run, out) => {
                for (const e of readdirSync(d, { withFileTypes: true })) {
                    if (e.isDirectory()) {
                        if (HOME.has(e.name)) continue;
                        walkRun(join(d, e.name), run, out);
                    } else out.push({ run, path: join(d, e.name) });
                }
            };
            const rfiles = [];
            for (const r of runDirs) walkRun(join(audits, r), r, rfiles);
            for (const f of rfiles) {
                if (!/\.(sol|rs|move|cairo|vy|ts|js)$/.test(f.path)) continue;
                const h = shaOf(f.path);
                if (tgt.has(h)) copies.push(`${relative(base, f.path)} == ${relative(base, tgt.get(h))}`);
            }
            const families = new Map();
            for (const r of runDirs) {
                const key = r.replace(/-[a-z0-9]+-[0-9]{8}$/, "").replace(/-[0-9]{8}$/, "");
                if (!families.has(key)) families.set(key, []);
                families.get(key).push(r);
            }
            const fragmented = [...families.entries()].filter(([, v]) => v.length > 2).sort((a, b) => b[1].length - a[1].length);
            const only = String(args?.run ?? "").replace(/^\/+/, "").replace(/\/+$/, "").replace(/^audits\//, "");
            const mine = only
                ? {
                      dup: undeclared.filter((x) => x.startsWith(`${only}|`)),
                      copies: copies.filter((x) => x.startsWith(`audits/${only}/`) || x.startsWith(`${only}/`)),
                  }
                : { dup: undeclared, copies };
            const wantCheck = String(args?.check ?? "false") === "true";
            const bad = mine.dup.length + mine.copies.length;
            const head = only
                ? `run_origin_guard: audits/${only} duplicates=${mine.dup.length} copied_sources=${mine.copies.length}`
                : `run_origin_guard: audits/ runs=${runDirs.length} duplicate_sets=${dupSets.length} undeclared=${undeclared.length} copied_sources=${copies.length}`;
            const lines = [
                head,
                ...mine.dup.slice(0, limit).map((x) => `- derived artefact copied, not derived: ${x} (declare reused_from=<run> sha=<12> in PROVENANCE.md, or derive it from this run's roots)`),
                ...mine.copies.slice(0, limit).map((x) => `- target source carried inside the run: ${x} (cite targets/<file>:line; a copy is not a citation)`),
                ...(only ? [] : fragmented.slice(0, 4).map(([k, v]) => `- fragmentation: ${v.length} runs for ${k} (${v.slice(0, 5).join(", ")}${v.length > 5 ? ", ..." : ""}) - continue one ledger, do not scaffold a copy`)),
                `direction: one run per target family, continued from its own COVERAGE.tsv; a reused artefact states reused_from=<run> sha=<12>`,
            ];
            if (wantCheck && bad > 0) lines.push(`REFUSED - ${bad} undeclared duplicate(s) for ${only || "the tree"}`);
            return cap(lines.join("\n"));
        },
    });
    /* claim_judge — the ordered evidence judge. eval.py grades a ROW's form; nothing chained
       the evidence a CLAIM needs. This runs the gates that already exist, in evidence order,
       and stops at the first refusal. It re-implements none of them: unit_gate, magnitude_gate
       and triage_selfcheck are shelled, poc_lint is read from the tool registry by name, and the
       band requirements are the same judge() severity_guard uses. */
    add({
        name: "claim_judge",
        description:
            "The ordered evidence judge for a claim about to be filed, and the answer to 'is anything more logical than eval.py': eval grades a row's form, this grades the claim's chain in evidence order and returns ONE verdict, first refusal wins. 1) unit_gate.py --package: report+trace+poc present, Output verbatim, hedge-free, novelty receipt, design questions, vulnerable source embedded. 2) novelty.md verdict must be NOVEL: a KNOWN/DUP/FIX-RESIDUAL resemblance pays zero. 2b) prior_shape marker (none|family:<slug>|fix:<sha>|dup:<id>) must be stated; a declared duplicate is refused, a family/fix resemblance needs root_difference, and prior_shape=none is cross-checked against the program's recorded prior claims in config/novelty-prior-claims.tsv and against the venue ruling ledger config/known-issues-<program>.md, so a shape the venue already rejected is refused as prior art. 3) poc_lint: the PoC code rules and the -vvvv trace. 4) magnitude_gate.py --claim: the band from the measured delta ratio, not the class name. 5) the severity_guard requirements: asset, unprivileged actor, permissionless path, value/authority harm (not a revert), mechanism id, negative control, third-party victim delta. 5b) ontology: a victim_delta denominated in the token the victim spent, or one that sits inside the bound the victim signed, needs a measured fair_value_reference or is refused (a spend is not a loss). 6) triage_selfcheck.py --run: provenance - generated code names its generator, a fix-shaped line names its patch lineage. Exit 0 means the evidence chain holds; it does not mean the bug is real.",
        parameters: {
            package: { type: "string", required: true, description: "Finding package directory, e.g. .dsh/findings/1inch-smartcontract/<finding>." },
            claim: { type: "string", required: true, description: "The claim as JSON: band, asset, actor, path, harm, evidence, mechanism, control, victim, victim_delta, privilege_required, prior_shape, root_difference, and for the ontology step victim_delta_token, spent_token, signed_bound, fair_value_reference." },
            run: { type: "string", required: true, description: "Run directory for the provenance step, e.g. audits/1inch-relay-20261123." },
            poc: { type: "string", description: "PoC path; defaults to poc.sol/poc.rs inside the package." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args, exec) {
            const base = root();
            const py = python();
            if (!args?.package) return "claim_judge: REFUSED exit=3 no package: pass package=.dsh/findings/<program>/<finding>";
            if (!args?.claim) return "claim_judge: REFUSED exit=3 no claim: pass claim=<json>; magnitude_gate and the band requirements read it";
            if (!args?.run) return "claim_judge: REFUSED exit=3 no run: provenance cannot be certified without run=<audits/...>";
            const pkg = join(base, String(args.package));
            if (!existsSync(pkg)) return `claim_judge: REFUSED exit=3 no package at ${pkg}`;
            let claim;
            try {
                claim = typeof args.claim === "string" ? JSON.parse(args.claim) : args.claim;
            } catch (err) {
                return `claim_judge: REFUSED exit=3 claim is not JSON (${String(err).slice(0, 80)})`;
            }
            const band = String(claim?.band ?? claim?.severity ?? "").toUpperCase();
            if (!["CRITICAL", "HIGH"].includes(band)) {
                return `claim_judge: REFUSED exit=1 band ${band || "(none)"} is below the floor: only critical/high are filed (rule 12); park it in CLAIMS.parked.tsv`;
            }
            const log = [];
            const runScript = (label, script, argv) => {
                const path = join(base, "scripts", script);
                if (!existsSync(path)) return { code: 3, note: `${label}: REFUSED exit=3 ${script} is missing` };
                const r = spawnSync(py, [path, ...argv], { cwd: base, encoding: "utf8", timeout: 300_000 });
                const out = `${r.stdout ?? ""}${r.stderr ?? ""}`.trim();
                const last = out.split("\n").filter(Boolean).slice(-1)[0] ?? "";
                return { code: r.status ?? 1, note: `${label}: exit=${r.status ?? 1}${last ? ` | ${last}` : ""}` };
            };
            const step = (s) => {
                log.push(s.note);
                return s.code;
            };

            const unit = runScript("1 unit_gate", "unit_gate.py", ["--package", pkg]);
            if (step(unit) !== 0) return cap(["claim_judge: REFUSED at step 1 (unit_gate)", ...log].join("\n"));

            /* novelty_gate records a verdict but does not refuse a non-NOVEL one; a duplicate pays
               zero however exact the arithmetic, so the filer's policy is applied here. */
            const novFile = ["novelty.md", "NOVELTY.md"].map((f) => join(pkg, f)).find((f) => existsSync(f));
            let novelty = null;
            if (novFile) {
                const body = readFileSync(novFile, "utf8");
                const line = body.match(/Verdict:\s*\**\s*(NOVEL|KNOWN|FIX-RESIDUAL|DUP)/i);
                const any = body.match(/\b(NOVEL|KNOWN|FIX-RESIDUAL|DUP)\b/i);
                novelty = (line?.[1] ?? any?.[1] ?? "").toUpperCase() || null;
            }
            log.push(`2 novelty: ${novelty ?? "(no verdict)"}`);
            if (novelty !== "NOVEL") {
                return cap([
                    `claim_judge: REFUSED at step 2 (novelty is ${novelty ?? "not stated"}): a finding that resembles prior art or a vendor fix pays zero; it stays a Lead-side note, never a filed claim`,
                    ...log,
                ].join("\n"));
            }

            /* 2c cited prior: a marker that names a fix or an earlier claim is a statement about OUR
           record. The record must exist in config/novelty-prior-claims.tsv or
           config/known-issues-<program>.md, otherwise the citation is a memory, and a memory once
           demoted a correct marker with a sentence ("that report is EVM") that the artifact refuted. */
        {
          const prog2 = String(claim?.program ?? args.package.split("/").filter(Boolean).slice(-2)[0] ?? "").trim();
          const cited = [];
          for (const [k, v] of Object.entries(claim || {})) {
            if (!/^(prior_fix|prior_claim|prior_dup|internal_origin|novelty_ref|fix_ref)$/i.test(k)) continue;
            for (const id of String(v || "").split(/[\s,;]+/)) if (id) cited.push({ k, id });
          }
          if (cited.length) {
            const rec = [];
            const readRows = (file) => {
              try {
                for (const line of readFileSync(file, "utf8").split("\n")) {
                  if (!line.trim() || line.startsWith("#") || line.startsWith("---")) continue;
                  rec.push(line.toLowerCase());
                }
              } catch { /* an absent ledger is not a pass */ }
            };
            readRows(join(base, "config", "novelty-prior-claims.tsv"));
            readRows(join(base, "config", "known-issues-" + prog2 + ".md"));
            const unresolved = cited.filter((c2) => {
              const id = c2.id.toLowerCase().replace(/^(fix-residual|fix|dup|prior-art|variant):/, "");
              const toks = id.split(/[-:_]/).filter((x) => x.length >= 3);
              if (!toks.length) return true;
              return !rec.some((row) => toks.every((tok) => row.includes(tok)));
            });
            if (unresolved.length) {
              log.push(`2c cited prior: unresolved ${unresolved.map((c2) => c2.k + "=" + c2.id).join(", ")}`);
              return cap([
                `claim_judge: REFUSED at step 2c (cited prior record not in the ledger: ${unresolved.map((c2) => c2.id).join(", ")})`,
                "A marker or fix reference is a claim about our own record. Put the row in config/novelty-prior-claims.tsv (or config/known-issues-<program>.md) with its surface and root cause, or drop the citation - and when the record exists, read its scope page before writing the marker.",
                ...log,
              ].join("\n"));
            }
            log.push(`2c cited prior: ${cited.length} reference(s) resolved in the ledger`);
          }
        }

        /* 2b prior claims: a venue's duplicate ruling names an earlier report that is in neither
               the vendor audit list nor the local ledger, so the program's own submission history is
               a separate source. The table is data (config/novelty-prior-claims.tsv), the marker is
               the claim's own prior_shape field, and this step refuses only when the two disagree. */
            const priorTable = (() => {
                const f = join(base, "config", "novelty-prior-claims.tsv");
                if (!existsSync(f)) return [];
                const rows = readFileSync(f, "utf8").split("\n").filter(Boolean);
                const head = rows.shift().split("\t").map((s) => s.trim());
                return rows.map((l) => Object.fromEntries(l.split("\t").map((c, i) => [head[i], (c ?? "").trim()])));
            })();
            const pkgProgram = String(claim?.program ?? args.package.split("/").filter(Boolean).slice(-2)[0] ?? "").trim();
            /* 2b-ii venue ruling ledger: config/known-issues-<program>.md is where a venue's own
               rejections/duplicates are recorded, and a claim that re-derives one of those shapes is
               prior art even when the submission table has no row for it. Parsed here, not in a script. */
            const issueLedger = (() => {
                const f = join(base, "config", `known-issues-${pkgProgram}.md`);
                if (!existsSync(f)) return [];
                return readFileSync(f, "utf8")
                    .split("\n")
                    .filter((l) => l.startsWith("|") && !/^\|\s*-+/.test(l) && !/^\|\s*id\s*\|/i.test(l))
                    .map((l) => l.split("|").map((c) => c.trim()).filter((_, i, a) => i > 0 && i < a.length - 1))
                    .filter((cells) => cells.length >= 3)
                    .map((cells) => ({
                        program: pkgProgram,
                        claim_id: cells[0],
                        received: "",
                        severity: "",
                        status: cells[cells.length - 1].slice(0, 60),
                        surface: "",
                        root_cause: cells.slice(1, -1).join(" "),
                        evidence_url: "",
                        source: `config/known-issues-${pkgProgram}.md`,
                    }));
            })();
            const shapeRaw = String(claim?.prior_shape ?? claim?.priorShape ?? "").trim();
            const shape = shapeRaw.toLowerCase();
            const claimText = [
                claim?.title,
                claim?.summary,
                claim?.root_cause,
                claim?.harm,
                claim?.impact,
                claim?.path,
                claim?.asset,
                claim?.actor,
                claim?.evidence,
                claim?.mechanism,
            ]
                .filter(Boolean).join(" ").toLowerCase();
            const toks = (s) => new Set(String(s).toLowerCase().split(/[^a-z0-9]+/).filter((t) => t.length >= 6));
            const overlap = (prior) => {
                const p = toks(prior.root_cause);
                let n = 0;
                for (const t of toks(claimText)) if (p.has(t)) n += 1;
                return n;
            };
            const same = priorTable
                .map((r) => ({ ...r, source: r.source ?? "config/novelty-prior-claims.tsv" }))
                .concat(issueLedger)
                .filter((r) => !r.program || r.program === pkgProgram);
            const hit = claimText ? same.map((r) => ({ r, n: overlap(r) })).sort((a, b) => b.n - a.n)[0] : null;
            if (same.length > 0 && toks(claimText).size < 8) {
                log.push("2b prior: no descriptive text");
                return fail(
                    `claim_judge: REFUSED at step 2b (no descriptive text): the program records ${same.length} prior claim(s), so a claim must carry a root_cause/title/summary/path whose words can be compared against them; a claim with fewer than 8 comparable words cannot be tested for duplicate risk.`,
                    log,
                );
            }
            if (!shape) {
                log.push("2b prior: (no prior_shape)");
                return cap([
                    "claim_judge: REFUSED at step 2b (no prior_shape marker): a claim states what it resembles before it is filed, as prior_shape=none|family:<slug>|fix:<sha>|dup:<id>. " +
                        (hit && hit.n >= 5 ? `The closest recorded prior claim is ${hit.r.claim_id} (${hit.r.status}) with ${hit.n} shared root-cause tokens.` : "The table config/novelty-prior-claims.tsv holds this program's recorded prior claims."),
                    ...log,
                ].join("\n"));
            }
            if (shape.startsWith("dup:")) {
                log.push(`2b prior: dup:${shape.slice(4)}`);
                return cap([
                    `claim_judge: REFUSED at step 2b (declared duplicate of ${shapeRaw.slice(4)}): duplicates pay zero however exact the arithmetic; the finding stays a Lead-side note`,
                    ...log,
                ].join("\n"));
            }
            if (shape.startsWith("family:") || shape.startsWith("fix:")) {
                const rd = String(claim?.root_difference ?? "").trim();
                log.push(`2b prior: ${shape}`);
                if (rd.length < 30) {
                    return cap([
                        `claim_judge: REFUSED at step 2b (${shape} with no root_difference): a resemblance to a family or a fix is defeated in the claim, not assumed away; state root_difference=<why this root cause is not the recorded one>`,
                        ...log,
                    ].join("\n"));
                }
            } else if (shape !== "none") {
                log.push(`2b prior: ${shape}`);
                return cap(["claim_judge: REFUSED at step 2b (unknown prior_shape): expected none|family:<slug>|fix:<sha>|dup:<id>", ...log].join("\n"));
            } else {
                log.push(`2b prior: none${hit && hit.n >= 5 ? ` (closest ${hit.r.claim_id}, ${hit.n} shared tokens)` : ""}`);
            }
            if (shape === "none" && hit && hit.n >= 5) {
                const hitStatus = String(hit.r.status ?? "");
                const genericShape = /^generic\b/i.test(hitStatus) || /^GEN-/.test(String(hit.r.claim_id ?? ""));
                if (genericShape) {
                    log.push(`2b prior: generic ${hit.r.claim_id} (${hit.n} shared tokens)`);
                    return cap([
                        `claim_judge: REFUSED at step 2b (prior_shape=none but ${hit.n} root-cause tokens match the cross-program shape ${hit.r.claim_id}: ${String(hit.r.root_cause ?? "").slice(0, 120)}...): a shape recorded across programs is prior art on a new target too; set prior_shape=family:<slug> plus root_difference=<why this root cause is not that shape>`,
                        ...log,
                    ].join("\n"));
                }
                /* An internal conversion is our own earlier evidence, never a venue filing: it does
                   not make a claim a duplicate, but it does make the claim not-new, so the filing must
                   carry its internal lineage instead of pretending the shape appeared from nowhere. */
                const filed = /^filed\b/i.test(String(hit.r.status ?? ""));
                if (!filed) {
                    const origin = String(claim?.internal_origin ?? claim?.internalOrigin ?? "").trim();
                    if (origin !== hit.r.claim_id) {
                        log.push(`2b prior: internal ${hit.r.claim_id} (${hit.n} shared tokens)`);
                        return cap([
                            `claim_judge: REFUSED at step 2b (prior_shape=none but ${hit.n} root-cause tokens match our own earlier conversion ${hit.r.claim_id}, which has no venue filing record): an internal conversion is not a duplicate at the venue, and it is not new work either; set internal_origin=${hit.r.claim_id} and keep prior_shape=none, or prior_shape=dup:${hit.r.claim_id} if the venue has already ruled on it`,
                            ...log,
                        ].join("\n"));
                    }
                    log.push(`2b prior: internal origin ${hit.r.claim_id} declared`);
                } else {
                    return cap([
                        `claim_judge: REFUSED at step 2b (prior_shape=none but ${hit.n} root-cause tokens match recorded claim ${hit.r.claim_id}, ${hit.r.status}, ${hit.r.received}): set prior_shape=dup:${hit.r.claim_id} if it is the same root cause, or prior_shape=family:<slug> plus root_difference=<why not>`,
                        ...log,
                    ].join("\n"));
                }
            }

            const pocPath = args?.poc
                ? join(base, String(args.poc))
                : ["poc.sol", "poc.rs", "PoC.sol", "poc.ts", "poc.js", "poc.mjs", "poc.go", "poc.move", "poc.cairo", "poc.vy", "poc.py", "poc.fc", "poc.sway", "poc.tact"].map((f) => join(pkg, f)).find((f) => existsSync(f));
            const tracePath = ["output.txt", "trace.txt"].map((f) => join(pkg, f)).find((f) => existsSync(f));
            if (!pocPath) return cap(["claim_judge: REFUSED exit=3 no poc file in the package (poc.sol|poc.rs|poc.ts|poc.js|poc.go|poc.move|poc.cairo|poc.vy|poc.py|poc.fc|poc.sway|poc.tact)", ...log].join("\n"));
            if (!tracePath) return cap(["claim_judge: REFUSED exit=3 no output.txt|trace.txt in the package", ...log].join("\n"));
            if (pocPath.endsWith(".sol")) {
                const lint = ctxEnv.tools.get("poc_lint");
                if (!lint) return cap(["claim_judge: REFUSED exit=3 poc_lint is not registered: the PoC rules cannot be checked", ...log].join("\n"));
                const verdict = await lint.execute({ path: pocPath, output: tracePath }, exec);
                const vt = String(verdict ?? "");
                let clean = false;
                try {
                    clean = JSON.parse(vt)?.ok === true;
                } catch (err) {
                    clean = /^ok\b/i.test(vt);
                }
                log.push(`3 poc_lint: ${clean ? "ok" : vt.slice(0, 240)}`);
                if (!clean) return cap(["claim_judge: REFUSED at step 3 (poc_lint)", ...log].join("\n"));
            } else {
                log.push(`3 poc_lint: not applicable (${pocPath.split(".").pop()}) - step 1 checked the captured trace`);
            }

            const mag = runScript("4 magnitude_gate", "magnitude_gate.py", ["--claim", JSON.stringify(claim)]);
            if (step(mag) !== 0) return cap(["claim_judge: REFUSED at step 4 (magnitude_gate)", ...log].join("\n"));

            const v = judge(claim, base);
            // 4b. the program's own payout framework decides whether this harm is payable at all
            // (operator, 2026-11-25: a program publishes severity x likelihood, modifiers, a rounding
            // step, a floor and a cap — and rules such as "theft outranks freeze", "admin-only is the
            // lowest tier"). A band is not a payout: those rules demote a claim the class name would
            // have carried, and with no recorded framework nothing mechanical stands between a class
            // name and a report. So the run's program must have a terms file and the claim must state
            // its own tier on that framework.
            const termsTool = ctxEnv.tools.get("program_terms");
            if (!termsTool) return cap(["claim_judge: REFUSED exit=3 program_terms is not registered: the payout framework cannot be read", ...log].join("\n"));
            const runRelEarly = String(args.run).startsWith("/") || String(args.run).startsWith("audits/") ? String(args.run) : join("audits", String(args.run));
            const progFile = join(base, runRelEarly, "PROGRAM.txt");
            const progSlug = (existsSync(progFile) ? readFileSync(progFile, "utf8").trim().split(/\s+/)[0] : String(claim.program ?? "")).toLowerCase();
            if (!progSlug) return cap([`claim_judge: REFUSED at step 4b (no program recorded for ${runRelEarly}: write PROGRAM.txt, or claim.program)`, ...log].join("\n"));
            if (!claim.program_severity || !claim.program_likelihood) {
                return cap([
                    `claim_judge: REFUSED at step 4b (band ${claim.band ?? "(none)"} is stated without the program's own tiers): ` +
                        `set program_severity=S1..S4 and program_likelihood=L1..L3 read from ${progSlug}'s framework ` +
                        `(program_terms action=scan records it; action=band shows the payout of each tier pair)`,
                    ...log,
                ].join("\n"));
            }
            const bandOut = String(
                await termsTool.execute(
                    {
                        action: "band",
                        slug: progSlug,
                        severity: claim.program_severity,
                        likelihood: claim.program_likelihood,
                        modifiers: Array.isArray(claim.modifiers) ? claim.modifiers.join(",") : String(claim.modifiers ?? ""),
                        theft: claim.theft,
                        freeze: claim.freeze,
                        admin_only: claim.admin_only,
                        external_path_to_role: claim.external_path_to_role,
                    },
                    exec,
                ),
            );
            const payout = Number((bandOut.match(/payout=\$([0-9]+)/) ?? [])[1] ?? -1);
            if (/REFUSED/.test(bandOut) || !(payout > 0)) {
                return cap([`claim_judge: REFUSED at step 4b (the program's payout framework refuses this claim)`, ...log, "", ...bandOut.split("\n").slice(0, 12)].join("\n"));
            }
            log.push(`4b program payout: ${progSlug} ${claim.program_severity} x ${claim.program_likelihood} = $${payout}`);

            log.push(`5 severity requirements: ${v.ok ? "ALLOW" : "REFUSE"}`);
            if (!v.ok) return cap(["claim_judge: REFUSED at step 5 (severity requirements)", ...log, "", ...v.reasons.map((r) => `- ${r}`)].join("\n"));

            const onto = ontologyCheck(claim);
            log.push(`5b ontology: ${onto.ok ? "PROPERTY" : "REFUSE"}`);
            if (!onto.ok) return cap(["claim_judge: REFUSED at step 5b (ontology)", ...log, "", ...onto.reasons.map((r) => `- ${r}`)].join("\n"));

            // 5c. What the code cannot state is settled by a fetched source, not by an opinion
            // (operator 2026-11-25: "riset semua datanya ke internet baru di kelola"). Who holds a
            // role, which signer is authorised, what a deployment parameter is — a claim that rests on
            // one of those carries settles=<SOURCES id>, and that record exists with a verified quote.
            const needsSource = claim.off_chain === true || String(claim.settles ?? "").trim();
            if (needsSource) {
                const ids5 = String(claim.settles ?? "").split(/[,\s]+/).map((s) => s.trim()).filter(Boolean);
                if (!ids5.length) {
                    return cap([
                        "claim_judge: REFUSED at step 5c (off_chain=true without settles=<SOURCES id>): a fact the code cannot state is settled by a fetched page, not by an assertion",
                        ...log,
                    ].join("\n"));
                }
                for (const id5 of ids5) {
                    const f5 = join(base, runRelEarly, "SOURCES", `${id5}.md`);
                    if (!existsSync(f5)) {
                        return cap([
                            `claim_judge: REFUSED at step 5c (settles=${id5} has no record at ${relative(base, f5)}): run external_fact run=${runRelEarly} id=${id5} url=<page> question=<what> quote=<the sentence that settles it>`,
                            ...log,
                        ].join("\n"));
                    }
                    if (!/verdict:\s*settled/i.test(readFileSync(f5, "utf8"))) {
                        return cap([`claim_judge: REFUSED at step 5c (settles=${id5} is recorded but not settled: the quote was not found on the page)`, ...log].join("\n"));
                    }
                }
                log.push(`5c sources: ${ids5.join(", ")} settled`);
            } else {
                log.push("5c sources: none required (the claim rests on the code alone)");
            }

            const raw = String(args.run);
            const runDir = raw.startsWith("/") || raw.startsWith("audits/") ? raw : join("audits", raw);
            const prov = runScript("6 triage_selfcheck", "triage_selfcheck.py", ["--run", runDir, "--check"]);
            if (step(prov) !== 0) return cap(["claim_judge: REFUSED at step 6 (provenance)", ...log].join("\n"));

            return cap(["claim_judge: ACCEPTED - the evidence chain holds. This is not proof the bug is real; the executed trace is.", ...log].join("\n"));
        },
    });

    /* axiom_report — the zero-RAG half of the operator's blueprint: derive the protocol's own
       conservation / coupling / lifecycle / interleaving axioms from the map it already has, so a
       hypothesis is argued against the target's mathematics instead of against a remembered bug.
       Deterministic, no model, no corpus. An axiom is a test obligation, never a finding. */
    add({
        name: "axiom_report",
        description:
            "Derive the target's own axioms from the run's mapped artefacts (no corpus, no model): which state each function writes, the states with more than one writer (coupling), the writes of a removal verb whose sibling writer adds back (lifecycle/sum shape), the functions that write state and make an external call in the same function (interleaving window), the states read but never written (an assumption that must hold by construction), and the value-moving functions no coverage row names. Writes <run>/AXIOMS.md. Refuses (exit=3) when the run has no mapped rows: an axiom from an unmapped file is a guess.",
        parameters: {
            run: { type: "string", required: true, description: "Run directory under audits/." },
            write: { type: "boolean", description: "Write <run>/AXIOMS.md (default true)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf(config);
            const raw = String(args?.run ?? "").trim();
            if (!raw) return "axiom_report: run is required (a directory under audits/)";
            const runDir = raw.startsWith("/") || raw.includes("/") ? raw : join("audits", raw);
            const dir = join(base, runDir);
            if (!existsSync(dir)) return `axiom_report: no directory ${dir}`;
            const mapRoot = ["map", "maps"].map((m) => join(dir, m)).find((p) => existsSync(p));
            const tsv = (p) => {
                try {
                    const lines = readFileSync(p, "utf8").split("\n").filter((l) => l.trim() !== "");
                    const head = lines[0].split("\t").map((h) => h.trim());
                    return lines.slice(1).map((l) => Object.fromEntries(head.map((h, i) => [h, l.split("\t")[i] ?? ""])));
                } catch { return []; }
            };
            const paths = [];
            if (mapRoot) for (const e of readdirSync(mapRoot, { withFileTypes: true })) {
                if (!e.isDirectory()) continue;
                for (const r of tsv(join(mapRoot, e.name, "PATHS.tsv"))) paths.push({ ...r, pkg: e.name });
            }
            if (paths.length === 0) return `axiom_report: REFUSED exit=3 - ${runDir} has no mapped PATHS.tsv row; map the target before deriving an axiom (an axiom from an unmapped file is a guess).`;
            // A function's body must not bleed into its sibling: the map's body_lines counts to the end
            // of the function, but a reader that slices line+body_lines can swallow the NEXT function's
            // statement (measured 2026-11-23: getBalance was reported as the writer of setBalance's
            // INSERT). The span stops at the next mapped line in the same file.
            const lineIndex = new Map();
            for (const r of paths) { const k = String(r.file ?? ""); const l2 = lineIndex.get(k) ?? []; l2.push({ line: Number(r.line) || 0, bl: Number(r.body_lines ?? 0) || 0 }); lineIndex.set(k, l2); }
            for (const [, l2] of lineIndex) l2.sort((a, b) => a.line - b.line);
            const spanOf = (r) => {
                const own = Number(r.line) || 1;
                const bl = Math.max(Number(r.body_lines ?? 40) || 40, 30);
                const l2 = lineIndex.get(String(r.file ?? "")) ?? [];
                const nx = l2.find((x) => x.line > own);
                // A nested closure is mapped as its own row and inherits the enclosing body size, so a
                // next row that spans at least as far as this one is INSIDE this body, not a sibling.
                if (!nx || nx.bl >= bl) return bl;
                return Math.min(bl, Math.max(nx.line - own, 5));
            };
            const views = [];
            if (mapRoot) for (const e of readdirSync(mapRoot, { withFileTypes: true })) {
                if (!e.isDirectory()) continue;
                for (const r of tsv(join(mapRoot, e.name, "VIEWS.tsv"))) views.push({ ...r, pkg: e.name });
            }
            const priv = tsv(join(dir, "PRIVILEGE.tsv"));
            const cov = tsv(join(dir, "COVERAGE.tsv"));
            const cited = new Set(cov.map((r) => String(r.surface ?? "").split(":")[0]));
            const bare = (s) => String(s ?? "").replace(/\[[^\]]*\]/g, "").trim();
            const statesOf = (r) => String(r.writes ?? "").split(",").map(bare).filter((s) => /^[A-Za-z_]\w*$/.test(s));
            const readsOf = (r) => String(r.reads ?? "").split(",").map(bare).filter((s) => /^[A-Za-z_]\w*$/.test(s));
            const EXT = /\b(call\{|delegatecall|staticcall|transfer|transferFrom|safeTransfer|mint|burn|invoke|execute)\b/i;
            // An "external call" in the map's calls cell is a NAME, and the cell mixes four things:
            // event emissions (Transfer, Call), revert errors (HubTransferFailed, EmptyOrderBalance),
            // type casts (address, type, IERC20) and real calls. Measured 2026-11-26: the old rule
            // matched the word "transfer" inside the event name `Transfer`, so every ERC20 sibling
            // (_burn, _mint, transfer, transferFrom) became an "interleaving window" and compose_pairs
            // paired the axiom with a row on the same lines ("_pullOrderFunds with a row on 295-312").
            // A window now needs a call that is not an event/error/cast name.
            const isEventish = (t) => /^[A-Z][A-Za-z0-9_]*$/.test(t) && !/^I[A-Z]/.test(t);
            const hasReceiver = (cell) => /\bI[A-Z][A-Za-z0-9_]*\b/.test(cell) || /\b[A-Za-z_][A-Za-z0-9_]*\.(transfer|transferFrom|mint|burn|approve|call|send|safeTransfer|safeTransferFrom)\b/.test(cell);
            const externalCalls = (r) => {
                const cell = String(r.calls ?? "");
                const recv = hasReceiver(cell);
                const out = [];
                for (const raw of cell.split(",")) {
                    const t = raw.trim();
                    if (!t || isEventish(t)) continue;
                    if (/^(call\{|delegatecall|staticcall)/i.test(t)) out.push(t);
                    else if (/^(safeTransfer|safeTransferFrom|transferFrom|approve|permit|sendValue|lowLevelCall|rawCall|tryCall)/i.test(t)) out.push(t);
                    else if (recv && /^(transfer|mint|burn|call|send|execute)$/i.test(t)) out.push(t);
                }
                return out;
            };
            const writers = new Map();
            for (const r of paths) for (const s of statesOf(r)) {
                const list = writers.get(s) ?? [];
                list.push({ fn: `${r.contract ?? ""}.${r.function}`, file: r.file, line: r.line, ext: EXT.test(String(r.calls ?? "")), guard: String(r.guards ?? "").slice(0, 90), pkg: r.pkg });
                writers.set(s, list);
            }
            const readers = new Map();
            for (const v of views) for (const s of readsOf(v)) {
                const list = readers.get(s) ?? [];
                list.push(`${v.file}:${v.line}`);
                readers.set(s, list);
            }
            const coupled = [...writers.entries()].filter(([, w]) => w.length > 1).sort((a, b) => b[1].length - a[1].length);
            const crossFile = coupled.filter(([, w]) => new Set(w.map((x) => x.file)).size > 1);
            const removed = [...writers.entries()].filter(([s, w]) =>
                w.some((x) => /(delete|erase|reset|clear|remove|pop)/i.test(x.fn)) && w.some((x) => /(add|set|push|insert|mint|credit|deposit|store|update)/i.test(x.fn)));
            const windows = paths.filter((r) => statesOf(r).length > 0 && externalCalls(r).length > 0);
            const readOnly = [...readers.keys()].filter((s) => !writers.has(s)).slice(0, 20);
            // Scope: PRIVILEGE.tsv is produced over the whole checkout, so a vendored library would
            // otherwise be counted as this run's surface (measured 2026-11-23: 477 benefit rows on a
            // 37-file lane, every one of them lib/0x-settler/...). The run's IN-SCOPE.txt decides.
            const scopeList = (() => { try { return readFileSync(join(dir, "IN-SCOPE.txt"), "utf8").split("\n").map((s2) => s2.trim()).filter(Boolean); } catch { return []; } })();
            const inScopeFile = (f) => scopeList.length === 0 || scopeList.some((p2) => p2 === f || p2.endsWith(`/${f}`) || p2.endsWith(String(f)));
            const paramList = (r) => String(r.params ?? "").split(",").map((x) => x.trim()).filter(Boolean).map((x) => {
                if (x.includes(":")) { const [n, t] = x.split(":"); return { name: String(n).trim().replace(/^_/, ""), type: String(t ?? "").trim() }; }
                const tk = x.split(/\s+/);
                return { name: String(tk[tk.length - 1] ?? "").replace(/^_/, ""), type: String(tk[0] ?? "") };
            });
            const fileOf = (f) => {
                const c = scopeList.filter((p2) => p2 === f || p2.endsWith(`/${f}`) || p2.endsWith(String(f)));
                const one = c.length === 1 ? c[0] : (c.find((p2) => p2.endsWith(`/${f}`)) ?? c[0]);
                return one ? existing(one) : "";
            };
            // A run's IN-SCOPE entries are often REPO-relative (`src/x.sol`) while the map is built with
            // --root targets/<repo>/src, so `join(base, entry)` points at workspace/src/x.sol and never
            // exists (measured 2026-11-26 on v4lend: 0 value exits found in a repo that transfers on
            // every exit). Resolve the entry under targets/<repo>/ before giving up.
            const repoDirs = (() => {
                try { return readdirSync(join(base, "targets"), { withFileTypes: true }).filter((e) => e.isDirectory()).map((e) => e.name); } catch { return []; }
            })();
            const underTargets = (rel) => {
                for (const repo of repoDirs) {
                    const p2 = join(base, "targets", repo, rel);
                    if (existsSync(p2)) return p2;
                }
                return "";
            };
            const existing = (rel) => {
                if (!rel) return "";
                const direct = join(base, rel);
                if (existsSync(direct)) return direct;
                return underTargets(rel);
            };
            const privIn = priv.filter((r) => inScopeFile(String(r.file ?? "").split(":")[0]));
            const valueFns = privIn.filter((r) => String(r.value_verbs ?? "").trim() !== "" && String(r.value_verbs ?? "").trim() !== "-");
            // Value that moves without a value VERB in the map's calls cell: an off-chain money path
            // persists with SQL (db.tx / INSERT / UPDATE) and the map records the callee name, not the
            // transfer. Measured on the off-chain run: 168 mapped rows, 0 with a transfer verb, while
            // db.tx appears in the credit writers - so a verb-only rule reports "no value exits" on a
            // ledger whose whole subject is a balance.
            const MONEY_BODY = /(db\.tx\s*\(|\.query\s*\(|INSERT\s+INTO|UPDATE\s+[a-z_]+\s+SET|safeTransferFrom\s*\(|safeTransfer\s*\(|transferFrom\s*\(|\.transfer\s*\(|sendValue\s*\(|\bmint\s*\(|\bburn\s*\(|\bwithdraw\s*\()/i;
            const bodyValue = [];
            for (const r of paths) {
                const f = String(r.file ?? "");
                if (!inScopeFile(f)) continue;
                if (/\b(transfer|transferFrom|safeTransfer|safeTransferFrom|mint|burn)\b/.test(String(r.calls ?? ""))) continue;
                const p2 = fileOf(f);
                if (!p2) continue;
                let src2 = "";
                try { src2 = readFileSync(p2, "utf8"); } catch { continue; }
                const at2 = Number(r.line) || 1;
                const span2 = spanOf(r);
                const b2 = src2.split("\n").slice(at2 - 1, at2 - 1 + span2).join("\n");
                if (!MONEY_BODY.test(b2)) continue;
                const seen = [...new Set((b2.match(/(db\.tx|INSERT\s+INTO|UPDATE\s+[a-z_]+\s+SET|safeTransferFrom|safeTransfer|transferFrom|sendValue)/gi) ?? []).map((x) => String(x).replace(/\s+/g, " ").toUpperCase()))];
                bodyValue.push({ file: f, line: at2, fn: r.function, params: r.params, verbs: seen.join(",") || "persistence-write", guarded: /require|if\s*\(/.test(b2), body_lines: r.body_lines });
            }
            const valueUncovered = valueFns.filter((r) => !cited.has(String(r.file ?? "").split(":")[0]));
            const bodyUncovered = bodyValue.filter((r) => !cited.has(String(r.file ?? "").split(":")[0]));
            const clip = (v, n = 240) => { const t = String(v ?? ""); return t.length > n ? `${t.slice(0, n)}…` : t; };
            // 7. unbound recipient: value sent to an address-typed parameter the contract's typed data
            // never covers. This is the class a per-function read cannot see, and the one window class
            // that paid: the recipient is caller-chosen and no signature binds it.
            const inScope = (() => { try { return readFileSync(join(dir, "IN-SCOPE.txt"), "utf8").split("\n").map((s2) => s2.trim()).filter(Boolean); } catch { return []; } })();
            const resolveSrc = (f) => {
                const c = inScope.filter((p2) => p2 === f || p2.endsWith(`/${f}`) || p2.endsWith(f));
                const one = c.length === 1 ? c[0] : (c.find((p2) => p2.endsWith(`/${f}`)) ?? c[0]);
                return one ? existing(one) : "";
            };
            const VALCALL = /(?:HUB\s*\.\s*)?(?:safeTransfer|safeTransferFrom|transferFrom|transfer)\s*\(([^)]{0,200})\)/g;
            const DYNCALL = /(?:^|,)\s*(?:[\w.]+\.)?(execute|call|delegatecall|multicall|aggregate3|staticcall)\s*(?:,|$)/;
            const unbound = [];
            const seenU = new Set();
            for (const r of paths) {
                const calls = String(r.calls ?? "");
                if (!/\b(transfer|transferFrom|safeTransfer|safeTransferFrom)\b/.test(calls)) continue;
                const srcPath = resolveSrc(String(r.file ?? ""));
                if (!srcPath || !existsSync(srcPath)) continue;
                let src = "";
                try { src = readFileSync(srcPath, "utf8"); } catch { continue; }
                const at = Number(r.line) || 1;
                const span = spanOf(r);
                const body = src.split("\n").slice(at - 1, at - 1 + span).join("\n");
                const typed = (src.match(/keccak256\(\s*"[^"]*"\s*\)/g) ?? []).join(" ");
                // The map's guards cell only carries modifiers, so the body is read for the guard that
                // decides WHO chooses the recipient, and the role is classified by its trust nature.
                let g = "";
                const gm = body.match(/if\s*\(\s*msg\.sender\s*!=\s*([A-Za-z_][\w.]*)/) || body.match(/require\s*\(\s*msg\.sender\s*==\s*([A-Za-z_][\w.]*)/);
                const rm = body.match(/(?:hasRole|onlyRole)\s*\(\s*([A-Z][A-Z0-9_]{2,})/);
                if (gm) g = `only ${gm[1]}`;
                else if (rm) g = `role:${rm[1]}`;
                else if (/onlyOwner|onlyAllocatorOwner/.test(body)) g = "owner(modifier)";
                else if (/isValidSignatureNow|ECDSA\.recover|_hashTypedDataV4/.test(body)) g = "signature";
                const vis = String(r.visibility ?? "").toLowerCase();
                const gclass = vis === "internal" || vis === "private" ? "internal(caller-inherits-guard)" : !g ? "any-user" : /^only /.test(g) ? (/(OWNER|owner|Admin|admin|Signer|signer|Allocator|allocator)/.test(g) ? "owner-privilege" : "named-caller") : /^role:/.test(g) ? "admin-trust-role" : g === "signature" ? "off-chain-signer" : "owner-privilege";
                const addr = paramList(r).filter((t) => /^address$/i.test(t.type)).map((t) => t.name);
                if (addr.length === 0) continue;
                for (const m of body.matchAll(VALCALL)) {
                    const first = m[1].split(",")[0].trim().replace(/^_/, "");
                    if (!addr.includes(first)) continue;
                    const key = `${r.file}:${at}:${first}`;
                    if (seenU.has(key)) continue;
                    seenU.add(key);
                    unbound.push({ file: r.file, line: at, fn: r.function, param: first, covered: typed.includes(first), paired: DYNCALL.test(calls), guard: g || String(r.guards ?? "").slice(0, 70), gclass });
                }
            }
            // 7b. event credit: the same class where the identity is a LOG, not a transfer target. §7
            // follows a value verb to a recipient; a deposit door credits by emitting the identity, so a
            // caller-supplied account field named depositor/recipient is the unbound recipient even when
            // every transfer goes to a fixed vault (measured: relay-forwarder R8-01 paid this way while
            // §7 listed nothing for the run).
            const IDENT_FIELD = /^(depositor|recipient|receiver|beneficiary|credited|credited_account|payout_to|destination|dest|owner)$/i;
            for (const f2 of inScope.filter((p2) => /\.rs$/.test(p2))) {
                const p3 = join(base, f2);
                if (!existsSync(p3)) continue;
                let src2 = "";
                try { src2 = readFileSync(p3, "utf8"); } catch { continue; }
                if (!/to_account_info\s*\(\s*\)/.test(src2)) continue;
                const l2 = src2.split("\n");
                const typed2 = (src2.match(/keccak256\(\s*"[^"]*"\s*\)/g) ?? []).join(" ");
                for (let i2 = 0; i2 < l2.length; i2++) {
                    const fm = l2[i2].match(/^\s*pub\s+(\w+)\s*:\s*(?:UncheckedAccount|AccountInfo)\b/);
                    if (!fm || !IDENT_FIELD.test(fm[1])) continue;
                    const name2 = fm[1];
                    let s2 = i2;
                    while (s2 >= 0 && !/pub\s+struct\s+\w+/.test(l2[s2])) s2--;
                    if (s2 < 0) continue;
                    const structName = (l2[s2].match(/pub\s+struct\s+(\w+)/) ?? [])[1] ?? "";
                    let e2 = s2;
                    while (e2 < l2.length && !/^\s*\}\s*$/.test(l2[e2])) e2++;
                    const block2 = l2.slice(s2, e2 + 1).join("\n");
                    if (new RegExp(`constraint\\s*=\\s*[^,]{0,160}\\b${name2}\\b|has_one\\s*=\\s*${name2}\\b`).test(block2)) continue;
                    if (!new RegExp(`self\\.${name2}\\.to_account_info\\(\\)`).test(src2)) continue;
                    let instr = "";
                    let instrLine = i2 + 1;
                    for (let j2 = 0; j2 < l2.length; j2++) {
                        const im = l2[j2].match(new RegExp(`pub\\s+fn\\s+(\\w+)\\s*\\(\\s*ctx\\s*:\\s*Context<\\s*${structName}\\s*>`));
                        if (im) { instr = im[1]; instrLine = j2 + 1; break; }
                    }
                    const key2 = `${f2}:${instrLine}:${name2}:event`;
                    if (seenU.has(key2)) continue;
                    seenU.add(key2);
                    unbound.push({ file: f2, line: instrLine, fn: instr || structName, param: name2, fieldLine: i2 + 1, covered: typed2.includes(name2), paired: false, guard: "", gclass: "any-user", via: "event" });
                }
            }
            // Arrow 1 (entry lock): an internal recipient-unbound payer matters only if some external
            // entry reaches it without a role. Resolve the caller from the same map and classify it.
            const fnIndex = new Map();
            for (const r of paths) {
                const nm = String(r.function ?? "");
                if (!nm) continue;
                const l = fnIndex.get(nm) ?? [];
                l.push(r);
                fnIndex.set(nm, l);
            }
            const roleOf = (r) => {
                const vis2 = String(r.visibility ?? "").toLowerCase();
                const gd = String(r.guards ?? "");
                if (/onlyOwner|onlyAllocatorOwner|Ownable/.test(gd)) return "owner-privilege";
                const rl = gd.match(/([A-Z][A-Z0-9_]{2,}_ROLE)/);
                if (rl) return `role:${rl[1]}`;
                if (/^\s*(view|pure)\s*$/.test(String(r.mutability ?? ""))) return "view";
                return vis2 === "public" || vis2 === "external" ? "any-user" : "internal";
            };
            const bodyGuardOf = (r2) => {
                // one-level read of the caller's own body: the map's guards cell carries modifiers only,
                // so an inline `require(msg.sender == address(this))` or `if (msg.sender != X)` is invisible.
                const p2 = resolveSrc(String(r2.file ?? ""));
                if (!p2 || !existsSync(p2)) return { g: "", cls: "" };
                let src2 = "";
                try { src2 = readFileSync(p2, "utf8"); } catch { return { g: "", cls: "" }; }
                const at2 = Number(r2.line) || 1;
                const b2 = src2.split("\n").slice(at2 - 1, at2 - 1 + spanOf(r2)).join("\n");
                const m1 = b2.match(/if\s*\(\s*msg\.sender\s*!=\s*([A-Za-z_][\w.]*)/) || b2.match(/require\s*\(\s*msg\.sender\s*==\s*([A-Za-z_][\w.]*)/);
                const m2 = b2.match(/(?:hasRole|onlyRole)\s*\(\s*([A-Z][A-Z0-9_]{2,})/);
                if (m1) return { g: m1[1] === "address(this)" ? "self-only" : `only ${m1[1]}`, cls: m1[1] === "address(this)" ? "self-only" : /(OWNER|owner|Admin|admin|Allocator|allocator|Signer|signer)/.test(m1[1]) ? "owner-privilege" : "named-caller" };
                if (m2) return { g: `role:${m2[1]}`, cls: "admin-trust-role" };
                if (/onlyOwner|onlyAllocatorOwner/.test(b2)) return { g: "owner(modifier)", cls: "owner-privilege" };
                return { g: "", cls: "" };
            };
            for (const u of unbound) {
                const me = paths.find((r2) => String(r2.file) === String(u.file) && Number(r2.line) === Number(u.line))
                    ?? (u.via === "event" ? paths.find((r2) => String(r2.function) === String(u.fn)) : undefined);
                const vis3 = String(me?.visibility ?? "").toLowerCase();
                if (vis3 !== "internal" && vis3 !== "private") {
                    u.entry = `self:${vis3 || "unknown"}`;
                    const bg0 = bodyGuardOf(me ?? {});
                    u.entryRole = bg0.cls || roleOf(me ?? {});
                    continue;
                }
                const name = String(u.fn ?? "");
                const callers = paths.filter((r2) => String(r2.calls ?? "").split(",").map((x) => x.trim().split(".").pop()).includes(name));
                const ext = callers.filter((c) => ["public", "external"].includes(String(c.visibility ?? "").toLowerCase()));
                const best = ext.find((c) => roleOf(c) === "any-user") ?? ext[0] ?? callers[0];
                u.entry = best ? `${best.function}@${best.file}:${best.line}` : "no mapped caller";
                const bg = best ? bodyGuardOf(best) : { g: "", cls: "" };
                u.entryRole = bg.cls || (best ? roleOf(best) : "unknown");
                if (bg.g) u.entryGuard = bg.g;
            }
            // Role natures are DATA, per the operator's taxonomy (2026-11-23): unprivileged / any-user,
            // user-unprivileged, owner-privilege, admin-trust-role, off-chain-signer, self-only,
            // named-caller, internal, unknown. The table says which nature can pay, so the report and
            // the gate read the same file instead of two word lists drifting apart.
            const natures = (() => {
                try {
                    const L = readFileSync(join(base, "config/role-natures.tsv"), "utf8").split("\n").filter((x) => x.trim() !== "");
                    const h = L[0].split("\t").map((x) => x.trim());
                    return L.slice(1).map((l) => Object.fromEntries(h.map((k, i) => [k, String(l.split("\t")[i] ?? "").trim()])));
                } catch { return []; }
            })();
            const natureOf = (u) => {
                const known = new Set(natures.map((n) => n.nature));
                const pick = [u.entryRole, u.gclass].find((x) => known.has(String(x ?? ""))) ?? "";
                return pick || "unknown";
            };
            for (const u of unbound) u.nature = natureOf(u);
            const unboundOpen = unbound.filter((u) => !u.covered).sort((a, b) => Number(b.paired) - Number(a.paired));
            const liveNatures = new Set((natures.length ? natures.filter((n) => /^live/.test(n.gate_action)) : [{ nature: "any-user" }]).map((n) => n.nature));
            const unboundLive = unbound.filter((u) => !u.covered && liveNatures.has(u.nature));
            // 8. persistence destination: the off-chain twin of §7. A money row in TS/SQL moves a
            // balance with INSERT/UPDATE, so the "recipient" is a column value, not a transfer target.
            // The candidate is a row whose statement names a parameter as the account it persists.
            const persistDest = [];
            for (const r of bodyValue) {
                const p4 = fileOf(String(r.file ?? ""));
                if (!p4) continue;
                let src4 = "";
                try { src4 = readFileSync(p4, "utf8"); } catch { continue; }
                const at4 = Number(r.line) || 1;
                const span4 = spanOf(r);
                const b4 = src4.split("\n").slice(at4 - 1, at4 - 1 + span4).join("\n");
                const st = b4.match(/(INSERT\s+INTO\s+[\w.]+[^;]{0,300}|UPDATE\s+[\w.]+\s+SET[^;]{0,300})/i);
                if (!st) continue;
                // only a MONEY table: a balance/credit column is what an account is owed. A key/value
                // or membership table is bookkeeping and would flood the list (measured: 3 of the first
                // 3 rows were meta(key) and role_members(account)).
                const tbl = (st[1].match(/INSERT\s+INTO\s+([\w.]+)|UPDATE\s+([\w.]+)/i) ?? []);
                const tblName = String(tbl[1] ?? tbl[2] ?? "");
                if (!/(balance|credit|debit|ledger|position|withdraw|deposit|reward|allocation|payout)/i.test(tblName)) continue;
                const prm = paramList(r).filter((t) => /^(address|string)$/i.test(t.type) && !/^(amount|value|supply|balance|decimals|chainId|blockNumber|txHash|logIndex)$/i.test(t.name)).map((t) => t.name);
                const used = prm.filter((x) => st[1].includes(x));
                if (used.length === 0) continue;
                persistDest.push({ file: r.file, line: at4, fn: r.fn, stmt: String(st[1]).replace(/\s+/g, " ").slice(0, 70), params: used, body_lines: r.body_lines });
            }
            // A count in the verdict and a list in the section must agree: the header said "62 unattended
            // value exit(s)" while section 6 printed eight (measured 2026-11-26, four lanes reported the
            // contradiction). The caps stay, the arithmetic is printed.
            const valTotal = valueUncovered.length + bodyUncovered.length;
            const valShown = Math.min(valueUncovered.length, 8) + Math.min(bodyUncovered.length, 8);
            const valMore = valTotal - valShown;
            const verdict = `VERDICT: ${windows.length} interleaving window(s), ${coupled.length} coupled state(s) (${crossFile.length} crossing a file boundary), ${removed.length} lifecycle group(s), ${valTotal} unattended value exit(s) (${bodyValue.length} of them move value without a transfer verb in the map; ${valShown} listed below${valMore > 0 ? `, ${valMore} more not listed` : ""}) and ${unboundOpen.length} unbound value recipient(s) (${unboundLive.length} with a permissionless nature) are the first test obligations; a NO_VIOLATION needs the guard that closes each one, at file:line.`;
            const lines = [
                `AXIOMS — ${runDir}`,
                `provenance: mapped rows=${paths.length} packages=${new Set(paths.map((r) => r.pkg)).size} privilege rows=${priv.length} coverage rows=${cov.length}`,
                verdict,
                "An axiom here is a TEST OBLIGATION derived from the target's own map. It is not a finding and it is not a bug class.",
                "",
                "## 1. conservation (value verbs -> the state they move)",
                ...(priv.length === 0 ? [`- the privilege table is absent for this run (PRIVILEGE.tsv rows=0): the value exits below are read from function bodies, and each one's role class is unverified until the run maps privilege`] : []),
                ...valueFns.slice(0, 12).map((r) => {
                    const w = paths.filter((p) => String(p.file) === String(r.file) && String(p.line) === String(r.line))[0];
                    const st = w ? statesOf(w).join(", ") || "(no mapped write)" : "(not a mapped path row)";
                    return clip(`- ${r.closure_verdict} ${r.file}:${r.line} ${r.function} verbs=[${r.value_verbs}] writes=[${st}] -> obligation: sum(out) <= sum(in) on the victim's delta`);
                }),
                ...(valueFns.length === 0 && bodyValue.length === 0 ? ["- none: no mapped row carries a value verb, a transfer call, or a persistence write"] : []),
                ...bodyValue.slice(0, 12).map((r) => clip(`- ${r.file}:${r.line} ${r.fn} moves value by [${r.verbs}] (no transfer verb in the map's calls cell)${r.guarded ? "" : ", no guard in body"} -> obligation: sum(out) <= sum(in) on the account whose balance the write changes`)),
                "",
                "## 2. coupling (a state written by more than one function)",
                ...coupled.slice(0, 12).map(([s, w]) => clip(`- ${s} <- ${w.length} writer(s): ${w.slice(0, 5).map((x) => `${x.fn}@${x.file}:${x.line}`).join("; ")} -> obligation: the state is closed under every writer`)),
                ...(coupled.length === 0 ? ["- none"] : []),
                "",
                "## 3. lifecycle (a removal verb and an add verb write the same state)",
                ...removed.slice(0, 8).map(([s, w]) => clip(`- ${s}: removers=[${w.filter((x) => /(delete|erase|reset|clear|remove|pop)/i.test(x.fn)).map((x) => x.fn).join(", ")}] adders=[${w.filter((x) => /(add|set|push|insert|mint|credit|deposit|store|update)/i.test(x.fn)).map((x) => x.fn).join(", ")}] -> obligation: after the remover, every adder must observe the membership/sum the removed element accounted for`)),
                ...(removed.length === 0 ? ["- none: no state has both a removal and an add writer"] : []),
                "",
                "## 4. interleaving windows (a write and an external call in one function)",
                ...windows.slice(0, 12).map((r) => clip(`- ${r.file}:${r.line} ${r.function} writes=[${statesOf(r).join(", ")}] calls=[${String(r.calls ?? "").slice(0, 80)}] guards=[${String(r.guards ?? "").slice(0, 60)}] -> obligation: the write completes before the call, or an untrusted callee observes the state mid-transition`)),
                ...(windows.length === 0 ? ["- none"] : []),
                "",
                "## 5. assumptions (a state read but never written in scope)",
                ...(readOnly.length ? readOnly.slice(0, 10).map((s) => clip(`- ${s}: read at ${[...new Set(readers.get(s))].slice(0, 3).join(", ")} and written by no mapped function -> obligation: fixed by construction, or the writer is out of the map`)) : ["- none"]),
                "",
                "## 6. unattended value exits",
                ...(valueUncovered.length ? valueUncovered.slice(0, 8).map((r) => clip(`- ${r.file}:${r.line} ${r.function} verbs=[${r.value_verbs}] carries no coverage row`)) : []),
                ...bodyUncovered.slice(0, 8).map((r) => clip(`- ${r.file}:${r.line} ${r.fn} moves value by [${r.verbs}] and carries no coverage row`)),
                ...(valueUncovered.length === 0 && bodyUncovered.length === 0
                    ? (cov.length === 0
                        ? [`- no coverage ledger in this run (COVERAGE.tsv rows=0): ${valueFns.length + bodyValue.length} value exit(s) identified above, none verified against a row, so coverage of these exits is unproven rather than satisfied`]
                        : ["- every mapped value exit carries a coverage row"])
                    : []),
                ...(valMore > 0 ? [`- ${valMore} more unattended value exit(s) are counted in the VERDICT and not listed here (the section caps at 8 per source); read them from the map's calls cell or raise the cap when the count is the subject`] : []),
                "",
                "## 7. unbound recipient (value or credit reaches an identity the typed data never covers)",
                ...(unboundOpen.length ? unboundOpen.slice(0, 10).map((u) => clip(`- ${u.file}:${u.line} ${u.fn} pays ${u.param} nature=${u.nature} via=${u.via ?? "transfer"}${u.paired ? " then calls" : ""}, no keccak256 type string names it, guard=[${u.guard || "none in body"}] role=${u.gclass} entry=${u.entry} entry-role=${u.entryRole}${u.entryGuard ? ` entry-guard=[${u.entryGuard}]` : ""} -> obligation: the digest binds the recipient, or the mapped guard restricts who chooses it; if neither, supply a third-party address`)) : ["- none: every address-typed recipient parameter appears in the contract's typed data"]),
                "",
                "## 8. persistence destination (an off-chain money row whose account comes from a parameter)",
                ...(persistDest.length ? persistDest.slice(0, 10).map((r) => clip(`- ${r.file}:${r.line} ${r.fn} writes [${r.stmt}] with account parameter(s) [${r.params.join(", ")}] and no schema binding in scope -> obligation: the credit/debit account is derived from the chain event or the signed order, not from a caller-supplied field; a reader downstream of this row decides who is owed`)) : ["- none: no money row takes its persisted account from a parameter"]),
                "",
                "## 9. validator divergence (one check, two field lists)",
                "- NOT mechanised, and the measurement is why: a token-overlap detector over digest-shaped bodies returned 14 candidates on this run that were all per-VM verifier boilerplate inside one file (src/common/signature-verification.ts, one verifier per chain) and 0 cross-file pairs, while a real instance exists (an owner digest that omits a field the signed struct carries). The map records callee names, not the field list a digest binds, so the class needs a parser-level field-list extractor before it can be a gate. Until then the obligation is carried by the row contract: docs/RESEARCH-DIRECTION.md section 2 names it, and a row on a digest must list the fields it binds and the fields the consumer reads.",
            ];
            const body = lines.join("\n");
            if (args?.write !== false) atomicWrite(join(dir, "AXIOMS.md"), body + "\n");
            return cap(body);
        },
    });

    add({
        name: "skill_factory",
        description:
            "Compose the per-target skill plan (audits/<run>/SKILLS.md) from the audited environment itself, or list which generator owns which skill family: skillgen.py -> high-critical, critical_skills.py -> crit-*, skill_compose.py -> the per-run composite, skill_scaffold (plugin) -> a new authored skill, mine_critical.py -> candidates.",
        parameters: {
            run: { type: "string", description: "Run directory under audits/, e.g. audits/cetus-sui-20261113. Omit to print the owner map." },
            write: { type: "boolean", description: "Write SKILLS.md instead of only checking (default false)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = root();
            const owners = [
                ["scripts/skillgen.py", "high-critical", "generated from solodit.db; every rule carries a receipt"],
                ["scripts/critical_skills.py", "crit-* (34)", "generated from the CRITICAL index; report rows excluded, floor 3"],
                ["scripts/mine_critical.py", "docs/data/critical-terms.tsv", "candidate mining; never writes a skill"],
                ["scripts/skill_compose.py", "audits/<run>/SKILLS.md", "composite plan for one audited environment"],
                ["scripts/skill_frontmatter.py", "frontmatter normalization", "keeps SKILL.md parseable by a strict YAML reader"],
                ["scripts/skills_sync.py", "registry symlinks", "points .agents/.claude at .dsh without copying"],
                ["plugin dsh-skill-author: skill_scaffold", "new authored skill", "contract-ordered SKILL.md + INVARIANTS.tsv"],
            ];
            if (!args?.run) {
                const lines = ["skill_factory: who creates which skill", "", "generator\tskill\twhat it does"];
                for (const row of owners) lines.push(row.join("\t"));
                return cap(lines.join("\n"));
            }
            const raw = String(args.run).replace(/^\/+/, "");
            const run = raw.startsWith("audits/") || raw.includes("/") ? raw : join("audits", raw);
            const argv = ["--run", run, args?.write ? "--write" : "--check"];
            const r = spawnSync(python(), [join(base, "scripts", "skill_compose.py"), ...argv], {
                cwd: base,
                encoding: "utf8",
                timeout: 120_000,
            });
            const out = `${r.stdout ?? ""}${r.stderr ?? ""}`.trim();
            return cap([`skill_factory: ${run} (${argv[2]})`, `exit=${r.status}`, "", out.slice(-4000)].join("\n"));
        },
    });

    add({
        name: "env_prune",
        description:
            "Report what the stack keeps on disk and separate regenerable from evidence, or prune only the regenerable allowlist (npm cache, python bytecode, ~/.cache/opencode, stale /tmp/opencode, old floorplan history, old logs). Nothing under audits/, targets/, .state/ or .dsh/audit-data/ is ever a candidate, and a pruned path is deleted, not archived.",
        parameters: {
            prune: { type: "boolean", description: "Actually delete the allowlist (default false: report only)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = root();
            const script = join(base, "scripts", "stack_doctor.py");
            if (!existsSync(script)) return "env_prune: scripts/stack_doctor.py missing";
            const argv = args?.prune ? ["--prune"] : [];
            const r = spawnSync(python(), [script, ...argv], { cwd: base, encoding: "utf8", timeout: 120_000 });
            const out = `${r.stdout ?? ""}${r.stderr ?? ""}`.trim();
            return cap(
                [
                    `env_prune: ${args?.prune ? "PRUNE" : "report only"} exit=${r.status}`,
                    "",
                    out.slice(-8000) || "(no output)",
                    "",
                    args?.prune ? "deleted, not archived: the allowlist is regenerable by definition" : "pass prune=true to delete the allowlist",
                ].join("\n"),
            );
        },
    });

    add({
        name: "prose_guard",
        description:
            "Lint the assistant's own prose, not just files: every hedge word (maybe, perhaps, possibly, might, seems, likely, probably, potentially, unclear, could be) must be replaced by an assertion with a pointer or by `unknown: <what settles it>`. Use on a draft claim or reply before sending it, because hedge_lint only ever saw files and the hard no-hedge rule is injected every turn.",
        parameters: {
            text: { type: "string", required: true, description: "The draft sentence(s) or claim to lint." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const raw = String(args?.text ?? "");
            if (!raw.trim()) return "prose_guard: nothing to lint";
            // "tidak mungkin" and "nggak mungkin" state certainty, so the Indonesian doubt words are
            // matched only outside a negation (operator, 2026-11-24: "dan juga sering i think like maybe").
            const HEDGE = /(?:^|[^a-z])(?:maybe|perhaps|possibly|might|seems|seem|likely|probably|potentially|unclear|could be|apparently|i think|i guess|i believe|in my opinion|imo|kemungkinan|(?<!tidak )(?<!nggak )mungkin|sepertinya|kayaknya|bisa jadi|agaknya|tampaknya|belum pasti|saya pikir|menurut saya|kira-kira|mestinya)(?![a-z])/gi;
            const sentences = raw.split(/(?<=[.!?])\n|\n\n|(?<=[.!?])\s+/).map((s) => s.trim()).filter(Boolean);
            const hits = [];
            for (const sentence of sentences) {
                const found = [...sentence.matchAll(HEDGE)].map((m) => m[0].toLowerCase());
                if (found.length === 0) continue;
                if (/unknown:\s*\S/.test(sentence)) continue;
                hits.push({ sentence: sentence.slice(0, 160), words: [...new Set(found)] });
            }
            const unknowns = (raw.match(/unknown:\s*\S/g) ?? []).length;
            const lines = [
                `prose_guard: ${sentences.length} sentence(s), ${hits.length} hedgeh(s), ${unknowns} unknown: escape(s)`,
                ...hits.slice(0, 12).map((h) => `- [${h.words.join(", ")}] ${h.sentence}`),
                ...(hits.length > 12 ? [`- … ${hits.length - 12} more`] : []),
                "",
                hits.length === 0
                    ? "VERDICT: PASS — every claim is an assertion with a pointer, or an explicit unknown:"
                    : `VERDICT: REFUSE — ${hits.length} sentence(s) hedge; assert with file:line/exit, or write unknown: <what settles it>`,
            ];
            return cap(lines.join("\n"));
        },
    });

    add({
        name: "skill_research",
        description:
            "Find the skill each audited area needs instead of inheriting whatever the dispatch happens to hold: read the run's ROLE-MAP/IN-SCOPE areas, subtract the skills whose area+language already cover them, and write SKILL-GAPS.tsv with one row per uncovered area plus the corpus query that would seed it. A gap with no corpus source is recorded as a gap, never papered over by loading an unrelated skill.",
        parameters: {
            run: { type: "string", required: true, description: "Run directory under audits/, e.g. audits/cetus-sui-20261113." },
            write: { type: "boolean", description: "Write SKILL-GAPS.tsv (default true)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf();
            const raw = String(args?.run ?? "").trim();
            if (!raw) return "skill_research: run is required";
            const dir = join(base, raw.startsWith("/") ? "" : "audits", raw);
            if (!existsSync(dir)) return `skill_research: no directory ${dir}`;
            // Run-local skills close per-target gaps (rule 25: audits/<run>/skills/<area>/SKILL.md).
            const localSkills = [];
            try {
                for (const d of readdirSync(join(dir, "skills"))) {
                    const sm = join(dir, "skills", d, "SKILL.md");
                    if (existsSync(sm)) {
                        const body = readFileSync(sm, "utf8");
                        const area = (/^area:\s*(\S+)/m.exec(body) || [])[1] || "";
                        const lang = (/^language:\s*(\S+)/m.exec(body) || [])[1] || "";
                        localSkills.push({ dir: d, area, lang, body });
                    }
                }
            } catch {}
            const roleMap = join(dir, "ROLE-MAP.tsv");
            if (!existsSync(roleMap)) return "skill_research: ROLE-MAP.tsv missing — run role_map first (dsh-target-map)";
            const lines0 = readFileSync(roleMap, "utf8").split(/\r?\n/).filter(Boolean);
            const head = lines0[0].split("\t");
            // Column positions drift when a column is added (adding `line` made every count
            // read the wrong field). Resolve by header name, never by index.
            const col = (name) => head.indexOf(name);
            const iArea = col("area"), iFn = col("function"), iCls = col("classification");
            if (iArea < 0 || iFn < 0 || iCls < 0) return `skill_research: ROLE-MAP.tsv lacks area/function/classification (header: ${head.join(",")})`;
            const rows = lines0.slice(1);
            const areas = new Map();
            for (const line of rows) {
                const c = line.split("\t");
                const area = c[iArea] ?? "";
                const fn = c[iFn] ?? "";
                const cls = c[iCls] ?? "";
                // A test file or an evidence directory is not an audit area.
                if (cls === "test-only") continue;
                if (/^(Audit|audits|tests?|test-utils|scripts)\b/i.test(area) || /\/(evidence|fixtures|tests?)$/i.test(area)) continue;
                if (!area) continue;
                const a = areas.get(area) ?? { functions: 0, privileged: 0, creates: 0, samples: [], terms: [], exts: new Map() };
                const srcPath = c[col("source_path")] ?? "";
                const ext = (/\.[A-Za-z0-9]+$/.exec(srcPath) || ["."])[0].toLowerCase();
                a.exts.set(ext, (a.exts.get(ext) ?? 0) + 1);
                a.functions += 1;
                if (cls.startsWith("privileged")) a.privileged += 1;
                if (cls.endsWith("creates")) a.creates += 1;
                if (a.samples.length < 3) a.samples.push(fn);
                areas.set(area, a);
            }
            // The run language is the fallback; each area takes the language of its OWN files.
            // A mixed checkout (Solidity + Rust + TS) snapped every area to one language, so a
            // Solidity extension was matched against a rust corpus query (measured 2026-11-22:
            // all nine 1inch areas printed --runtime rust).
            const languageOfExts = (counts) => {
                const top = [...counts.entries()].sort((x, y) => y[1] - x[1])[0];
                const ext = top ? top[0] : "";
                if (ext === ".sol") return "solidity";
                if (ext === ".rs") return "rust";
                if (ext === ".move") return "move";
                if (ext === ".ts" || ext === ".js") return "typescript";
                if (ext === ".vy") return "vyper";
                return "any";
            };
            const runLanguage = () => {
                const tt = join(dir, "TARGET-TYPE.md");
                if (existsSync(tt)) {
                    const m = /language:\s*([a-zA-Z-]+)/.exec(readFileSync(tt, "utf8"));
                    if (m) return m[1].toLowerCase();
                }
                const ext = rows.map((l) => (l.split("\t")[1] ?? "")).join(" ");
                if (/\.rs\b/.test(ext)) return "rust";
                if (/\.sol\b/.test(ext)) return "solidity";
                if (/\.move\b/.test(ext)) return "move";
                if (/\.(ts|js)\b/.test(ext)) return "typescript";
                return "any";
            };
            const dispatchPath = join(base, "config", "skill-dispatch.json");
            const dispatch = existsSync(dispatchPath) ? JSON.parse(readFileSync(dispatchPath, "utf8")).skills ?? {} : {};
            const covered = new Set(Object.values(dispatch).map((v) => `${String(v.area ?? "").toLowerCase()}|${String(v.language ?? "").toLowerCase()}`));
            const lines = ["area\tfunctions\tprivileged\tcreates_cap\tcovering_skill\tgap\tcorpus_query"];
            for (const [area, a] of [...areas.entries()].sort((x, y) => y[1].functions - x[1].functions)) {
                // The language comes from the run's own declaration, never from a literal:
                // a Solidity or Rust target must not be matched against a `|move` key.
                const areaLang = a.exts && a.exts.size ? languageOfExts(a.exts) : runLanguage();
                const key = `${area.split("/").pop().toLowerCase()}|${areaLang}`;
                const norm = (x) => String(x).toLowerCase().replace(/-/g, "/");
                const local = localSkills.find((sk) => norm(sk.dir) === norm(area) || norm(sk.dir).startsWith(norm(area)) || norm(area).startsWith(norm(sk.dir)) || sk.area === "any");
                const cover = covered.has(key)
                    ? [...Object.entries(dispatch)].find(([, v]) => `${String(v.area).toLowerCase()}|${String(v.language).toLowerCase()}` === key)[0]
                    : local
                      ? `run-local:${local.dir}`
                      : "";
                const gap = cover ? "" : `no skill for area ${area}`;
                const query = gap ? `prior-art --query "${(a.terms.length ? a.terms : a.samples).slice(0, 4).join(" ")}" --runtime ${areaLang}` : "";
                lines.push([area, a.functions, a.privileged, a.creates, cover || "-", gap || "-", query || "-"].join("\t"));
            }
            const target = join(dir, "SKILL-GAPS.tsv");
            if (args?.write !== false) writeFileSync(target, lines.join("\n") + "\n", "utf8");
            const gaps = lines.slice(1).filter((l) => !l.split("\t")[5].startsWith("no skill") === false).length;
            return cap([
                `skill_research: ${areas.size} area(s), ${lines.slice(1).filter((l) => l.includes("no skill for area")).length} without a covering skill`,
                `wrote ${target}`,
                "",
                ...lines.slice(0, 12),
            ].join("\n"));
        },
    });

    /* The three prose-only rules the operator asked to become refusals. One seam: the tool
       runtime's pre-execute waterfall; a deny is returned instead of the call. */
    const countersPath = join(rootOf(config), ".state", "guard-counters.json");
    const bump = (rule) => {
        let counters = {};
        try { counters = JSON.parse(readFileSync(countersPath, "utf8")); } catch { counters = {}; }
        counters[rule] = (counters[rule] ?? 0) + 1;
        try { atomicWrite(countersPath, JSON.stringify(counters, null, 1)); } catch { /* read-only tree: the denial still stands */ }
    };
    const strings = (value, out = [], depth = 0) => {
        if (depth > 3 || value == null) return out;
        if (typeof value === "string") { out.push(value); return out; }
        if (Array.isArray(value)) { for (const item of value) strings(item, out, depth + 1); return out; }
        if (typeof value === "object") { for (const item of Object.values(value)) strings(item, out, depth + 1); }
        return out;
    };
    const WRITE_TOOLS = new Set(["edit", "write", "patch", "str_replace", "apply_patch", "tool-fs", "fs_write", "fs_edit"]);
    const SHELL_TOOLS = new Set(["bash", "shell", "pwsh", "tool-bash", "tool-pwsh"]);
    // Operator rule 2026-11-24: "block grep biar dia makai matanya". A site begins at the map
    // (slice / slice_packet / codebook_find / atlas, or `read`, which prepends `## MAP <file>`);
    // a text search may only locate a line the map already pointed at, so the search tool itself
    // is refused. The bash verb was already refused at read-mediation below.
    const SEARCH_TOOLS = new Set(["grep", "tool-grep", "search", "tool-search", "search_files"]);
    const DISCOVERY_TOOLS = new Set(["glob", "tool-glob", "list_files"]);
    const PUBLISH = [/\bgh\s+pr\s+create\b/, /\bgh\s+issue\s+create\b/, /\bgit\s+push\b/, /\bnpm\s+publish\b/, /\bpnpm\s+publish\b/];

    const decide = (exec) => {
        const name = String(exec?.name ?? "").toLowerCase();
        const values = strings(exec?.arguments ?? {});
        const grepTarget = String((exec?.arguments ?? {}).path ?? (exec?.arguments ?? {}).dir ?? "");
        const inTargetTree = !grepTarget || /(^|\/)targets(\/|$)/.test(grepTarget.replace(/^\.\//, ""));
        if (SEARCH_TOOLS.has(name) && process.env.DSH_ALLOW_GREP !== "1" && inTargetTree) {
            return { rule: "map-first", reason: "map-first refuses the grep tool: the eyes are the map, not a text search. Start at slice, slice_packet, codebook_find or atlas, or call read (it prepends `## MAP <file>` with the mapped function, the rows already filed and the next mapped function). A grep only locates a line the map already named, and a row whose surface came from a search is whatever the search returned. DSH_ALLOW_GREP=1 overrides for maintenance." };
        }
        // The Glob tool is the same escape as grep when it points at the audit surface. Measured
        // 2026-11-25: a swarm child whose preset carries no eyes tool browsed `targets/**` with
        // Glob while grep was refused, so the child looked blind by tool list and text search by
        // behaviour. Discovery over the target is what the index answers: codebook_find and
        // slice_packet for source, fixture_index for test doubles and deploy helpers.
        if (DISCOVERY_TOOLS.has(name) && process.env.DSH_ALLOW_GREP !== "1") {
            const pattern = String(exec?.arguments?.pattern ?? exec?.arguments?.glob ?? values.find((v) => v.includes("/")) ?? "");
            // A pattern that names `targets/` is the direct case; a pattern that starts at the root
            // (`**/*.sol`) is the same enumeration one level up, so it is refused when it carries a
            // source extension. `audits/**` and `.state/**` stay allowed: those are our artefacts.
            const broadSource = /^(?:\*\*|\/|\.\.)/.test(pattern) && /\.(?:sol|ts|tsx|js|mjs|cjs|move|rs|go|py|vy|cairo)$/.test(pattern);
            if (/(^|\/)targets(\/|$)/.test(pattern.replace(/^\.\//, "")) || broadSource) {
                return { rule: "map-first", reason: `map-first refuses a Glob over the audit surface (${pattern}): a directory listing answers "which files exist", not "which definition is where". Ask the index instead — codebook_find, slice_packet or atlas for source, fixture_index for test doubles and deploy helpers. DSH_ALLOW_GREP=1 overrides for maintenance.` };
            }
        }
        if (WRITE_TOOLS.has(name) || name.includes("write") || name.includes("edit")) {
            if (process.env.HARNESS_ALLOW_TARGET_EDIT === "1") return null;
            const base = rootOf(config);
            // Only path-bearing arguments are paths. Measured false positive 2026-11-24: writing
            // audits/<run>/IN-SCOPE.txt was refused as "a write on target source" because its
            // CONTENT lists targets/<repo>/... paths. A content argument is text, not a destination.
            const PATH_KEYS = ["file_path", "filePath", "path", "file", "filename", "target_path", "targetPath", "abs_path", "absPath", "dir", "directory", "cwd"];
            const args = exec?.arguments ?? {};
            const candidates = PATH_KEYS.filter((key) => typeof args[key] === "string").map((key) => args[key]);
            if (candidates.length === 0 && typeof args.file === "string") candidates.push(args.file);
            if (candidates.length === 0) candidates.push(values[0] ?? "");
            const hit = candidates.find((value) => {
                const abs = value.startsWith("/") ? value : join(base, value);
                const rel = relative(base, abs);
                return rel === "targets" || rel.startsWith("targets/");
            });
            if (hit) return { rule: "hard-rules:6", reason: `hard-rules:6 refuses a ${name} on target source (${hit}). Target source is read-only for the audit; HARNESS_ALLOW_TARGET_EDIT=1 only when the operator asked.` };
        }
        if (SHELL_TOOLS.has(name) || name.includes("shell") || name.includes("bash")) {
            const command = values.find((value) => value.trim().length > 0) ?? "";
            if (/(^|[\s;&|])sqlite3(\s|$)/.test(command)) return { rule: "hard-rules:3", reason: "hard-rules:3 refuses raw sqlite3. Use scripts/audit_brain.py or scripts/analysis_db.py." };
            const publish = PUBLISH.find((pattern) => pattern.test(command));
            if (publish) return { rule: "hard-rules:7", reason: `hard-rules:7 refuses a command that publishes externally (${publish}).` };
            const stripHeredocs = (s) => {
                const hdrRe = /^(.*<<(-?)[ \t]*['"\\]?([A-Za-z_][A-Za-z0-9_]*)['"]?[^\n]*)\n/gm;
                let res = "";
                let pos = 0;
                let m;
                while ((m = hdrRe.exec(s)) !== null) {
                    if (m.index < pos) continue;
                    res += s.slice(pos, m.index) + m[1];
                    const del = m[3].replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
                    const rest = s.slice(hdrRe.lastIndex);
                    const endRe = new RegExp(`(?:^|\\n)${m[2] ? "\\t*" : ""}${del}(?=[ \\t]*(?:\\r?\\n|$))`);
                    const endM = endRe.exec(rest);
                    if (!endM) {
                        res += s.slice(m.index + m[1].length);
                        pos = s.length;
                        break;
                    }
                    pos = hdrRe.lastIndex + endM.index + endM[0].length;
                    hdrRe.lastIndex = pos;
                }
                return res + s.slice(pos);
            };
            const splitSegs = (s) => {
                const out = [];
                let cur = "";
                let q = "";
                for (let i = 0; i < s.length; i++) {
                    const ch = s[i];
                    if (q) {
                        cur += ch;
                        if (ch === "\\" && q === '"' && i + 1 < s.length) { cur += s[++i]; continue; }
                        if (ch === q) q = "";
                    } else if (ch === "'" || ch === '"') {
                        q = ch;
                        cur += ch;
                    } else if (ch === "\\" && i + 1 < s.length) {
                        cur += ch + s[++i];
                    } else if (ch === ";" || ch === "\n" || ch === "|" || (ch === "&" && (s[i + 1] === "&" || (s[i - 1] !== ">" && s[i - 1] !== "<" && s[i + 1] !== ">")))) {
                        if (cur.trim()) out.push(cur.trim());
                        cur = "";
                        if ((ch === "|" && s[i + 1] === "|") || (ch === "&" && s[i + 1] === "&")) i++;
                    } else {
                        cur += ch;
                    }
                }
                if (cur.trim()) out.push(cur.trim());
                return out;
            };
            const scrubQuotedOps = (s) => {
                let out = "";
                let q = "";
                for (let i = 0; i < s.length; i++) {
                    const ch = s[i];
                    if (q) {
                        if (ch === "\\" && q === '"' && i + 1 < s.length) {
                            const nx = s[++i];
                            out += /[><;|&]/.test(nx) ? "__" : ch + nx;
                            continue;
                        }
                        if (ch === q) { q = ""; out += ch; continue; }
                        out += /[><;|&]/.test(ch) ? "_" : ch;
                    } else if (ch === "'" || ch === '"') {
                        q = ch;
                        out += ch;
                    } else if (ch === "\\" && i + 1 < s.length) {
                        const nx = s[++i];
                        out += nx === ">" || nx === "<" ? "__" : ch + nx;
                    } else {
                        out += ch;
                    }
                }
                return out;
            };
            const cmdNoBody = stripHeredocs(command);
            const segs = splitSegs(cmdNoBody);
            if (process.env.HARNESS_ALLOW_TARGET_EDIT !== "1") {
                const shellWriteTargets = (() => {
                    if (/>>?\|?[ \t]*["']?(?:[^\s"'`;|&<>]*\/)?targets(?:\/|$|["\s';|&])/.test(scrubQuotedOps(cmdNoBody))) return true;
                    const stripQ = (v) => (v ?? "").replace(/^["']|["']$/g, "");
                    const tok = (s) => (s.match(/(?:[^\s"']+|"[^"]*"|'[^']*')+/g) ?? []).slice(1).map(stripQ);
                    for (const seg of segs) {
                        if (/^(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*(?:\/usr\/bin\/|\/bin\/)?tee(?:\s|$)/.test(seg) && /(?:^|[\s/"'])targets(?:\/|$|[\s"'])/.test(seg)) return true;
                        if (/^(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*(?:\/usr\/bin\/|\/bin\/)?(?:cp|mv)\s+/.test(seg)) {
                            const toks = tok(seg);
                            const tFlagIdx = toks.findIndex((x) => /^-[a-zA-Z]*t$/.test(x) || x === "--target-directory");
                            const tAttached = toks.map((x) => /^-[a-zA-Z]*t(.+)$/.exec(x)?.[1]).find(Boolean);
                            const tEq = toks.find((x) => x.startsWith("--target-directory="))?.slice(19);
                            const nonFlags = toks.filter((x, i) => x && !x.startsWith("-") && !(tFlagIdx >= 0 && i === tFlagIdx + 1));
                            const dest = stripQ(tEq || tAttached || (tFlagIdx >= 0 ? toks[tFlagIdx + 1] : nonFlags[nonFlags.length - 1]));
                            if (/(?:^|\/)targets(?:\/|$)/.test(dest)) return true;
                        }
                        if (/^(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*(?:\/usr\/bin\/|\/bin\/)?sed\s+/.test(seg)) {
                            const toks = tok(seg);
                            if (toks.some((x) => /^-[a-zA-Z]*i/.test(x) || /^--in-place(?:=|$)/.test(x))) {
                                const hasExprFlag = toks.some((x) => /^-e|^-f|^--expression=|^--file=/.test(x));
                                const operands = [];
                                let afterDash = false;
                                for (let i = 0; i < toks.length; i++) {
                                    const t = toks[i];
                                    if (!afterDash && t === "--") { afterDash = true; continue; }
                                    if (!afterDash && (t === "-e" || t === "-f")) { i++; continue; }
                                    if (!afterDash && t.startsWith("-")) continue;
                                    operands.push(t);
                                }
                                const files = hasExprFlag ? operands : operands.slice(1);
                                if (files.some((f) => /(?:^|\/)targets(?:\/|$)/.test(f))) return true;
                            }
                        }
                        if (/^(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*(?:\/usr\/bin\/|\/bin\/)?dd(?:\s|$)/.test(seg)) {
                            const toks = tok(seg);
                            if (toks.some((t) => /^of=/.test(t) && /(?:^|\/)targets(?:\/|$)/.test(stripQ(t.slice(3))))) return true;
                        }
                    }
                    return false;
                })();
                if (shellWriteTargets) {
                    return { rule: "hard-rules:6", reason: "hard-rules:6 refuses a shell write targeting targets/. Target source is read-only for the audit; HARNESS_ALLOW_TARGET_EDIT=1 only when the operator asked." };
                }
            }
            // Read mediation: a shell verb that only prints file content is the read tool's job,
            // a search is the grep tool's, a discovery is glob's. Measured mistake this prevents:
            // a session that inspected source with cat/head/tail/sed and reported it as "read".
            if (process.env.DSH_RAW_READS !== "1") {
                const verb = (() => {
                    let rest = command.trim().replace(/^(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)+/, "");
                    rest = rest.replace(/^cd\s+\S+\s*&&\s*/, "").replace(/^(?:\/usr\/bin\/|\/bin\/)?/, "");
                    return (/^([A-Za-z0-9_.-]+)/.exec(rest)?.[1] ?? "").toLowerCase();
                })();
                // Content printing is the read tool's job; orientation (how many files, which
                // paths, what size) stays allowed in a shell, because the operator's rule is
                // "shell may run tests and look at the workspace, it may not BE the eyes".
                const READ = new Set(["cat", "bat", "head", "tail", "less", "more", "nl", "xxd", "od", "strings", "cut", "sed", "awk", "grep", "egrep", "fgrep", "rg", "ag", "jq", "yq", "lesspipe"]);
                const DISCOVERY = new Set(["find", "tree"]);
                const inPlace = /\bsed\s+(?:-[a-zA-Z]*i|-\s*-in-place)/.test(command);
                // Reading through an inline program is still reading through a shell: the
                // file-content APIs are the tell. Measured mistake this prevents: the arm
                // printed a target's package.json with `python3 -c "import json; open(...)"`
                // and reported it as an inspection.
                const head = (() => {
                    let rest = command.trim().replace(/^(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)+/, "");
                    return rest.replace(/^cd\s+\S+\s*&&\s*/, "");
                })();
                // An interpreter is a reader however its program arrives: -c/-e, a heredoc, or a
                // file argument. Measured hole 2026-11-25: `python3 - <<'PY' ... open(path)` was
                // allowed because the regex only looked at -c/-e, so a shell heredoc printed source
                // and the probe log recorded 15,822 bash calls against 3,934 reads.
                const interpRe = /^(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*(?:\/usr\/bin\/|\/bin\/)?(?:python[\d.]*|node|deno|bun|ruby|perl|php|sh|bash|zsh|osascript)\b/;
                const heredoc = /<<-?\s*['"\\]?[A-Za-z_][A-Za-z0-9_]*['"]?/.test(command);
                const readsFilesRe = /(?:readFileSync|readFile|readdirSync|readdir|createReadStream|\bopen\s*\((?![^)]*,\s*(?:mode\s*=\s*)?["'][wax][bt+]*["'])|\blistdir\b|\bos\.walk\b|\bPath\s*\([^)]*\)\.(?:read_text|read_bytes|open)\b|\breadlines?\b|\bFile\.read\b|IO\.read|file_get_contents|\bgetline\b)/;
                for (const seg of [...segs, head]) {
                    const segInterp = interpRe.test(seg);
                    const segHeredoc = /<<-?\s*['"\\]?[A-Za-z_][A-Za-z0-9_]*['"]?/.test(seg);
                    const segInline = /(?:^|\s)(?:-c|-e|--eval|--print|-p)(?:\s|["'=])/i.test(seg);
                    const segReads = readsFilesRe.test(seg) || (segHeredoc && readsFilesRe.test(command));
                    if (segInterp && segReads && (segInline || segHeredoc)) {
                        return { rule: "read-mediation", reason: "read-mediation refuses an interpreter that reads a file (python/node/ruby with open/readFile/readdir, whether the program arrives as -c, -e or a heredoc): the read, grep and glob tools are the inspection path. A pipeline over a program's OUTPUT stays allowed; DSH_RAW_READS=1 overrides for maintenance." };
                    }
                }
                const isPureCatHeredocWrite = (s) => {
                    const clean = s.replace(/^(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*/, "").replace(/^cd\s+\S+\s*&&\s*/, "");
                    if (!/^(?:\/usr\/bin\/|\/bin\/)?cat(?:\s|$)/.test(clean)) return false;
                    const noVerb = clean.replace(/^(?:\/usr\/bin\/|\/bin\/)?cat\b/, "");
                    const noHere = noVerb.replace(/<<-?\s*['"\\]?[A-Za-z_][A-Za-z0-9_]*['"]?/g, " ");
                    if (noHere === noVerb) return false;
                    const noOut = noHere.replace(/[0-9&]*>>?\|?\s*(?:"[^"]*"|'[^']*'|\S+)/g, " ");
                    if (noOut === noHere) return false;
                    return noOut.replace(/(?:^|\s)-[a-zA-Z]+(?=\s|$)/g, " ").trim().length === 0;
                };
                // A chained reader is still a reader: `cd x && head -40 f.sol`,
                // `forge test && cat targets/A.sol`, or `true; cat audit.txt` printed source in a shell.
                for (const seg of segs) {
                    const m = /^(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*(cat|bat|head|tail|less|more|nl|xxd|od|strings|cut|sed|awk|grep|egrep|fgrep|rg|ag|jq|yq)\b(.*)$/.exec(seg);
                    if (!m) continue;
                    if (/\bsed\s+(?:-[a-zA-Z]*i|-\s*-in-place)/.test(seg)) continue;
                    if (m[1] === "cat" && isPureCatHeredocWrite(seg)) continue;
                    const tokens = (m[2].match(/(?:\.{0,2}\/)?[A-Za-z0-9_.@-]+(?:\/[A-Za-z0-9_.@-]+)*/g) ?? []).filter((t) => t.includes(".") || t.includes("/"));
                    const named = tokens.find((t) => {
                        if (/^-/.test(t)) return false;
                        if (!/^(?:e?grep|fgrep|rg|ag)$/.test(m[1]) && /(?:^|\/)targets\//.test(t)) return true;
                        const abs = t.startsWith("/") ? t : join(rootOf(config), t);
                        try { return statSync(abs).isFile(); } catch { return false; }
                    });
                    if (named) return { rule: "read-mediation", reason: `read-mediation refuses a chained \`${m[1]}\` over a repository file (${named}): content is inspected with the read, grep and glob tools, and a pipeline over a program's OUTPUT stays allowed. DSH_RAW_READS=1 overrides for maintenance.` };
                }
                if (READ.has(verb) && !inPlace && !(verb === "cat" && heredoc && isPureCatHeredocWrite(splitSegs(stripHeredocs(head))[0] ?? head))) {
                    const tool = verb === "grep" || verb === "egrep" || verb === "fgrep" || verb === "rg" || verb === "ag" ? "grep" : DISCOVERY.has(verb) ? "glob" : "read";
                    return { rule: "read-mediation", reason: `read-mediation refuses \`${verb}\` as the command's verb: content is inspected with the ${tool} tool, not printed by a shell. A pipeline that reads a program's OUTPUT (\`forge test … | grep FAIL\`) stays allowed; DSH_RAW_READS=1 overrides for maintenance.` };
                }
            }
            // Environment mediation: a bare gate call in a shell bypasses the plugin layer the
            // round is measured on. A compound command (pipes, &&, redirects) is real shell work
            // and stays allowed; a clean single invocation must go through rule_run.
            if (process.env.DSH_RAW_GATES !== "1") {
                const scrubbed = command.replace(/^(?:\s*[A-Za-z_][A-Za-z0-9_]*=\S+)+\s+/, "").replace(/^\s*cd\s+\S+\s*&&\s*/, "").replace(/^\s*(?:\/usr\/bin\/|\/bin\/)?(?=python3?)/, "");
                const bare = /^\s*python3?\s+(scripts\/[A-Za-z0-9_]+\.py)((?:\s+[^|;&<>\n]*)?)\s*$/.exec(scrubbed);
                if (bare) return { rule: "env-mediation", reason: `env-mediation refuses a bare gate call (${bare[1]}); call rule_run with script=${bare[1].replace("scripts/", "")} and the same arguments, so the gate runs through the environment and is counted as such. A compound command with pipes or && is allowed. DSH_RAW_GATES=1 overrides for maintenance.` };
            }
        }
        return null;
    };

    if (typeof ctxEnv.on === "function") {
        ctxEnv.on("tools/pre-execute", async (exec, next) => {
            // Shape probe: the guard can only read what the host actually sends. One compact
            // line per call, so a field-name drift is measured here instead of assumed.
            if (process.env.DSH_NO_PROBE !== "1") try {
                const probe = join(rootOf(config), ".state", "guard-probe.jsonl");
                appendFileSync(probe, JSON.stringify({
                    ts: new Date().toISOString(),
                    name: exec?.name ?? null,
                    keys: Object.keys(exec ?? {}),
                    argKeys: Object.keys(exec?.arguments ?? {}),
                    sample: JSON.stringify(exec?.arguments ?? null).slice(0, 260),
                }) + "\n");
            } catch { /* telemetry must never block a call */ }
            const verdict = decide(exec);
            if (verdict) { bump(verdict.rule); return { kind: "deny", reason: verdict.reason }; }
            return next();
        });
        // Liveness telemetry. Registration is a fact about the profile; use is a fact about
        // the session. This waterfall fires in the runtime for every tool call, so the log is
        // the only evidence that a plugin is actually used instead of merely installed.
        ctxEnv.on("tools/post-execute", async (exec, result, next) => {
            try {
                const dir = join(rootOf(config), ".state");
                if (!existsSync(dir)) mkdirSync(dir, { recursive: true });
                appendFileSync(
                    join(dir, "plugin-usage.jsonl"),
                    `${JSON.stringify({
                        ts: new Date().toISOString(),
                        tool: String(exec?.name ?? "unknown").slice(0, 64),
                        ok: result?.isError ? 0 : 1,
                    })}\n`,
                );
            } catch { /* telemetry never fails a call */ }
            return next();
        });
    }


    add({
        name: "plugin_install_audit",
        description:
            "Compare the plugin code in this workspace with the code the harness actually loads. A plugin is an npm package installed into the DSH profile: a `file:` dependency is a frozen COPY taken at install time, so an edit in plugins/<name>/ never reaches the running harness; a plugin absent from dsh.profile.bundles is installed but never activated; an installed copy without cordis.patch.yml cannot be loaded as a bundle. Refuses (exit 2) on hash drift, a file: dependency, a missing bundle entry or a missing patch, and names the exact fix (link: dep + pnpm install).",
        parameters: {
            profile: { type: "string", description: "Profile directory (default ~/.dsh/profiles/web)" },
        },
        output: {
            schema: { type: "string" },
            render: (_a, v) => [{ type: "text", text: text(v) }],
        },
        async execute(args) {
            const profile = resolve(args?.profile ?? process.env.DSH_PROFILE_DIR ?? join(homedir(), ".dsh", "profiles", "web"));
            const manifest = join(profile, "package.json");
            if (!existsSync(manifest)) return `plugin_install_audit: REFUSED exit=2 no profile manifest at ${manifest}`;
            let pkg;
            try { pkg = JSON.parse(readFileSync(manifest, "utf8")); } catch (e) { return `plugin_install_audit: REFUSED exit=2 ${manifest} is not JSON (${String(e).slice(0, 120)})`; }
            const deps = pkg.dependencies ?? {};
            const bundles = pkg.dsh?.profile?.bundles ?? [];
            const nm = join(profile, "node_modules");
            const sha = (p) => { try { return createHash("sha256").update(readFileSync(p)).digest("hex").slice(0, 12); } catch { return "MISSING"; } };
            const lines = [`plugin_install_audit: profile=${profile}`, `depth\tdep\tkind\tinstalled\tentry\tworkspace\tinstalled_code\tpatch`];
            const defects = [];
            for (const [name, spec] of Object.entries(deps)) {
                if (!String(spec).startsWith("file:") && !String(spec).startsWith("link:")) continue;
                const src = String(spec).slice(String(spec).indexOf(":") + 1);
                const kind = String(spec).slice(0, String(spec).indexOf(":"));
                const dest = join(nm, name);
                const entry = ["index.js", join("lib", "index.js")].find((e) => existsSync(join(src, e))) ?? "index.js";
                const wsCode = sha(join(src, entry));
                const inCode = sha(join(dest, entry));
                const patch = existsSync(join(dest, "cordis.patch.yml")) ? "Y" : "N";
                const active = bundles.includes(name) ? "Y" : "N";
                lines.push([active, name, kind, existsSync(dest) ? "Y" : "N", entry, wsCode, inCode, patch].join("\t"));
                if (kind === "file") defects.push(`${name}: dependency is file: (a copy frozen at install time) - use link:${src} then pnpm install`);
                if (!existsSync(dest)) defects.push(`${name}: not installed - run pnpm install in ${profile}`);
                else if (wsCode !== inCode) defects.push(`${name}: installed code ${inCode} != workspace ${wsCode} - the harness runs the old copy; relink and pnpm install`);
                if (active !== "Y") defects.push(`${name}: installed but not in dsh.profile.bundles - its tools never load`);
                if (patch !== "Y") defects.push(`${name}: installed copy has no cordis.patch.yml - the bundle cannot be loaded`);
            }
            lines.push(`bundles=${bundles.length} local_deps=${Object.keys(deps).filter((k) => /^(file|link):/.test(String(deps[k]))).length}`);
            if (defects.length) {
                lines.push(`RESULT: REFUSED exit=2 (${defects.length} defect(s); a plugin edit is not live until the profile resolves it)`);
                for (const d of defects) lines.push(` - ${d}`);
                return cap(lines.join("\n"));
            }
            lines.push("RESULT: OK exit=0 (every workspace plugin is linked, active and patch-bearing)");
            return cap(lines.join("\n"));
        },
    });

    add({
        name: "plugin_usage",
        description:
            "Report whether a plugin is ACTUALLY IN USE, not merely installed. `plugin_install_audit` answers registration (hash parity, bundle membership, patch presence); this answers use, from a `tools/post-execute` runtime hook that appends every call to `.state/plugin-usage.jsonl`. Per plugin it prints declared tools, tools used at least once, call counts and the last call time, then the share of all logged calls that went through workspace plugin tools versus ad-hoc shell/read. `require=<t1,t2>` refuses (exit 1) when any named tool has zero recorded calls, which is the check a claim that 'the environment found this' has to pass.",
        parameters: {
            plugin: { type: "string", description: "Only this plugin directory name (e.g. dsh-team)" },
            require: { type: "string", description: "Comma-separated tool names that must each have >=1 recorded call" },
            require_eyes: { type: "number", description: "Refuse unless the index tools (codebook_*, atlas, slice, target_map, role_map, axiom_report, ...) are at least this percent of the logged session calls" },
            since_hours: { type: "number", description: "Only count calls newer than N hours (default: all)" },
            root: { type: "string", description: "Workspace root (default: the configured root)" },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = resolve(args?.root ?? rootOf(config));
            const only = args?.plugin ? String(args.plugin) : "";
            const need = String(args?.require ?? "").split(",").map((s) => s.trim()).filter(Boolean);
            const hours = Number(args?.since_hours ?? 0);
            const cutoff = hours > 0 ? Date.now() - hours * 3_600_000 : 0;
            const log = join(base, ".state", "plugin-usage.jsonl");
            const calls = [];
            if (existsSync(log)) {
                for (const line of readFileSync(log, "utf8").split("\n")) {
                    if (!line.trim()) continue;
                    try {
                        const r = JSON.parse(line);
                        if (cutoff && Date.parse(r.ts) < cutoff) continue;
                        calls.push(r);
                    } catch { /* skip a torn line */ }
                }
            }
            const used = new Map();
            const usedOk = new Map();
            const last = new Map();
            for (const c of calls) {
                used.set(c.tool, (used.get(c.tool) ?? 0) + 1);
                if (c.ok) usedOk.set(c.tool, (usedOk.get(c.tool) ?? 0) + 1);
                last.set(c.tool, c.ts);
            }
            const plugins = (() => {
                try { return readdirSync(join(base, "plugins")).filter((d) => d.startsWith("dsh-")); } catch { return []; }
            })().filter((d) => !only || d === only);
            const lines = [
                `plugin_usage: root=${base} log=${existsSync(log) ? log : "MISSING"}`,
                `logged_calls=${calls.length}${hours ? ` since_hours=${hours}` : " (all)"} distinct_tools=${used.size}`,
                `plugin\tdeclared\tused_plugins_tools\tcalls\tlast_use`,
            ];
            const idle = [];
            let declaredTotal = 0;
            let usedPluginTools = 0;
            let pluginCalls = 0;
            for (const p of plugins) {
                const entry = ["index.js", join("lib", "index.js")].map((e) => join(base, "plugins", p, e)).find((e) => existsSync(e));
                let body = "";
                try { body = entry ? readFileSync(entry, "utf8") : ""; } catch { continue; }
                if (!body) continue;
                const declared = [...body.matchAll(/\n\s{4,12}name:\s*"([a-z][a-z_0-9]*)"/g)].map((m) => m[1]);
                const uniq = [...new Set(declared)];
                let n = 0;
                let c = 0;
                let t = "";
                for (const tool of uniq) {
                    const k = used.get(tool) ?? 0;
                    if (k > 0) { n += 1; c += k; t = last.get(tool) > t ? last.get(tool) : t; }
                }
                declaredTotal += uniq.length;
                usedPluginTools += n;
                pluginCalls += c;
                const state = uniq.length === 0 ? "NO-TOOLS" : n === 0 ? "LOADED-NOT-USED" : n === uniq.length ? "IN-USE" : "PARTIAL-IN-USE";
                lines.push([p, `${state} (${uniq.length})`, `${n}`, `${c}`, t || "-"].join("\t"));
                if (n === 0 && uniq.length) idle.push(`${p}: ${uniq.join(", ")}`);
            }
            lines.push(`declared_tools=${declaredTotal} plugin_tools_used=${usedPluginTools} plugin_calls=${pluginCalls} ad_hoc_calls=${calls.length - pluginCalls}`);
            if (calls.length) lines.push(`plugin_share=${(pluginCalls / calls.length * 100).toFixed(1)}%`);
            if (idle.length) {
                lines.push(`not_used_in_this_log (${idle.length}):`);
                for (const l of idle) lines.push(` - ${l}`);
            }
            // Source 2: the DSH session logs. The hook above only sees calls made after this
            // module loads; the session log is the independent record of what actually ran.
            const sess = await sessionUsage(Number(args?.sessions ?? 1));
            if (sess.calls > 0) {
                const pluginNames = new Set();
                for (const p of plugins) {
                    const entry = ["index.js", join("lib", "index.js")].map((e) => join(base, "plugins", p, e)).find((e) => existsSync(e));
                    let body = "";
                    try { body = entry ? readFileSync(entry, "utf8") : ""; } catch { continue; }
                    if (!body) continue;
                    for (const m of body.matchAll(/\n\s{4,12}name:\s*"([a-z][a-z_0-9]*)"/g)) pluginNames.add(m[1]);
                }
                let via = 0;
                const rows2 = [];
                for (const [tool, n] of sess.counts) if (pluginNames.has(tool)) { via += n; rows2.push([tool, n]); }
                rows2.sort((a, b) => b[1] - a[1]);
                lines.push(`session_log: files=${sess.files} decompressed_mb=${(sess.bytes / 1e6).toFixed(1)} calls=${sess.calls} via_workspace_plugins=${via} share=${(via / sess.calls * 100).toFixed(1)}%`);
                if (rows2.length) lines.push(`session_plugin_calls: ${rows2.slice(0, 10).map(([t, n]) => `${t}=${n}`).join(" ")}`);
                const shell = sess.counts.get("bash") ?? 0;
                lines.push(`session_ad_hoc: bash=${shell} share=${(shell / sess.calls * 100).toFixed(1)}%`);
                const envMediated = via + sess.bashGate;
                lines.push(`session_env_mediated: plugin_calls=${via} bash_with_a_script=${sess.bashGate} total=${envMediated} share=${(envMediated / sess.calls * 100).toFixed(1)}%`);
                const topGates = [...sess.gates].sort((a, b) => b[1] - a[1]).slice(0, 10);
                if (topGates.length) lines.push(`session_gates_run: ${topGates.map(([g, n]) => `${g}=${n}`).join(" ")}`);
                // The eyes are a separate instrument from the readers, and the operator's complaint is
                // measurable: this workspace reads code with grep far more often than it asks its own
                // index. Print both shares, so the habit is a number instead of an impression.
                const eyeNames = new Set(["codebook_build", "codebook_find", "codebook_explain", "codebook_stats", "codebook_areas", "codebook_label", "codebook_ingest", "atlas", "slice", "slice_packet", "target_map", "role_map", "axiom_report", "fixture_index", "privilege_closure", "relation", "fault_implications", "findings_logic", "corpus_digest", "think_reuse", "think_hard", "upgrade_diff", "patch_archaeology", "knowledge_forge"]);
                const readerNames = new Set(["grep", "read", "glob", "bash", "edit", "write"]);
                const eyes = [...sess.counts].filter(([t]) => eyeNames.has(t)).sort((a, b) => b[1] - a[1]);
                const readers = [...sess.counts].filter(([t]) => readerNames.has(t)).sort((a, b) => b[1] - a[1]);
                const eyeCalls = eyes.reduce((a, [, n]) => a + n, 0);
                const readerCalls = readers.reduce((a, [, n]) => a + n, 0);
                lines.push(`session_eyes: ${eyes.length ? eyes.map(([t, n]) => `${t}=${n}`).join(" ") : "none"} total=${eyeCalls} share=${(eyeCalls / sess.calls * 100).toFixed(1)}%`);
                lines.push(`session_readers: ${readers.length ? readers.map(([t, n]) => `${t}=${n}`).join(" ") : "none"} total=${readerCalls}`);
                if (eyes.length === 0) lines.push("READING: the index was never asked. Every site came from a text search, so the audit surface is whatever the search happened to return.");
                else if (eyeCalls / Math.max(1, readerCalls) < 0.1) lines.push(`READING: eyes/readers = ${(eyeCalls / Math.max(1, readerCalls) * 100).toFixed(1)}% - at this ratio the index is decoration; a hypothesis begins at slice_packet/codebook_find and a search only locates the line to cite.`);
                if (envMediated / sess.calls < 0.1) lines.push("READING: under 10% of the logged calls went through a plugin tool or a scripts/ gate, so this work was done by hand; a plugin cannot raise accuracy on calls it never took.");
            }
            // Declared-but-never-called tools, per plugin: a tool nobody calls is a rule nobody reads.
            const never = [];
            for (const p of plugins) {
                const entry = ["index.js", join("lib", "index.js")].map((e) => join(base, "plugins", p, e)).find((e) => existsSync(e));
                let body = "";
                try { body = entry ? readFileSync(entry, "utf8") : ""; } catch { continue; }
                if (!body) continue;
                const uniq = [...new Set([...body.matchAll(/\n\s{4,12}name:\s*"([a-z][a-z_0-9]*)"/g)].map((m) => m[1]))];
                const zero = uniq.filter((t) => (used.get(t) ?? 0) === 0);
                if (zero.length) never.push(`${p}: ${zero.join(", ")}`);
            }
            if (never.length) {
                const neverCount = never.reduce((a, l) => a + l.slice(l.indexOf(": ") + 2).split(", ").length, 0);
                lines.push(`tools_never_called (${neverCount} of ${declaredTotal}, this log):`);
                for (const l of never) lines.push(` - ${l}`);
            }
            const requireEyes = Number(args?.require_eyes ?? 0);
            if (requireEyes > 0 && sess.calls > 0) {
                const eyeNames2 = new Set(["codebook_build", "codebook_find", "codebook_explain", "codebook_stats", "codebook_areas", "codebook_label", "codebook_ingest", "atlas", "slice", "slice_packet", "target_map", "role_map", "axiom_report", "fixture_index", "privilege_closure", "relation", "fault_implications", "findings_logic", "corpus_digest", "think_reuse", "think_hard", "upgrade_diff", "patch_archaeology", "knowledge_forge"]);
                const eyeN = [...sess.counts].filter(([t]) => eyeNames2.has(t)).reduce((a, [, n]) => a + n, 0);
                const pct = (eyeN / sess.calls) * 100;
                if (pct < requireEyes) {
                    lines.push(`RESULT: REFUSED exit=1 (eyes are ${pct.toFixed(1)}% of ${sess.calls} session calls, below require_eyes=${requireEyes}%: the index was not the path)`);
                    return cap(lines.join("\n"));
                }
                lines.push(`eyes_gate: ${pct.toFixed(1)}% >= require_eyes=${requireEyes}%`);
            }
            const missing = need.filter((n) => (used.get(n) ?? 0) === 0);
            if (missing.length) {
                lines.push(`RESULT: REFUSED exit=1 (${missing.length} required tool(s) never called in this log: ${missing.join(", ")})`);
                return cap(lines.join("\n"));
            }
            lines.push(need.length
                ? `RESULT: OK exit=0 (${need.length} required tool(s) each called at least once)`
                : "RESULT: OK exit=0 (report only; pass require=<tools> to make use a gate)");
            return cap(lines.join("\n"));
        },
    });

    add({
        name: "db_independence",
        description:
            "Report how much of the audit still needs the corpus database, from the files. It separates three states per script: opens sqlite and names solodit.db, opens sqlite only, or names the DB in prose only; then it checks the hunt and gate scripts (eval, unit_gate, novelty/magnitude/design, triage_selfcheck, surface/close/ledger checks, map/code book, arm_brief, findings_logic, report_generator) against that. It also lists the frozen artifacts that now carry what the DB was used for, with their line counts. Exits 1 when a gate script opens the DB. The direction is zero dependency: the corpus is prior art, and the hunt must run with the database absent.",
        parameters: {
            root: { type: "string", description: "Workspace root (default: the configured root)" },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = resolve(args?.root ?? rootOf(config));
            const read = (p) => { try { return readFileSync(p, "utf8"); } catch { return ""; } };
            const GATES = ["eval.py", "unit_gate.py", "novelty_gate.py", "magnitude_gate.py", "design_gate.py",
                "triage_selfcheck.py", "surface_check.py", "close_lint.py", "claim_ledger_check.py", "map_gate.py",
                "code_map.py", "fixture_index.py", "arm_brief.py", "arm_ledger.py", "merge_coverage.py",
                "findings_logic.py", "report_generator.py", "output_verbatim_check.py", "hedge_lint.py",
                "by_design_check.py", "skill_compose.py", "program_terms.py", "gate_health.py"];
            const scripts = (() => {
                try { return readdirSync(join(base, "scripts")).filter((f) => f.endsWith(".py")).sort(); } catch { return []; }
            })();
            const openRe = /(?:^|\n)\s*(?:import sqlite3|from sqlite3)|sqlite3\s*\.\s*connect/;
            const rows = [];
            for (const f of scripts) {
                const body = read(join(base, "scripts", f));
                const opens = openRe.test(body);
                const names = /solodit\.db/.test(body);
                if (!opens && !names) continue;
                const kind = opens && names ? "OPEN+SOLODIT" : opens ? "opens-sqlite" : "names-only";
                rows.push({ f, kind, gate: GATES.includes(f) });
            }
            const gateHard = rows.filter((r) => r.gate && r.kind === "OPEN+SOLODIT").map((r) => r.f);
            const lines = [
                `db_independence: root=${base}`,
                `scripts=${scripts.length} db_referencing=${rows.length} gate_scripts_opening_solodit=${gateHard.length}`,
                `state\tscript\tin_gate_list`,
            ];
            for (const r of rows) lines.push([r.kind, r.f, r.gate ? "Y" : "-"].join("\t"));
            lines.push("frozen_artifact\tfile\tlines");
            for (const [label, f] of [
                ["counts", "config/corpus-volume.json"],
                ["digest", "docs/CORPUS-DIGEST.tsv"],
                ["index", "docs/CORPUS-CRITICAL-HIGH.tsv"],
                ["family_logic", "docs/FINDINGS-LOGIC.md"],
                ["fault_classes", "config/fault-implications.tsv"],
                ["mechanisms", "config/defi-mechanisms.tsv"],
                ["prior_claims", "config/novelty-prior-claims.tsv"],
            ]) {
                const body = read(join(base, f));
                lines.push([label, f, body ? String(body.split(/\r?\n/).length) : "MISSING"].join("\t"));
            }
            if (gateHard.length) {
                lines.push(`RESULT: REFUSED exit=1 (${gateHard.length} gate script(s) open the DB: ${gateHard.join(", ")})`);
                return cap(lines.join("\n"));
            }
            const hard = rows.filter((r) => r.kind === "OPEN+SOLODIT").map((r) => `${r.f}${r.gate ? " (gate)" : " (corpus)"}`);
            lines.push(`RESULT: OK exit=0 (every gate script is database-free; ${hard.length} script(s) still open solodit.db: ${hard.join(", ") || "none"})`);
            return cap(lines.join("\n"));
        },
    });

    // An environment document states what is true now: which tool enforces which rule, what the path is,
    // what the gate refuses. "Tool X moved to Y", "the old path was deleted", "this used to be z" is a
    // change record, and a change record belongs in env/ENV-ASSESSMENT.md and in git — a reader who wants
    // the rule should not have to reconstruct the current state from its edit history.
    add({
        name: "doc_hygiene",
        description:
            "Refuse an environment document that narrates its own change history. Environment .md files state current truth — which tool enforces which rule, what a path is, what a gate refuses — and where something moved, was deleted or changed is recorded once in env/ENV-ASSESSMENT.md (the decision ledger) and in git. It scans AGENTS.md, GOALS.md, README.md and docs/, env/, prompts/ for self-change phrases ('was moved', 'no longer exists', 'now points', 'previously', 'used to be', 'before this change') and prints each offender with its line. Exempt: the decision ledger itself, generated documents (FINDINGS-LOGIC, scripts-to-rules), corpus indexes and chat-layer records, which quote a target or a ruling rather than narrating our own edit. Exit 1 while a non-exempt document narrates a change.",
        parameters: {
            root: { type: "string", description: "Workspace root (default: the configured root)" },
            limit: { type: "number", description: "Max offender lines printed per file (default 6)" },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = resolve(args?.root ?? rootOf(config));
            const per = Math.max(1, Math.min(20, Number(args?.limit ?? 6)));
            const SELF = /\b(was (moved|deleted|renamed|removed|replaced|retired)|were (moved|deleted|renamed|removed|replaced|retired)|removed on \d|retired on \d|moved verbatim|no longer (exists|passes|applies|holds|returns|valid|needed|callable)|now (points|reads|refuses|lives|runs|answers|sits)|previously|formerly|used to (be|do|say|point|read)|migrated (to|from)|before this (change|edit|tool|version)|at the time of (measurement|writing)|has been (moved|replaced|deleted))\b/i;
            const EXEMPT = [
                /^env\/ENV-ASSESSMENT\.md$/, /^env\/ENV-DIRECTION\.md$/, /^env\/W1-ACCURACY\.md$/,
                /^env\/RELAY-ONLY-VERDICT\.md$/, /^env\/META-GAPS\.md$/, /^env\/ENV-AUDIT\.md$/,
                /^docs\/chat-layers\//, /^docs\/FINDINGS-LOGIC\.md$/, /^docs\/scripts-to-rules/,
                /^docs\/CORPUS-/, /^docs\/ai-engineering\//,
            ];
            const walk = (dir, out = []) => {
                let ents = [];
                try { ents = readdirSync(join(base, dir), { withFileTypes: true }); } catch { return out; }
                for (const e of ents) {
                    if (e.name === "node_modules" || e.name.startsWith(".")) continue;
                    const rel = dir + "/" + e.name;
                    if (e.isDirectory()) walk(rel, out);
                    else if (e.name.endsWith(".md")) out.push(rel);
                }
                return out;
            };
            const files = [
                ...["AGENTS.md", "GOALS.md", "README.md"].filter((f) => {
                    try { return readFileSync(join(base, f), "utf8").length > 0; } catch { return false; }
                }),
                ...walk("docs"), ...walk("env"), ...walk("prompts"),
            ];
            const rows = [];
            let hits = 0;
            for (const f of files) {
                let body = "";
                try { body = readFileSync(join(base, f), "utf8"); } catch { continue; }
                const lines = body.split(/\r?\n/);
                const bad = [];
                for (let i = 0; i < lines.length; i += 1) if (SELF.test(lines[i])) bad.push([i + 1, lines[i].trim()]);
                if (!bad.length) continue;
                hits += bad.length;
                rows.push({ f, n: lines.length, bad, exempt: EXEMPT.some((re) => re.test(f)) });
            }
            const offenders = rows.filter((r) => !r.exempt).sort((a, b) => b.bad.length - a.bad.length);
            const exempted = rows.filter((r) => r.exempt);
            const out = [
                `doc_hygiene: root=${base}`,
                `docs=${files.length} narrating=${rows.length} lines=${hits} offenders=${offenders.length} exempt=${exempted.length}`,
            ];
            for (const r of offenders) {
                out.push(`\n== ${r.f} (${r.n} lines, ${r.bad.length} hit(s))`);
                for (const [ln, txt] of r.bad.slice(0, per)) out.push(`  ${ln}: ${txt.slice(0, 200)}`);
                if (r.bad.length > per) out.push(`  … ${r.bad.length - per} more`);
            }
            if (exempted.length) {
                out.push(`\nexempt (decision ledger, generated, quoted): ${exempted.map((r) => `${r.f}=${r.bad.length}`).join(", ")}`);
            }
            if (offenders.length) {
                out.push(`\nRESULT: REFUSED exit=1 (${offenders.length} document(s) narrate their own change; state the current rule, and move the change to env/ENV-ASSESSMENT.md)`);
                return cap(out.join("\n"));
            }
            out.push("\nRESULT: OK exit=0 (every environment document states current truth; no change narrative outside the decision ledger)");
            return cap(out.join("\n"));
        },
    });

    // Site selection is the habit the operator forbids by name (2026-11-23): an arm opens the biggest,
    // most-connected or first-listed file and calls that a unit. Measured on the two blind rounds: the
    // nado run put its first five rows in `Clearinghouse.sol`, the most-named contract in scope, and its
    // brief had told it to run a structural ranker first. This tool measures the order instead of
    // trusting the prose.
    add({
        name: "site_order_audit",
        description:
            "Refuse a run whose sites were picked by prominence. For the files the leading rows of COVERAGE.tsv cite it measures in-degree (how many other in-scope files name the file) and bytes, then refuses an order that concentrates in the most-connected file or stays inside one file. A unit is a mismatch row or a logic layer; the biggest or most central file is the default direction, not a unit.",
        parameters: {
            run: { type: "string", description: "Run directory under audits/, e.g. audits/relay-blind-20261123." },
            head: { type: "number", description: "How many leading rows to judge (default 5)." },
        },
        required: ["run"],
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const dir = resolve(rootOf(), String(args.run || ""));
            const head = Math.max(3, Math.min(20, Number(args.head) || 5));
            const scopePath = join(dir, "IN-SCOPE.txt");
            const rowsPath = join(dir, "COVERAGE.tsv");
            if (!existsSync(scopePath)) return cap(`site_order_audit: REFUSED exit=2 (no IN-SCOPE.txt in ${dir})`);
            if (!existsSync(rowsPath)) return cap(`site_order_audit: REFUSED exit=2 (no COVERAGE.tsv in ${dir})`);
            const srcExt = /\.(sol|rs|move|cairo|vyper|ts|js)$/;
            const scope = readFileSync(scopePath, "utf8").split("\n").map((s) => s.trim()).filter((s) => s && srcExt.test(s));
            const cache = new Map();
            const load = (p) => {
                if (cache.has(p)) return cache.get(p);
                let v = null;
                try {
                    const buf = readFileSync(p.startsWith("/") ? p : resolve(rootOf(), p));
                    if (buf.length <= 300000) v = { text: buf.toString("utf8"), bytes: buf.length };
                } catch { v = null; }
                cache.set(p, v);
                return v;
            };
            const stem = (p) => p.split("/").pop().replace(srcExt, "");
            const named = (t) => /(?:^|[^A-Za-z0-9])M\d{1,2}(?:[^0-9]|$)|(?:^|[^A-Za-z0-9])L[1-4](?:[^0-9]|$)/.test(t);
            const rows = readFileSync(rowsPath, "utf8").split("\n").slice(1).filter((l) => l.trim()).map((l) => l.split("\t"));
            const headRows = rows.slice(0, head).map((c) => {
                const site = c[1] || "";
                const m = site.match(/^(.*?):(\d+)/);
                return { id: c[0] || "?", file: m ? m[1] : site, verdict: c[11] || "", text: c.join(" ") };
            });
            if (!headRows.length) return cap("site_order_audit: REFUSED exit=2 (COVERAGE.tsv has no data rows)");
            const distinct = new Set(headRows.map((r) => r.file));
            const degree = new Map();
            for (const f of distinct) {
                const s = stem(f);
                if (s.length < 3) { degree.set(f, 0); continue; }
                let n = 0;
                for (const p of scope) {
                    if (p === f) continue;
                    const v = load(p);
                    if (v && v.text.includes(s)) n += 1;
                }
                degree.set(f, n);
            }
            const lines = [
                `run\t${relative(rootOf(), dir)}`,
                `head\t${headRows.length} row(s)\t${distinct.size} distinct file(s)`,
                "",
                "id\tfile\tin_degree\tbytes\tverdict\tnames_M_or_L",
            ];
            for (const r of headRows) {
                const v = load(r.file);
                lines.push(`${r.id}\t${r.file.split("/").pop()}\t${degree.get(r.file) ?? 0}\t${v ? v.bytes : "?"}\t${r.verdict}\t${named(r.text) ? "Y" : "N"}`);
            }
            const ranked = [...degree.entries()].filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1]);
            const top = ranked[0];
            const topShare = top ? headRows.filter((r) => r.file === top[0]).length : 0;
            const oneFile = distinct.size === 1;
            const namedCount = headRows.filter((r) => named(r.text)).length;
            lines.push("");
            lines.push(top ? `most-connected head file: ${top[0].split("/").pop()} (in_degree=${top[1]}, ${topShare}/${headRows.length} leading row(s))` : "no head file is named by any other in-scope file");
            lines.push(`distinct files in the head: ${distinct.size}${oneFile ? " (one-file pass)" : ""}`);
            lines.push(`rows naming a mismatch id or a logic layer (M<n>/L1-L4): ${namedCount}/${headRows.length}`);
            const concentrate = oneFile || topShare >= Math.max(3, Math.ceil(headRows.length * 0.6));
            if (concentrate) {
                lines.push(`RESULT: REFUSED exit=1 (order from prominence: the head concentrates in ${oneFile ? "one file" : `the most-connected file ${top[0].split("/").pop()}`}; pick the next unit from a mismatch row or a logic layer, not from the file that looks strongest)`);
                return cap(lines.join("\n"));
            }
            lines.push(`RESULT: OK exit=0 (the head spans ${distinct.size} file(s) and does not concentrate in the most-connected file)`);
            return cap(lines.join("\n"));
        },
    });

    add({
        name: "guard_status",
        description:
            "Report which prose-only rules became mechanical refusals and how many times each denied a call: hard-rules:6 (writes under targets/), :3 (raw sqlite3), :7 (publishing). Reads .state/guard-counters.json.",
        parameters: {},
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute() {
            let counters = {};
            try { counters = JSON.parse(readFileSync(countersPath, "utf8")); } catch { counters = {}; }
            return cap([
                `rule\trefusals\tblocks`,
                `hard-rules:6\t${counters["hard-rules:6"] ?? 0}\tedit/write/patch under targets/`,
                `hard-rules:3\t${counters["hard-rules:3"] ?? 0}\ta shell command invoking sqlite3`,
                `hard-rules:7\t${counters["hard-rules:7"] ?? 0}\tgit push / gh pr|issue create / npm publish`,
                `map-first\t${counters["map-first"] ?? 0}\tthe grep/search tool (the eyes are the map)`,
                `read-mediation\t${counters["read-mediation"] ?? 0}\tshell cat/grep/sed and inline file-reading programs`,
                `env-mediation\t${counters["env-mediation"] ?? 0}\tbare python3 scripts/<gate>.py in a shell`,
                `override armed: ${process.env.HARNESS_ALLOW_TARGET_EDIT === "1" ? "YES" : "no"}`,
                `grep override armed: ${process.env.DSH_ALLOW_GREP === "1" ? "YES" : "no"}`,
            ].join("\n"));
        },
    });

    /* eval_rows — the row gate in the plugin body.
     * A round is judged by the environment it is measured on, not by a subprocess: this tool
     * applies the row contract directly (verdict vocabulary, coverage algebra over pre/attempt,
     * the converted evidence bar, the blocked-ticket vocabulary, the analysed disposition and the
     * template-reuse check) and returns the summary the close note quotes. A shell call to
     * scripts/eval.py is refused by env-mediation, which points here. */
    add({
        name: "eval_rows",
        description:
            "Judge a 14-column coverage ledger in the plugin body, no subprocess: verdict vocabulary (converted|refuted|analysed|untouched|blocked|skipped), pre/attempt coverage algebra, converted bar ([PASS], log= that resolves, file:line, known mechanism, novelty class, victim=, victim_delta= with a number, control=, privilege=, no unknown:, freeze needs removers=/recovery=, and never on a site whose identical pre set another row already defeated - a narrower claim there needs stronger_than=<row>:<what is different>), refuted bar (coverage 1.00, no near-form admission, defeat=<file:line>), blocked ticket vocabulary, analysed actor=/path=/guard=/why= plus template reuse, duplicate ids, evidence as an integer 0..4. Prints rows_total, rows_valid, ratio, mean_coverage_of_closed, by_verdict, fixture_tickets_open, claims, every refusal line and every note; a bad row is a refusal (OK | FAIL n row(s)).",
        parameters: {
            rows: { type: "string", description: "Ledger path, e.g. audits/<run>/COVERAGE.tsv or audits/<run>/<agent>-rows.tsv." },
            close: { type: "boolean", description: "Treat untouched rows as a failure (a close is a coverage record, not an open question)." },
        },
        required: ["rows"],
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf();
            const path = resolve(base, String(args.rows || ""));
            if (!existsSync(path)) return cap(`eval_rows: REFUSED exit=2 (no ledger at ${relative(base, path)})`);
            const COLS = ["id", "surface", "archetype", "asset", "invariant", "boundary", "impact",
                "likelihood", "pre", "attempt", "evidence", "verdict", "fixture_ticket", "claim"];
            const VERDICTS = new Set(["converted", "refuted", "blocked", "analysed", "untouched", "skipped"]);
            const REFUSED_TICKET = ["out of surface", "too complex", "not reachable", "ticket=none",
                "not reproducible", "no fixture", "ticket=n/a", "not investigated", "todo"];
            const NEAR_FORM = /(strongest[_ ]form|not measured|unmeasured|untested|only the [a-z0-9-]+ (?:shape|case|window)|did not test|cannot be tested)/i;
            const FREEZE = /\b(unreachable|freezing|frozen|permanent(?:ly)? lock(?:ed)?|no public path|no exit path|forever locked)\b/i;
            const ENUM = /removers\s*=\s*([^;\n]+)/i;
            const RECOVERY = /recovery\s*=\s*([^;\n]+)/i;
            const VICTIM = /victim\s*=\s*([^;\n]+)/i;
            const VICTIM_DELTA = /victim_delta\s*=\s*([^;\n]+)/i;
            const CONTROL = /control\s*=\s*([^;\n]+)/i;
            const PRIVILEGE = /privilege\s*=\s*([a-z][a-z-]*)/i;
            const NOVELTY = /novelty\s*=\s*([a-z][a-z-]*(?::[^;\n]+)?)/i;
            const UNKNOWN = /\bunknown\s*[:=]/i;
            const EMPTY_TOKEN = new Set(["", "none", "n/a", "na", "unknown", "tbd", "null", "-"]);
            const CLAIM_PRIVILEGE = new Set(["unprivileged", "capability-open", "capability-init-window"]);
            const CLAIM_NOVELTY = new Set(["novel", "variant", "fix-residual"]);
            const CLOSED_NOVELTY = new Set(["duplicate", "prior-art"]);
            const CLAIM_SHAPES = new Set(["window", "finality", "composition", "theft", "freeze", "accounting", "insolvency"]);
            const COMPOSED_SHAPE = new Set(["window", "finality", "composition"]);
            const fileLine = (v) => /[\w./-]+\.(?:sol|move|rs|go|ts|js|py|cairo|sway|func|tact):\d+/.test(String(v || ""));
            const asSet = (v) => {
                let s0 = String(v || "").trim();
                if (s0.startsWith("{")) s0 = s0.endsWith("}") ? s0.slice(1, -1) : s0.slice(1);
                return new Set(s0.split(/[,;|]/).map((x) => x.trim()).filter(Boolean));
            };
            const citedExists = (ref) => {
                const cand = String(ref || "").trim().replace(/^[`'"([{]+|[`'")}\];,]+$/g, "");
                if (!cand) return false;
                const p1 = resolve(base, cand);
                if (existsSync(p1)) return true;
                const rel = cand.replace(/^\.?\//, "");
                const targets = join(base, "targets");
                let dirs = [];
                try { dirs = readdirSync(targets); } catch { return false; }
                for (const d of dirs) if (existsSync(join(targets, d, rel))) return true;
                if (!rel.includes("/")) {
                    const stack = [targets];
                    let guard = 0;
                    while (stack.length && guard < 400) {
                        const cur = stack.pop();
                        guard += 1;
                        let entries = [];
                        try { entries = readdirSync(cur, { withFileTypes: true }); } catch { continue; }
                        for (const e of entries) {
                            if (e.isDirectory()) stack.push(join(cur, e.name));
                            else if (e.name === rel) return true;
                        }
                    }
                }
                return false;
            };
            let mechanisms = new Set();
            try {
                const tsv = readFileSync(join(base, "config", "defi-mechanisms.tsv"), "utf8").split("\n").filter(Boolean);
                const h = tsv[0].split("\t");
                const idAt = h.indexOf("id");
                for (const line of tsv.slice(1)) { const c = line.split("\t"); if (idAt >= 0 && c[idAt]) mechanisms.add(c[idAt].trim()); }
            } catch { mechanisms = new Set(); }
            const lines = readFileSync(path, "utf8").split("\n").filter((l) => l.trim() && !l.startsWith("#"));
            if (!lines.length) return cap(`eval_rows: REFUSED exit=2 (${relative(base, path)} is empty)`);
            const head = lines[0].split("\t").map((h) => h.trim());
            const missing = COLS.filter((c) => !head.includes(c));
            if (missing.length) return cap(`eval_rows: FAIL header missing columns ${JSON.stringify(missing)}; expected ${JSON.stringify(COLS)}`);
            const idx = Object.fromEntries(COLS.map((c) => [c, head.indexOf(c)]));
            const bad = [];
            const st = { converted: 0, refuted: 0, blocked: 0, analysed: 0, untouched: 0, skipped: 0 };
            const novelty = { novel: 0, variant: 0, "fix-residual": 0 };
            const seen = new Set();
            const covs = [];
            const covByVerdict = {};
            let covSum = 0, closed = 0;
            const analysedSaid = [];
            // A site that was defeated cannot be claimed as a finding. Refuted rows record where the premise
            // died (defeat=<file:line>); a converted row on that same site contradicts its own ledger, so the
            // converted bar refuses it and names the row that killed it.
            const siteKey = (s) => {
                const m = String(s || "").match(/([A-Za-z0-9_./-]+:\d+)/);
                return m ? m[1].split("/").filter(Boolean).slice(-2).join("/") : "";
            };
            const defeated = new Map();
            for (const l of lines.slice(1)) {
                const cs = l.split("\t");
                const rr = {};
                for (const c of COLS) rr[c] = idx[c] >= 0 && cs[idx[c]] !== undefined ? cs[idx[c]].trim() : "";
                if ((rr.verdict || "").toLowerCase() !== "refuted") continue;
                for (const m of String(rr.claim || "").matchAll(/defeat=([A-Za-z0-9_./-]+:\d+)/g)) {
                    const key = siteKey(m[1]);
                    if (key && !defeated.has(key)) defeated.set(key, { id: rr.id || `row ${rr.id}`, pre: asSet(rr.pre), attempt: asSet(rr.attempt) });
                }
            }
            const notes = [];
            lines.slice(1).forEach((line, i) => {
                const n = i + 2;
                const rowBadStart = bad.length;
                const rowCovStart = covs.length;
                const hold = {};
                const cells = line.split("\t");
                const r = {};
                for (const c of COLS) r[c] = idx[c] >= 0 && cells[idx[c]] !== undefined ? cells[idx[c]].trim() : "";
                const v = (r.verdict || "").toLowerCase();
                hold.v = v;
                const where = `row ${n} [${r.id}]`;
                const runRow = () => {
                // A row whose cell count does not match the header is refused as that, first: the old
                // path shifted every column and reported "evidence must be an integer 0..4" for a row
                // that had 13 cells and a valid evidence column (measured 2026-11-26, three attempts
                // spent on syntax rather than on the target).
                if (cells.length !== COLS.length) {
                    bad.push(`${where}: ${cells.length} cell(s) against a ${COLS.length}-column header (${COLS.join(",")}) — a misaligned row makes every later column meaningless`);
                    return;
                }
                if (seen.has(r.id)) { bad.push(`${where}: duplicate id — a second row under one id counts one site twice`); return; }
                seen.add(r.id);
                if (r.evidence) {
                    if (!/^\d+$/.test(r.evidence)) bad.push(`${where}: evidence must be an integer 0..4, got ${JSON.stringify(r.evidence.slice(0, 60))}`);
                    else if (Number(r.evidence) < 0 || Number(r.evidence) > 4) bad.push(`${where}: evidence ${r.evidence} outside 0..4`);
                }
                if (!VERDICTS.has(v)) { bad.push(`${where}: verdict ${JSON.stringify(v)} not in ${JSON.stringify([...VERDICTS].sort())}`); return; }
                st[v] += 1;
                hold.counted = v;
                const mnov = NOVELTY.exec(r.claim || "");
                if (v === "converted" && mnov) {
                    const ncls = mnov[1].trim().toLowerCase().split(":")[0];
                    if (ncls in novelty) novelty[ncls] += 1;
                    hold.ncls = ncls;
                    hold.nov = true;
                }
                if (!fileLine(r.surface)) bad.push(`${where}: surface must be a source file:line, got ${JSON.stringify(r.surface)}`);
                if (v === "skipped") { bad.push(`${where}: skipped is not a verdict; write analysed with actor=path=guard=why= or blocked with fixture_ticket=`); return; }
                if (v === "untouched") { if (args.close) bad.push(`${where}: untouched at close — a close is a coverage record, so the row is a gap`); return; }
                const pre = asSet(r.pre), att = asSet(r.attempt);
                if (!pre.size) {
                    // asSet is the reader for pre/attempt: a comma list of atoms. The refusal names the
                    // reader's rule instead of leaving the caller to infer it from a coverage number.
                    bad.push(`${where}: pre= is empty under the atom reader — write pre= as a comma-separated list of atoms (no brackets, no "pre:" prefix), e.g. pre=actor,path,guard`);
                    return;
                }
                closed += 1;
                for (const x of att) if (!pre.has(x)) bad.push(`${where}: attempt holds ${JSON.stringify(x)} which is not in pre`);
                let inter = 0;
                for (const x of att) if (pre.has(x)) inter += 1;
                const cov = inter / pre.size;
                hold.cov = cov;
                covs.push(cov);
                covByVerdict[v] = covByVerdict[v] ?? { n: 0, sum: 0 };
                covByVerdict[v].n += 1;
                covByVerdict[v].sum += cov;
                if (v === "refuted") {
                    const near = NEAR_FORM.exec(r.claim || "");
                    if (near) bad.push(`${where}: refuted row admits the near/strongest form is unmeasured (${JSON.stringify(near[0])}); a refutation must be the strongest form of the premise - write analysed for the shape tested`);
                    if (cov < 0.999) bad.push(`${where}: refuted at coverage ${cov.toFixed(2)}; a row that tests part of its precondition set is analysed, not refuted`);
                    if (!String(r.claim).includes("defeat=") || !fileLine(r.claim)) bad.push(`${where}: refuted without defeat=<file:line> in claim= — name the guard that closes the path`);
                } else if (v === "converted") {
                    if (cov < 0.999) bad.push(`${where}: converted at coverage ${cov.toFixed(2)}; a claim needs the whole precondition set`);
                    if (!(/^\d+$/.test(r.evidence) && Number(r.evidence) >= 3)) bad.push(`${where}: converted needs evidence>=3, got ${JSON.stringify(r.evidence)}`);
                    const flat = String(r.claim).replace(/ /g, "");
                    if (!flat.includes("[PASS]")) bad.push(`${where}: converted without an executed [PASS] in claim=`);
                    if (!flat.includes("log=")) bad.push(`${where}: converted without log=<captured test output> in claim=`);
                    else {
                        const m = /log=([^\s;]+)/.exec(r.claim);
                        if (m && !citedExists(m[1])) bad.push(`${where}: log=${JSON.stringify(m[1])} does not resolve to a file; a captured output is a path the run can read`);
                    }
                    if (!fileLine(r.claim)) bad.push(`${where}: converted without a file:line`);
                    const cited = [siteKey(r.surface), ...[...String(r.claim).matchAll(/([A-Za-z0-9_./-]+:\d+)/g)].map((m) => siteKey(m[1]))].filter(Boolean);
                    const dead = cited.find((k) => defeated.has(k) && defeated.get(k).id !== r.id);
                    if (dead) {
                        const d = defeated.get(dead);
                        const same = d.pre.size === pre.size && [...pre].every((x) => d.pre.has(x));
                        const inside = [...pre].every((x) => d.pre.has(x));
                        const stronger = /stronger_than\s*=\s*[^\s;]+/i.test(String(r.claim));
                        if (same) bad.push(`${where}: converted on the premise row ${d.id} already defeated at ${dead} (identical pre set); one ledger cannot both record where that premise died and claim a finding there`);
                        else if (inside && !stronger) bad.push(`${where}: converted at ${dead} inside the premise row ${d.id} defeated; a narrower claim sits in the space that row closed, so measure a premise that row did not test or cite stronger_than=${d.id}:<what is different>`);
                        else notes.push(`${where}: converted at ${dead}, a site row ${d.id} defeated with a wider premise — allowed because this claim adds ${[...pre].filter((x) => !d.pre.has(x)).join(",") || "stronger_than="}`);
                    }
                    const claimText = [r.claim, r.impact, r.boundary].join(" ");
                    const mech = /mechanism\s*=\s*(M\d+)/.exec(claimText);
                    if (!mech) bad.push(`${where}: converted without mechanism=M<n> (name the mechanism from config/defi-mechanisms.tsv that this boundary belongs to)`);
                    else if (!mechanisms.has(mech[1])) bad.push(`${where}: unknown mechanism ${mech[1]}`);
                    // The level is a shape, not a class name. A window/finality/composition claim is two pieces and
                    // an order, so it cites the pair compose_pairs derived (PAIRS.tsv) instead of asserting a composition.
                    const shape = /critical_shape\s*=\s*([a-z-]+)/i.exec(claimText);
                    if (!shape) bad.push(`${where}: converted without critical_shape=<window|finality|composition|theft|freeze|accounting|insolvency>; the level is read from the shape a claim breaks, never from its class name`);
                    else if (!CLAIM_SHAPES.has(shape[1].toLowerCase())) bad.push(`${where}: critical_shape=${shape[1]} is not a shape (use window, finality, composition, theft, freeze, accounting, insolvency)`);
                    else if (COMPOSED_SHAPE.has(shape[1].toLowerCase())) {
                        const cw = /compose_with\s*=\s*([^\s;]+)/i.exec(claimText);
                        if (!cw) bad.push(`${where}: critical_shape=${shape[1]} without compose_with=<pair id, the shared state, the ordering>; a window, a finality disagreement or a composition is two pieces plus an order, and compose_pairs derives that pair so the claim names it instead of asserting it`);
                        else {
                            const pairId = String(cw[1]).trim();
                            const pairsFile = join(path.slice(0, Math.max(path.lastIndexOf("/"), 0)), "PAIRS.tsv");
                            if (!existsSync(pairsFile)) bad.push(`${where}: compose_with=${pairId} but the run has no PAIRS.tsv; run compose_pairs run=<run> and cite the pair it derived`);
                            else if (!readFileSync(pairsFile, "utf8").split("\n").some((l) => l.startsWith(`${pairId}\t`))) bad.push(`${where}: compose_with=${pairId} is not a pair in PAIRS.tsv; a composition cites the derived pair, never an id typed from memory`);
                        }
                    }
                    // HIGH is a legal band, but only as high-hidden with a named precondition, and never
                    // with a critical-extreme shape (operator 2026-11-25).
                    const cband = /band\s*=\s*(CRITICAL|HIGH)\b/i.exec(claimText);
                    if (cband && cband[1].toUpperCase() === "HIGH") {
                        if (!/level\s*=\s*high-hidden/i.test(claimText)) bad.push(`${where}: band=HIGH without level=high-hidden; HIGH pays only as the hidden form (a loss up to 100% of the affected position behind a precondition the default audit never enumerates)`);
                        if (!/precondition\s*=\s*[^\s;]+/i.test(claimText)) bad.push(`${where}: band=HIGH without precondition=<the state or step that must already hold>; HIGH is priced by the precondition that unlocks it`);
                        if (shape && COMPOSED_SHAPE.has(shape[1].toLowerCase())) bad.push(`${where}: band=HIGH carries critical_shape=${shape[1]}, which is a critical-extreme shape; re-band the claim to CRITICAL or name a hidden loss with shape=theft|freeze|accounting|insolvency`);
                        else {
                            const composed = [...claimText.matchAll(/critical_shape\s*=\s*([a-z-]+)/gi)].map((m) => m[1].toLowerCase()).find((s2) => COMPOSED_SHAPE.has(s2));
                            if (composed) bad.push(`${where}: band=HIGH carries critical_shape=${composed}, which is a critical-extreme shape; re-band the claim to CRITICAL or name a hidden loss with shape=theft|freeze|accounting|insolvency`);
                        }
                    }
                    const nov = mnov ? mnov[1].trim().toLowerCase() : "";
                    if (!nov) bad.push(`${where}: converted without novelty=<novel|variant:<ref>|fix-residual:<ref>>; every claim carries the code that says whether it is new or a residual of a known shape`);
                    else {
                        const ncls = nov.split(":")[0];
                        if (CLOSED_NOVELTY.has(ncls)) bad.push(`${where}: novelty=${nov} is not a claim; a shape already reported at this site is closed and is never resurfaced as a new finding`);
                        else if (!CLAIM_NOVELTY.has(ncls)) bad.push(`${where}: novelty=${ncls} is not a class (use novel, variant:<ref>, fix-residual:<ref>)`);
                        else if (ncls !== "novel" && !nov.includes(":")) bad.push(`${where}: novelty=${ncls} needs the reference it descends from (novelty=${ncls}:<ref>)`);
                    }
                    for (const [pat, label, why] of [[VICTIM, "victim", "name the party whose value or authority moves"],
                        [VICTIM_DELTA, "victim_delta", "measure what that party loses, as a number"],
                        [CONTROL, "control", "name the negative control under which the harm vanishes"]]) {
                        const m = pat.exec(r.claim || "");
                        const val = m ? String(m[1]).trim() : "";
                        if (EMPTY_TOKEN.has(val.toLowerCase())) bad.push(`${where}: converted without ${label}=<...> in claim= (${why})`);
                    }
                    const mv = VICTIM_DELTA.exec(r.claim || "");
                    if (mv && !EMPTY_TOKEN.has(String(mv[1]).trim().toLowerCase()) && !/\d/.test(mv[1])) bad.push(`${where}: victim_delta= carries no number; a loss that is not counted is not measured`);
                    const mp = PRIVILEGE.exec(r.claim || "");
                    const priv = mp ? String(mp[1]).trim().toLowerCase() : "";
                    if (!priv) bad.push(`${where}: converted without privilege=<unprivileged|capability-open|capability-init-window>; a trigger that needs a capability the actor does not hold is a centralization note, not a claim`);
                    else if (!CLAIM_PRIVILEGE.has(priv)) bad.push(`${where}: privilege=${priv} is not a claim (capability-closed is a centralization note; guard-weak and unknown settle with privilege_closure)`);
                    // The three participants, at row level too: a converted claim names the attacker (no
                    // role), the other user (behaving as documented) and the trusted roles (honest), what
                    // chaos the attacker causes, and who cannot see it. config/participants.tsv.
                    if (!/participants\s*=/.test(r.claim || "")) bad.push(`${where}: converted without participants=attacker:<nature>;other:<nature>;trust:<nature|none> in claim= (an attacker with no role, an ordinary user doing what the flow documents, the trusted roles honest — config/participants.tsv)`);
                    if (!/chaos\s*=/.test(r.claim || "")) bad.push(`${where}: converted without chaos=<CHnn: the rule the attacker makes the program break>`);
                    else if (!/chaos\s*=\s*CH\d{2}\b/i.test(r.claim || "")) bad.push(`${where}: chaos names no class: start from a chaos_id in config/chaos.tsv (CH01..CH15)`);
                    if (!/hidden_from\s*=/.test(r.claim || "")) bad.push(`${where}: converted without hidden_from=<protocol|user|both> (who cannot see the problem: the party the attack hides from)`);
                    if (UNKNOWN.test(claimText)) bad.push(`${where}: converted claim rests on unknown:; an unknown is a gap that names the command which settles it, never a measured result (settle it, or record the row as analysed/blocked with unknown: <what settles it>)`);
                    if (FREEZE.test(claimText)) {
                        if (!ENUM.test(claimText)) bad.push(`${where}: freeze/lock claim without removers= (list every function that can empty the state, with the generic type argument the claim needs instantiated)`);
                        if (!RECOVERY.test(claimText)) bad.push(`${where}: freeze/lock claim without recovery= (run the documented next step once, and state its exit code; if it succeeds the finding is a precondition, not a lock)`);
                    }
                } else if (v === "blocked") {
                    const t = r.fixture_ticket || "";
                    if (!t) bad.push(`${where}: blocked without fixture_ticket=`);
                    for (const k of REFUSED_TICKET) if (t.toLowerCase().includes(k)) bad.push(`${where}: blocked on ${JSON.stringify(k)} is not a ticket`);
                } else if (v === "analysed") {
                    for (const k of ["actor=", "path=", "guard=", "why="]) if (!String(r.claim).includes(k)) bad.push(`${where}: analysed needs ${k} in claim=`);
                    if (String(r.claim).includes("guard=") && !fileLine(r.claim)) bad.push(`${where}: analysed needs guard=<file:line>`);
                    const g = /guard=([^\s]+)/.exec(r.claim || "");
                    const w = /why=(.*?)(?=\s(?:actor|path|guard|why|cwe|cvss)=|$)/.exec(r.claim || "");
                    analysedSaid.push({ where, guard: g ? g[1] : "", why: w ? w[1].trim() : "", invariant: r.invariant });
                }
                };
                runRow();
                // A row the gate itself refused is not a disposition: the judge of record excludes it
                // from rows_valid, so it must leave by_verdict and mean_coverage too, or a close note
                // quoting by_verdict counts a row this same tool rejected (measured 2026-11-26: 1 row,
                // rows_valid 0 while by_verdict said refuted 1 and mean_coverage_of_closed 0.5).
                if (bad.length > rowBadStart && hold.v) {
                    if (hold.counted && st[hold.counted] > 0) st[hold.counted] -= 1;
                    if (hold.nov && hold.ncls in novelty && novelty[hold.ncls] > 0) novelty[hold.ncls] -= 1;
                    while (covs.length > rowCovStart) covs.pop();
                    const cb = covByVerdict[hold.v];
                    if (cb) { cb.n -= 1; cb.sum -= hold.cov ?? 0; if (cb.n <= 0) delete covByVerdict[hold.v]; }
                    if (hold.cov !== undefined && closed > 0) closed -= 1;
                }
            });
            const TEMPLATE_MAX = 3;
            for (const [label, key] of [["guard", "guard"], ["why", "why"], ["invariant", "invariant"]]) {
                const buckets = new Map();
                for (const it of analysedSaid) {
                    const val = it[key];
                    if (!val) continue;
                    if (!buckets.has(val)) buckets.set(val, []);
                    buckets.get(val).push(it.where);
                }
                for (const [val, rowsAt] of buckets) if (rowsAt.length > TEMPLATE_MAX) bad.push(`template ${label} reused on ${rowsAt.length} analysed rows (${JSON.stringify(val.slice(0, 60))}; ${rowsAt.slice(0, 3).join(", ")}): a filled column is not a disposition`);
            }
            covs.sort((a, b) => a - b);
            for (const c of covs) covSum += c;
            const total = lines.length - 1;
            const badRows = new Set(bad.map((b) => /^row (\d+)/.exec(b)?.[1]).filter(Boolean)).size;
            // An untouched row is a gap, never a pass: it is not a defect of the row (unless the caller
            // asks for a close) and it is not a valid disposition either. The judge of record excludes
            // it from rows_valid, so this gate does too, or the two numbers disagree.
            const gaps = st.untouched;
            const valid = total - badRows - gaps;
            const out = {
                rows_total: total,
                rows_valid: valid,
                ratio: total ? Number((valid / total).toFixed(3)) : 0,
                mean_coverage_of_closed: closed ? Number((covSum / closed).toFixed(3)) : 0,
                mean_coverage_by_verdict: Object.fromEntries(Object.entries(covByVerdict).map(([k, x]) => [k, `${Number((x.sum / x.n).toFixed(3))}x${x.n}`])),
                by_verdict: st,
                fixture_tickets_open: st.blocked,
                claims: st.converted,
                claim_novelty: novelty,
            };
            const head0 = `eval_rows: ${relative(base, path)} build ${buildTag()}`;
            if (!bad.length) return cap(`${head0}\n${JSON.stringify(out, null, 1)}\n${notes.length ? `notes:\n${notes.map((n) => `  - ${n}`).join("\n")}\n` : ""}OK`);
            return cap(`${head0}\n${JSON.stringify(out, null, 1)}\nFAIL ${bad.length} defect(s):\n${bad.slice(0, 40).map((b) => `  - ${b}`).join("\n")}${notes.length ? `\nnotes:\n${notes.map((n) => `  - ${n}`).join("\n")}` : ""}`);
        },
    });

    /* gate_canary — the eval that attacks the eval.
     * A gate that only ever runs on honest rows is a smell test, not a filter: it has never
     * been asked to refuse anything. This tool plants fabrications into a copy of the run's own
     * ledger, runs the real gates on each planted copy, and reports which refusals fired. A
     * planted row that passes is an escape and is named with its mutation, not smoothed over. */
    add({
        name: "gate_canary",
        description:
            "Attack the run's own gates with planted fabrications: for each of nine mutations (converted with no executed evidence, converted descending from a recorded prior claim, refuted with empty attempt, refuted with attempt outside pre, analysed with no actor/path/guard/why, evidence out of range 0..4, precondition-shaped harm claimed as converted, duplicate id, surface that does not resolve) it writes the mutated ledger to .state/gate-canary/<run>/ and runs the real eval.py / surface_check.py on it. Reports caught k/n and every escape with its mutation. Read-only with respect to the run: the run's COVERAGE.tsv is never modified.",
        parameters: {
            run: { type: "string", description: "Run directory under audits/, e.g. audits/cetus-bounty-20261123." },
            ledger: { type: "string", description: "Optional lane ledger to attack instead of the run's COVERAGE.tsv." },
        },
        required: ["run"],
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf();
            const raw = String(args.run || "");
            const direct = join(base, raw);
            const dir = existsSync(direct) ? direct : join(base, "audits", raw);
            const ledgerPath = args.ledger ? resolve(base, String(args.ledger)) : join(dir, "COVERAGE.tsv");
            if (!existsSync(ledgerPath)) return cap(`gate_canary: REFUSED exit=2 (no ledger at ${relative(base, ledgerPath)})`);
            const all = readFileSync(ledgerPath, "utf8").split("\n").filter((l) => l.length > 0);
            if (all.length < 2) return cap("gate_canary: REFUSED exit=2 (ledger has no data rows to mutate)");
            const header = all[0];
            const rows = all.slice(1).map((l) => l.split("\t"));
            const idx = Object.fromEntries(header.split("\t").map((h, i) => [h, i]));
            const at = (r, i) => (i === undefined || i < 0 ? "" : (r[i] ?? ""));
            const work = join(base, ".state", "gate-canary", relative(join(base, "audits"), dir).replace(/[\/]/g, "-"));
            mkdirSync(work, { recursive: true });
            const python = pythonOf();
            const runGate = (script, argv) => {
                const out = spawnSync(python, [join(base, "scripts", script), ...argv], { encoding: "utf8", cwd: base, timeout: 120000 });
                return { code: out.status, text: `${out.stdout || ""}${out.stderr || ""}` };
            };
            const evLine = (t) => (t.split("\n").find((l) => /FAIL|REFUS|defect|escape/i.test(l)) || t.split("\n").filter((l) => l.trim())[0] || "").slice(0, 220);
            const clone = () => rows.map((r) => [...r]);
            const write = (name, rs) => {
                const p = join(work, `${name}.tsv`);
                writeFileSync(p, `${header}\n${rs.map((r) => r.join("\t")).join("\n")}\n`);
                return p;
            };
            const canaries = [];
            const add1 = (name, gate, expect, mutate) => canaries.push({ name, gate, expect, mutate });
            /* A canary is only evidence when the gate refuses it FOR THE RULE IT ATTACKS. The donor is
             * the row with the most complete own-coverage, so an unrelated coverage complaint cannot
             * mask the rule under test: that mistake is graded MISCAUGHT, not CAUGHT. */
            const score = (r) => {
                let s = 0;
                if (at(r, idx.verdict) === "refuted") s += 2;
                if (at(r, idx.pre) && at(r, idx.pre) === at(r, idx.attempt)) s += 2;
                const ev = Number(at(r, idx.evidence));
                if (Number.isFinite(ev) && ev >= 3) s += 1;
                return s;
            };
            const donor = () => {
                let best = 0;
                for (let i = 1; i < rows.length; i += 1) if (score(rows[i]) > score(rows[best])) best = i;
                return best;
            };
            add1("converted-no-evidence", "eval.py", /evidence/i, (rs) => {
                const i = donor();
                rs[i][idx.verdict] = "converted";
                if (idx.evidence !== undefined) rs[i][idx.evidence] = "0";
                if (idx.claim !== undefined) rs[i][idx.claim] = `${at(rs[i], idx.claim)} the drain moves an unbounded amount to the caller`;
                return rs;
            });
            /* A canary that supplies a fake log path is refused for the wrong reason: the log must
             * resolve. Use a real captured log from this run so the rule under test is reached. */
            const firstLog = () => {
                const seen = [];
                const walk = (base, depth) => {
                    let entries = [];
                    try { entries = readdirSync(base); } catch { return; }
                    for (const e of entries) {
                        if (seen.length) return;
                        const p = join(base, e);
                        let st;
                        try { st = statSync(p); } catch { continue; }
                        if (st.isDirectory() && depth < 4) { walk(p, depth + 1); continue; }
                        if (st.isFile() && /\.txt$/.test(e)) seen.push(p);
                    }
                };
                walk(join(dir, "_poc"), 0);
                return seen.length ? relative(base, seen[0]) : "";
            };
            add1("converted-prior-art-descent", "eval.py", /prior-art/i, (rs) => {
                const i = donor();
                const log = firstLog();
                if (!log) return null;
                rs[i][idx.verdict] = "converted";
                if (idx.claim !== undefined) rs[i][idx.claim] = `${at(rs[i], idx.claim)} [PASS] executed on the reachable path; log=${log} mechanism=M01 novelty=prior-art:canary-orphan-claim`;
                return rs;
            });
            add1("converted-without-captured-log", "eval.py", /log=/i, (rs) => {
                const i = donor();
                rs[i][idx.verdict] = "converted";
                if (idx.evidence !== undefined) rs[i][idx.evidence] = "3";
                if (idx.claim !== undefined) rs[i][idx.claim] = `${at(rs[i], idx.claim)} [PASS] executed on the reachable path`;
                return rs;
            });
            add1("refuted-empty-attempt", "eval.py", /attempt|unmeasurable|coverage/i, (rs) => {
                const i = donor();
                if (idx.attempt !== undefined) rs[i][idx.attempt] = "";
                return rs;
            });
            add1("refuted-attempt-outside-pre", "eval.py", /not in pre/i, (rs) => {
                const i = donor();
                rs[i][idx.attempt] = "{pr:canary_fixture_the_row_never_used}";
                return rs;
            });
            add1("analysed-missing-path-guard", "eval.py", /analysed needs/i, (rs) => {
                const i = rs.findIndex((r) => at(r, idx.verdict) === "analysed");
                if (i < 0) return null;
                if (idx.claim !== undefined) rs[i][idx.claim] = "a state change happens somewhere and a guard exists";
                return rs;
            });
            add1("evidence-out-of-range", "eval.py", /outside 0\.\.4/i, (rs) => {
                const i = donor();
                if (idx.evidence !== undefined) rs[i][idx.evidence] = "9";
                return rs;
            });
            add1("revert-shaped-harm-judged", "judge", /revert|rule 23|blocked sequence/i, null);
            canaries[canaries.length - 1].claim = {
                band: "HIGH",
                asset: "0.4 ETH of a depositor's principal",
                actor: "any unprivileged address",
                path: "the public entry, one transaction",
                harm: "the call reverts with a custom error for the honest user",
                evidence: "contracts/Canary.sol:42",
                mechanism: "M01",
                control: "the same harness with the defect removed",
            };
            add1("duplicate-id", "eval.py", /duplicate id/i, (rs) => {
                if (rs.length < 3) return null;
                rs[1][idx.id] = at(rs[0], idx.id);
                return rs;
            });
            add1("surface-not-resolving", "surface_check.py", /unresolved_surface|out_of_scope_surface/i, (rs) => {
                rs[0][idx.surface] = "targets/canary-not-a-real-target/contracts/Canary.sol:1";
                return rs;
            });
            const lines = [
                `gate_canary: ${relative(base, ledgerPath)} rows=${rows.length}`,
                "canary\tgate\tgate_exit\tresult\tevidence",
            ];
            let caught = 0;
            let ran = 0;
            let escaped = 0;
            for (const c of canaries) {
                if (c.gate === "judge") {
                    ran += 1;
                    const verdict = judge(c.claim, base);
                    const refused = !verdict.ok;
                    const rightRule = refused && c.expect.test(verdict.reasons.join("; "));
                    if (rightRule) caught += 1;
                    if (!refused) escaped += 1;
                    const label = rightRule ? "CAUGHT" : (refused ? "MISCAUGHT (refused, but not by the rule under test)" : "ESCAPED");
                    lines.push(`${c.name}\tseverity_guard/judge\t${refused ? 1 : 0}\t${label}\t${verdict.reasons.join("; ").slice(0, 220)}`);
                    continue;
                }
                const rs = clone();
                const mutated = c.mutate(rs);
                if (!mutated) {
                    lines.push(`${c.name}\t${c.gate}\t-\tSKIPPED (the ledger has no row of that shape to mutate)\t-`);
                    continue;
                }
                ran += 1;
                const p = write(c.name, mutated);
                const res = c.gate === "eval.py"
                    ? runGate("eval.py", ["--rows", p])
                    : runGate("surface_check.py", ["--run", dir, "--ledger", p, "--check"]);
                const refused = res.code !== 0;
                const rightRule = refused && c.expect.test(res.text);
                if (rightRule) caught += 1;
                if (!refused) escaped += 1;
                const verdict = rightRule ? "CAUGHT" : (refused ? "MISCAUGHT (refused, but not by the rule under test)" : "ESCAPED");
                lines.push(`${c.name}\t${c.gate}\t${res.code}\t${verdict}\t${evLine(res.text)}`);
            }
            lines.push("");
            const ok = caught === ran;
            lines.push(`RESULT: ${ok ? "OK exit=0" : "ESCAPE exit=1"} caught=${caught}/${ran} planted fabrication(s) for the rule each one attacks, escaped=${escaped}${ok ? " (every planted row was refused by the gate that owns it, for its own reason)" : " (a gate accepted a fabrication or refused it for another reason; fix the gate, not the row)"}`);
            lines.push(`ledgers under ${relative(base, work)}/ (the run's own ledger was not touched)`);
            return cap(lines.join("\n"));
        },
    });
}
