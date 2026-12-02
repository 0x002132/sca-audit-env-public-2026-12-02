/**
 * dsh-team — the team surface of one blind audit run.
 *
 * The failure this replaces: a team whose coordination lives in model messages. A message turn is
 * the slowest and least durable channel available: it wakes an arm, costs a context, and leaves no
 * record a later reader can audit. This plugin puts the team state where the rest of the audit
 * already lives — files under the run directory:
 *
 *   <run>/BOARD.jsonl               append-only blackboard (cursor, thought, discovery, directive)
 *   <run>/TEAM/ARMS.jsonl           lane registration: agent, lane, owned files, status
 *   <run>/TEAM/<agent>.inbox.jsonl  directives queued for one arm, readable without a turn
 *
 * Five tools, one job each:
 *   team_register  an arm claims a lane; a file owned by two active arms is refused
 *   team_board     append/read the blackboard
 *   team_inbox     queue a directive for an arm, or read what is queued for you
 *   team_status    one line per arm: lane, owned, covered, cursor, unread
 *   team_dispatch  derive the next unit from COVERAGE.tsv + IN-SCOPE.txt + the board
 *
 * The dispatcher keeps the team honest: it never ranks by size, centrality or file order. It
 * reports which in-scope files carry no row and which mismatch id in TARGET-TYPE.md no row names,
 * and refuses a unit when every arm already owns one.
 */
import { readFileSync, writeFileSync, existsSync, mkdirSync, readdirSync, statSync, openSync, readSync, closeSync } from "node:fs";
import { join } from "node:path";
import z from "@deepseek-ai/schemastery";
import { defineTool } from "@deepseek-ai/dsh-tools";
import { subagentBriefing as thinkingBriefing, appendLine, atomicWrite, withLock, lockAcquire, lockRelease, listLocks } from "../dsh-thinking/index.js";

// Team owns the arm registry, so its briefing is thinking's briefing (vocabularies + the run facts
// the eyes own) plus the arm count from TEAM/ARMS.jsonl. No duplicated body (operator 2026-11-24, m02873).
export function subagentBriefing(root = process.env.DSH_AUDIT_ROOT ?? "/root/SMART_CONTRACT_AUDIT", run = "") {
    const base = thinkingBriefing(root, run);
    const p = join(root, "audits", run || "", "TEAM", "ARMS.jsonl");
    const arms = run && existsSync(p) ? readFileSync(p, "utf8").split("\n").filter((l) => l.trim()).length : 0;
    return `${base}\narms: ${arms}`;
}

export const name = "team";
export const inject = ["tools"];
export const Config = z.object({
    root: z.string().default("/root/SMART_CONTRACT_AUDIT"),
    run: z.string().default(""),
});

const MAX_TEXT = 24000;
const text = (v) => (typeof v === "string" ? v : JSON.stringify(v, null, 2));
const cap = (s) => {
    const v = text(s);
    return v.length > MAX_TEXT ? v.slice(0, MAX_TEXT) + "\n...[truncated]" : v;
};
const readText = (p) => {
    try {
        return existsSync(p) ? readFileSync(p, "utf8") : null;
    } catch {
        return null;
    }
};
const readJsonl = (p) =>
    (readText(p) ?? "")
        .split("\n")
        .filter(Boolean)
        .flatMap((l) => {
            try {
                return [JSON.parse(l)];
            } catch {
                return [];
            }
        });
