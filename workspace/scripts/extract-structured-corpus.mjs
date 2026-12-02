import { DatabaseSync } from "node:sqlite";
import * as fs from "node:fs";
import * as path from "node:path";

// Staging extraction: structured uint/ERC/severity columns from the local corpus -> .state/staging-corpus-structured.db Scope — PARALLEL STAGING ONLY (debate4 INGEST-VERDICT: "acquire full bodies, parse, hash, dedupe, and build offline indexes in isolated staging. Keep staging invisible to every pilot arm"). This is NOT memory.db and never feeds the frozen benchmark. Sources are read-only. Honesty rules baked in: - severity_norm is a DOCUMENTED label map; severity_raw is always kept. - title-only rows NEVER receive decimals/uint guesses — those columns stay NULL unless a regex matched the actual text. - loss_usd only when the text carries an explicit "$" amount.

const CORPUS = "/home/Create AI/neuron/corpus/findings";
const RARE = "/home/Create AI/neuron/rare-skills";
const RAW_IMMUNEFI = "/home/Create AI/neuron/corpus/immunefi-reports/raw";
const OUT = "/root/SMART_CONTRACT_AUDIT/.state/staging-corpus-structured.db";

// ── documented severity label map (raw always preserved) ───────────────────
const SEV_MAP = new Map([
  ["critical", "critical"], ["c", "critical"],
  ["high", "high"], ["h", "high"], ["major", "high"],
  ["medium", "medium"], ["m", "medium"],
  ["low", "low"], ["l", "low"], ["minor", "low"],
  ["informational", "informational"], ["info", "informational"],
  ["gas", "informational"],
]);
function normSeverity(raw) {
  if (raw === null || raw === undefined) return null;
  const k = String(raw).trim().toLowerCase();
  if (!k || k === "null") return null;
  return SEV_MAP.get(k) ?? null; // unmapped -> null, counted separately
}

// ── ERC/EIP reference extraction (list, never a guess) ─────────────────────
const ERC_PATTERNS = [
  [/\bERC[-\s]?(\d{2,4})\b/gi, (m) => `ERC${m[1]}`],
  [/\bEIP[-\s]?(\d{2,4})\b/gi, (m) => `EIP${m[1]}`],
  [/\bDN404\b/gi, () => "DN404"],
  [/\bUUPS\b/g, () => "PROXY-UUPS"],
  [/\bEIP-?7702\b/gi, () => "EIP7702"],
];
function extractErcs(text) {
  const out = new Set();
  for (const [re, tag] of ERC_PATTERNS) {
    for (const m of String(text).matchAll(re)) out.add(tag(m));
  }
  return [...out].join(",") || null;
}

// ── uint/typing risk tags (only what the text actually says) ───────────────
const UINT_CHECKS = [
  [/\buint(8|16|32|64|128|256)\b/gi, (m) => `uint${m[1]}`],
  [/(?<!u)\bint(8|16|32|64|128|256)\b/gi, (m) => `int${m[1]}`],
  [/unsafe (cast|convers)/gi, () => "cast-unsafe"],
  [/\bdowncast|truncat(e|ion)/gi, () => "cast-down"],
  [/\bunchecked\b/g, () => "unchecked"],
  [/(decimals?\s*(!=|≠)\s*18|wrong decimals|decimals?\s*mismatch|non-standard uint)/gi, () => "decimals-mismatch"],
  [/\boverflow|underflow\b/gi, () => "overflow"],
  [/\brounding|precision[- ]loss\b/gi, () => "rounding"],
  [/\b\d+\*\*decimals\b/gi, () => "pow-decimals"],
];
function extractUint(text) {
  const out = new Set();
  for (const [re, tag] of UINT_CHECKS) {
    for (const m of String(text).matchAll(re)) out.add(tag(m));
  }
  return [...out].join(",") || null;
}

