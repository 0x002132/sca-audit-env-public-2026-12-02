#!/usr/bin/env node
/**
 * Full-corpus prior-art checker & cross-session exclusion register for SMART_CONTRACT_AUDIT.
 * Scans ALL prior TSV ledgers (including unmerged lane-*.tsv, COVERAGE.*.tsv,
 * ROWS.tsv, SUBMITTED-MARKS.tsv, VERDICTS.tsv), .dsh/findings/, and
 * config/known-issues-*.md so agents never miss prior art buried in lane files
 * or re-report the same root cause across continuation sessions.
 *
 * Usage:
 *   node prior-art-check.mjs --target <prefix> --register
 *   node prior-art-check.mjs --target <prefix> --query "symbol|field"
 *   node prior-art-check.mjs --target <prefix> --file "path/to/file.ts" --query "symbol"
 */

import fs from "node:fs";
import path from "node:path";

const ROOT = process.env.SCA_ROOT || "/root/SMART_CONTRACT_AUDIT";

function parseArgs(argv) {
  const out = { target: "", query: "", file: "", limit: 25, excludeRun: "", register: false };
  for (let i = 2; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--target" && argv[i + 1]) out.target = argv[++i];
    else if (a === "--query" && argv[i + 1]) out.query = argv[++i];
    else if (a === "--file" && argv[i + 1]) out.file = argv[++i];
    else if (a === "--exclude-run" && argv[i + 1]) out.excludeRun = argv[++i];
    else if (a === "--limit" && argv[i + 1]) out.limit = Number(argv[++i]) || 25;
    else if (a === "--register") out.register = true;
  }
  return out;
}

function walkFiles(dir, predicate, acc = []) {
  if (!fs.existsSync(dir)) return acc;
  for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, ent.name);
    if (ent.isDirectory()) {
      if (ent.name === "node_modules" || ent.name === ".git" || ent.name === "out" || ent.name === "cache") continue;
      walkFiles(full, predicate, acc);
    } else if (predicate(full, ent.name)) {
      acc.push(full);
    }
  }
  return acc;
}

const GENERIC_FILES = new Set([
  "index.ts", "index.js", "index.mjs", "lib.rs", "mod.rs", "main.rs",
  "utils.sol", "utils.ts", "types.ts", "errors.sol", "storage.sol",
]);