const appendJsonl = (p, row) => {
    // O_APPEND, one write: two agents appending at the same moment keep both rows. The old
    // read-modify-write (`writeFileSync(prev + row)`) silently dropped one of them.
    appendLine(p, row);
};
const rows = (p) => {
    const s = readText(p);
    return s ? s.split("\n").filter(Boolean).map((l) => l.split("\t")) : [];
};
const norm = (v) => String(v ?? "").replace(/^\.\//, "").replace(/^targets\/[^/]+\//, "").replace(/[:#]L?\d+(-\d+)?$/, "");
const liveArms = (p) => {
    const live = new Map();
    for (const a of readJsonl(p)) {
        if (a.status === "closed") live.delete(a.agent);
        else live.set(a.agent, a);
    }
    return live;
};

export async function apply(ctxEnv, config) {
    const base = config?.root ?? "/root/SMART_CONTRACT_AUDIT";
    // A run lives under audits/. Resolving a bare slug to the workspace root wrote a stray
    // directory twice (measured 2026-11-23: BOARD.jsonl and LOOP.jsonl landed in
    // <root>/relay-oracle-20261123 while the run sits in audits/relay-oracle-20261123).
    const runDir = (run) => {
        const v = String(run ?? "");
        if (v.includes("audits/") || v.startsWith("/")) return join(base, v);
        const under = join(base, "audits", v);
        return existsSync(under) || !existsSync(join(base, v)) ? under : join(base, v);
    };
    const runNameOf = (run) => join(runDir(run)).split("/").filter(Boolean).pop() ?? "run";
    const out = { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] };
    const add = (tool) => ctxEnv.tools.register(defineTool(tool));

    add({
        name: "team_register",
        description:
            "Register an arm's lane and the in-scope files it owns for this run, or close the lane. Refuses a lane whose " +
            "files overlap another ACTIVE arm: two agents on one file is a coordination defect that later surfaces as a " +
            "duplicated row or a missed site. Writes <run>/TEAM/ARMS.jsonl.",
        parameters: {
            run: { type: "string", required: true, description: "Run directory under audits/." },
            agent: { type: "string", required: true, description: "Arm name, e.g. relay-3, arm-state." },
            lane: { type: "string", description: "Lane name, e.g. settlement, indexer, periphery." },
            files: { type: "string", description: "Comma or newline separated in-scope files (or prefixes) the arm owns." },
            mode: {
                type: "string",
                description:
                    "The epistemic instrument this arm hunts with: execution | differential | invariant | window | history | capability | quote. " +
                    "Two live arms may not share a mode — identical thinking finds identical holes, and a run of six execution arms is one arm run six times.",
            },
            cursor: { type: "string", description: "Where the arm currently is, file:start-end." },
            status: { type: "string", description: "active (default) | closed" },
        },
        output: out,
        async execute(args) {
            const p = join(runDir(args?.run), "TEAM", "ARMS.jsonl");
            const agent = String(args?.agent ?? "");
            const status = String(args?.status ?? "active");
            const mode = String(args?.mode ?? "").trim().toLowerCase();
            const MODES = ["execution", "differential", "invariant", "window", "history", "capability", "quote"];
            const files = String(args?.files ?? "")
                .split(/[\n,]/)
                .map((s) => norm(s.trim()))
                .filter(Boolean);
            const runName = runNameOf(args?.run);
            const lock = await lockAcquire(`team.registry.${runName}`, { root: base, agent });
            if (!lock.ok) return lock.out;
            try {
            if (status !== "closed") {
                if (!MODES.includes(mode)) {
                    return (
                        "team_register: REFUSED exit=2 — mode must be one of " +
                        MODES.join(" | ") +
                        " (got " +
                        JSON.stringify(mode) +
                        "). The mode is the arm's instrument, not a label: each one produces a different artefact, so a run of arms in one mode " +
                        "is the same audit repeated."
                    );
                }
                for (const [other, r] of liveArms(p)) {
                    if (other === agent) continue;
                    if ((r.mode ?? "") === mode) {
                        return (
                            "team_register: REFUSED exit=2 — " +
                            agent +
                            " would hunt in mode=" +
                            mode +
                            ", already held by " +
                            other +
                            " (lane=" +
                            (r.lane ?? "-") +
                            "). Two arms in one mode produce the same negatives from the same reasoning; give this arm a different instrument " +
                            "(differential | invariant | window | history | capability | quote)."
                        );
                    }
                }
                for (const [other, r] of liveArms(p)) {
                    if (other === agent) continue;
                    for (const f of r.files ?? []) {
                        for (const m of files) {
                            if (norm(f).startsWith(m) || m.startsWith(norm(f))) {
                                return (
                                    "team_register: REFUSED exit=2 — " +
                                    agent +
                                    " claims " +
                                    m +
                                    ", already owned by " +
                                    other +
                                    " (lane=" +
                                    (r.lane ?? "-") +
                                    "). Two active arms on one file is a coordination defect; narrow the claim or close the other lane first."
                                );
                            }
                        }
                    }
                }
            }
            appendJsonl(p, { ts: new Date().toISOString(), agent, lane: args?.lane ?? null, mode: mode || null, files, cursor: args?.cursor ?? null, status });
            const liveNow = [...liveArms(p).values()];
            const modes = [...new Set(liveNow.map((r) => r.mode).filter(Boolean))];
            return (
                "team_register: " +
                agent +
                " " +
                status +
                " lane=" +
                (args?.lane ?? "-") +
                " mode=" +
                (mode || "-") +
                " files=" +
                files.length +
                " live_arms=" +
                liveArms(p).size +
                " live_modes=" +
                (modes.join(",") || "-")
            );
            } finally {
                lockRelease(lock.lockPath);
            }
        },
    });

    add({
        name: "team_board",
        description:
            "The run's shared blackboard: append a live cursor, one thought, a measured discovery or a Lead directive, or " +
            "read the tail. Append-only JSONL at <run>/BOARD.jsonl, so an arm sees another arm's position without a message " +
            "turn and a later reader can audit who knew what, when.",
        parameters: {
            run: { type: "string", required: true, description: "Run directory under audits/." },
            action: { type: "string", required: true, description: "read | append" },
            agent: { type: "string", description: "Who writes: lead, relay-3, arm-a, ..." },
            cursor: { type: "string", description: "file:start-end the writer is at." },
            thought: { type: "string", description: "One sentence of live status." },
            discovery: { type: "string", description: "A measured fact with file:line, if any." },
            directive: { type: "string", description: "Redirect an agent's next step." },
            limit: { type: "number", description: "read: trailing entries (default 15)." },
        },
        output: out,
        async execute(args) {
            const p = join(runDir(args?.run), "BOARD.jsonl");
            if (String(args?.action) === "append") {
                appendJsonl(p, {
                    ts: new Date().toISOString(),
                    agent: args?.agent ?? "unknown",
                    cursor: args?.cursor ?? null,
                    thought: args?.thought ?? null,
                    discovery: args?.discovery ?? null,
                    directive: args?.directive ?? null,
                });
                return "team_board: appended (" + readJsonl(p).length + " entries) " + p;
            }
            const all = readJsonl(p);
            const tail = all.slice(-Math.max(1, Math.min(50, Number(args?.limit ?? 15))));
            const lines = ["team_board: " + all.length + " entries, showing last " + tail.length];
            for (const e of tail) {
                lines.push(
                    e.agent +
                        " @ " +
                        (e.cursor ?? "-") +
                        " :: " +
                        (e.thought ?? "-") +
                        (e.discovery ? " :: DISC " + e.discovery : "") +
                        (e.directive ? " :: DIRECTIVE " + e.directive : ""),
                );
            }
            return cap(lines.join("\n"));
        },
    });

    add({
        name: "team_inbox",
        description:
            "Queue a directive for one arm, or read what is queued for you. The queue is a file " +
            "(<run>/TEAM/<agent>.inbox.jsonl): the arm reads it at its next turn boundary instead of the Lead spending a " +
            "message to steer it, and an unread count is visible from team_status.",
        parameters: {
            run: { type: "string", required: true, description: "Run directory under audits/." },
            agent: { type: "string", required: true, description: "Recipient arm." },
            action: { type: "string", required: true, description: "add | read | clear" },
            from: { type: "string", description: "Sender, default lead." },
            message: { type: "string", description: "The directive text (add)." },
            limit: { type: "number", description: "read: trailing entries (default 10)." },
        },
        output: out,
        async execute(args) {
            const p = join(runDir(args?.run), "TEAM", String(args?.agent ?? "arm") + ".inbox.jsonl");
            const action = String(args?.action ?? "read");
            if (action === "add") {
                appendJsonl(p, { ts: new Date().toISOString(), from: args?.from ?? "lead", message: String(args?.message ?? ""), read: false });
                return "team_inbox: queued for " + args?.agent + " (" + readJsonl(p).filter((r) => !r.read).length + " unread)";
            }
            if (action === "clear") {
                // read-modify-write over one agent's inbox: two clears (or a clear racing a lead's add)
                // lose an entry, so the whole step holds the inbox lock and rewrites by rename.
                const held = await withLock(`inbox.${runNameOf(args?.run)}.${args?.agent}`, { root: base, waitMs: 6000 }, async () => {
                    const all = readJsonl(p).map((r) => ({ ...r, read: true }));
                    atomicWrite(p, all.map((r) => JSON.stringify(r)).join("\n") + (all.length ? "\n" : ""));
                    return all.length;
                });
                if (held && held.locked) return held.out;
                return "team_inbox: cleared " + held + " entries for " + args?.agent;
            }
            const all = readJsonl(p);
            const tail = all.slice(-Math.max(1, Math.min(50, Number(args?.limit ?? 10))));
            return cap(
                [
                    "team_inbox: " + args?.agent + " " + all.length + " entries, " + all.filter((r) => !r.read).length + " unread",
                    ...tail.map((e) => (e.read ? "[read] " : "[NEW] ") + e.from + ": " + e.message),
                ].join("\n"),
            );
        },
    });

    add({
        name: "team_status",
        description:
            "One line per registered arm: lane, files owned, files that carry a ledger row, last blackboard cursor, unread " +
            "directives. Reads files only — no message turn, no live process.",
        parameters: {
            run: { type: "string", required: true, description: "Run directory under audits/." },
        },
        output: out,
        async execute(args) {
            const dir = runDir(args?.run);
            const cover = rows(join(dir, "COVERAGE.tsv")).slice(1);
            const cited = cover.map((r) => norm(r[1]));
            const lastCursor = new Map();
            for (const e of readJsonl(join(dir, "BOARD.jsonl"))) if (e.agent && e.cursor) lastCursor.set(e.agent, e.cursor);
            const live = liveArms(join(dir, "TEAM", "ARMS.jsonl"));
            if (!live.size) return "team_status: no registered arm in " + dir + "/TEAM/ARMS.jsonl (register a lane before dispatching a unit)";
            const unreadOf = (a) => { try { return readJsonl(dir + "/TEAM/" + a + ".inbox.jsonl").filter((e) => e && e.message).length; } catch { return 0; } };
      const lines = ["team_status: " + (live.size + 1) + " member(s) = 1 lead (this agent) + " + live.size + " arm(s), " + cover.length + " ledger row(s)"];
      if (!live.has("lead")) lines.push("lead role=main-agent lane=all covered=" + cover.length + " unread=" + unreadOf("lead"));
            for (const [agent, a] of live) {
                const owned = (a.files ?? []).map(norm).filter(Boolean);
                const onFiles = cited.filter((m) => owned.some((f) => m.startsWith(f) || f.startsWith(m)));
                const unread = readJsonl(join(dir, "TEAM", agent + ".inbox.jsonl")).filter((r) => !r.read).length;
                lines.push(
                    agent +
                        " lane=" +
                        (a.lane ?? "-") +
                        " owned=" +
                        owned.length +
                        " covered=" +
                        onFiles.length +
                        " cursor=" +
                        (lastCursor.get(agent) ?? a.cursor ?? "-") +
                        " unread=" +
                        unread,
                );
            }
            return cap(lines.join("\n"));
        },
    });

    add({
        name: "team_dispatch",
        description:
            "Derive the next unit for an idle arm from the run's own artefacts: in-scope files with no ledger row, mismatch " +
            "ids in TARGET-TYPE.md that no row names, and which arm already owns what. Refuses when every active arm owns a " +
            "unit, or when no lane is registered. Ranks by absence of a row, never by size or centrality — that ranking is " +
            "the default audit direction this workspace refuses.",
        parameters: {
            run: { type: "string", required: true, description: "Run directory under audits/." },
            agent: { type: "string", description: "Ask for one arm specifically." },
            limit: { type: "number", description: "How many uncovered files to print (default 8)." },
        },
        output: out,
        async execute(args) {
            const dir = runDir(args?.run);
            const inScope = (readText(join(dir, "IN-SCOPE.txt")) ?? "")
                .split("\n")
                .map((s) => norm(s.trim()))
                .filter(Boolean);
            if (!inScope.length) return "team_dispatch: REFUSED exit=2 — " + dir + "/IN-SCOPE.txt is missing or empty; a unit cannot be derived without the scope list";
            const cover = rows(join(dir, "COVERAGE.tsv")).slice(1);
            const cited = new Set(cover.map((r) => norm(r[1])));
            const uncovered = inScope.filter((f) => !cited.has(f));
            const live = liveArms(join(dir, "TEAM", "ARMS.jsonl"));
            const named = new Set();
            for (const r of cover) {
                const blob = r.join(" ");
                for (const m of blob.match(/M\d+/g) ?? []) named.add(m);
                for (const l of blob.match(/L[1-4]\b/g) ?? []) named.add(l);
            }
            const mismatch = (readText(join(dir, "TARGET-TYPE.md")) ?? "").match(/^\|\s*(M\d+)\b/gm) ?? [];
            const unnamed = [...new Set(mismatch.map((s) => s.replace(/[|\s]/g, "")))].filter((m) => !named.has(m));
            const busy = new Set(readJsonl(join(dir, "BOARD.jsonl")).slice(-12).map((e) => e.agent).filter(Boolean));
            const idle = [...live.keys()].filter((a) => !busy.has(a) && (!args?.agent || a === args.agent));
            const lines = [
                "team_dispatch: " + dir,
                "in_scope=" + inScope.length + " cited=" + cited.size + " uncovered=" + uncovered.length + " arms=" + live.size + " idle=" + idle.length,
                "mismatch_ids_without_a_row=" + (unnamed.length ? unnamed.join(",") : "none") + " rows=" + cover.length,
            ];
            if (!live.size) lines.push("REFUSED exit=2 — no registered arm; call team_register first so ownership is a fact");
            else if (!idle.length) lines.push("REFUSED exit=2 — every active arm owns a unit right now; a new lane is the work, not a new row on an owned file");
            else if (!uncovered.length && !unnamed.length)
                lines.push("REFUSED exit=2 — every in-scope file carries a row and every mismatch id is named; the next unit is a residue test on an existing row, not a new file");
            else {
                const n = Math.max(1, Math.min(30, Number(args?.limit ?? 8)));
                const pick = idle[0];
                const own = (live.get(pick)?.files ?? []).map(norm);
                const mine = uncovered.filter((f) => !own.length || own.some((o) => f.startsWith(o)));
                lines.push("dispatch: agent=" + pick + " lane=" + (live.get(pick)?.lane ?? "-") + " unit=file:" + (mine[0] ?? uncovered[0]));
                lines.push("uncovered_sample=" + (mine.length ? mine : uncovered).slice(0, n).join(","));
                lines.push(unnamed.length ? "layer_hint=name one of " + unnamed.join(",") + " in the row" : "layer_hint=cite the mismatch row or an L1-L4 layer in the row");
            }
            return cap(lines.join("\n"));
        },
    });

    /* The claim face: every shared write is ordered by an exclusive lock file, so two agents (and the
       Lead) never write one artefact at the same moment. A compound step — check-then-append on the arm
       registry, clear-an-inbox — holds the lock across both halves. `conflicts` is the witness: a torn
       JSONL tail, the same row id carrying two different claims across lane ledgers, or a live lock. */
    add({
        name: "team_claim",
        description:
            "Order a shared write. acquire|release a named lock (<root>/.state/locks/<key>.lock, pid+agent+ttl), " +
            "status every lock, sweep stale ones, or run action=conflicts: torn JSONL tails, one row id with two " +
            "different claims across lane ledgers, and live locks. A refused acquire means the write is queued " +
            "behind another agent, never forced.",
        parameters: {
            run: { type: "string", description: "Run directory under audits/ (scopes conflicts; optional for status)." },
            action: { type: "string", required: true, description: "acquire | release | status | sweep | conflicts" },
            key: { type: "string", description: "Lock name, e.g. team.registry.<run>, coverage.merge.<run>, why.-close.<run>." },
            agent: { type: "string", description: "Who claims it (default: DSH_AGENT_ID)." },
            ttl_ms: { type: "number", description: "Stale after this many ms (default 120000)." },
            wait_ms: { type: "number", description: "How long acquire waits behind a live holder (default 8000)." },
            limit: { type: "number", description: "Max conflicts printed (default 20)." },
        },
        output: out,
        async execute(args) {
            const action = String(args?.action ?? "status");
            const key = String(args?.key ?? "").trim();
            if (action === "acquire") {
                if (!key) return "team_claim: REFUSED exit=2 - key is required (name the artefact being written)";
                const held = await lockAcquire(key, { root: base, agent: args?.agent, ttl: args?.ttl_ms, waitMs: args?.wait_ms });
                if (!held.ok) return held.out;
                return `team_claim: ACQUIRED ${key} by ${held.agent} pid=${process.pid} - release it when the write is done (team_claim action=release key=${key})`;
            }
            if (action === "release") {
                if (!key) return "team_claim: REFUSED exit=2 - key is required";
                const p = join(base, ".state", "locks", `${key.replace(/[^A-Za-z0-9_.-]/g, "_")}.lock`);
                if (!existsSync(p)) return `team_claim: ${key} was not locked`;
                let body = null;
                try {
                    body = JSON.parse(readFileSync(p, "utf8"));
                } catch {}
                const mine = body?.pid === process.pid || (args?.agent && body?.agent === args.agent);
                if (!mine && !body) return `team_claim: REFUSED exit=2 - ${key} holds an unreadable lock body; owner unknown`;
                if (!mine) {
                    return `team_claim: REFUSED exit=2 - ${key} is held by ${body?.agent ?? "?"} pid=${body?.pid ?? "?"}; only its owner (or action=sweep once it is stale) may release it`;
                }
                lockRelease(p);
                return `team_claim: RELEASED ${key}`;
            }
            if (action === "sweep" || action === "status") {
                const locks = listLocks(base);
                const stale = locks.filter((l) => l.stale);
                if (action === "sweep") for (const l of stale) lockRelease(l.path);
                const lines = [
                    `team_claim: locks=${locks.length} live=${locks.length - stale.length} stale=${stale.length}`,
                    ...locks.map(
                        (l) =>
                            `  ${l.key} holder=${l.agent ?? "?"} pid=${l.pid ?? "?"} age=${Math.round(Number(l.age_ms ?? 0) / 1000)}s${l.stale ? " STALE" : ""}${l.pid_alive === false ? " PID-GONE" : ""}`,
                    ),
                ];
                if (action === "sweep") lines.push(`swept: ${stale.length} stale lock(s) removed`);
                return cap(lines.join("\n"));
            }
            if (action !== "conflicts") return `team_claim: REFUSED exit=2 - unknown action ${JSON.stringify(action)} (acquire | release | status | sweep | conflicts)`;
            const dir = args?.run ? runDir(args.run) : "";
            const limit = Math.max(1, Math.min(50, Number(args?.limit ?? 20)));
            const found = [];
            const locks = listLocks(base).filter((l) => !l.stale);
            for (const l of locks) found.push({ kind: "live-lock", where: l.key, detail: `held by ${l.agent ?? "?"} pid=${l.pid ?? "?"} age=${Math.round(Number(l.age_ms ?? 0) / 1000)}s` });
            const jsonls = [];
            const walk = (d, depth = 0) => {
                if (!d || !existsSync(d) || depth > 2) return;
                for (const e of readdirSync(d, { withFileTypes: true })) {
                    const p = join(d, e.name);
                    if (e.isDirectory()) walk(p, depth + 1);
                    else if (e.name.endsWith(".jsonl")) jsonls.push(p);
                }
            };
            walk(dir);
            for (const p of jsonls) {
                const st = statSync(p);
                if (!st.size) continue;
                const fd = openSync(p, "r");
                const last = Buffer.alloc(1);
                readSync(fd, last, 0, 1, st.size - 1);
                closeSync(fd);
                if (last[0] !== 0x0a) found.push({ kind: "torn-JSONL", where: p.replace(base + "/", ""), detail: "last line has no newline: an append was interrupted mid-write" });
            }
            const lanes = existsSync(dir) ? readdirSync(dir).filter((f) => /^COVERAGE.*\.tsv$/.test(f)) : [];
            const claims = new Map();
            for (const f of lanes) {
                const table = rows(join(dir, f));
                if (!table.length) continue;
                const head = table[0].map((h) => String(h).trim().toLowerCase());
                const idCol = head.indexOf("id");
                const claimCol = head.indexOf("claim");
                for (const r of table.slice(1)) {
                    const id = r[idCol >= 0 ? idCol : 0];
                    if (!id) continue;
                    const claim = claimCol >= 0 ? String(r[claimCol] ?? "").trim() : "";
                    const prev = claims.get(id);
                    if (prev && prev.claim && claim && prev.claim !== claim) found.push({ kind: "duplicate-id", where: `${id} in ${prev.file} and ${f}`, detail: "same id, two different claims: two writers edited one row" });
                    else if (!prev) claims.set(id, { file: f, claim });
                }
            }
            const lines = [`team_claim: conflicts run=${args?.run ?? "-"} found=${found.length} live_locks=${locks.length} jsonl_scanned=${jsonls.length} lane_ledgers=${lanes.length}`];
            for (const f of found.slice(0, limit)) lines.push(`  ${f.kind} ${f.where} :: ${f.detail}`);
            lines.push(found.length ? "COLLISION exit=1 - the write is not ordered; take the lock (team_claim action=acquire) before the artefact, and merge lane ledgers with the merge tool instead of editing COVERAGE.tsv" : "OK exit=0 - no torn append, no duplicate-id divergence, no live lock");
            return cap(lines.join("\n"));
        },
    });

    /* Live context injection — the half of the operator's blueprint that removes the wait.
       A message turn is the slowest channel; the board is a file, so every agent's next model
       call carries the tail of it and an arm sees a peer's discovery one step later without any
       message. The injection is appended as a trailing user message, which keeps the cached
       prefix intact (agent/pre-step may spread { ...decision, messages }). It is inert unless
       config.run names the active run, and it appends only when the board actually grew. */
    if (typeof ctxEnv.on === "function" && config?.run) {
        const dir = join(base, String(config.run));
        const inboxDir = join(dir, "TEAM");
        const boardPath = join(dir, "BOARD.jsonl");
        let seen = -1;
        ctxEnv.on("agent/pre-step", async (decision, next) => {
            try {
                if (!decision || !Array.isArray(decision.messages)) return next();
                const entries = readJsonl(boardPath);
                if (entries.length === 0 || entries.length === seen) return next();
                seen = entries.length;
                const last = decision.messages[decision.messages.length - 1];
                const lastText = typeof last?.content === "string" ? last.content : "";
                if (lastText.includes("LIVE TEAM BOARD")) return next();
                const directives = [];
                try {
                    for (const f of readdirSync(inboxDir)) {
                        if (!f.endsWith(".inbox.jsonl")) continue;
                        for (const r of readJsonl(join(inboxDir, f)).filter((x) => !x.read)) {
                            directives.push(`${f.replace(".inbox.jsonl", "")}: ${r.message}`);
                        }
                    }
                } catch { /* no TEAM dir yet */ }
                const body = [
                    "LIVE TEAM BOARD (file-backed, no waiting; you are one of several arms)",
                    ...entries.slice(-6).map((e) => `${e.agent} @ ${e.cursor ?? "-"} :: ${e.thought ?? "-"}${e.discovery ? ` :: DISC ${e.discovery}` : ""}${e.directive ? ` :: DIRECTIVE ${e.directive}` : ""}`),
                    ...(directives.length ? [`unread directives: ${directives.slice(-5).join(" | ")}`] : []),
                    "Publish your own cursor/thought/discovery with team_board so the next agent sees it without a message turn.",
                ].join("\n").slice(0, 1400);
                const messages = [...decision.messages, { role: "user", content: [{ type: "text", text: body }] }];
                return { ...decision, messages };
            } catch {
                return next();
            }
        });
    }

    /* Provider guard. A spawn whose provider names something the host does not register fails
       every later tool call of that child with `no adapter registered for provider "X"`, which
       reads as a broken environment and costs a full arm. The registered set is read from the
       live profile provider map, so a rename in the profile cannot drift from this check. */
    if (typeof ctxEnv.on === "function") {
        const patch = join(process.env.DSH_HOME ?? "/root/.dsh", "profiles", "web", "cordis.patch.yml");
        const registeredProviders = () => {
            const out = new Set(["spawn", "inherit", "session-default"]);
            try {
                const lines = readFileSync(patch, "utf8").split("\n");
                const start = lines.findIndex((l) => l.trim() === "providers:");
                if (start >= 0) {
                    for (const line of lines.slice(start + 1)) {
                        if (!line.trim()) continue;
                        const m = /^ {6}([a-z0-9][a-z0-9._-]*):\s*$/.exec(line);
                        if (m) { out.add(m[1]); continue; }
                        if (line.search(/\S/) <= 4) break;
                    }
                }
            } catch { /* unreadable profile: the refusal below still names the real route */ }
            out.delete("providers");
            return out;
        };
        ctxEnv.on("tools/pre-execute", async (exec, next) => {
            if (!/^(subagent|subagent_fork|spawn_teammate)$/.test(String(exec?.name ?? ""))) return next();
            let args = exec?.arguments;
            if (typeof args === "string") { try { args = JSON.parse(args); } catch { return next(); } }
            const asked = args?.llmProvider ?? args?.provider;
            if (!asked) return next();
            const allowed = registeredProviders();
            if (allowed.has(String(asked))) return next();
            return {
                kind: "deny",
                reason: `provider "${asked}" is not registered in this host (registered: ${[...allowed].sort().join(", ") || "none"}). A spawn on an unregistered provider fails every later call with 'no adapter registered', so it is refused here: use provider token-harbor with model deepseek-v4.1-flash-1017 or mimo-v2.6-pro, or omit the field to inherit the session route.`,
            };
        });
    }
}
