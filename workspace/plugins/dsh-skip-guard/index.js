/**
 * dsh-skip-guard — measure what a round jumped over, instead of a coverage percentage.
 *
 * A coverage number answers "how many rows closed". It cannot answer the two questions
 * that decide whether a critical is lost:
 *
 *   1. Which in-scope file has no row at all? A jump over code leaves no trace in a
 *      ratio; it only shows up as a file that never appears.
 *   2. Which claim's proof is a setup step? A converted row whose evidence has no
 *      executed command, or whose harm is a revert, is not proof of the harm.
 *
 * skip_guard reads IN-SCOPE.txt and COVERAGE.tsv of one run and prints the gap list:
 * files with zero rows, converted rows without executed evidence or a control,
 * precondition-shaped harms, thin `analysed` rows, and duplicate surfaces.
 */
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join, basename } from "node:path";
import { spawnSync } from "node:child_process";
import z from "@deepseek-ai/schemastery";
import { defineTool } from "@deepseek-ai/dsh-tools";

export const name = "skip-guard";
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
const REVERT_ONLY = /^(revert|reverts|reverting|fails?|failing|blocked|cannot (call|execute)|gas|dos)\b/i;

function tsv(path) {
    if (!existsSync(path)) return null;
    const lines = readFileSync(path, "utf8").split(/\r?\n/).filter((l) => l.trim());
    const header = (lines[0] ?? "").split("\t").map((h) => h.trim());
    const rows = lines.slice(1).map((line) => {
        const cells = line.split("\t");
        return Object.fromEntries(header.map((h, i) => [h, (cells[i] ?? "").trim()]));
    });
    return { header, rows };
}

/** "vaults/sources/x.move:120" -> "vaults/sources/x.move" */
function surfaceFile(surface) {
    return String(surface ?? "").split(":")[0].trim();
}

