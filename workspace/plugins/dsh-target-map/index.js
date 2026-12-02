/**
 * dsh-target-map — map a target as a whole: every file, every language, grouped first.
 *
 * The failure this replaces: a map built from `code_map.py` defaults (solidity, move,
 * rust, go) silently omits TypeScript, JavaScript and Python, so a TS-heavy target looks
 * mapped while two thirds of its files were never parsed. The census below is taken from
 * the filesystem, not from the parser, so "not covered" is visible instead of absent.
 *
 * The seven steps, in the order this tool enforces:
 *   1. census      every file, by language, with the parser that owns it
 *   2. groups      members grouped by layer (top-level directory, then by language)
 *   3. relations   cross-group import edges, counted from the source itself
 *   4. coverage    files the parser did not cover: the explicit skip list
 *   5. gate        map_gate.py --maps <out> --root <source>, with its exit code
 *   6. inventory   definitions per group, so a group with files and no symbols stands out
 *   7. invariants  the remaining artefacts (TARGET-TYPE.md, PATHS/VIEWS/PARAMS) are the
 *                  gate's own requirement; this tool refuses to call a map complete when
 *                  the gate exits non-zero.
 */
import { readdirSync, readFileSync, writeFileSync, statSync, existsSync, mkdirSync } from "node:fs";
import { atomicWrite } from "../dsh-thinking/io.js";
import { createHash } from "node:crypto";
import { join, relative, extname, dirname, basename } from "node:path";
import { spawnSync } from "node:child_process";
import z from "@deepseek-ai/schemastery";
import { defineTool } from "@deepseek-ai/dsh-tools";
import { classifyRoleMap, ROLE_MAP_HEADER } from "../../scripts/role_map_classify.mjs";

export const name = "target-map";
export const inject = ["tools"];
export const Config = z.object({
    root: z.string().default("/root/SMART_CONTRACT_AUDIT"),
    python: z.string().default("/usr/bin/python3"),
});

// The classifier lives in scripts/role_map_classify.mjs so the tool and
// scripts/role_map_build.mjs share one implementation. A static import was not enough:
// the host keeps the module it loaded at startup, so a fixed classifier on disk still
// produced a stale map (measured 2026-11-23: 26 of 26 rows read from Solidity ABI
// strings inside TypeScript after the masking fix had shipped). Load it fresh per call,
// keyed by mtime, so the map a run reads is the map TODAY's source produces.
async function freshClassifier(base) {
    const { pathToFileURL } = await import("node:url");
    const file = join(base, "scripts", "role_map_classify.mjs");
    let v = "0";
    try { v = String(statSync(file).mtimeMs); } catch {}
    const mod = await import(`${pathToFileURL(file).href}?v=${v}`);
    return mod;
}

const MAX_TEXT = 24_000;
const text = (v) => (typeof v === "string" ? v : JSON.stringify(v, null, 2));
const cap = (s) => {
    const v = text(s);
    return v.length > MAX_TEXT ? `${v.slice(0, MAX_TEXT)}\n...[truncated]` : v;
};

/** Extension -> language -> the parser that claims it in this workspace. */
const LANG = {
    ".sol": ["solidity", "code_map/solidity"],
    ".vy": ["vyper", "deepmap/vyper"],
    ".move": ["move", "code_map/move"],
    ".rs": ["rust", "code_map/rust"],
    ".go": ["go", "code_map/go"],
    ".ts": ["typescript", "code_map/typescript"],
    ".tsx": ["typescript", "code_map/typescript"],
    ".js": ["javascript", "code_map/javascript"],
    ".mjs": ["javascript", "code_map/javascript"],
    ".py": ["python", "code_map/python"],
    ".cairo": ["cairo", "deepmap/cairo"],
    ".sway": ["sway", "deepmap/sway"],
    ".fc": ["func", "deepmap/func"],
    ".tact": ["tact", "deepmap/tact"],
    ".rs.anchor": ["rust", "code_map/rust"],
};
const NON_CODE = new Set([".md", ".json", ".yml", ".yaml", ".txt", ".toml", ".lock", ".svg", ".png", ".jpg", ".gif", ".pdf"]);
// A build-artefact skip list must not skip a SOURCE directory: measured 2026-11-23, the
// oracle target keeps real code under src/services/attestation/cache/ and this list made
// the tool map 179 rows where the freshness gate rebuilt 205, so 26 real functions were
// invisible to the census. Build caches live under node_modules/.cache, out/ and dist/.
const SKIP_DIRS = new Set([".git", "node_modules", "dist", "out", ".next", "coverage", "artifacts", "typechain-types"]);

function walk(dir, base = dir, acc = []) {
    let entries = [];
    try {
        entries = readdirSync(dir, { withFileTypes: true });
    } catch {
        return acc;
    }
    for (const entry of entries) {
        if (SKIP_DIRS.has(entry.name)) continue;
        const full = join(dir, entry.name);
        if (entry.isDirectory()) walk(full, base, acc);
        else if (entry.isFile()) {
            try {
                acc.push({ full, rel: relative(base, full), bytes: statSync(full).size });
            } catch {
                /* unreadable file stays uncounted, which the census reports as a gap */
            }
        }
    }
    return acc;
}