// ── loss: USD only when explicitly dollar-denominated ──────────────────────
function parseLossUsd(text) {
  if (!text) return null;
  const m = String(text).match(/\$\s*([\d.,]+)\s*([KMB])?/i);
  if (!m) return null;
  const mult = { K: 1e3, M: 1e6, B: 1e9 }[String(m[2] ?? "").toUpperCase()] ?? 1;
  const val = Number(String(m[1]).replace(/,/g, ""));
  return Number.isFinite(val) ? val * mult : null;
}

function* readJsonl(file) {
  const lines = fs.readFileSync(file, "utf8").split("\n");
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    if (!line) continue;
    try {
      yield [i + 1, JSON.parse(line)];
    } catch {
      yield [i + 1, { __parse_error: true, raw: line }];
    }
  }
}

if (fs.existsSync(OUT)) fs.rmSync(OUT);
const db = new DatabaseSync(OUT);
db.exec(`
PRAGMA journal_mode=WAL;
CREATE TABLE structured_findings (
  id INTEGER PRIMARY KEY,
  origin_source TEXT NOT NULL,
  source_file TEXT NOT NULL,
  source_line INTEGER,
  report_ref TEXT,
  title TEXT NOT NULL,
  target TEXT,
  severity_raw TEXT,
  severity_norm TEXT,
  severity_kind TEXT,
  severity_unmapped INTEGER NOT NULL DEFAULT 0,
  rejected INTEGER NOT NULL DEFAULT 0,
  is_duplicate INTEGER NOT NULL DEFAULT 0,
  bug_class TEXT,
  loss_raw TEXT,
  loss_usd REAL,
  poc_path TEXT,
  erc_refs TEXT,
  uint_refs TEXT,
  body_path TEXT,
  admission TEXT NOT NULL,
  source_pattern TEXT,
  report_type TEXT
);
CREATE INDEX idx_sf_sev ON structured_findings(severity_norm);
CREATE INDEX idx_sf_origin ON structured_findings(origin_source);
CREATE TABLE curriculum (
  slug TEXT PRIMARY KEY, title TEXT, vm TEXT, lang TEXT,
  chars INTEGER, code_blocks INTEGER, url TEXT
);
CREATE TABLE run_meta (k TEXT PRIMARY KEY, v TEXT);
`);

const ins = db.prepare(`INSERT INTO structured_findings
(origin_source, source_file, source_line, report_ref, title, target, severity_raw, severity_norm,
 severity_kind, severity_unmapped, rejected, is_duplicate, bug_class, loss_raw, loss_usd, poc_path,
 erc_refs, uint_refs, body_path, admission, source_pattern, report_type)
VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`);

let parseErrors = 0;
let unmapped = 0;

function addRow(r) {
  if (r.severity_raw !== undefined && r.severity_raw != null && r.severity_raw !== "" && !r.severity_norm) unmapped++;
  // node — sqlite rejects undefined/NaN at bind time — normalize everything
  const v = (x) => {
    if (x === undefined || (typeof x === "number" && !Number.isFinite(x))) return null;
    if (x !== null && typeof x === "object") return JSON.stringify(x); // arrays/objects kept raw
    return x;
  };
  ins.run(
    v(r.origin), v(r.file), v(r.line), v(r.ref), v(r.title), v(r.target),
    v(r.sevRaw), v(r.sevNorm), v(r.sevKind),
    v(r.sevRaw != null && r.sevRaw !== "" && !r.sevNorm ? 1 : 0),
    v(r.rejected ? 1 : 0), v(r.duplicate ? 1 : 0), v(r.bugClass),
    v(r.lossRaw), v(r.lossUsd), v(r.poc), v(r.erc), v(r.uint), v(r.body), v(r.admission),
    v(r.pola), v(r.reportType),
  );
}

// audit-reports.jsonl — titles only
const arFile = path.join(CORPUS, "audit-reports.jsonl");
let arCount = 0;
for (const [line, d] of readJsonl(arFile)) {
  if (d.__parse_error) { parseErrors++; continue; }
  const title = d.title ?? "";
  addRow({
    origin: "audit-reports", file: arFile, line, ref: d.ref ? `${d.firma ?? ""}:${d.ref}` : null,
    title, sevRaw: d.severity, sevNorm: normSeverity(d.severity), sevKind: d.severity == null ? "null_label" : "decided",
    bugClass: null, pola: d.pola ?? null,
    erc: extractErcs(title), uint: extractUint(title), admission: "title_only",
  });
  arCount++;
}