function normalizePathTail(p) {
  if (!p) return "";
  const clean = String(p).replace(/^https?:\/\/[^/]+\/[^/]+\/[^/]+\/blob\/[^/]+\//i, "").replace(/#L\d+.*$/, "").replace(/:\d+(?:-\d+)?$/, "");
  const parts = clean.split("/").filter(Boolean);
  if (parts.length === 0) return "";
  const base = parts[parts.length - 1];
  if (GENERIC_FILES.has(base.toLowerCase())) {
    if (parts.length >= 3) return parts.slice(-3).join("/");
    if (parts.length === 2) return parts.slice(-2).join("/");
    return "";
  }
  return parts.length >= 2 ? parts.slice(-2).join("/") : base;
}

const SYMBOL_STOP = new Set([
  "function", "return", "returns", "require", "revert", "calldata", "memory",
  "storage", "string", "uint256", "uint64", "uint32", "bytes32", "address",
  "boolean", "number", "public", "private", "internal", "external", "override",
  "virtual", "export", "import", "default", "const", "async", "await", "promise",
  "throws", "error", "undefined", "protocol", "contract", "mainnet", "balance",
  "amount", "sender", "receiver", "caller", "transaction", "message", "payload",
  "signature", "timestamp", "without", "within", "always", "before", "because",
  "bigint", "tolowercase", "touppercase", "tostring", "parseint", "startswith",
  "endswith", "includes", "foreach", "indexof", "replace", "uint8array",
  "keccak256", "abiencode", "zerohash", "throw_unless", "throw_if",
]);

function extractRootSymbols(text) {
  const seen = new Set();
  const out = [];
  const matches = String(text || "").match(/\b(?:_[A-Za-z][A-Za-z0-9_]{3,}|[A-Za-z][a-z0-9]+(?:[A-Z][A-Za-z0-9]*)+|[a-z][a-z0-9]*(?:_[a-z0-9]+)+)\b/g) || [];
  for (const m of matches) {
    const low = m.toLowerCase();
    if (low.length < 5 || SYMBOL_STOP.has(low) || seen.has(low)) continue;
    seen.add(low);
    out.push(m);
    if (out.length >= 8) break;
  }
  return out;
}

function firstSentence(text, maxLen = 220) {
  const clean = String(text || "").replace(/\s+/g, " ").trim();
  if (!clean) return "";
  const m = clean.match(/^.{20,}?[.!?](?:\s|$)/);
  const s = m ? m[0].trim() : clean;
  return s.length > maxLen ? `${s.slice(0, maxLen - 3)}...` : s;
}

function extractMdSection(md, heading) {
  const rx = new RegExp(`## ${heading}\\n([\\s\\S]*?)(?=\\n## |$)`, "i");
  const m = String(md || "").match(rx);
  return m ? m[1].trim() : "";
}

const args = parseArgs(process.argv);
if (!args.target || (!args.register && !args.query && !args.file)) {
  console.error("Usage: node prior-art-check.mjs --target <prefix> (--register | [--file <substr>] [--query <regex>]) [--exclude-run <dir>] [--limit 25]");
  process.exit(2);
}

const targetRx = new RegExp(args.target, "i");
const queryRx = args.query ? new RegExp(args.query, "i") : null;
const fileRx = args.file ? new RegExp(args.file.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "i") : null;

const auditsRoot = path.join(ROOT, "audits");
const auditDirs = fs.existsSync(auditsRoot)
  ? fs.readdirSync(auditsRoot)
      .filter((d) => targetRx.test(d) && d !== args.excludeRun && fs.statSync(path.join(auditsRoot, d)).isDirectory())
      .sort()
  : [];

const ledgerFiles = [];
const LEDGER_NAME_RX = /(COVERAGE|lane-|rows|ROWS|SUBMITTED|CLAIMS|VERDICTS|TRIAGE|MECHANISMS|PAIRS).*\.tsv$/i;
for (const d of auditDirs) {
  walkFiles(path.join(auditsRoot, d), (_full, name) => LEDGER_NAME_RX.test(name), ledgerFiles);
}

const knownFiles = walkFiles(path.join(ROOT, "config"), (_full, name) => targetRx.test(name) && /\.md$/i.test(name));
const findingFiles = walkFiles(path.join(ROOT, ".dsh", "findings"), (full, name) => targetRx.test(full) && /\.(md|json|tsv)$/i.test(name));

if (args.register) {
  const pkgDirs = new Set();
  for (const f of findingFiles) {
    if (path.basename(f) === "report.md" || path.basename(f) === "report.json") {
      pkgDirs.add(path.dirname(f));
    }
  }
  const excludedFindings = [];
  for (const dir of [...pkgDirs].sort()) {
    const slug = path.basename(dir);
    const program = path.basename(path.dirname(dir));
    const jsonPath = path.join(dir, "report.json");
    const mdPath = path.join(dir, "report.md");
    const novPath = path.join(dir, "novelty.md");
    let data = null;
    if (fs.existsSync(jsonPath)) {
      try { data = JSON.parse(fs.readFileSync(jsonPath, "utf8")); } catch { data = null; }
    }
    const mdText = fs.existsSync(mdPath) ? fs.readFileSync(mdPath, "utf8") : "";
    const novText = fs.existsSync(novPath) ? fs.readFileSync(novPath, "utf8") : "";
    const title = data?.title || (mdText.match(/^#\s+(.+)$/m)?.[1] ?? slug).trim();
    const severity = data?.severity || (mdText.match(/\*\*Severity:\*\*\s*([A-Za-z]+)/i)?.[1] ?? "UNKNOWN").toUpperCase();
    const targetPath = data?.target_path || (mdText.match(/\*\*Target:\*\*\s*(\S+)/i)?.[1] ?? "");
    const rootCauseText = data?.root_cause || extractMdSection(mdText, "Root Cause");
    const mitigationText = data?.mitigation || extractMdSection(mdText, "Recommendation") || extractMdSection(mdText, "Mitigation");
    const symbols = extractRootSymbols(`${rootCauseText}\n${data?.root_cause_source || ""}`);
    const fileTail = normalizePathTail(targetPath);
    const explicitFp = data?.root_cause_fingerprint || (novText.match(/Root-cause fingerprint:\s*(.+)/i)?.[1] ?? "").trim();
    const fingerprint = explicitFp || `${fileTail || slug}::${symbols.slice(0, 3).join(",") || "unknown"} | ${firstSentence(rootCauseText, 140)}`;
    const novVerdict = (novText.match(/Verdict:\s*\**\s*(NOVEL|KNOWN|FIX-RESIDUAL|DUP)/i)?.[1] ?? (novText ? "UNSPECIFIED" : "MISSING")).toUpperCase();
    excludedFindings.push({
      program,
      slug,
      severity,
      novelty_verdict: novVerdict,
      target_file: fileTail || targetPath,
      root_symbols: symbols,
      root_cause_fingerprint: fingerprint,
      single_patch_summary: firstSentence(mitigationText, 180),
      title: title.slice(0, 128),
    });
  }

  const ledgerCounts = { converted: 0, analysed: 0, refuted: 0, verdicts: 0, other: 0 };
  for (const lf of ledgerFiles) {
    const lines = fs.readFileSync(lf, "utf8").split("\n");
    for (let i = 1; i < lines.length; i++) {
      const line = lines[i];
      if (!line.trim()) continue;
      if (/VERDICTS\.tsv$/i.test(lf)) { ledgerCounts.verdicts++; continue; }
      const cols = line.split("\t");
      const v = (cols[11] || cols[1] || "").trim().toLowerCase();
      if (v === "converted") ledgerCounts.converted++;
      else if (v === "analysed") ledgerCounts.analysed++;
      else if (v === "refuted") ledgerCounts.refuted++;
      else ledgerCounts.other++;
    }
  }

  const opSubPath = path.join(ROOT, "config", "operator-submissions.tsv");
  const priorSubmissions = [];
  if (fs.existsSync(opSubPath)) {
    const lines = fs.readFileSync(opSubPath, "utf8").split("\n");
    for (let i = 1; i < lines.length; i++) {
      const line = lines[i].trim();
      if (!line || !targetRx.test(line)) continue;
      priorSubmissions.push(line.replace(/\s+/g, " ").slice(0, 220));
    }
  }

  console.log(JSON.stringify({
    mode: "register",
    target: args.target,
    rule: "Patch-Collapse Test: drop any candidate eliminated by a single minimal patch to an excluded root cause (unless FIX-RESIDUAL on a newer commit).",
    scanned: {
      auditRuns: auditDirs.length,
      tsvLedgers: ledgerFiles.length,
      knownDocs: knownFiles.map((f) => path.relative(ROOT, f)),
      findingPackages: excludedFindings.length,
    },
    ledgerSummary: ledgerCounts,
    priorSubmissionsCount: priorSubmissions.length,
    priorSubmissions: priorSubmissions.slice(0, args.limit),
    excludedFindings,
  }, null, 2));
  process.exit(0);
}

const matches = [];
const byCategory = { converted: 0, analysed: 0, refuted: 0, verdicts: 0, known_or_findings: 0, other: 0 };

function scanFile(filePath, kind) {
  const rel = path.relative(ROOT, filePath);
  const text = fs.readFileSync(filePath, "utf8");
  const lines = text.split("\n");
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (!line.trim()) continue;
    if (fileRx && !fileRx.test(line)) continue;
    if (queryRx && !queryRx.test(line)) continue;
    let bucket = kind;
    let id = "";
    let verdict = "";
    if (kind === "tsv") {
      const cols = line.split("\t");
      id = (cols[0] || "").trim();
      verdict = (cols[11] || cols[1] || "").trim().toLowerCase();
      if (/VERDICTS\.tsv$/i.test(filePath)) bucket = "verdicts";
      else if (verdict === "converted") bucket = "converted";
      else if (verdict === "analysed") bucket = "analysed";
      else if (verdict === "refuted") bucket = "refuted";
      else bucket = "other";
    } else {
      bucket = "known_or_findings";
    }
    byCategory[bucket] = (byCategory[bucket] || 0) + 1;
    if (matches.length < args.limit) {
      matches.push({
        bucket,
        ref: `${rel}:${i + 1}`,
        id,
        verdict,
        snippet: line.replace(/\s+/g, " ").slice(0, 260),
      });
    }
  }
}

for (const f of knownFiles) scanFile(f, "known_or_findings");
for (const f of findingFiles) scanFile(f, "known_or_findings");
for (const f of ledgerFiles) scanFile(f, "tsv");

const totalHits = Object.values(byCategory).reduce((a, b) => a + b, 0);
const status = byCategory.converted > 0 || byCategory.analysed > 0 || byCategory.known_or_findings > 0
  ? "PRIOR_ART_CANDIDATE"
  : totalHits > 0
    ? "PRIOR_REFUTED_OR_OTHER"
    : "CLEAR";

console.log(JSON.stringify({
  status,
  target: args.target,
  fileFilter: args.file || null,
  query: args.query || null,
  scanned: {
    auditRuns: auditDirs.length,
    tsvLedgers: ledgerFiles.length,
    knownDocs: knownFiles.length,
    findingFiles: findingFiles.length,
  },
  counts: byCategory,
  totalHits,
  matches,
}, null, 2));