export async function apply(ctxEnv, config) {
    const add = (tool) => ctxEnv.tools.register(defineTool(tool));
    const rootOf = () => process.env.DSH_AUDIT_ROOT ?? config?.root ?? "/root/SMART_CONTRACT_AUDIT";

    add({
        name: "skip_guard",
        description:
            "Answer what a round did not look at, from the run's own artifacts: in-scope files with zero rows (a jump over code leaves no trace in a coverage ratio), converted rows with no executed evidence or no negative control, harms that are a revert or a blocked sequence (rule 23), thin analysed rows missing actor/path/guard, analysed/refuted rows with no executed evidence (a source-readable guard is a hypothesis until a test shows it firing), executed rows whose cited trace does not exist, has no passing suite line, or does not contain the measured number the claim quotes, and duplicate surfaces. Use before claiming accuracy or closing a round.",
        parameters: {
            run: { type: "string", description: "Run directory under audits/, e.g. audits/cetus-sui-20261113." },
            limit: { type: "number", description: "Max gaps per list (default 12)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: text(v) }] },
        async execute(args) {
            const base = rootOf();
            const raw = String(args?.run ?? "").trim();
            if (!raw) return "skip_guard: run is required (a directory under audits/)";
            const dir = raw.startsWith("/")
                ? raw
                : join(base, "audits", raw.replace(/^\.\//, "").replace(/^audits\//, ""));
            const coverage = tsv(join(dir, "COVERAGE.tsv"));
            if (!coverage) return `skip_guard: no COVERAGE.tsv in ${dir}`;
            const scopePath = join(dir, "IN-SCOPE.txt");
            const scope = existsSync(scopePath)
                ? readFileSync(scopePath, "utf8").split(/\r?\n/).map((l) => l.trim()).filter((l) => l && !l.startsWith("#"))
                : [];
            const limit = Number(args?.limit ?? 12);

            const covered = new Set(coverage.rows.map((r) => surfaceFile(r.surface)).filter(Boolean));
            const byFile = new Map();
            for (const r of coverage.rows) {
                const f = surfaceFile(r.surface);
                if (!f) continue;
                byFile.set(f, (byFile.get(f) ?? 0) + 1);
            }

            // 1. files never touched
            const untouched = scope
                .map((entry) => entry.split(/\s+/)[0])
                .filter((f) => f && !covered.has(f) && ![...covered].some((c) => c.endsWith(f) || f.endsWith(c)));

            // The eyes are the index, not a keyword: a site that the run's own map carries came from the
            // map even when the row did not type `eyes=`. Measured 2026-11-26 on the v4lend run: two
            // converted rows were reported as "no eyes=" while both surfaces sit in map/src/PATHS.tsv.
            const mappedFiles = new Set();
            try {
                for (const pkg of readdirSync(join(dir, "map"), { withFileTypes: true })) {
                    if (!pkg.isDirectory()) continue;
                    const paths = join(dir, "map", pkg.name, "PATHS.tsv");
                    if (!existsSync(paths)) continue;
                    for (const line of readFileSync(paths, "utf8").split(/\r?\n/).slice(1)) {
                        const f = line.split("\t")[0]?.trim();
                        if (f) mappedFiles.add(f.replace(/^\.\//, ""));
                    }
                }
            } catch {
                // no map in this run: the claim token is then the only evidence of eyes
            }
            // 2. converted rows with weak proof
            const weakProof = coverage.rows.flatMap((r) => {
                if ((r.verdict ?? "").toLowerCase() !== "converted") return [];
                const ev = `${r.evidence ?? ""} ${r.attempt ?? ""} ${r.claim ?? ""}`;
                const executed = /exit=|-vvvv|\[PASS\]|log=|forge test|move test|sui move test|cargo test|anchor test|go test|hardhat test|npx hardhat test|yarn test|pnpm test|jest|snforge test/.test(ev);
                const control = /control|negatif|negative/i.test(`${r.claim ?? ""} ${r.evidence ?? ""}`);
                // Eyes-first (operator m03244/m03260): a converted row must name the index artefact it came
                // from (map/slice/codebook/atlas/eyes=). A row whose surface came only from a text search is refused.
                const surfacePath = String(r.surface ?? "").replace(/:\d+.*$/, "").trim();
                const inMap = surfacePath
                    ? [...mappedFiles].some((f) => f === surfacePath || f.endsWith("/" + surfacePath) || surfacePath.endsWith("/" + f))
                    : false;
                const eyes = /(map|slice|codebook|atlas|eyes)=/i.test(String(r.claim ?? "")) || inMap;
                const missing = [];
                if (!executed) missing.push("no executed command (exit=/log=/forge test/…)");
                if (!control) missing.push("no control named");
                if (!eyes) missing.push("no eyes= (map/slice/codebook/atlas)");
                return missing.length ? [{ row: r, missing }] : [];
            });

            // 3. precondition-shaped harm
            const preconditions = coverage.rows.filter((r) => {
                const harm = `${r.impact ?? ""} ${r.claim ?? ""}`.trim();
                return REVERT_ONLY.test(harm) || /^(1|yes|true)$/i.test(r.pre ?? "");
            });

            // 4. thin analysed rows
            const thin = coverage.rows.filter((r) => {
                if ((r.verdict ?? "").toLowerCase() !== "analysed") return false;
                const blob = `${r.attempt ?? ""} ${r.evidence ?? ""} ${r.claim ?? ""}`;
                return blob.trim().length < 40 || !/actor|caller|anyone|attacker/i.test(blob);
            });

            // 5. empty-reading rows: analysed or refuted with no executed evidence
            const emptyReading = coverage.rows.filter((r) => {
                const v = (r.verdict ?? "").toLowerCase();
                if (v !== "analysed" && v !== "refuted") return false;
                const ev = Number(String(r.evidence ?? "").trim());
                return !Number.isFinite(ev) || ev < 3;
            });

            // 6. receipts: an executed row must find its own measured number in the trace it cites
            const brokenReceipts = [];
            for (const r of coverage.rows) {
                const ev = Number(String(r.evidence ?? "").trim());
                if (!Number.isFinite(ev) || ev < 3) continue;
                const blob = `${r.claim ?? ""} ${r.attempt ?? ""}`;
                // The row contract names the executed log `log=`; `trace=` is the older spelling. A row
                // that cites either one is a receipt, and the pass line is required in one of them
                // (measured 2026-11-26: demanding trace= alone reported two executed rows as unproven).
                const refs = [...blob.matchAll(/(?:^|[\s|,;])(trace|log)=([^\s,;]+)/g)].map((m) => m[2]);
                if (!refs.length) {
                    brokenReceipts.push(`${r.id} ${r.surface} — evidence=${ev} but no trace= or log= path`);
                    continue;
                }
                let trace = "";
                let traceRef = "";
                let traceReason = "";
                for (const ref of refs) {
                    const p = ref.startsWith("/") ? ref : join(base, ref);
                    if (!existsSync(p)) {
                        traceReason = traceReason || `receipt path missing: ${ref}`;
                        continue;
                    }
                    const body = readFileSync(p, "utf8");
                    const tail = body.length > 4_000_000 ? body.slice(-4_000_000) : body;
                    if (!/Suite result:\s*ok|\[PASS\]|ALL TESTS PASSED/i.test(tail)) {
                        traceReason = traceReason || `receipt has no passing suite line: ${ref}`;
                        continue;
                    }
                    trace = tail;
                    traceRef = ref;
                    break;
                }
                if (!trace) {
                    brokenReceipts.push(`${r.id} ${r.surface} — ${traceReason || "no passing receipt"}`);
                    continue;
                }
                if (traceRef !== refs[0]) brokenReceipts.push(`${r.id} ${r.surface} — first receipt unusable, measured against ${traceRef}`);
                // A measurement usually lands in the -vv capture (log=) while trace= carries the -vvvv run,
                // so every receipt the row cites is searched, not only trace=.
                const receipts = [trace];
                for (const lm of blob.matchAll(/(?:^|[\s|,;])log=([^\s,;]+)/g)) {
                    const lp = lm[1].startsWith("/") ? lm[1] : join(base, lm[1]);
                    if (existsSync(lp)) {
                        let lt = readFileSync(lp, "utf8");
                        if (lt.length > 4_000_000) lt = lt.slice(-4_000_000);
                        receipts.push(lt);
                    }
                }
                // Only measurement-shaped tokens count: `key=NNN` / `key: NNN` always, and bare numbers of
                // six or more digits that are neither a 0x hex fragment, a hex word with a-f, nor a
                // yyyymmdd date (a run name like relay-core-20261125 is not a measurement).
                const cleaned = String(blob)
                    .replace(/0x[0-9a-fA-F]+/g, " ")
                    .replace(/hex"[0-9a-fA-F]*"/g, " ")
                    .replace(/\b[0-9a-fA-F]{6,}\b/g, (t) => (/[a-fA-F]/.test(t) || /^20\d{6}$/.test(t) ? " " : t));
                const measured = new Set();
                const isMeasurement = (n) => n.length > 1 ? !/^0\d+$/.test(n) : false;
                // Rows cite lines with `:` and measurements with `=` (delta=…, gas=…), so only the `=`
                // form is read as a measurement; a bare `symbol :NNN` is a line citation.
                for (const km of cleaned.matchAll(/(?:^|[\s|,;(])([A-Za-z_][\w.]*)=(-?\d[\d_,]*)/g)) {
                    const value = km[2].replace(/[_,]/g, "");
                    if (/\.(sol|ts|tsx|js|mjs|rs|move|go|py|json|md|toml|yaml|yml)$/i.test(km[1])) continue;
                    if (isMeasurement(value)) measured.add(value);
                }
                for (const bm of cleaned.matchAll(/\b\d{6,}\b/g)) if (isMeasurement(bm[0])) measured.add(bm[0]);
                const haystack = receipts.join("\n");
                const missing = [...measured].filter((n) => !haystack.includes(n));
                if (missing.length > 0) brokenReceipts.push(`${r.id} ${r.surface} — number(s) not in the cited receipts: ${missing.slice(0, 3).join(", ")}`);
            }

            // 7. duplicate surfaces
            const seen = new Map();
            const dupes = [];
            for (const r of coverage.rows) {
                const key = `${r.surface}|${r.invariant ?? ""}`;
                if (seen.has(key)) dupes.push(`${r.surface} (rows ${seen.get(key)} and ${r.id})`);
                else seen.set(key, r.id);
            }

            const counts = coverage.rows.reduce((acc, r) => {
                const v = (r.verdict ?? "untouched").toLowerCase();
                acc[v] = (acc[v] ?? 0) + 1;
                return acc;
            }, {});
            const list = (title, items, fmt) => {
                const lines = [`## ${title}: ${items.length}`];
                if (items.length === 0) lines.push("- none");
                for (const item of items.slice(0, limit)) lines.push(`- ${fmt(item)}`);
                if (items.length > limit) lines.push(`- … ${items.length - limit} more`);
                return lines;
            };

            const out = [
                `skip_guard: ${basename(dir)}`,
                `rows=${coverage.rows.length} in_scope_files=${scope.length || "(no IN-SCOPE.txt)"} covered_files=${byFile.size}`,
                `verdicts=${JSON.stringify(counts)}`,
                "",
                ...list("files with zero rows (jumped over code)", untouched, (f) => f),
                "",
                ...list("converted rows without executed evidence or control", weakProof, (w) => `${w.row.id} ${w.row.surface} — missing: ${w.missing.join("; ")}`),
                "",
                ...list("precondition-shaped harm (rule 23)", preconditions, (r) => `${r.id} ${r.surface} — "${(r.impact ?? r.claim ?? "").slice(0, 60)}"`),
                "",
                ...list("thin analysed rows (no actor/path named)", thin, (r) => `${r.id} ${r.surface ?? ""}`),
                "",
                ...list("analysed/refuted rows with no executed evidence (empty reading)", emptyReading, (r) => `${r.id} ${r.surface} evidence=${r.evidence ?? "?"} verdict=${r.verdict}`),
                "",
                ...list("executed rows whose cited trace does not carry their number", brokenReceipts, (s) => s),
                "",
                ...list("duplicate surface+invariant", dupes, (d) => d),
                "",
                `VERDICT: ${untouched.length + weakProof.length + preconditions.length + thin.length + emptyReading.length + brokenReceipts.length === 0 ? "no measured gap in these six classes" : `${untouched.length + weakProof.length + preconditions.length + thin.length + emptyReading.length + brokenReceipts.length} measured gap(s) — accuracy is not claimable until each is closed or ticketed`}`,
            ];
            return cap(out.join("\n"));
        },
    });

    add({
        name: "close_guard",
        description:
            "Refuse a round close that a coverage ratio cannot justify. Maps every COVERAGE surface line to the function that owns it (ROLE-MAP line ranges), so a production function with no row and no JUMP-LEDGER entry is named as abandoned. Also refuses a converted row with no victim (or a third-party victim with no measured victim_delta) and any close that claims safety without an exhausted surface. Accepts only on numbers: production, covered, abandoned, converted, gate exit.",
        parameters: {
            run: { type: "string", description: "Run directory under audits/, e.g. audits/relay-20261115." },
            limit: { type: "number", description: "Max rows per list (default 10)." },
        },
        output: { schema: { type: "string" }, render: (_a, v) => [{ type: "text", text: String(v) }] },
        execute: async (args) => {
            // one implementation: scripts/close_guard.py is the reference; this tool is a wrapper
            const base = rootOf();
            const raw = String(args?.run ?? "").trim();
            if (!raw) return "close_guard: run is required (a directory under audits/)";
            const dir = raw.startsWith("/") ? raw : join(base, raw.startsWith("audits/") ? raw : join("audits", raw));
            const r = spawnSync(process.env.DSH_PYTHON ?? "python3", [join(base, "scripts", "close_guard.py"), dir], {
                cwd: base,
                encoding: "utf8",
                timeout: 60_000,
            });
            return cap(`${r.stdout ?? ""}${r.stderr ?? ""}`.trim() || `exit=${r.status}`);
        },
    });
}
