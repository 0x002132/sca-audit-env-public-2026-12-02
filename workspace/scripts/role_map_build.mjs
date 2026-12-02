#!/usr/bin/env node
/**
 * role_map_build — write or verify a run's ROLE-MAP.tsv from TODAY's classifier.
 *
 * The failure this closes (measured 2026-11-22): the `role_map` tool runs the module a
 * long-lived host loaded at startup. On a target that host had never mapped, the tool
 * returned 565 of 572 functions classified `unknown` with the visibility column reading
 * `function` — the parser before the 2026-11-21 visibility fix — while the file on disk
 * already carried the fix. A run that cites the stale map hands its arms an actor census
 * that says nothing, and `privilege_closure` cannot decide a single site.
 *
 * The classifier is scripts/role_map_classify.mjs (imported by both the tool and this
 * script, so there is one implementation). This script is the mechanism that makes the
 * staleness visible: `--check` exits 1 when the map on disk is not what today's source
 * produces, and `--auto` picks the newest run so the gate stays target-agnostic.
 *
 * Usage:
 *   node scripts/role_map_build.mjs --source targets/<repo> --out audits/<run> \
 *        [--files audits/<run>/IN-SCOPE-SURFACE.txt] [--map <path>] [--check]
 *   node scripts/role_map_build.mjs --auto [--check]
 */
import { readdirSync, readFileSync, writeFileSync, existsSync, statSync, mkdirSync } from "node:fs";
import { join, dirname, relative } from "node:path";
import { classifyRoleMap, roleMapText, ROLE_MAP_HEADER } from "./role_map_classify.mjs";

const ROOT = process.cwd();
const args = process.argv.slice(2);
const opt = (name, fallback = null) => {
    const i = args.indexOf(`--${name}`);
    if (i === -1) return fallback;
    const v = args[i + 1];
    return v && !v.startsWith("--") ? v : true;
};
const CHECK = args.includes("--check");
const AUTO = args.includes("--auto");
const CODE_EXT = /\.(sol|rs|go|ts|move|vy|cairo|sway|func|tact)$/;

function walk(dir, base = dir, acc = []) {
    for (const name of readdirSync(dir)) {
        if (name === "node_modules" || name === ".git" || name === "out" || name === "cache") continue;
        const full = join(dir, name);
        const st = statSync(full);
        if (st.isDirectory()) walk(full, base, acc);
        else acc.push(relative(base, full).split("\\").join("/"));
    }
    return acc;
}

