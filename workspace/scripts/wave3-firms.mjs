import fs from "node:fs";
import crypto from "node:crypto";

/**
 * Gelombang-2: panen nama program/firma dari record yang sudah terkumpul,
 * lalu query per nama (aturan korpus: nama protokol = query valid) untuk
 * menjangkau findings program lain → iterasi tertutup sampai tak ada nama baru.
 * Metadata baru → persist (idempoten) → body via corpus_read (8 konkuren).
 */

const DIST = "/root/SMART_CONTRACT_AUDIT/dist/smartcontract-audit";
const { runtimeForCli } = await import(`${DIST}/index.js`);
const { withAgentMemoryServer, searchLocalKnowledge } = await import(`${DIST}/sources/agent-memory.js`);
const MCP = await import("/root/plugins/agentmemory/mcp/audit-memory-server.mjs");

const AUDIT = process.argv[2] || "ripio-wfiat-2026-10b";
const LOG = "/tmp/opencode/wave3.log";
const STATE = "/tmp/opencode/full-ingest-state.json";
const WAVE_STATE = "/tmp/opencode/wave2-queried.json"; // dipakai bersama (resume)
const log = (m) => fs.appendFileSync(LOG, `${new Date().toISOString()} ${m}\n`);

const corpusSearch = MCP.corpusSearch;
const isNegativeRecord = MCP.isNegativeRecord;
const sha = (s) => crypto.createHash("sha256").update(s).digest("hex");
const loadJson = (p, d) => { try { return JSON.parse(fs.readFileSync(p, "utf8")); } catch { return d; } };
const saveJson = (p, v) => fs.writeFileSync(p, JSON.stringify(v));

const sevNorm = (label, title) => {
  const x = `${label || ""} ${title || ""}`.toLowerCase();
  if (x.includes("critical")) return "critical";
  if (x.includes("high") || x.includes("major")) return "high";
  if (x.includes("medium") || x.includes("moderate")) return "medium";
  if (x.includes("low") || x.includes("minor") || x.includes("insight") || x.includes("informational")) return "low";
  return "unknown";
};
const claimKindOf = (negative, sev) =>
  negative ? "corpus_negative" : `corpus_finding_${["critical","high","medium","low"].includes(sev) ? sev : "info"}`;

const seen = loadJson(STATE, {});
const queried = new Set(loadJson(WAVE_STATE, []));
log(`WAVE3 start records=${Object.keys(seen).length} queried=${queried.size}`);

// kandidat nama: field firm (nama program) + token protokol dari judul (Kapital/protokol umum)
const firms = new Set();
for (const r of Object.values(seen)) {
  if (r.firm && typeof r.firm === "string") {
    const f = r.firm.trim().toLowerCase();
    if (f.length >= 5 && !["?", "unknown", "n/a", "corpora", "immunefi", "code4rena", "hackenproof", "certik", "consensys", "openzeppelin", "trail of bits", "quantstamp"].includes(f)) firms.add(f);
  }
}
log(`WAVE3 candidate programs=${firms.size}`);

const { repo } = await runtimeForCli();
const db = repo.db;
const sourceId = (() => {
  const row = db.prepare("SELECT id FROM external_sources WHERE audit_id = ? AND canonical_url LIKE 'agentmemory://corpus-full/%' LIMIT 1").get(AUDIT);
  if (row) return String(row.id);
  const id = `src_${Date.now().toString(36)}`;
  db.prepare("INSERT INTO external_sources (id, audit_id, kind, canonical_url, publisher, title, authority_class, accessed_at, content_hash) VALUES (?,?, 'agent_memory', ?, 'agentmemory', ?, 'D', ?, ?)")
    .run(id, AUDIT, `agentmemory://corpus-full/${new Date().toISOString().slice(0,10)}`, "Agent Memory full corpus ingest (metadata+body)", new Date().toISOString(), sha("corpus-full"));
  return id;
})();