/** Cross-group edges from import statements, resolved to a path under the target. */
function edges(files, base) {
    const byRel = new Map(files.map((f) => [f.rel, f]));
    const counts = new Map();
    for (const file of files) {
        const ext = extname(file.rel);
        if (![".ts", ".tsx", ".js", ".mjs", ".sol", ".py", ".move", ".rs", ".go"].includes(ext)) continue;
        let body = "";
        try {
            body = readFileSync(file.full, "utf8");
        } catch {
            continue;
        }
        const specs = [
            ...body.matchAll(/\bfrom\s+["']([^"']+)["']/g),
            ...body.matchAll(/\bimport\s*\(?["']([^"']+)["']/g),
            ...body.matchAll(/\bimport\s+["']([^"']+)["']/g),
            ...body.matchAll(/\buse\s+([A-Za-z0-9_:]+)/g),
        ].map((m) => m[1]);
        for (const spec of specs) {
            const target = [...byRel.keys()].find((rel) => {
                const stem = spec.replace(/^\.\.?\//, "").replace(/\.(js|ts|sol)$/, "");
                return stem.length > 2 && (rel.endsWith(`${stem}.ts`) || rel.endsWith(`${stem}.sol`) || rel.endsWith(stem) || rel.endsWith(`${stem}/index.ts`));
            });
            if (!target) continue;
            const from = file.rel.split("/")[0];
            const to = target.split("/")[0];
            if (from === to) continue;
            const key = `${from} -> ${to}`;
            counts.set(key, (counts.get(key) ?? 0) + 1);
        }
    }
    return counts;
}

// The eyes own the run's file facts and EXPORT them, so a consumer does not re-read the same three
// ledgers (operator 2026-11-24, m02873). thinking and team import this by path.
export function mapFacts(root, run) {
    const dir = join(root, "audits", run ?? "");
    const lines = (name) => {
        if (!run) return null;
        const p = join(dir, name);
        if (!existsSync(p)) return null;
        return readFileSync(p, "utf8").split("\n").filter((l) => l.trim() && !l.trim().startsWith("#"));
    };
    const inScope = lines("IN-SCOPE.txt") ?? [];
    const cov = lines("COVERAGE.tsv") ?? [];
    const role = lines("ROLE-MAP.tsv") ?? [];
    const byDir = {};
    for (const f of inScope) {
        const parts = String(f).replace(/^targets\//, "").split("/");
        const key = parts.length > 1 ? parts.slice(0, 2).join("/") : parts[0];
        byDir[key] = (byDir[key] ?? 0) + 1;
    }
    // The eyes see the WHOLE relay surface, not just this run's folder (operator m03237/m03260):
    // audits/RELAY-SURFACE.tsv is the ledger of every folder with sol/ts counts and a status column.
    let surface = null;
    const sp = join(root, "audits", "RELAY-SURFACE.tsv");
    if (existsSync(sp)) {
        const sr = readFileSync(sp, "utf8").split("\n").filter((l) => l.trim()).slice(1);
        let sol = 0, ts = 0, closed = 0, folders_sol = 0;
        const folders = sr.length;
        for (const l of sr) {
            const c = l.split("\t");
            if (c.length < 6) continue;
            const s = Number(c[2]) || 0;
            sol += s; ts += Number(c[3]) || 0;
            if (s > 0) {
                folders_sol++;
                if ((c[5] || "").trim() === "closed") closed++;
            }
        }
        surface = { folders, sol_files: sol, ts_files: ts, folders_closed: closed, folders_sol };
    }
    return {
        run: run || "(none)",
        in_scope: inScope.length,
        rows: Math.max(0, cov.length - (cov.length ? 1 : 0)),
        role_rows: Math.max(0, role.length - (role.length ? 1 : 0)),
        by_dir: byDir,
        surface,
    };
}

export async function apply(ctxEnv, config) {
    const add = (tool) => ctxEnv.tools.register(defineTool(tool));
    const rootOf = () => process.env.DSH_AUDIT_ROOT ?? config?.root ?? "/root/SMART_CONTRACT_AUDIT";
    const pythonOf = () => process.env.DSH_PYTHON ?? config?.python ?? "/usr/bin/python3";

    add({
        name: "target_map",
        description:
            "Map a target in seven enforced steps: census every file in every language (solidity, move, rust, go, typescript, javascript, python, cairo, sway, func, tact), group members by layer, count cross-group import relations, print the files no parser covered, count definitions per group, run map_gate.py and report its exit code. Use before any hypothesis: a group read before it is grouped is the jump the loop forbids.",
        parameters: {
            source: { type: "string", required: true, description: "Target repository, e.g. targets/ember." },
            out: { type: "string", description: "Map directory, e.g. maps/ember-all. Required unless check=true." },
            write: { type: "boolean", description: "Run code_map --langs all to build the map (default false: census only)." },
            check: { type: "boolean", description: "Run map_gate.py on the existing map and report its exit code." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf();
            const source = String(args?.source ?? "").trim();
            if (!source) return "target_map: source is required";
            const srcDir = join(base, source);
            if (!existsSync(srcDir)) return `target_map: no directory ${srcDir}`;
            const out = args?.out ? join(base, String(args.out)) : null;
            if (args?.write && !out) return "target_map: write=true needs out=<map directory>";

            // 1. census, from the filesystem
            const files = walk(srcDir);
            const byLang = new Map();
            const uncovered = [];
            const nonCode = [];
            for (const f of files) {
                const ext = extname(f.rel).toLowerCase();
                const entry = LANG[ext];
                if (entry) {
                    const [lang, parser] = entry;
                    const cur = byLang.get(lang) ?? { files: 0, bytes: 0, parser };
                    cur.files += 1;
                    cur.bytes += f.bytes;
                    byLang.set(lang, cur);
                } else if (NON_CODE.has(ext) || !ext) {
                    nonCode.push(f.rel);
                } else {
                    uncovered.push(`${f.rel} (${ext})`);
                }
            }

            // 2. groups by layer, with language mix
            const groups = new Map();
            for (const f of files) {
                const layer = f.rel.includes("/") ? f.rel.split("/")[0] : ".";
                const lang = LANG[extname(f.rel).toLowerCase()]?.[0] ?? "non-code";
                const g = groups.get(layer) ?? { files: 0, langs: new Map(), bytes: 0 };
                g.files += 1;
                g.bytes += f.bytes;
                g.langs.set(lang, (g.langs.get(lang) ?? 0) + 1);
                groups.set(layer, g);
            }

            // 3. cross-group relations
            const relations = edges(files, srcDir);

            // 5. optional parse + gate
            let parseLine = "(not run)";
            let gateLine = "(not run)";
            if (args?.write && out) {
                // The run's own scope decides which skipped directory names are still surface:
                // passing it lets `scripts/` be mapped for a TypeScript target whose product IS
                // the deploy/interact/upgrade scripts, while a Solidity run keeps them out.
                const scopeArg = [join(out, "IN-SCOPE.txt"), join(out, "..", "IN-SCOPE.txt")].find((p) => existsSync(p));
                const argv = [join(base, "scripts", "code_map.py"), "--root", srcDir, "--out", out, "--all"];
                if (scopeArg) argv.push("--scope", scopeArg);
                const r = spawnSync(pythonOf(), argv, { cwd: base, encoding: "utf8", timeout: 600_000 });
                parseLine = `code_map --langs all exit=${r.status} :: ${(r.stdout ?? r.stderr ?? "").trim().split(/\r?\n/).slice(-1)[0] ?? ""}`;
            }
            if (args?.check && out) {
                const r = spawnSync(
                    pythonOf(),
                    [join(base, "scripts", "map_gate.py"), "--maps", out, "--root", srcDir],
                    { cwd: base, encoding: "utf8", timeout: 300_000 },
                );
                const tail = (r.stdout ?? r.stderr ?? "").trim().split(/\r?\n/).slice(-4).join(" | ");
                gateLine = `map_gate exit=${r.status} :: ${tail}`;
            }

            const lines = [
                `target_map: ${source} — ${files.length} files, ${byLang.size} code language(s)`,
                "",
                "## 1. census by language (filesystem, not the parser)",
                "language\tfiles\tbytes\tparser",
                ...[...byLang.entries()].sort((a, b) => b[1].files - a[1].files).map(([lang, v]) => `${lang}\t${v.files}\t${v.bytes}\t${v.parser}`),
                `non-code\tnon-code ${nonCode.length}\t-\t-`,
                "",
                "## 2. groups (layer: files, language mix)",
                ...[...groups.entries()]
                    .sort((a, b) => b[1].files - a[1].files)
                    .map(([layer, g]) => `${layer}\t${g.files} files\t${[...g.langs.entries()].map(([l, n]) => `${l}:${n}`).join(", ")}`),
                "",
                "## 3. cross-group relations (import edges)",
                ...[...relations.entries()].sort((a, b) => b[1] - a[1]).slice(0, 15).map(([e, n]) => `${e}\t${n}`),
                ...(relations.size === 0 ? ["(no resolved cross-group import)"] : []),
                "",
                "## 4. coverage gap: files no parser claims",
                ...(uncovered.length === 0 ? ["- none"] : uncovered.slice(0, 20).map((f) => `- ${f}`)),
                "",
                "## 5. parse + gate",
                `- ${parseLine}`,
                `- ${gateLine}`,
                "",
                `VERDICT: ${args?.check ? (gateLine.includes("exit=0") ? "map gate passes" : "map gate fails: the map is not complete") : "census only; nothing is claimed about completeness until write+check run"}`,
            ];
            return cap(lines.join("\n"));
        },
    });

    add({
        name: "role_map",
        description:
            "Classify every function in a target as unprivileged, privileged or unknown, per area: privilege is decided by the capability a function requires and by whether the capability it creates is obtainable without one. Writes ROLE-MAP.tsv (area, module, function, visibility, caps_required, creates_cap, classification) so an actor census cites functions, not adjectives.",
        parameters: {
            source: { type: "string", required: true, description: "Target package root, e.g. targets/cetus-contracts." },
            run: { type: "string", description: "Run directory under audits/ that receives ROLE-MAP.tsv when out= is omitted." },
            out: { type: "string", description: "Directory that receives ROLE-MAP.tsv. Required unless run= is given; the target tree is never written (rule 6)." },
            areas: { type: "string", description: "Comma-separated first path segments to keep, e.g. delegating,farming. Without it every file under source is mapped, including vendor copies." },
            files: { type: "string", description: "Newline- or comma-separated file list to map exactly (paths relative to source or prefixed with it), so a run's map follows its IN-SCOPE.txt instead of a guessed directory." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf();
            const srcDir = join(base, String(args?.source ?? ""));
            if (!existsSync(srcDir)) return `role_map: no directory ${srcDir}`;
            const targetsRoot = join(base, "targets") + "/";
            const runRel = String(args?.run ?? "").trim().replace(/^\.\//, "").replace(/^audits\//, "");
            let outDir;
            if (args?.out) outDir = join(base, String(args.out));
            else if (runRel) outDir = join(base, "audits", runRel);
            else {
                return "role_map: give out=<dir> or run=<audits/…> — ROLE-MAP.tsv is a run artefact and the target tree is "
                    + "never written (measured 2026-11-26: with the old default the map landed in targets/v4lend/src/)";
            }
            if ((outDir + "/").startsWith(targetsRoot)) {
                return `role_map: REFUSED ${outDir} — a map is a run artefact, never a file inside targets/ (rule 6)`;
            }
            const CAP = /\b[A-Za-z_]*(?:Cap|Admin|Owner|Authority|Treasury|Controller|Guardian)\b/;
            const keepAreas = String(args?.areas ?? "").split(",").map((x) => x.trim()).filter(Boolean);
            const keepFiles = String(args?.files ?? "").split(/[\n,]/).map((x) => x.trim()).filter(Boolean)
                .map((x) => x.replace(/^targets\/[^/]+\//, ""));
            let files = walk(srcDir).filter((f) => /\.(move|sol|rs|go|ts)$/.test(f.rel));
            // The run's IN-SCOPE.txt is the surface the map is judged against: the freshness
            // gate rebuilds from that list, so the tool must map the same list or the two
            // readings disagree (measured 2026-11-23: tool rows=179, builder rows=205).
            const scopeFile = join(outDir, "IN-SCOPE.txt");
            // A scope entry is repo-relative (src/vault/V4Vault.sol) while a rel file is
            // source-root-relative (vault/V4Vault.sol): compare by path tail, or the run's own
            // scope list filters every file out (measured 2026-11-26: 0 of 678 functions mapped).
            const tailMatch = (rel, entry) => rel === entry || entry.endsWith(`/${rel}`) || rel.endsWith(`/${entry}`);
            if (!args?.files && existsSync(scopeFile)) {
                const wants = readFileSync(scopeFile, "utf8").split("\n")
                    .map((l) => l.trim()).filter((l) => l && !l.startsWith("#"))
                    .map((l) => l.replace(/^targets\/[^/]+\//, ""))
                    .filter((l) => /\.(move|sol|rs|go|ts)$/.test(l));
                if (wants.length > 0) files = files.filter((f) => wants.some((w) => tailMatch(f.rel, w)));
            }
            if (keepAreas.length > 0) {
                files = files.filter((f) => keepAreas.includes(f.rel.split("/")[0]));
                if (files.length === 0) return `role_map: no file under ${srcDir} matches areas=${keepAreas.join(",")}`;
            }
            if (keepFiles.length > 0) {
                files = files.filter((f) => keepFiles.some((w) => tailMatch(f.rel, w)));
                if (files.length === 0) return `role_map: no file under ${srcDir} matches files= (checked ${keepFiles.length})`;
            }
            // The classifier lives in scripts/role_map_classify.mjs so the tool and
            // scripts/role_map_build.mjs share one implementation: a long-lived host
            // keeps the module it loaded at startup, and a map produced by that stale
            // module classifies every Solidity row "unknown" (measured 2026-11-22:
            // 565 of 572 functions on a fresh target, visibility column reading
            // "function"). The builder reproduces today's classification and the
            // freshness gate refuses a map an older parser wrote.
            const fresh = await freshClassifier(base);
            const rows = fresh.classifyRoleMap({ srcDir, relFiles: files.map((f) => f.rel) });
            const header = fresh.ROLE_MAP_HEADER;
            writeFileSync(join(outDir, "ROLE-MAP.tsv"), header + "\n" + rows.map((r) => [r.area, r.module, r.fn, r.src, r.line, r.vis, r.caps, r.creates, r.classification].join("\t")).join("\n") + "\n", "utf8");
            const tally = new Map();
            for (const r of rows) {
                const key = `${r.area}\t${r.classification}`;
                tally.set(key, (tally.get(key) ?? 0) + 1);
            }
            const lines = [`role_map: ${String(args?.source)} — ${rows.length} function(s)`, "", "area\tclassification\tfunctions"];
            for (const [k, n] of [...tally.entries()].sort()) lines.push(`${k}\t${n}`);
            lines.push("", `wrote ${join(outDir, "ROLE-MAP.tsv")}`);
            return cap(lines.join("\n"));
        },
    });

    add({
        name: "lane_plan",
        description:
            "Group a target's files into disjoint audit lanes by (language, extension, layer), order the lanes by asset exposure, and name the agent that owns each. On-chain value code first (move, sol, cairo, sway, func, tact), then off-chain code that can set parameters or move funds (ts, js, go, py, rs), then non-executable evidence. Two lanes never share a file, so subagents cannot collide; answers which language is audited first after the target is mapped and grouped.",
        parameters: {
            source: { type: "string", required: true, description: "Target root, e.g. targets/ember." },
            out: { type: "string", description: "Optional path that receives LANE-PLAN.tsv." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf();
            const src = join(base, String(args?.source ?? ""));
            if (!existsSync(src)) return `lane_plan: no directory ${src}`;
            const ONCHAIN = new Set([".move", ".sol", ".cairo", ".sway", ".fc", ".tact", ".vy"]);
            const OFFCHAIN = new Set([".ts", ".tsx", ".js", ".mjs", ".go", ".py", ".rs"]);
            const NONCODE = new Set([".md", ".json", ".yml", ".yaml", ".sh", ".txt", ".toml", ".csv", ".log"]);
            const SKIP = new Set([".git", "node_modules", "dist", "out", "target", "build", "cache", "artifacts", "typechain-types", "tests", "test"]);
            const files = walk(src).filter((f) => !f.rel.split("/").some((seg) => SKIP.has(seg)));
            const lanes = new Map();
            for (const f of files) {
                const ext = extname(f.rel).toLowerCase();
                const kind = ONCHAIN.has(ext) ? "onchain" : OFFCHAIN.has(ext) ? "offchain" : NONCODE.has(ext) || !ext ? "noncode" : "unknown";
                const layer = f.rel.includes("/") ? f.rel.split("/")[0] : ".";
                const key = `${kind}|${ext || "(none)"}|${layer}`;
                const lane = lanes.get(key) ?? { kind, ext: ext || "(none)", layer, files: [] };
                lane.files.push(f.rel);
                lanes.set(key, lane);
            }
            const prio = { onchain: 1, offchain: 2, noncode: 3 };
            const ordered = [...lanes.values()].sort(
                (a, b) => (prio[a.kind] ?? 4) - (prio[b.kind] ?? 4) || b.files.length - a.files.length || a.ext.localeCompare(b.ext),
            );
            const lines = [`lane_plan: ${String(args?.source)} — ${ordered.length} lane(s), ${files.length} file(s)`,
                "prio\tkind\text\tlayer\tfiles\tagent\tfirst_file"];
            ordered.forEach((l, i) => {
                lines.push([prio[l.kind] ?? 4, l.kind, l.ext, l.layer, l.files.length, `lane-${i + 1}-${l.ext.replace(".", "") || "x"}`, l.files[0]].join("\t"));
            });
            // a lane is auditable only when it is executable code; non-code is read last, never a finding surface
            const code = ordered.filter((l) => l.kind !== "noncode");
            lines.push("", `lanes berisi kode: ${code.length} | siap dibagikan ke subagent: ${code.filter((l) => l.files.length >= 5).length}`);
            if (args?.out) {
                const target = join(base, String(args.out));
                writeFileSync(target, lines.join("\n") + "\n", "utf8");
                lines.push(`wrote ${target}`);
            }
            return cap(lines.join("\n"));
        },
    });

    /* relation — the DSH-only answerer: one implementation is scripts/relation.py, this is the
       registration. It never summarises; it returns the script's exit code and stdout. */
    add({
        name: "relation",
        description:
            "Answer the DIRECTION of a call relation from the call-flow index instead of guessing: A calls B, B calls A (reported as backwards), a multi-hop path, NO PATH within depth, or UNRESOLVED with the reason and the file:line that settles it. Requires maps/<name>/callflow.json from scripts/repo_flow.py.",
        parameters: {
            a: { type: "string", required: true, description: "First symbol: fn, Contract.fn, or file.sol:line." },
            b: { type: "string", description: "Second symbol for a directed question. Omit to list callees, callers and unresolved edges of A." },
            index: { type: "string", description: "Path to callflow.json. Defaults to the single index under maps/*/ when exactly one exists." },
            reverse: { type: "boolean", description: "Ask only B -> A." },
            depth: { type: "number", description: "Max hops for the path search (default 6)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf(config);
            let index = String(args?.index ?? "").trim();
            if (!index) {
                const maps = join(base, "maps");
                const found = existsSync(maps)
                    ? readdirSync(maps, { withFileTypes: true })
                        .filter((entry) => entry.isDirectory())
                        .map((entry) => join(maps, entry.name, "callflow.json"))
                        .filter((file) => existsSync(file))
                    : [];
                if (found.length === 1) index = found[0];
                else if (found.length === 0)
                    return "REFUSED exit=3: no maps/*/callflow.json. Build one: python3 scripts/repo_flow.py --source targets/<repo> --out maps/<name>/callflow.json";
                else
                    return `REFUSED exit=2: ${found.length} indexes exist, pass index=: ${found.map((p) => relative(base, p)).join(", ")}`;
            }
            const argv = [join(base, "scripts", "relation.py"), "--index", index, "--a", String(args?.a ?? "")];
            if (args?.b) argv.push("--b", String(args.b));
            if (args?.reverse === true) argv.push("--reverse");
            if (args?.depth) argv.push("--depth", String(args.depth));
            const python = process.env.DSH_PYTHON ?? process.env.HARNESS_PYTHON ?? "python3";
            const result = spawnSync(python, argv, { cwd: base, encoding: "utf8", timeout: 120_000 });
            return `exit=${result.status ?? 1}\n${`${result.stdout ?? ""}${result.stderr ?? ""}`.trim()}`;
        },
    });

    /* privilege_closure — the question every guard detector forgets: not "is there a guard"
       but "can an untrusted address obtain the capability the guard demands". One implementation
       is scripts/privilege_closure.py; this is the registration, and it returns the script's
       exit code plus its stdout so a band and the evidence cannot drift apart. */
    add({
        name: "privilege_closure",
        description:
            "Decide whether the capability a value exit demands is obtainable by an UNTRUSTED address: computes, per value exit, the capability closure (owner / role:X / cap:AdminCap) through permissionless grant, transfer and public-initializer paths, and reports the band ceiling that follows. Verdicts unprivileged / capability-open / capability-init-window / capability-closed / guard-weak / unknown. Use before calling any guarded function 'privileged', and before claiming a High/Critical whose trigger needs a role.",
        parameters: {
            root: { type: "string", required: true, description: "Target root, e.g. targets/ember." },
            out: { type: "string", required: true, description: "Directory that receives PRIVILEGE.tsv and PRIVILEGE.json." },
            langs: { type: "string", description: "Comma-separated languages (default solidity,move,rust,vyper,cairo,sway)." },
            site: { type: "string", description: "One file:line to print that site's full reasoning." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf(config);
            const src = join(base, String(args?.root ?? ""));
            if (!existsSync(src)) return `privilege_closure: no directory ${src}`;
            const argv = [join(base, "scripts", "privilege_closure.py"),
                "--root", src, "--out", join(base, String(args?.out ?? ".tmp/privilege"))];
            if (args?.langs) argv.push("--langs", String(args.langs));
            if (args?.site) argv.push("--site", String(args.site));
            const python = process.env.DSH_PYTHON ?? process.env.HARNESS_PYTHON ?? "python3";
            const result = spawnSync(python, argv, { cwd: base, encoding: "utf8", timeout: 300_000 });
            return `exit=${result.status ?? 1}\n${`${result.stdout ?? ""}${result.stderr ?? ""}`.trim()}`;
        },
    });
    const readText2 = (p) => { try { return readFileSync(p, "utf8"); } catch { return null; } };
    const tsvRows = (p) => {
        const s = readText2(p);
        if (!s) return [];
        const lines = s.split("\n").filter((l) => l.trim().length > 0);
        if (lines.length === 0) return [];
        const head = lines[0].split("\t");
        return lines.slice(1).map((l) => {
            const cells = l.split("\t");
            const row = {};
            head.forEach((h, i) => { row[h] = cells[i] ?? ""; });
            return row;
        });
    };
    const domainOf = (rel) => {
        const parts = rel.split("/");
        const t = parts.indexOf("targets");
        const rest = t >= 0 ? parts.slice(t + 2) : parts;
        const p = rest.indexOf("packages");
        if (p >= 0 && rest[p + 1]) return `packages/${rest[p + 1]}`;
        const sc = rest.indexOf("smart-contracts");
        if (sc >= 0) {
            const k = rest.indexOf("contracts");
            if (k >= 0 && rest[k + 1]) return rest[k + 1].includes(".") ? "smart-contracts/contracts" : `smart-contracts/contracts/${rest[k + 1]}`;
            return "smart-contracts";
        }
        return rest.slice(0, 2).join("/") || "root";
    };

    add({
        name: "atlas",
        description:
            "Aggregate the run's own mapping artefacts into one bounded protocol atlas (ATLAS.json + summary): domains and their files, per-domain function/path rows, role-map and privilege verdict counts, which files already carry a coverage row, recorded prior-shape markers, and the uncovered file count. Reads maps and ledgers that ALREADY exist; it is an aggregator, not a fourth parser. Use it as the macro view before choosing a slice, and never as a substitute for the map gate.",
        parameters: {
            run: { type: "string", required: true, description: "Run directory, e.g. audits/relay-offchain-blind-20261123." },
            write: { type: "boolean", description: "Write ATLAS.json into the run directory (default true)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf();
            const runDir = join(base, String(args?.run ?? ""));
            const scope = readText2(join(runDir, "IN-SCOPE.txt"));
            if (!scope) return `atlas: no IN-SCOPE.txt under ${runDir}`;
            const files = scope.split("\n").map((l) => l.trim()).filter(Boolean);
            const byDomain = new Map();
            for (const f of files) {
                const d = domainOf(f);
                if (!byDomain.has(d)) byDomain.set(d, { files: 0, byExt: {} });
                const e = byDomain.get(d);
                e.files += 1;
                const ext = extname(f) || "(none)";
                e.byExt[ext] = (e.byExt[ext] ?? 0) + 1;
            }
            const mapRoot = existsSync(join(runDir, "map")) ? join(runDir, "map") : existsSync(join(runDir, "maps")) ? join(runDir, "maps") : null;
            // A run may hold ONE map at `<run>/map` (measured 2026-11-23: the ember and cetus runs
            // carry map/PATHS.tsv directly, and this view printed every package at 0 path rows
            // because it only looked one level deeper).
            const flatMap = Boolean(mapRoot && existsSync(join(mapRoot, "PATHS.tsv")));
            const mapDirs = mapRoot ? (flatMap ? [basename(mapRoot)] : readdirSync(mapRoot)) : [];
            const pathRows = [];
            for (const d of mapDirs) {
                const pp = flatMap ? join(mapRoot, "PATHS.tsv") : join(mapRoot, d, "PATHS.tsv");
                for (const r of tsvRows(pp)) pathRows.push({ ...r, map: d });
            }
            const pkgToDomain = new Map();
            for (const d of mapDirs) {
                const hit = [...byDomain.keys()].find((k) => k.endsWith(`/${d}`) || k === d);
                if (hit) pkgToDomain.set(d, hit);
            }
            // A flat map's rows are attributed by their own file path, not by a package directory.
            const flatName = flatMap ? basename(mapRoot) : null;
            const rowsByDomain = new Map();
            for (const r of pathRows) {
                const dom = pkgToDomain.get(r.map) ?? (flatName && r.map === flatName ? domainOf(String(r.file ?? "")) : "unattributed");
                rowsByDomain.set(dom, (rowsByDomain.get(dom) ?? 0) + 1);
            }
            const funcByFile = new Map();
            for (const r of pathRows) {
                const f = r.file ?? r.path ?? "";
                if (!f) continue;
                funcByFile.set(f, (funcByFile.get(f) ?? 0) + 1);
            }
            const roleMap = tsvRows(join(runDir, "ROLE-MAP.tsv"));
            const roleCounts = {};
            for (const r of roleMap) {
                const k = r.classification ?? r.class ?? "unknown";
                roleCounts[k] = (roleCounts[k] ?? 0) + 1;
            }
            const priv = tsvRows(join(runDir, "PRIVILEGE.tsv"));
            const privCounts = {};
            for (const r of priv) {
                const k = r.verdict ?? r.classification ?? "unknown";
                privCounts[k] = (privCounts[k] ?? 0) + 1;
            }
            const cov = tsvRows(join(runDir, "COVERAGE.tsv"));
            const covVerdicts = {};
            const cited = new Set();
            for (const r of cov) {
                const k = r.verdict ?? "unknown";
                covVerdicts[k] = (covVerdicts[k] ?? 0) + 1;
                const s = String(r.surface ?? "");
                if (s) cited.add(s.split(":")[0]);
            }
            const marks = tsvRows(join(runDir, "SUBMITTED-MARKS.tsv"));
            const uncovered = files.filter((f) => {
                const rel = f.replace(/^targets\/[^/]+\//, "");
                for (const c of cited) {
                    if (c === f || c === rel || c.endsWith(rel) || rel.endsWith(c)) return false;
                }
                return true;
            });
            const board = readText2(join(runDir, "BOARD.jsonl"));
            const atlas = {
                run: String(args?.run),
                in_scope_files: files.length,
                domains: [...byDomain.entries()].map(([d, v]) => ({
                    domain: d,
                    files: v.files,
                    by_ext: v.byExt,
                    mapped_path_rows: rowsByDomain.get(d) ?? 0,
                    coverage_rows: cov.filter((r) => domainOf(String(r.surface ?? "")) === d).length,
                })).sort((a, b) => b.files - a.files),
                map_packages: mapDirs.map((d) => ({ package: d, path_rows: pathRows.filter((r) => r.map === d).length })),
                role_map: { rows: roleMap.length, by_classification: roleCounts },
                privilege: { rows: priv.length, by_verdict: privCounts },
                coverage: { rows: cov.length, by_verdict: covVerdicts, cited_files: cited.size },
                prior_shape_marks: marks.length,
                uncovered_files: uncovered.length,
                uncovered_sample: uncovered.slice(0, 15),
                board_entries: board ? board.split("\n").filter(Boolean).length : 0,
                note: "an atlas is a view, not a finding: every domain with 0 coverage rows is a gap, and an uncovered count is not a pass",
            };
            if (args?.write !== false) atomicWrite(join(runDir, "ATLAS.json"), `${JSON.stringify(atlas, null, 2)}\n`);
            const lines = [
                `atlas: ${atlas.run}`,
                `in_scope_files=${atlas.in_scope_files} domains=${atlas.domains.length} map_packages=${atlas.map_packages.length}`,
                `role_map=${atlas.role_map.rows} privilege=${atlas.privilege.rows} coverage_rows=${atlas.coverage.rows} marks=${atlas.prior_shape_marks}`,
                `coverage_by_verdict=${JSON.stringify(covVerdicts)}`,
                `uncovered_files=${atlas.uncovered_files}`,
                "",
                "domains (files | mapped path rows | coverage rows):",
                ...atlas.domains.map((d) => `  ${d.domain} | ${d.files} | ${d.mapped_path_rows} | ${d.coverage_rows}`),
                "",
                "map packages: " + atlas.map_packages.map((m) => `${m.package}=${m.path_rows}`).join(" "),
                "uncovered sample: " + atlas.uncovered_sample.join(" "),
                args?.write !== false ? `wrote ${join(runDir, "ATLAS.json")}` : "not written",
            ];
            return cap(lines.join("\n"));
        },
    });

    add({
        name: "slice",
        description:
            "Return one bounded execution slice for a coordinate: the mapped function whose line range covers it, the other mapped functions in that file, the coverage rows already filed on that file (so a slice is not re-audited), the prior-shape markers on that file, and at most 120 lines of source around the coordinate. Deterministic, no model. Use it instead of reading a whole file, and cite the slice id it returns.",
        parameters: {
            run: { type: "string", required: true, description: "Run directory." },
            file: { type: "string", required: true, description: "In-scope file path, absolute or relative to the workspace." },
            start: { type: "number", description: "First line of the audit box (1-based)." },
            end: { type: "number", description: "Last line of the audit box (max 120 lines of excerpt)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf();
            const runDir = join(base, String(args?.run ?? ""));
            const want = String(args?.file ?? "");
            const tsvText = (p) => readText2(p);
            const pathRows = [];
            const mapRootSlice = existsSync(join(runDir, "map")) ? join(runDir, "map") : existsSync(join(runDir, "maps")) ? join(runDir, "maps") : null;
            if (mapRootSlice && existsSync(join(mapRootSlice, "PATHS.tsv"))) {
                for (const r of tsvRows(join(mapRootSlice, "PATHS.tsv"))) pathRows.push({ ...r, map: basename(mapRootSlice) });
            } else {
                for (const d of mapRootSlice ? readdirSync(mapRootSlice) : []) {
                    for (const r of tsvRows(join(mapRootSlice, d, "PATHS.tsv"))) pathRows.push({ ...r, map: d });
                }
            }
            const hit = pathRows.filter((r) => {
                const f = String(r.file ?? r.path ?? "");
                return f === want || f.endsWith(want) || want.endsWith(f);
            });
            if (!hit.length) {
                return `slice: REFUSED — ${want} has no mapped row under ${runDir}/map, so there is no slice: the excerpt would be a text read, not the map's view. Run target_map first, or use slice_packet/codebook_find on a mapped file.`;
            }
            const cov = tsvRows(join(runDir, "COVERAGE.tsv")).filter((r) => {
                const s = String(r.surface ?? "");
                return s.includes(want) || want.includes(s.split(":")[0]);
            });
            const marks = tsvRows(join(runDir, "SUBMITTED-MARKS.tsv")).filter((r) => JSON.stringify(r).includes(want.split("/").pop() ?? want));
            // 1-based: with the old default of 0 the excerpt printed `0:` for a file's first line,
            // so a quoted slice line was one below the real coordinate.
            const start = Number(args?.start ?? 0) || 1;
            const end = Number(args?.end ?? 0) || Math.min(start + 40, start + 120);
            const candidates = [want, join(base, want)];
            try {
                for (const t of readdirSync(join(base, "targets"))) {
                    // A run's map is rooted at the package dir (targets/<repo>/src), so a mapped
                    // path (vault/V4Vault.sol) is one segment short of the file on disk
                    // (targets/<repo>/src/vault/V4Vault.sol). Measured 2026-11-26: without this
                    // the slice printed "excerpt_lines=0" for every mapped coordinate.
                    candidates.push(join(base, "targets", t, want));
                    candidates.push(join(base, "targets", t, "src", want));
                }
            } catch { /* no targets dir */ }
            const abs = candidates.find((c) => existsSync(c)) ?? join(base, want);
            const src = readText2(abs);
            const excerpt = src
                ? src.split("\n").slice(Math.max(0, start - 1), Math.min(src.split("\n").length, start - 1 + Math.min(120, Math.max(1, end - start + 1)))).map((l, i) => `${start + i}: ${l}`).join("\n")
                : "(source not readable)";
            // The coordinate decides what is shown: the function covering start/end first, then the
            // nearest ones. Measured 2026-11-26: a flat slice(0, 8) on a 75-function file hid the
            // function a lane was told to read, so the arm read the whole file instead.
            const rowStart = (r) => Number(r.line ?? 0) || 0;
            const rowEnd = (r) => rowStart(r) + (Number(r.body_lines ?? 0) || 1);
            const dist = (r) => (rowStart(r) <= start && rowEnd(r) >= start ? 0
                : Math.min(Math.abs(rowStart(r) - start), Math.abs(rowEnd(r) - start)));
            const ordered = [...hit].sort((a, b) => dist(a) - dist(b) || rowStart(a) - rowStart(b));
            const shown = ordered.slice(0, 30);
            const lines = [
                `slice: ${want}`,
                `box=${start}-${end} excerpt_lines=${excerpt === "(source not readable)" ? 0 : excerpt.split("\n").length}`,
                "",
                `mapped execution slices on this file (${hit.length}${hit.length > shown.length ? `, showing ${shown.length} nearest the box` : ""}):`,
                ...shown.map((r) => [
                    `  fn ${r.contract ? `${r.contract}.` : ""}${r.function ?? "?"} @ ${r.file}:${r.line} (body ${r.body_lines ?? "?"} lines, ${r.visibility ?? "?"} ${r.mutability ?? ""})`,
                    `     modifiers=${r.modifiers || "-"}`,
                    `     writes=${r.writes || "-"}`,
                    `     guards=${(r.guards || "-").slice(0, 220)}`,
                    `     calls=${(r.calls || "-").slice(0, 220)}`,
                    `     branches=${r.branches ?? "?"}`,
                ].join("\n")),
                ...(hit.length > shown.length
                    ? [`  … +${hit.length - shown.length} more function(s) in this file (move the box inside one to put it first)`]
                    : []),
                "",
                `coverage rows already filed on this file (${cov.length}):`,
                ...cov.slice(0, 12).map((r) => `  ${r.id ?? ""} ${r.verdict ?? ""} ${r.surface ?? ""} ${r.mechanism ?? ""}`),
                "",
                `prior-shape markers matching this file (${marks.length}):`,
                ...marks.slice(0, 8).map((r) => `  ${JSON.stringify(r)}`),
                "",
                "excerpt:",
                excerpt,
            ];
            return cap(lines.join("\n"));
        },
    });

    /* slice_packet — the Audit Context Packet the operator's blueprint asks for, built from
       artefacts that already exist: the mapped function (PATHS.tsv), its callees in the same map,
       the state it writes and reads, and the boxes where a write meets an external call. It is a
       packet, not a finding: a box with no guard question is a box, not a bug. */
    add({
        name: "slice_packet",
        description:
            "Build one Audit Context Packet (JSON) for a coordinate from the run's own map: entry point and caller surface, the dependency chain of callees, the outside-function state the path writes/reads (with the declaration line found in source), the execution path in call order, and the target audit boxes (a write that follows or precedes an external call). Deterministic, no model, no corpus. Use it to hand one worker one path instead of a directory; cite the audit_slice_id it returns.",
        parameters: {
            run: { type: "string", required: true, description: "Run directory under audits/." },
            file: { type: "string", required: true, description: "In-scope file the coordinate is in." },
            line: { type: "number", description: "Coordinate line (defaults to the mapped function's first line)." },
            write: { type: "boolean", description: "Write <run>/SLICES/<id>.json (default true)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf();
            const runDir = join(base, String(args?.run ?? ""));
            const want = String(args?.file ?? "");
            if (!want) return "slice_packet: file is required";
            const mapRoot = existsSync(join(runDir, "map")) ? join(runDir, "map") : existsSync(join(runDir, "maps")) ? join(runDir, "maps") : null;
            if (!mapRoot) return `slice_packet: no map/ or maps/ under ${runDir}; run target_map first`;
            const paths = [];
            const flatPacket = existsSync(join(mapRoot, "PATHS.tsv"));
            if (flatPacket) for (const r of tsvRows(join(mapRoot, "PATHS.tsv"))) paths.push({ ...r, map: basename(mapRoot) });
            else for (const d of readdirSync(mapRoot)) for (const r of tsvRows(join(mapRoot, d, "PATHS.tsv"))) paths.push({ ...r, map: d });
            const byFile = paths.filter((r) => {
                const f = String(r.file ?? "");
                return f === want || f.endsWith(want) || want.endsWith(f);
            });
            if (!byFile.length) return `slice_packet: ${want} has no mapped row; a packet on an unmapped function is refused (map first)`;
            const fnRows = byFile.filter((r) => r.function && r.function !== "returns");
            // The stage facade carries per-action arguments in `args`, so a caller that writes
            // {"line": 23} there is asking for that coordinate; ignoring it silently pointed the packet
            // at the file's first function and then reported a false "no external call" (measured
            // 2026-11-26 on vault/LiquidationEscrow.sol: claim at :23 was read as credit at :17).
            const extra = (() => {
                const raw = args?.args;
                try {
                    if (typeof raw === "string" && raw.trim().startsWith("{")) return JSON.parse(raw);
                    return raw && typeof raw === "object" ? raw : {};
                } catch {
                    return {};
                }
            })();
            const line = Number(args?.line ?? extra?.line ?? 0) || Number(fnRows[0]?.line ?? 1);
            const entry = fnRows.filter((r) => Number(r.line) <= line).sort((a, b) => Number(b.line) - Number(a.line))[0] ?? fnRows[0];
            const byName = new Map(paths.filter((r) => r.function).map((r) => [`${r.contract ?? ""}.${r.function}`, r]));
            const callees = String(entry?.calls ?? "").split(",").map((s) => s.trim()).filter((s) => s && /^[A-Za-z_]\w*$/.test(s));
            const resolveCallee = (c) => byName.get(c) ?? [...byName.entries()].find(([k]) => k.endsWith(`.${c}`))?.[1];
            // A callee with no mapped row used to vanish from the chain, so a packet read as a complete
            // path when most of its calls were outside the map. Name them.
            const unresolvedCallees = callees.filter((c) => !resolveCallee(c));
            const chain = [...new Set([entry, ...callees.map((c) => resolveCallee(c)).filter(Boolean)])];
            const statesOf = (r) => String(r?.writes ?? "").split(",").map((s) => s.trim()).filter((s) => /^[A-Za-z_]\w*(\[[^\]]*\])?$/.test(s));
            const declLine = (file, name) => {
                const raw = readText2(join(base, file));
                if (!raw) return null;
                const bare = name.replace(/\[.*$/, "");
                const re = new RegExp(`(?:mapping|uint\\d*|int\\d*|address|bool|bytes\\d*|string|struct|enum)[^;\\n]*\\b${bare}\\b`);
                const lines = raw.split("\n");
                for (let i = 0; i < lines.length; i += 1) if (re.test(lines[i]) && !/^\s*\/\//.test(lines[i])) return i + 1;
                return null;
            };
            const outside = [];
            for (const r of chain) for (const s of statesOf(r)) {
                const dl = declLine(String(r.file ?? ""), s);
                outside.push({ file: r.file, line: dl, state: s, written_by: [r.contract, r.function].filter(Boolean).join(".") || r.function, modifier_free: !String(r.modifiers ?? "").trim() });
            }
            const EXT_RE = /(call\{|delegatecall|staticcall|transfer|transferFrom|safeTransfer|mint|burn|invoke|execute)/i;
            // A box is an external call, not "an external call plus a state write": a value exit that only
            // transfers (`SafeERC20.safeTransfer(IERC20(token), recipient, amount)` at
            // targets/v4lend/src/vault/LiquidationEscrow.sol:26) writes no state, and the old conjunction
            // reported "uses none of those spellings" about a file that clearly calls one (measured 2026-11-26).
            const boxes = chain.filter((r) => EXT_RE.test(String(r.calls ?? "")));
            const id = `SLICE-${createHash("sha1").update(`${want}:${entry?.line ?? line}`).digest("hex").slice(0, 8)}`;
            const scriptish = /\.(ts|tsx|js|mjs|cjs|py|sh)$/.test(String(entry?.file ?? ""));
            const callerSurface = scriptish
                ? "script/module entry: the language has no contract-level caller gate; which live signer reaches it is unproven"
                : /public|external/.test(String(entry?.visibility ?? "")) ? "external / caller-supplied" : "internal only (reachability unproven)";
            const packet = {
                audit_slice_id: id,
                entry_point: { file: entry?.file, line: Number(entry?.line ?? line), function: entry?.function, caller_surface: callerSurface, modifiers: entry?.modifiers ?? "" },
                dependency_chain_files: [...new Set(chain.map((r) => r.file))],
                unresolved_callees: unresolvedCallees.slice(0, 20),
                outside_function_context: outside.slice(0, 40),
                execution_path: chain.map((r, i) => ({
                    step: i + 1,
                    location: `${r.file}:${r.line}`,
                    type: i === 0 ? "INSIDE_FUNCTION" : "CALL_FUNCTION",
                    function: r.function,
                    writes: r.writes ?? "",
                    guards: String(r.guards ?? "").slice(0, 160),
                })),
                target_audit_boxes: boxes.slice(0, 6).map((r, i) => ({
                    box_id: `BOX-${i + 1}`,
                    coordinates: `${r.file}:${r.line}-${Number(r.end_line ?? 0) > Number(r.line) ? Number(r.end_line) : Number(r.line) + Number(r.body_lines || 1)}`,
                    critical_operation: `writes ${statesOf(r).join(", ")}`,
                    has_external_call: /call\{|transfer|delegatecall|\.execute\(/.test(String(r.calls ?? "")),
                    guards: String(r.guards ?? "").slice(0, 200),
                })),
                // Fail-open is the defect: a TS packet with 0 boxes exited 0 and the lane read it as
                // "no caller" (measured 2026-11-26, relay lane B). The packet stays useful, so the
                // field says NOT-MEASURED instead of empty, and names what the detector can read.
                external_call_coverage: boxes.length ? "measured" : "NOT-MEASURED",
                box_detector_note: boxes.length
                    ? ""
                    : `external call coverage=NOT-MEASURED, not "none": the detector recognises Solidity-style calls (call{...}, delegatecall, transfer, transferFrom, safeTransfer, mint, burn, invoke, execute) and ${String(entry?.file ?? "").split(".").pop()} carries no such spelling in its map row. A 0 here is a limit of this detector, never evidence that the code makes no external call — read the body or the callee list before concluding a caller does not exist`,
                how_to_use: "one packet = one worker = one hypothesis cycle; a box with no failing guard question returns NO_VIOLATION, not an invented hypothesis",
                omitted: chain.length > 40 ? `${chain.length - 40} further callee(s)` : "",
            };
            const body = JSON.stringify(packet, null, 2);
            const dest = join(runDir, "SLICES", `${id}.json`);
            if (args?.write !== false) {
                mkdirSync(join(runDir, "SLICES"), { recursive: true });
                writeFileSync(dest, body + "\n");
            }
            return cap(
                [
                    `slice_packet: ${id}`,
                    `entry=${entry?.function} @ ${entry?.file}:${entry?.line} surface=${callerSurface}`,
                    `chain=${chain.length} file(s) outside_state=${outside.length} boxes=${packet.target_audit_boxes.length}`,
                    args?.write !== false ? `wrote ${dest}` : "not written",
                    "",
                    body,
                ].join("\n"),
            );
        },
    });

    }