function normalise(entry, source) {
    let p = entry.trim().replace(/^\.\//, "");
    if (!p || p.startsWith("#")) return null;
    if (p.startsWith("targets/")) p = p.replace(/^targets\/[^/]+\//, "");
    if (source && p.startsWith(source + "/")) p = p.slice(source.length + 1);
    return p;
}

function newestRun() {
    const dir = join(ROOT, "audits");
    const runs = readdirSync(dir)
        .map((n) => join(dir, n))
        .filter((p) => existsSync(join(p, "ROLE-MAP.tsv")))
        .map((p) => ({ p, t: statSync(join(p, "ROLE-MAP.tsv")).mtimeMs }))
        .sort((a, b) => b.t - a.t);
    return runs.length > 0 ? runs[0].p : null;
}

let source = opt("source");
let outDir = opt("out");
let listFile = opt("files");
if (AUTO) {
    const run = newestRun();
    if (!run) {
        console.log("role_map_build: no run under audits/ carries ROLE-MAP.tsv");
        process.exit(2);
    }
    outDir = relative(ROOT, run);
    const cand = ["IN-SCOPE-SURFACE.txt", "IN-SCOPE.txt"].map((f) => join(run, f)).find((p) => existsSync(p));
    if (!cand) {
        console.log(`role_map_build: ${outDir} has neither IN-SCOPE-SURFACE.txt nor IN-SCOPE.txt`);
        process.exit(2);
    }
    listFile = relative(ROOT, cand);
    const first = readFileSync(cand, "utf8").split("\n").map((l) => l.trim()).find((l) => l && !l.startsWith("#")) ?? "";
    const m = first.match(/^(targets\/[^/]+)\//);
    if (!m) {
        console.log(`role_map_build: cannot infer the target root from ${listFile} first line ${JSON.stringify(first)}`);
        process.exit(2);
    }
    source = m[1];
}
if (!source || !outDir) {
    console.log("role_map_build: --source and --out are required (or --auto)");
    process.exit(2);
}

const srcDir = join(ROOT, source);
if (!existsSync(srcDir)) {
    console.log(`role_map_build: no directory ${srcDir}`);
    process.exit(2);
}
let relFiles;
if (listFile && typeof listFile === "string") {
    relFiles = readFileSync(join(ROOT, listFile), "utf8")
        .split("\n")
        .map((l) => normalise(l, source))
        .filter((l) => l && CODE_EXT.test(l));
} else {
    relFiles = walk(srcDir).filter((r) => CODE_EXT.test(r));
}
const rows = classifyRoleMap({ srcDir, relFiles });
const text = roleMapText(rows);

const absOut = join(ROOT, outDir);
const mapPath = opt("map") ? join(ROOT, opt("map")) : join(absOut, "ROLE-MAP.tsv");

const tally = new Map();
for (const r of rows) tally.set(r.classification, (tally.get(r.classification) ?? 0) + 1);
const tallyText = [...tally.entries()].sort().map(([k, n]) => `${k}=${n}`).join(" ");

if (!CHECK) {
    mkdirSync(dirname(mapPath), { recursive: true });
    writeFileSync(mapPath, text, "utf8");
    console.log(`role_map_build: wrote ${relative(ROOT, mapPath)} rows=${rows.length} ${tallyText}`);
    process.exit(0);
}

if (!existsSync(mapPath)) {
    console.log(`role_map_build: STALE no map at ${relative(ROOT, mapPath)}; write it with --out ${outDir}`);
    process.exit(1);
}
const disk = readFileSync(mapPath, "utf8").split("\n").filter((l) => l.length > 0);
const key = (cells) => `${cells[3]}:${cells[2]}:${cells[4]}`;
const parse = (line) => line.split("\t");
const diskRows = disk.slice(1).map(parse);
const freshRows = text.split("\n").filter((l) => l.length > 0).slice(1).map(parse);
const diskBy = new Map(diskRows.map((c) => [key(c), c]));
const freshBy = new Map(freshRows.map((c) => [key(c), c]));
const missing = [...freshBy.keys()].filter((k) => !diskBy.has(k));
const extra = [...diskBy.keys()].filter((k) => !freshBy.has(k));
const changed = [...freshBy.entries()].filter(([k, c]) => diskBy.has(k) && (diskBy.get(k)[5] !== c[5] || diskBy.get(k)[8] !== c[8]));
const symptom = diskRows.filter((c) => c[5] === "function").length;
if (missing.length === 0 && extra.length === 0 && changed.length === 0) {
    console.log(`role_map_build: FRESH ${relative(ROOT, mapPath)} rows=${diskRows.length} ${tallyText}`);
    process.exit(0);
}
console.log(
    `role_map_build: STALE ${relative(ROOT, mapPath)} rows_disk=${diskRows.length} rows_today=${freshRows.length} ` +
        `missing=${missing.length} extra=${extra.length} changed=${changed.length} visibility_reads_function=${symptom}`,
);
for (const k of missing.slice(0, 5)) console.log(`  missing  ${k} -> ${freshBy.get(k)[8]}`);
for (const k of extra.slice(0, 5)) console.log(`  extra    ${k} (not in today's source scan)`);
for (const [k, c] of changed.slice(0, 5)) console.log(`  changed  ${k} vis ${diskBy.get(k)[5]}->${c[5]} class ${diskBy.get(k)[8]}->${c[8]}`);
process.exit(1);
