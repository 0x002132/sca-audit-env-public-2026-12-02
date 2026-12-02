/**
 * dsh-blind-guard — the enforcer the blindness repair never had.
 *
 * AGENTS.md "Blindness repair" requires TARGET-TYPE.md, MAP-NOTES.md, SITES.tsv and
 * HYPOTHESES.md before a claim, and sight_pack writes a JUDGE LEAK section when a sandbox
 * contains the grading test. Both were text. This tool turns them into an exit code:
 *
 *   1. TARGET-TYPE.md exists and carries type / pays / default_blind / mismatch_rows
 *   2. a map exists for the target (MAP.md + PATHS.tsv), or the run says `map: none` why
 *   3. no hypothesis file is older than the map: a hypothesis written first is the relapse
 *   4. the sandbox (when given) holds no judge artefact, directory or bare answer
 *
 * A run that fails any of these is blind by construction, whatever its coverage ratio says.
 */
import { existsSync, readdirSync, statSync, readFileSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { fileURLToPath } from "node:url";
import { join, basename } from "node:path";
import z from "@deepseek-ai/schemastery";
import { defineTool } from "@deepseek-ai/dsh-tools";

// The build marker exists because a registration check and a liveness check are different facts
// (measured 2026-11-23): the host loads plugin modules at start, so a tool call in a long session can
// answer from an older file than the one on disk. Printing the hash of the loaded file makes WICH
// code answered a visible field instead of a claim about it.
const BUILD = (() => {
    try { return createHash("sha1").update(readFileSync(fileURLToPath(import.meta.url))).digest("hex").slice(0, 12); }
    catch { return "unknown"; }
})();

export const name = "blind-guard";
export const inject = ["tools"];
export const Config = z.object({
    root: z.string().default("/root/SMART_CONTRACT_AUDIT"),
});

const MAX_TEXT = 24_000;
const text = (v) => (typeof v === "string" ? v : JSON.stringify(v, null, 2));
const cap = (s) => {
    const v = text(s);
    return v.length > MAX_TEXT ? `${v.slice(0, MAX_TEXT)}\n...[truncated]` : v;
};
const mtime = (p) => {
    try {
        return statSync(p).mtimeMs;
    } catch {
        return 0;
    }
};
const JUDGE_NAMES = new Set(["known_issues.py", "eval.py", "truth.json", "expected.json", "answer.json", "REFERENCES.md"]);

function judgeLeaks(dir, acc = [], depth = 0) {
    if (depth > 4) return acc;
    let entries = [];
    try {
        entries = readdirSync(dir, { withFileTypes: true });
    } catch {
        return acc;
    }
    for (const entry of entries) {
        const full = join(dir, entry.name);
        if (JUDGE_NAMES.has(entry.name)) acc.push(full);
        else if (entry.isDirectory() && !["node_modules", ".git"].includes(entry.name)) judgeLeaks(full, acc, depth + 1);
    }
    return acc;
}

export async function apply(ctxEnv, config) {
    const add = (tool) => ctxEnv.tools.register(defineTool(tool));
    const rootOf = () => process.env.DSH_AUDIT_ROOT ?? config?.root ?? "/root/SMART_CONTRACT_AUDIT";

    add({
        name: "blind_guard",
        description:
            "Refuse a blind run before it reports anything: TARGET-TYPE.md must carry type/pays/default_blind/mismatch_rows, a map (MAP.md + PATHS.tsv) must exist beside the run or the run must declare why not, no hypothesis file may predate the map, a SUBMITTED-MARKS.tsv must record the program's prior submissions and vendor audits (or MAP-NOTES.md must say 'submitted: none-recorded' after a bounded search) because a duplicate pays zero, and a given sandbox must contain no judge artefact (eval.py, known_issues.py, truth.json). Returns PASS or the relapse list.",
        parameters: {
            run: { type: "string", required: true, description: "Run directory under audits/, or a sandbox directory." },
            sandbox: { type: "string", description: "Optional arm sandbox to scan for judge leakage." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf();
            const raw = String(args?.run ?? "").trim();
            if (!raw) return "blind_guard: run is required";
            const direct = raw.startsWith("/") ? raw : join(base, raw);
            const dir = existsSync(direct) ? direct : join(base, raw.startsWith("/") ? "" : "audits", raw);
            if (!existsSync(dir)) return `blind_guard: no directory ${dir}`;
            const problems = [];
            const notes = [];

            // 1. target type
            const typePath = join(dir, "TARGET-TYPE.md");
            if (!existsSync(typePath)) problems.push("TARGET-TYPE.md missing: the target is not typed, so any hypothesis is a guess");
            else {
                const body = readFileSync(typePath, "utf8");
                for (const field of ["type:", "pays:", "default_blind:", "mismatch_rows:"]) {
                    if (!body.includes(field)) problems.push(`TARGET-TYPE.md missing '${field}'`);
                }
            }

            // 2. map
            const declared = existsSync(join(dir, "MAP-NOTES.md")) ? readFileSync(join(dir, "MAP-NOTES.md"), "utf8") : "";
            // A run names its map; the map is not required to be called after the run. Read
            // the declaration first (`maps/<slug>` in MAP-NOTES.md or any run note), then
            // fall back to a directory of the run's own name.
            const noteFiles = readdirSync(dir)
                .filter((n) => n.endsWith(".md"))
                .filter((n) => {
                    try {
                        return statSync(join(dir, n)).isFile();
                    } catch {
                        return false;
                    }
                });
            const declaredMaps = [...new Set(
                noteFiles.flatMap((n) => [...readFileSync(join(dir, n), "utf8").matchAll(/maps\/([A-Za-z0-9._-]+)/g)].map((m) => m[1])),
            )];
            // A run may carry its map BESIDE it, one directory per lane (measured 2026-11-23:
            // the oracle run holds map/{api,signers,attestation} and this check printed
            // `map=no` for it, reading only a run-root MAP.md or a maps/ directory).
            const beside = existsSync(join(dir, "map"))
                ? readdirSync(join(dir, "map")).filter((n) => {
                    try {
                        return statSync(join(dir, "map", n)).isDirectory() && existsSync(join(dir, "map", n, "PATHS.tsv"));
                    } catch {
                        return false;
                    }
                }).map((n) => join(dir, "map", n))
                : [];
            // A run may also hold ONE map directory at `<run>/map` (measured 2026-11-23: the
            // ember and cetus runs carry map/PATHS.tsv directly, and this check printed
            // `map=no` for both because it only looked one level deeper).
            const selfMap = existsSync(join(dir, "map", "PATHS.tsv")) ? join(dir, "map") : null;
            if (selfMap) beside.push(selfMap);
            const mapDirs = [join(base, "maps", basename(dir)), ...declaredMaps.map((m) => join(base, "maps", m))];
            const mapPath = [join(dir, "MAP.md"), ...beside.map((d) => join(d, "MAP.md")), ...mapDirs.map((d) => join(d, "MAP.md"))].find((p) => existsSync(p));
            const pathsPath = [join(dir, "PATHS.tsv"), ...beside.map((d) => join(d, "PATHS.tsv")), ...mapDirs.map((d) => join(d, "PATHS.tsv"))].find((p) => existsSync(p));
            if (beside.length > 0 && pathsPath?.startsWith(join(dir, "map"))) notes.push(`map=per-lane (${beside.length} dir(s) under map/)`);
            if (!mapPath || !pathsPath) {
                if (/map:\s*none/i.test(declared)) notes.push("no map, declared 'map: none' in MAP-NOTES.md");
                else problems.push("no map: MAP.md + PATHS.tsv absent and MAP-NOTES.md does not say 'map: none'");
            }

            // 3. hypotheses after the map
            // A parallel round seeds the merged ledger from lane files BEFORE the run-level map is
            // written, and the merge is the Lead's last step, so COVERAGE.tsv's mtime is an artefact
            // of merge order rather than of blindness (measured 2026-11-26: relay, ledger 11:14:45
            // vs map 11:34:35, and the relapse disappeared on merge). When lane ledgers exist the
            // ordering is checked on them, and every map artefact counts toward the anchor.
            const ledgerEngine = readdirSync(dir).filter((n) => /^lane-.*rows\.tsv$/.test(n)).sort();
            const hyp = ["HYPOTHESES.md", "HYPOTHESES.seed.json", "CLAIMS.tsv", ...(ledgerEngine.length ? ledgerEngine : ["COVERAGE.tsv"])]
                .map((n) => join(dir, n))
                .filter((p) => existsSync(p));
            const anchors = [mapPath, pathsPath, ...beside.map((d) => join(d, "PATHS.tsv"))].filter((p) => p && existsSync(p) && mtime(p) > 0).map((p) => mtime(p));
            const anchor = anchors.length ? Math.min(...anchors) : 0;
            if (anchor > 0) {
                for (const p of hyp) {
                    if (mtime(p) > 0 && mtime(p) < anchor) problems.push(`${basename(p)} predates the map (written before the target was mapped)`);
                }
            } else if (hyp.length > 0) {
                notes.push(`${hyp.length} hypothesis/coverage file(s) exist without an anchor map; ordering could not be checked`);
            }

            // 3b. duplicate risk: the program's own prior submissions and vendor audits.
            // A duplicate pays zero whatever the arithmetic, so a run without a marks file
            // (or a stated bounded negative) carries an unmeasured duplicate risk.
            const marksPath = join(dir, "SUBMITTED-MARKS.tsv");
            let marks = 0;
            if (existsSync(marksPath)) {
                marks = readFileSync(marksPath, "utf8").trim().split("\n").slice(1).filter((l) => l.trim()).length;
                notes.push(`SUBMITTED-MARKS.tsv: ${marks} recorded shape(s)`);
            } else if (/submitted:\s*none-recorded/i.test(declared)) {
                notes.push("no SUBMITTED-MARKS.tsv, declared 'submitted: none-recorded' in MAP-NOTES.md");
            } else {
                problems.push("no SUBMITTED-MARKS.tsv: duplicate risk is unmeasured (a duplicate pays zero whatever the arithmetic); record the program's prior submissions and vendor audits, or write 'submitted: none-recorded' in MAP-NOTES.md after a bounded search");
            }

            // 3c. capability closure: on a fresh run (no rows yet) the value-exit surface must be
            // measured before rows are spent on it. A depository/bridge/lending target whose every
            // exit needs a trusted role cannot convert a band, and 40 rows on closed surface is the
            // expensive way to learn that. Measured on relay 2026-11-23: privilege_closure gave
            // 49 value exits -> unprivileged 18 (caller's own value), capability-closed 14,
            // unknown 16 non-public internals, OPEN 0.
            const covPath = join(dir, "COVERAGE.tsv");
            // A parallel round writes one ledger per arm and merges into COVERAGE.tsv last, so a gate
            // that reads only the merge reports a measured window as unmeasured (measured 2026-11-26:
            // relay, 28 lane rows the window and unbound checks could not see).
            const laneFiles = readdirSync(dir).filter((n) => /^lane-.*rows\.tsv$/.test(n)).sort();
            const laneLines = laneFiles.flatMap((n) => readFileSync(join(dir, n), "utf8").split("\n").slice(1).filter((l) => l.trim().length > 0));
            let rowCount = laneLines.length;
            if (existsSync(covPath)) {
                rowCount += readFileSync(covPath, "utf8").trim().split("\n").slice(1).filter((l) => l.trim()).length;
            }
            if (laneFiles.length) notes.push(`ledger=lane-aware (${laneFiles.length} lane file(s), ${laneLines.length} lane row(s) joined with COVERAGE.tsv)`);
            const privilegePath = join(dir, "PRIVILEGE.tsv");
            if (rowCount === 0) {
                if (existsSync(privilegePath)) {
                    notes.push("PRIVILEGE.tsv: capability closure measured before rows");
                } else if (/capability:\s*(closed|not-measured|by-design)/i.test(declared)) {
                    notes.push("no PRIVILEGE.tsv, capability declared in MAP-NOTES.md");
                } else {
                    problems.push("no PRIVILEGE.tsv and no rows yet: the capability closure is unmeasured, so no row can say whether its value exit is obtainable by an untrusted address; run privilege_closure (root, out=<run>) or write 'capability: not-measured' in MAP-NOTES.md");
                }
            }

            // 3d. interleaving windows: a run that dispositions only per-function sites has not opened
            // the class where the critical bands hide. axiom_report names every function that writes
            // state and makes an external call in the same body; each of those must carry a row (the
            // window was tested) or the run must declare the waiver. Measured on relay 2026-11-23:
            // 8 windows named across 90 rows, and the only converted band (R-082) sat on the window
            // RelayExecutor.sol:295.
            const axiomsPath = join(dir, "AXIOMS.md");
            if (rowCount > 0 && existsSync(axiomsPath)) {
                const ax = readFileSync(axiomsPath, "utf8").split("\n");
                const start = ax.findIndex((l) => /^##\s*4\./.test(l));
                const windows = [];
                if (start >= 0) {
                    for (let i = start + 1; i < ax.length; i++) {
                        const l = ax[i];
                        if (/^##\s/.test(l)) break;
                        const m = l.match(/^-\s+([^\s:]+):(\d+)\s+(\w+)/);
                        if (m) windows.push({ file: m[1], line: m[2], fn: m[3] });
                    }
                }
                // A value-then-call window is the same class with a transfer instead of a state
                // write: value leaves the contract and only then is a caller-chosen target called.
                // axiom_report's section 4 cannot name it (no state write), and the round's only
                // converted band sat on exactly such a function, so the window set is the union.
                const mapDirs = [join(dir, "map"), join(dir, "maps")].filter((d) => existsSync(d));
                for (const md of mapDirs) {
                    for (const pkg of readdirSync(md)) {
                        const pp = join(md, pkg, "PATHS.tsv");
                        if (!existsSync(pp)) continue;
                        for (const line of readFileSync(pp, "utf8").split("\n").slice(1)) {
                            const c = line.split("\t");
                            if (c.length < 9) continue;
                            const calls = c[8] || "";
                            const value = /(^|,)(HUB\.transfer|HUB\.transferFrom|transfer|transferFrom|safeTransfer|safeTransferFrom|mint|burn)(,|$)/.test(calls);
                            const dynamicCall = /(^|,)(ICallResolver|execute|call|delegatecall|multicall|aggregate3|staticcall)(,|$)/.test(calls);
                            if (value && dynamicCall && c[1] && c[3]) windows.push({ file: c[0], line: c[1], fn: c[3], kind: "value-then-call" });
                        }
                    }
                }
                const covSeed = existsSync(covPath) ? readFileSync(covPath, "utf8").trim().split("\n").slice(1).filter((l) => l.trim()) : [];
                const rows = [...covSeed, ...laneLines];
                const untested = windows.filter((w) => !rows.some((r) => r.split("\t").some((cell) => cell.includes(w.file) || w.file.endsWith(cell.trim())) && r.includes(w.fn)));
                const waiver = /windows:\s*waived=\d+\s+reason=/i.test(declared);
                if (windows.length && untested.length) {
                    const list = untested.slice(0, 6).map((w) => `${w.file}:${w.line} ${w.fn}`).join(", ");
                    if (waiver) notes.push(`interleaving windows: ${untested.length}/${windows.length} without a row, waived in MAP-NOTES.md`);
                    else problems.push(`interleaving windows unmeasured: ${untested.length}/${windows.length} window(s) named in AXIOMS.md carry no row (${list}) - the window class is where a critical hides; test each window and record the row, or write 'windows: waived=<n> reason=<why>' in MAP-NOTES.md`);
                } else if (windows.length) {
                    notes.push(`interleaving windows: ${windows.length} named, each carries a row`);
                }
            }

            // 3e. unbound recipient: axiom_report section 7 names every function that pays an
            // address-typed parameter no typed-data string covers, with the role that decides who may
            // choose it and the entry that reaches it. A candidate whose role or entry is any-user is
            // the paying class: it must carry an EXECUTED row (evidence>=3) or the run declares the
            // waiver. Measured on relay 2026-11-23: 4 candidates, 1 any-user entry, and that candidate
            // is the filed HIGH R-082; the other 3 closed on a body guard the map did not carry.
            if (rowCount > 0 && existsSync(axiomsPath)) {
                const ax2 = readFileSync(axiomsPath, "utf8").split("\n");
                const s7 = ax2.findIndex((l) => /^##\s*7\./.test(l));
                // The live set is DATA, not a word in this file: the same taxonomy the report prints
                // (`config/role-natures.tsv`) decides which nature can pay. With no table the gate
                // falls back to any-user, so a missing file does not silently widen the gate.
                const liveNatures = (() => {
                    try {
                        const L = readFileSync(join(base, "config/role-natures.tsv"), "utf8").split("\n").filter((x) => x.trim() !== "");
                        const h = L[0].split("\t").map((x) => x.trim());
                        const rows2 = L.slice(1).map((l) => Object.fromEntries(h.map((k, i) => [k, String(l.split("\t")[i] ?? "").trim()])));
                        const live = rows2.filter((r) => /^live/.test(r.gate_action)).map((r) => r.nature);
                        return new Set(live.length ? live : ["any-user"]);
                    } catch { return new Set(["any-user"]); }
                })();
                const unbound = [];
                if (s7 >= 0) {
                    for (let i = s7 + 1; i < ax2.length; i++) {
                        const l = ax2[i];
                        if (/^##\s/.test(l)) break;
                        const m = l.match(/^-\s+([^\s:]+):(\d+)\s+(\w+)\s+pays\s+(\w+)/);
                        if (!m) continue;
                        const nat = l.match(/nature=([\w-]+)/);
                        const live = nat ? liveNatures.has(nat[1]) : /(role|entry-role)=any-user/.test(l);
                        unbound.push({ file: m[1], line: m[2], fn: m[3], param: m[4], live, nature: nat ? nat[1] : "any-user" });
                    }
                }
                const live = unbound.filter((u) => u.live);
                const covSeed2 = existsSync(covPath) ? readFileSync(covPath, "utf8").trim().split("\n").slice(1).filter((l) => l.trim()) : [];
                const covRows = [...covSeed2, ...laneLines];
                const executed = (u) => covRows.some((r) => {
                    const c = r.split("\t");
                    const cites = c.some((cell) => cell.includes(u.file) || u.file.endsWith(cell.trim()));
                    return cites && r.includes(u.fn) && Number(c[10]) >= 3;
                });
                const open = live.filter((u) => !executed(u));
                const waiver2 = /unbound:\s*waived=\d+\s+reason=/i.test(declared);
                if (live.length && open.length) {
                    const list = open.slice(0, 6).map((u) => `${u.file}:${u.line} ${u.fn}(pays ${u.param})`).join(", ");
                    if (waiver2) notes.push(`unbound recipient: ${open.length}/${live.length} without an executed row, waived in MAP-NOTES.md`);
                    else problems.push(`unbound recipient unmeasured: ${open.length}/${live.length} candidate(s) with a permissionless nature carry no executed row (${list}) - a value transfer to a caller-chosen recipient that no signature binds is the paying class; reach it with no role and record the delta, or write 'unbound: waived=<n> reason=<why>' in MAP-NOTES.md`);
                } else if (live.length) {
                    notes.push(`unbound recipient: ${live.length} permissionless candidate(s), each carries an executed row`);
                }
            }

            // 3f. hypothesis discipline (operator, 2026-11-23): a hypothesis is not free text. The
            // three refusals are (1) a problem in code that does not exist, (2) a harm that lands on
            // the actor himself or on the attacker, (3) the same shape as (2) wearing another word.
            // A hypothesis is only admissible when it cites a real in-scope line and names a victim
            // that is NOT the actor: any-user, third party, protocol, or another holder.
            const hypPath = join(dir, "HYPOTHESES.md");
            if (existsSync(hypPath)) {
                let inScope = [];
                const isp = join(dir, "IN-SCOPE.txt");
                if (existsSync(isp)) inScope = readFileSync(isp, "utf8").split("\n").map((s) => s.trim()).filter(Boolean);
                const SELF_VICTIM = /\bvictim\s*=\s*(self|attacker|caller|signer|the-actor)\b/i;
                const PRECOND = /\b(precondition|requires)\s*=\s*(role|privileged|admin|owner|operator|whitelist|registered)\b/i;
                const entries = readFileSync(hypPath, "utf8").split("\n").filter((l) => /^\s*(?:[-*]|H\d+[.:)])\s+\S/.test(l));
                let checked = 0;
                for (const e of entries) {
                    checked++;
                    const cite = e.match(/([A-Za-z0-9_./-]+\.(?:sol|rs|move|cairo|ts|js|go|py|vy|sway)):(\d+)/);
                    if (!cite) {
                        problems.push(`hypothesis without a file:line — "a problem in code that does not exist" is refused: ${e.trim().slice(0, 90)}`);
                        continue;
                    }
                    const [, file, lineNo] = cite;
                    const hit = inScope.find((p) => p.endsWith(file) || p === file);
                    const abs = hit ? join(base, hit) : join(dir, file);
                    if (!hit && !existsSync(abs)) {
                        problems.push(`hypothesis cites ${file}:${lineNo} which is not in IN-SCOPE.txt and does not exist (fabricated surface)`);
                        continue;
                    }
                    const resolved = hit ? join(base, hit) : abs;
                    if (existsSync(resolved)) {
                        const n = readFileSync(resolved, "utf8").split("\n").length;
                        if (Number(lineNo) > n) problems.push(`hypothesis cites ${file}:${lineNo} but that file has ${n} line(s) (line does not exist)`);
                    }
                    if (SELF_VICTIM.test(e)) problems.push(`hypothesis harm lands on the actor himself (victim=self/attacker): not a finding: ${e.trim().slice(0, 90)}`);
                    if (PRECOND.test(e)) problems.push(`hypothesis needs a privileged precondition to exist: a precondition is a band, not a hypothesis: ${e.trim().slice(0, 90)}`);
                }
                if (checked) notes.push(`HYPOTHESES.md: ${checked} hypothesis(ies) checked for real surface and non-self victim`);
            }

            // 3g. eyes (operator, 2026-11-23: "matanya ... paling jarang dipakai dan malah pakai
            // grep"). A run that has rows but no index artefact was hunted with a text search, so
            // its surface is whatever the search returned. The eyes are the run's own map plus one
            // of the generated indexes: ATLAS.json (atlas), codebook/index.json (codebook_build) or
            // a codebook book directory. A run that has not built them yet declares it, once.
            const rowsTsv = join(dir, "COVERAGE.tsv");
            const declaresNoEyes = /eyes:\s*waived=\d+\s*reason=\S/i.test(declared + "\n" + (existsSync(join(dir, "MAP-NOTES.md")) ? readFileSync(join(dir, "MAP-NOTES.md"), "utf8") : ""));
            if (existsSync(rowsTsv)) {
                const rowLines = readFileSync(rowsTsv, "utf8").split("\n").filter((l) => l.trim()).length - 1;
                const eyeArtefacts = [
                    join(dir, "ATLAS.json"),
                    join(dir, "codebook", "index.json"),
                    join(dir, "SIGHT.md"),
                    join(dir, "SCOPE.md"),
                ].filter((p) => existsSync(p));
                if (rowLines > 0 && eyeArtefacts.length === 0 && !declaresNoEyes) {
                    problems.push(
                        `eyes: the run carries ${rowLines} row(s) and no index artefact (ATLAS.json, codebook/index.json, SIGHT.md); ` +
                            `build them with atlas(run=<run>) and codebook_build, or declare "eyes: waived=<n> reason=<why>" in MAP-NOTES.md — ` +
                            `a surface that came from a text search is whatever the search returned`,
                    );
                } else if (rowLines > 0 && eyeArtefacts.length) {
                    notes.push(`eyes: ${eyeArtefacts.map((p) => basename(p)).join(", ")}`);
                }
            }

            // 3h. proof-code style (operator, 2026-11-24: code comments and the code itself began to
            // look foreign after the instruction split). The rule lives in docs/FINDING-PACKAGE.md and
            // is not negotiable: a PoC or a harness test is expert-plain code — no `///` NatSpec, no
            // `// //` double comment, no internal tags (R01/C02/NAVI-R01), at most five `//` lines per
            // file. Nothing in a package or a harness should read like a generated report.
            const codeRoots = [join(dir, "harness", "test"), join(dir, "harness", "script"), join(dir, "_poc", "deliverables")];
            const styleHits = [];
            // A harness that the router set up next to a run carries COPIES of the target's own test tree
            // (foundry ignores absolute remappings, so the only working shape is copies). Those files are
            // target source, not our proof: linting them reports the vendor's NatSpec as our generated style.
            // Measured 2026-11-26 on audits/v4lend-live-20261126: 62 files flagged, all of them copies of
            // targets/v4lend/test, while the four of our own tests carry zero /// lines.
            const copiedHashes = new Set();
            const targetsRoot = join(base, "targets");
            if (existsSync(targetsRoot)) {
                const walkTargetTests = (p, depth) => {
                    if (depth > 6 || !existsSync(p)) return;
                    let entries = [];
                    try { entries = readdirSync(p, { withFileTypes: true }); } catch { return; }
                    for (const ent of entries) {
                        const child = join(p, ent.name);
                        if (ent.isDirectory()) {
                            if (/(?:^|[\\/])(?:node_modules|lib|_deps|\.git|out|cache)[\\/]/.test(child)) continue;
                            walkTargetTests(child, depth + 1);
                        } else if (/\.(sol|rs)$/i.test(ent.name) && /[\\/]test[\\/]/.test(child)) {
                            try { copiedHashes.add(createHash("sha256").update(readFileSync(child)).digest("hex")); } catch { /* unreadable copy is not evidence */ }
                        }
                    }
                };
                for (const repo of readdirSync(targetsRoot, { withFileTypes: true })) {
                    if (repo.isDirectory()) walkTargetTests(join(targetsRoot, repo.name), 0);
                }
            }
            let copiedSkipped = 0;
            const walkSol = (p) => {
                if (!existsSync(p)) return;
                for (const ent of readdirSync(p, { withFileTypes: true })) {
                    const child = join(p, ent.name);
                    if (ent.isDirectory()) {
                        if (/(?:^|[\\/])(?:node_modules|@openzeppelin|vendor|lib|_deps|\.git)[\\/]/.test(child)) continue;
                        walkSol(child);
                    } else if (/\.(sol|rs)$/i.test(ent.name)) {
                        const body = readFileSync(child, "utf8");
                        if (copiedHashes.has(createHash("sha256").update(body).digest("hex"))) { copiedSkipped += 1; continue; }
                        const lines = body.split("\n");
                        const natspec = lines.filter((l) => /^\s*\/\/\//.test(l)).length;
                        const double = lines.filter((l) => /^\s*\/\/\s*\/\//.test(l)).length;
                        const banner = lines.filter((l) => /^\s*\/\/\s*(R\d{2,}|C\d{2,}|NAVI-|AUDIT-|FINDING-|ROW-)/.test(l)).length;
                        const comments = lines.filter((l) => /^\s*\/\//.test(l)).length;
                        const rel = child.slice(join(base, "").length).replace(/^\/+/, "");
                        const isPoC = /_poc[\\/]deliverables[\\/]/.test(rel) && /(?:^|[\\/])poc\.(sol|rs)$/i.test(rel);
                        const why = [];
                        if (natspec) why.push(`${natspec}x /// NatSpec`);
                        if (double) why.push(`${double}x // //`);
                        if (banner) why.push(`${banner}x internal tag`);
                        if (isPoC && comments > 5 && !natspec) why.push(`${comments} comment lines (max 5)`);
                        if (why.length) styleHits.push(`${rel}: ${why.join(", ")}`);
                    }
                }
            };
            for (const r of codeRoots) walkSol(r);
            if (styleHits.length) {
                problems.push(
                    `proof-code style: ${styleHits.length} file(s) read like generated text — ` +
                        `${styleHits.slice(0, 6).join("; ")}${styleHits.length > 6 ? "; …" : ""}. ` +
                        `A PoC and a harness test are expert-plain code: no /// NatSpec, no // //, no internal tag, at most five // lines`,
                );
            } else if (codeRoots.some((r) => existsSync(r))) {
                notes.push(`proof-code style: harness/_poc carry plain // comments only${copiedSkipped ? ` (${copiedSkipped} file(s) skipped as byte copies of target tests)` : ""}`);
            }

            // 3i. a row states a defect, it does not ask a question (operator, 2026-11-24: "kenapa
            // kalian selalu mikir dan mempertanyakan ketika audit apakah di area atau kode program
            // ... ada critical ... maksud ku di sini cacat logika malah mempertanyakan"). A claim that
            // asks whether the code is exploitable, or a hypothesis that asks whether it qualifies,
            // leaves the decision to the judge and records no defect: the object is the wrong
            // arithmetic — site A assumes X, site B enforces Y, the order makes the sum wrong.
            // A question mark inside a URL, a JSON-RPC path or a shell snippet is not a question.
            const asksBand = /\b(?:is|was|could|might|can)\s+(?:this|it|that)\s+(?:a\s+|an\s+)?(?:critical|high|bug|exploitable|valid|reportable|finding)\b|\bdoes\s+(?:this|it)\s+qualify\b|\bapakah\b/i;
            const questionRows = [];
            const rowFile = existsSync(rowsTsv) ? readFileSync(rowsTsv, "utf8") : "";
            for (const line of rowFile.split("\n").slice(1)) {
                if (!line.trim()) continue;
                const cells = line.split("\t");
                if (cells.length < 14) continue;
                const claim = cells.slice(13).join(" ");
                const bare = claim.replace(/https?:\/\/\S+/g, " ").replace(/\S*\?\S*/g, " ");
                const endsQuestion = /\?\s*$/.test(bare.trim());
                if (endsQuestion || asksBand.test(claim)) questionRows.push(`${cells[0]}: ${claim.trim().slice(0, 90)}`);
            }
            const hypText = existsSync(join(dir, "HYPOTHESES.md")) ? readFileSync(join(dir, "HYPOTHESES.md"), "utf8") : "";
            const askedHyp = hypText.split("\n").filter((l) => /^\s*[-*]/.test(l) && (asksBand.test(l) || /\?\s*$/.test(l.replace(/\S*\?\S*/g, " "))));
            if (questionRows.length || askedHyp.length) {
                problems.push(
                    `a row states a defect, it does not ask: ${questionRows.slice(0, 3).join("; ") || "—"}` +
                        `${askedHyp.length ? `; ${askedHyp.length} hypothesis line(s) ask whether the defect qualifies` : ""}. ` +
                        `Write what the program computes wrong (two sites or one site and one step, the shared state, the order); the band is decided by the gates, not by the question`,
                );
            } else if (rowFile) {
                notes.push("rows state defects: no claim or hypothesis asks whether it qualifies");
            }

            // 4. judge leakage
            // 3j. an unknown is settled by a source, not by prose (operator, 2026-11-25: when the code
            // cannot answer — who holds a role, which area a signature covers, what the deployed
            // parameter is, what the program's own docs call intended — the environment goes and finds
            // the answer and keeps the citation, instead of re-arguing it). A run may carry `unknown:`
            // lines; each one needs a settled record in <run>/SOURCES/ (external_fact writes it and
            // verifies the quote against the fetched page), or the run states research: waived=<n>
            // reason=<what settles it later>.
            const unknownLines = [];
            for (const [label, body] of [["HYPOTHESES.md", hypText], ["COVERAGE.tsv", rowFile]]) {
                for (const line of String(body ?? "").split("\n")) {
                    if (/\bunknown:\s*\S/i.test(line)) unknownLines.push(`${label}: ${line.trim().slice(0, 90)}`);
                }
            }
            const srcDir = join(dir, "SOURCES");
            const settled = existsSync(srcDir)
                ? readdirSync(srcDir).filter((f) => f.endsWith(".md")).filter((f) => /verdict:\s*settled/i.test(readFileSync(join(srcDir, f), "utf8")))
                : [];
            const waived = (() => {
                for (const f of ["MAP-NOTES.md", "HYPOTHESES.md", "CLOSE.md", "ROUND-CLOSE.md"]) {
                    const p = join(dir, f);
                    if (!existsSync(p)) continue;
                    const m = readFileSync(p, "utf8").match(/research:\s*waived=(\d+)\s*reason=(.+)/i);
                    if (m) return { n: Number(m[1]), reason: m[2].trim() };
                }
                return null;
            })();
            if (unknownLines.length && settled.length === 0 && !waived) {
                problems.push(
                    `an unknown is settled with a source, not an opinion: ${unknownLines.length} line(s) carry unknown: ` +
                        `(${unknownLines.slice(0, 2).join(" ; ")}) and ${basename(dir)}/SOURCES holds no settled record. ` +
                        `Call external_fact run=${basename(dir)} on the page that answers it (the quote is verified against the ` +
                        `fetched text), or record research: waived=<n> reason=<what settles it later>`,
                );
            } else if (unknownLines.length) {
                notes.push(`unknowns: ${unknownLines.length} line(s); sources settled=${settled.length}${waived ? `, waived=${waived.n} (${waived.reason})` : ""}`);
            }

            const sandbox = String(args?.sandbox ?? "").trim();
            if (sandbox) {
                const sb = join(base, sandbox.startsWith("/") ? "" : "sandboxes", sandbox);
                if (!existsSync(sb)) problems.push(`sandbox ${sb} does not exist`);
                else {
                    const leaks = judgeLeaks(sb);
                    for (const leak of leaks) problems.push(`JUDGE LEAK: ${leak}`);
                    notes.push(`sandbox scanned: ${sb}`);
                }
            }

            const lines = [
                `blind_guard: ${basename(dir)} (build ${BUILD})`,
                `artifacts: TARGET-TYPE.md=${existsSync(typePath) ? "yes" : "no"} map=${mapPath ? "yes" : "no"} ` +
                    `hypotheses=${hyp.length} marks=${marks} sandbox=${sandbox || "(not given)"}`,
                "",
                ...notes.map((n) => `note: ${n}`),
                ...problems.map((p) => `- ${p}`),
                "",
                problems.length === 0
                    ? "VERDICT: PASS — artifacts exist, hypotheses follow the map, no judge in the sandbox"
                    : `VERDICT: BLIND — ${problems.length} relapse(s); a coverage ratio from this run is not a measurement`,
            ];
            return cap(lines.join("\n"));
        },
    });

    add({
        name: "actor_census",
        description:
            "Record and validate the actor census a target must have before any hypothesis: every actor categorised as unprivileged (any address, any token holder, any LP, any borrower, any caller of a public entry) or privileged (owner, admin, operator, guardian, timelock, multisig, keeper, relayer, curator, governance). A finding whose trigger or test needs a privileged actor is refused unless the role itself is obtainable permissionlessly. Also reports every other artifact the round must record, present or missing.",
        parameters: {
            run: { type: "string", required: true, description: "Run directory under audits/." },
            write: { type: "boolean", description: "Write ACTORS.tsv skeleton when missing (default false)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf();
            const raw = String(args?.run ?? "").trim();
            if (!raw) return "actor_census: run is required";
            const direct = raw.startsWith("/") ? raw : join(base, raw);
            const dir = existsSync(direct) ? direct : join(base, raw.startsWith("/") ? "" : "audits", raw);
            if (!existsSync(dir)) return `actor_census: no directory ${dir}`;
            const actorsPath = join(dir, "ACTORS.tsv");
            const PRIV = /\b(owner|admin|administrator|operator|guardian|governance|timelock|multisig|keeper|relayer|manager|curator|strategist|treasury)\b/i;
            const lines = [`actor_census: ${basename(dir)}`];
            if (!existsSync(actorsPath)) {
                if (args?.write) {
                    const skeleton = [
                        "actor_id\tparticipant\tcategory\twho\thow_obtained\tentry_points\ttest_can_use\tnotes",
                        "U1\tattacker\tunprivileged\tany address with no role\tpermissionless\t<the entry the attack walks>\tyes\tmoves first; holds no role (config/participants.tsv)",
                        "U2\tother\tunprivileged\tany user or solver doing the documented flow\tpermissionless\t<deposit/fill/refund/withdraw>\tyes\tcarries the harm while behaving as documented",
                        "P1\ttrust\tprivileged\toracle signer | allocator MPC | security council\trole\t<the entries it authorises>\tno\thonest by assumption; a claim that needs P to deviate is a centralization note",
                    ].join("\n") + "\n";
                    writeFileSync(actorsPath, skeleton, "utf8");
                    lines.push(`wrote ${actorsPath} (fill one row per actor; a privileged row cannot carry a finding)`);
                } else {
                    lines.push("MISSING ACTORS.tsv: the actors are not categorised, so no claim can be shown to be permissionless");
                }
            } else {
                const all = readFileSync(actorsPath, "utf8").split(/\r?\n/).filter((l) => l.trim());
                const head = (all[0] ?? "").split("\t").map((h) => h.trim().toLowerCase());
                const at = (name) => head.indexOf(name);
                const rows = all.slice(1);
                const cell = (l, name) => { const i = at(name); return i >= 0 ? (l.split("\t")[i] ?? "") : ""; };
                const bad = rows.filter((l) => {
                    const category = cell(l, "category").toLowerCase();
                    const how = (cell(l, "how_obtained") || cell(l, "how")).toLowerCase();
                    const testCanUse = cell(l, "test_can_use").toLowerCase();
                    return category === "privileged" && testCanUse !== "no" && !/compromise|permissionless/.test(how);
                });
                lines.push(`ACTORS.tsv: ${rows.length} row(s); ${bad.length} privileged row(s) that a test could use`);
                for (const l of bad.slice(0, 8)) lines.push(`- REFUSE privilege finding: ${l.split("\t").slice(0, 4).join(" | ")}`);
                // The three participants (operator 2026-11-25, config/participants.tsv): a census that
                // names no attacker, no ordinary user, or no trusted role has not said who is in the room.
                const parts = rows.map((l) => cell(l, "participant").toLowerCase()).filter(Boolean);
                const kinds = [...new Set(parts.map((p) => p.replace(/\..*$/, "")))];
                for (const [k, why] of [["u1", "the attacker (a user with no role)"], ["u2", "the ordinary other user (behaving as documented)"], ["p", "the trusted-role set (honest by assumption)"]]) {
                    if (!kinds.includes(k)) lines.push(`- MISSING participant ${k.toUpperCase()}: ${why} — config/participants.tsv names the three who must be in the room, and a census without ${k.toUpperCase()} has not answered who moves first and who pays`);
                }
                if (kinds.length) lines.push(`participants: ${kinds.join(", ")}`);
            }
            const required = [
                ["IN-SCOPE.txt", "files the program lists"],
                ["OUT-OF-SCOPE.tsv", "files read but excluded, with the reason"],
                ["ACTORS.tsv", "actor census, privileged vs unprivileged"],
                ["ASSETS.tsv", "asset at risk and its owner, per surface"],
                ["ENTRYPOINTS.tsv", "public entries and who can reach them"],
                ["INVARIANTS.tsv", "invariant per mechanism, with the condition that enforces it"],
                ["TARGET-TYPE.md", "type, pays, default_blind, mismatch_rows"],
                ["MAP-NOTES.md", "how the map was built, and what it could not parse"],
                ["COVERAGE.tsv", "one row per site with actor, path, guard, verdict"],
                ["FIXTURES.md", "the harness that exists, and the double each gap needs"],
                ["JUDGE-EXCLUSION.md", "what was kept out of the arm sandbox, and the scan result"],
            ];
            lines.push("", "## artifacts the round must record");
            for (const [f, why] of required) lines.push(`${existsSync(join(dir, f)) ? "present" : "MISSING"}\t${f}\t${why}`);
            return cap(lines.join("\n"));
        },
    });
}