function insertRecord(auditId, rec) {
  const contentHash = sha(`${rec.file}:${rec.line}:${rec.record_sha256 || rec.title}`);
  const exists = db.prepare("SELECT id FROM knowledge_claims WHERE audit_id = ? AND content_hash = ?").get(auditId, contentHash);
  if (exists) return false;
  const excerpt =
    `file=${rec.file}:${rec.line}\nseverity_label=${rec.severity_label || "?"}\nseverity=${rec.severity}\n` +
    `source_tier=${rec.source_tier || "?"}\nfirm=${rec.firm}\nref=${rec.ref}\nbug_class=${rec.bug_class || ""}\n` +
    `loss=${rec.loss || ""}\npoc=${rec.poc || ""}\nurl=${rec.url || ""}\nnegative=${rec.negative ? "true" : "false"}\n` +
    `record_sha256=${rec.record_sha256 || ""}\nmatched=${rec.matched || ""}\ntitle=${rec.title}\n` +
    (rec.body ? `body:\n${rec.body}\n` : "") + `synced=${new Date().toISOString()}`;
  const docId = `kc_${Date.now().toString(36)}${Math.random().toString(36).slice(2,8)}`;
  db.prepare("INSERT INTO source_documents (id, audit_id, source_id, excerpt, page_title, fetched_at, content_hash, byte_size) VALUES (?,?,?,?,?,?,?,?)")
    .run(docId, auditId, sourceId, excerpt, String(rec.title).slice(0,200), new Date().toISOString(), contentHash, Buffer.byteLength(excerpt));
  const claimId = `kc_${Date.now().toString(36)}${Math.random().toString(36).slice(2,8)}`;
  db.prepare("INSERT INTO knowledge_claims (id, audit_id, source_id, doc_id, claim_text, claim_kind, authority_class, status, content_hash, created_at) VALUES (?,?,?,?,?,?,?,'active',?,?)")
    .run(claimId, auditId, sourceId, docId, `${rec.severity} :: ${String(rec.title).slice(0,440)} [${rec.file}:${rec.line}]`, claimKindOf(rec.negative, rec.severity), "D", contentHash, new Date().toISOString());
  db.prepare("INSERT INTO fts_index (artifact_id, audit_id, kind, title, body) VALUES (?,?,?,?,?)")
    .run(`${rec.file}:${rec.line}`, auditId, claimKindOf(rec.negative, rec.severity), String(rec.title).slice(0,300),
      [rec.severity, rec.bug_class, rec.firm, rec.title, rec.snippet || ""].filter(Boolean).join(" · ").slice(0,7000));
  return true;
}

let pages = 0, newRecords = 0;
const names = [...firms];
let nameIdx = 0;
const MAX_PAGES_TOTAL = 4000;
while (nameIdx < names.length && pages < MAX_PAGES_TOTAL) {
  const q = names[nameIdx++];
  if (queried.has(q)) continue;
  queried.add(q);
  let offset = 0, snapshot = null, qPages = 0;
  while (qPages < 40) {
    let r;
    try { r = corpusSearch(q, 100, "auto", snapshot ? { offset, snapshot } : { offset }); }
    catch (e) { log(`ERR ${q.slice(0,40)} :: ${String(e).slice(-140).replace(/\n/g," | ")}`); break; }
    if (!r.hits || !r.hits.length) break;
    for (const h of r.hits) {
      const o = h.record || h.obj || {};
      const key = `${h.index || h.index_file}:${h.index_line}`;
      if (seen[key]) continue;
      newRecords++;
      seen[key] = {
        file: h.index || h.index_file, line: h.index_line,
        severity_label: h.recorded_severity_label || o.severity || o.severity_tag || "",
        severity: sevNorm(h.recorded_severity_label || o.severity, o.title || h.title),
        source_tier: h.source_tier || "",
        firm: o.firma || o.comp || o.source || h.source || "",
        ref: o.ref || o.report_id || "", bug_class: o.bug_class || "", loss: o.loss || "", poc: o.poc || "",
        url: o.url || o.issue_url || "", negative: isNegativeRecord(o),
        record_sha256: h.record_sha256 || "", body_sha256: h.body_sha256 || "",
        matched: (h.matched_terms || []).join(" "),
        title: o.title || o.title_clean || h.title || "",
        snippet: h.body_match && h.body_match.text ? String(h.body_match.text).slice(0,600) : "",
      };
    }
    pages++; qPages++;
    if (qPages % 5 === 0) saveJson(STATE, seen);
    if (r.next_offset == null || r.next_offset === offset || !r.snapshot) break;
    offset = r.next_offset; snapshot = r.snapshot;
  }
  if (nameIdx % 25 === 0) log(`WAVE3 progress program=${nameIdx}/${names.length} pages=${pages} new=${newRecords} total=${Object.keys(seen).length}`);
}
saveJson(STATE, seen);
saveJson(WAVE_STATE, [...queried]);
log(`WAVE3 enumerasi done programs=${nameIdx} pages=${pages} new=${newRecords} total=${Object.keys(seen).length}`);