// immunefi.jsonl — metadata + raw body when present
const imFile = path.join(CORPUS, "immunefi.jsonl");
let imCount = 0, imBodies = 0;
for (const [line, d] of readJsonl(imFile)) {
  if (d.__parse_error) { parseErrors++; continue; }
  // d.path is already absolute when present
  const rawFallback = d.report_id ? path.join(RAW_IMMUNEFI, `${d.report_id}.md`) : null;
  let bodyAbs = d.path ? (path.isAbsolute(d.path) ? d.path : path.join("/home/Create AI/neuron/corpus", d.path)) : null;
  if (!bodyAbs || !fs.existsSync(bodyAbs)) bodyAbs = rawFallback;
  const bodyOk = bodyAbs && fs.existsSync(bodyAbs);
  if (bodyOk) imBodies++;
  const text = bodyOk ? `${d.title ?? ""} ${fs.readFileSync(bodyAbs, "utf8").slice(0, 20000)}` : (d.title ?? "");
  addRow({
    origin: "immunefi", file: imFile, line, ref: d.report_id ? String(d.report_id) : null,
    title: d.title ?? "", target: d.target ?? null, sevRaw: d.severity,
    sevNorm: normSeverity(d.severity), sevKind: d.severity == null ? "null_label" : "decided",
    rejected: d.rejected, bugClass: null, reportType: d.report_type ?? null,
    lossRaw: d.impacts ?? null,
    lossUsd: parseLossUsd(d.impacts), erc: extractErcs(text), uint: extractUint(text),
    body: bodyOk ? bodyAbs : null, admission: bodyOk ? "full_body" : "metadata",
  });
  imCount++;
}

// defihacklabs.jsonl — bug_class + loss + poc reference
const dhFile = path.join(CORPUS, "defihacklabs.jsonl");
let dhCount = 0, dhLoss = 0;
for (const [line, d] of readJsonl(dhFile)) {
  if (d.__parse_error) { parseErrors++; continue; }
  const title = d.title_clean ?? d.title ?? "";
  const lossUsd = parseLossUsd(d.loss);
  if (lossUsd != null) dhLoss++;
  addRow({
    origin: "defihacklabs", file: dhFile, line, title,
    sevRaw: null, sevNorm: null, sevKind: "absent", // this file carries NO severity
    bugClass: d.bug_class ?? null, lossRaw: d.loss ?? null, lossUsd,
    poc: d.poc ?? null, erc: extractErcs(`${title} ${d.loss ?? ""}`),
    uint: extractUint(title), admission: d.poc ? "poc_referenced" : "loss_only",
  });
  dhCount++;
}

// contest-submissions — CLAIMED severity, duplicate flag
const ctFile = path.join(CORPUS, "contest-submissions.jsonl");
let ctCount = 0, ctDup = 0;
for (const [line, d] of readJsonl(ctFile)) {
  if (d.__parse_error) { parseErrors++; continue; }
  if (d.is_duplicate) ctDup++;
  addRow({
    origin: "contest", file: ctFile, line, ref: d.issue_url ?? null, title: d.title ?? "",
    target: d.contest ?? null, sevRaw: d.claimed_severity,
    sevNorm: normSeverity(d.claimed_severity), sevKind: "claimed",
    duplicate: d.is_duplicate, bugClass: d.bug_class ?? null,
    erc: extractErcs(d.title ?? ""), uint: extractUint(d.title ?? ""),
    admission: d.is_duplicate ? "claimed_duplicate" : "claimed",
  });
  ctCount++;
}

