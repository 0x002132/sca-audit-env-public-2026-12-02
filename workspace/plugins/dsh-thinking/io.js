/**
 * Shared-write primitives — no imports, so every plugin may depend on this file without a cycle.
 *
 * A run is written by the Lead and every arm at the same time. Three shapes break under that:
 *   - `writeFileSync(readText(p) + row)`: the second writer's read is stale, so his row overwrites
 *     the first one (measured: 40 concurrent appends kept 1 row).
 *   - `writeFileSync(p, whole)`: truncate-then-write, so a reader in the gap parses half a ledger.
 *   - check-then-write without exclusion: two arms both pass the overlap check, both append.
 * The three fixes: one O_APPEND write per line, temp-file + rename for a whole file, and an exclusive
 * lock file (`openSync(path, "wx")`, pid + agent + ttl, stale takeover by a dead pid) around a
 * compound step. `listLocks` is the reader, so "who holds what" is a fact instead of a guess.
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
import { join } from "node:path";

const rootOf = (root) => root ?? process.env.DSH_AUDIT_ROOT ?? "/root/SMART_CONTRACT_AUDIT";
const lockDirOf = (root) => join(rootOf(root), ".state", "locks");
const pidAlive = (pid) => {
    try {
        process.kill(pid, 0);
        return true;
    } catch {
        return false;
    }
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export function atomicWrite(path, content) {
    mkdirSync(join(path, ".."), { recursive: true });
    const tmp = `${path}.tmp.${process.pid}.${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
    writeFileSync(tmp, content);
    renameSync(tmp, path);
    return path;
}

export function appendLine(path, row, opts = {}) {
    const maxBytes = Number(opts.maxBytes ?? 7000);
    const line = typeof row === "string" ? row : JSON.stringify(row);
    if (line.length > maxBytes) throw new Error(`appendLine: row is ${line.length}B > ${maxBytes}B; one append must stay one write`);
    mkdirSync(join(path, ".."), { recursive: true });
    // heal an interrupted previous append so two JSONL rows never fuse into one invalid line
    if (existsSync(path) && statSync(path).size > 0) {
        const fd = openSync(path, "r");
        try {
            const last = Buffer.alloc(1);
            readSync(fd, last, 0, 1, statSync(path).size - 1);
            if (last[0] !== 0x0a) appendFileSync(path, "\n");
        } finally {
            closeSync(fd);
        }
    }
    appendFileSync(path, `${line}\n`);
    return path;
}

export function listLocks(root) {
    const dir = lockDirOf(root);
    if (!existsSync(dir)) return [];
    return readdirSync(dir)
        .filter((f) => f.endsWith(".lock"))
        .map((f) => {
            const path = join(dir, f);
            let body = null;
            try {
                body = JSON.parse(readFileSync(path, "utf8"));
            } catch {
                body = null;
            }
            const age = body?.ts ? Date.now() - Date.parse(body.ts) : Infinity;
            const alive = body?.pid ? pidAlive(body.pid) : false;
            return { key: f.replace(/\.lock$/, ""), path, ...(body ?? {}), age_ms: age, pid_alive: alive, stale: !alive || age > (body?.ttl ?? 120_000) };
        });
}

export async function lockAcquire(key, opts = {}) {
    const dir = lockDirOf(opts.root);
    mkdirSync(dir, { recursive: true });
    const lockPath = join(dir, `${String(key).replace(/[^A-Za-z0-9_.-]/g, "_")}.lock`);
    const agent = opts.agent ?? process.env.DSH_AGENT_ID ?? "unknown";
    const ttl = Number(opts.ttl ?? 120_000);
    const waitMs = Number(opts.waitMs ?? 8000);
    const started = Date.now();
    for (;;) {
        try {
            const fd = openSync(lockPath, "wx");
            writeSync(fd, JSON.stringify({ key: String(key), agent, pid: process.pid, ts: new Date().toISOString(), ttl }));
            closeSync(fd);
            return { ok: true, lockPath, key: String(key), agent };
        } catch (e) {
            if (e?.code !== "EEXIST") throw e;
            let cur = null;
            try {
                cur = JSON.parse(readFileSync(lockPath, "utf8"));
            } catch {
                cur = null;
            }
            const age = cur?.ts ? Date.now() - Date.parse(cur.ts) : Infinity;
            const alive = cur?.pid ? pidAlive(cur.pid) : false;
            if (!alive || age > (cur?.ttl ?? ttl)) {
                try {
                    unlinkSync(lockPath);
                } catch {}
                continue;
            }
            if (Date.now() - started > waitMs) {
                return {
                    ok: false,
                    holder: cur,
                    out: `LOCKED exit=2 — "${key}" is held by ${cur?.agent ?? "?"} (pid ${cur?.pid ?? "?"}) for ${Math.round(age / 1000)}s; the write is ordered behind it, never forced. team_claim action=status lists every lock.`,
                };
            }
            await sleep(25);
        }
    }
}

export function lockRelease(lockPath) {
    try {
        const cur = JSON.parse(readFileSync(lockPath, "utf8"));
        if (cur?.pid === process.pid) unlinkSync(lockPath);
    } catch {}
}

export async function withLock(key, opts, fn) {
    const held = await lockAcquire(key, opts);
    if (!held.ok) return { locked: true, holder: held.holder, out: held.out };
    try {
        return await fn({ agent: held.agent, lockPath: held.lockPath });
    } finally {
        lockRelease(held.lockPath);
    }
}