// persist metadata baru
let inserted = 0;
for (const rec of Object.values(seen)) {
  try { if (insertRecord(AUDIT, rec)) inserted++; } catch (e) { /* unique race */ }
}
log(`WAVE3 persist inserted=${inserted}`);

// body untuk record yang belum punya
const missing = Object.values(seen).filter((r) => !r.bodyFetched && r.file && r.line != null && r.record_sha256);
log(`WAVE3 body target=${missing.length}`);
let bodyDone = 0, bodyFail = 0;
await withAgentMemoryServer(async (call) => {
  let idx = 0;
  async function worker() {
    while (idx < missing.length) {
      const i = idx++;
      const rec = missing[i];
      try {
        const raw = await call("audit_memory_search", {
          mode: "corpus_read", index: rec.file, index_line: rec.line,
          record_sha256: rec.record_sha256, body_sha256: rec.body_sha256 || undefined,
          start: 1, limit: 160,
        });
        let body = raw;
        try {
          const parsed = JSON.parse(raw);
          const strings = [];
          const walk = (v, d) => { if (d > 6) return; if (typeof v === "string") strings.push(v);
            else if (Array.isArray(v)) v.forEach((x) => walk(x, d+1));
            else if (v && typeof v === "object") Object.values(v).forEach((x) => walk(x, d+1)); };
          walk(parsed, 0);
          if (strings.length) body = strings.join("\n");
        } catch {}
        body = body.slice(0, 6000);
        rec.body = body; rec.bodyFetched = true;
        const contentHash = sha(`${rec.file}:${rec.line}:${rec.record_sha256 || rec.title}`);
        const doc = db.prepare("SELECT id, excerpt FROM source_documents WHERE audit_id = ? AND content_hash = ?").get(AUDIT, contentHash);
        if (doc) {
          const base = String(doc.excerpt).replace(/\nbody:\n[\s\S]*$/, "");
          const excerpt = `${base}\nbody:\n${body}\n`;
          db.prepare("UPDATE source_documents SET excerpt = ?, byte_size = ? WHERE id = ?").run(excerpt, Buffer.byteLength(excerpt), String(doc.id));
        }
        db.prepare("UPDATE fts_index SET body = ? WHERE artifact_id = ? AND audit_id = ?").run(
          [rec.severity, rec.bug_class, rec.firm, rec.title, body].filter(Boolean).join(" · ").slice(0,7000),
          `${rec.file}:${rec.line}`, AUDIT);
        bodyDone++;
      } catch { bodyFail++; }
      if (bodyDone % 300 === 0) log(`WAVE3 BODY done=${bodyDone} fail=${bodyFail} of=${missing.length}`);
    }
  }
  await Promise.all(Array.from({ length: 8 }, () => worker()));
});
saveJson(STATE, seen);
log(`WAVE3 body done=${bodyDone} fail=${bodyFail}`);
const probe = searchLocalKnowledge(repo, AUDIT, "liquidation collateral", 3);
log(`WAVE3 local probe rows=${probe.rows.length}`);
log("WAVE3_OK total=" + Object.keys(seen).length);
console.log("WAVE3_OK");
process.exit(0);