// gmx-solana-audits — solana region titles
const gmFile = path.join(CORPUS, "gmx-solana-audits.jsonl");
let gmCount = 0;
for (const [line, d] of readJsonl(gmFile)) {
  if (d.__parse_error) { parseErrors++; continue; }
  addRow({
    origin: "gmx-solana", file: gmFile, line, ref: d.ref ? String(d.ref) : null,
    title: d.title ?? "", target: d.target ?? null, sevRaw: d.severity,
    sevNorm: normSeverity(d.severity), sevKind: d.severity == null ? "null_label" : "decided",
    bugClass: null, pola: d.status ?? null,
    erc: extractErcs(d.title ?? ""), uint: extractUint(d.title ?? ""),
    admission: "title_only",
  });
  gmCount++;
}

// rare-skills — curriculum (never findings)
const rareFile = path.join(RARE, "index.jsonl");
let rareCount = 0;
const insRare = db.prepare(`INSERT OR IGNORE INTO curriculum (slug,title,vm,lang,chars,code_blocks,url)
VALUES (?,?,?,?,?,?,?)`);
if (fs.existsSync(rareFile)) {
  for (const [, d] of readJsonl(rareFile)) {
    if (d.__parse_error) continue;
    insRare.run(d.slug ?? null, d.title ?? null, d.vm ?? null, d.lang ?? null,
      d.chars ?? null, d.code_blocks ?? null, d.url ?? null);
    rareCount++;
  }
}

const meta = db.prepare("INSERT INTO run_meta (k, v) VALUES (?, ?)");
meta.run("generated_at", new Date().toISOString());
meta.run("sources", "audit-reports,immunefi,defihacklabs,contest,gmx-solana,rare-skills");
meta.run("scope", "staging only — invisible to pilot arms (INGEST-VERDICT)");

// ── summary ────────────────────────────────────────────────────────────────
const q = (sql) => db.prepare(sql).all();
console.log("== STAGING EXTRACT ==");
console.log("rows per origin:", JSON.stringify(q("SELECT origin_source, COUNT(*) n FROM structured_findings GROUP BY 1 ORDER BY n DESC")));
console.log("severity_norm:", JSON.stringify(q("SELECT severity_norm, COUNT(*) n FROM structured_findings GROUP BY 1 ORDER BY n DESC")));
console.log("unmapped severity labels (raw kept, norm=null):", unmapped);
console.log("parse errors:", parseErrors);
console.log("immunefi with full body:", imBodies, "/", imCount);
console.log("defihacklabs with USD loss:", dhLoss, "/", dhCount, "| contest duplicates:", ctDup, "/", ctCount);
console.log("admission:", JSON.stringify(q("SELECT admission, COUNT(*) n FROM structured_findings GROUP BY 1 ORDER BY n DESC")));
console.log("bug_class top10 (real classes only):", JSON.stringify(q("SELECT bug_class, COUNT(*) n FROM structured_findings WHERE bug_class IS NOT NULL GROUP BY 1 ORDER BY n DESC LIMIT 10")));
console.log("source_pattern top5 (extraction provenance, NOT bug class):", JSON.stringify(q("SELECT source_pattern, COUNT(*) n FROM structured_findings WHERE source_pattern IS NOT NULL GROUP BY 1 ORDER BY n DESC LIMIT 5")));
console.log("ERC refs top15:");
{
  const tally = new Map();
  for (const r of db.prepare("SELECT erc_refs FROM structured_findings WHERE erc_refs IS NOT NULL").all()) {
    for (const t of String(r.erc_refs).split(",")) tally.set(t, (tally.get(t) ?? 0) + 1);
  }
  console.log([...tally].sort((a,b)=>b[1]-a[1]).slice(0,15).map(([k,n])=>`  ${k} ${n}`).join("\n"));
}
console.log("uint/risk refs top15:");
{
  const tally = new Map();
  for (const r of db.prepare("SELECT uint_refs FROM structured_findings WHERE uint_refs IS NOT NULL").all()) {
    for (const t of String(r.uint_refs).split(",")) tally.set(t, (tally.get(t) ?? 0) + 1);
  }
  console.log([...tally].sort((a,b)=>b[1]-a[1]).slice(0,15).map(([k,n])=>`  ${k} ${n}`).join("\n"));
}
console.log("curriculum rows:", rareCount);
console.log("OUT:", OUT, fs.statSync(OUT).size, "bytes");
db.close();
