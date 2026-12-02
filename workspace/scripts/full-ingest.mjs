import fs from "node:fs";
import crypto from "node:crypto";

/**
 * FULL corpus ingest ke memori lokal audit — mengikuti aturan korpus sendiri:
 *  - query wajib "source-linked mechanism/protocol" (validator corpus)
 *  - pagination snapshot-chained (restart@0 kalau snapshot hilang)
 *  - severity memakai recorded_severity_label corpus + normalisasi
 *  - negative = isNegativeRecord() milik MCP server (bukan tebakan kita)
 *  - body/isi file via corpus_read (MCP), excerpt simpan sampai 6KB + selector
 * Phase 1: enumerasi metadata (round-robin antar query, resume-able per record)
 * Phase 2: isi file (body) dengan 8 panggilan konkuren
 * Target audit: ripio-wfiat-2026-10b (ingest per-audit, idempoten).
 */

const DIST = "/root/SMART_CONTRACT_AUDIT/dist/smartcontract-audit";
const { runtimeForCli } = await import(`${DIST}/index.js`);
const { syncKnowledge, withAgentMemoryServer, searchLocalKnowledge } = await import(
  `${DIST}/sources/agent-memory.js`
);
const MCP = await import("/root/plugins/agentmemory/mcp/audit-memory-server.mjs");

const AUDIT = process.argv[2] || "ripio-wfiat-2026-10b";
const LOG = "/tmp/opencode/full-ingest.log";
const STATE = "/tmp/opencode/full-ingest-state.json";
const BODY_STATE = "/tmp/opencode/full-ingest-bodies.json";
const log = (m) => fs.appendFileSync(LOG, `${new Date().toISOString()} ${m}\n`);

const isNegativeRecord = MCP.isNegativeRecord;
const corpusSearch = MCP.corpusSearch;

const MECHANISM_QUERIES = [
  "reentrancy state write external call",
  "access control missing authorization privilege",
  "oracle manipulation stale price feed",
  "rounding precision loss decimal truncation",
  "overflow underflow unchecked arithmetic wrap",
  "signature replay nonce deadline permit",
  "front running mev sandwich extraction",
  "flash loan economic attack manipulation",
  "liquidation collateral health factor debt",
  "inflation attack first depositor donation",
  "storage collision delegatecall proxy storage",
  "upgrade initializer proxy admin implementation",
  "approval allowance ERC20 transferFrom",
  "governance voting quorum proposal takeover",
  "bridge replay cross chain message",
  "denial of service unbounded loop gas",
  "accounting discrepancy total supply mint burn",
  "phishing malicious approval wallet",
  "centralization privileged role multisig operator",
  "oracle price deviation manipulation",
  "liquidation bonus bad debt",
  "first depositor share price manipulation",
  "uninitialized implementation takeover",
  "arbitrary call delegatecall target",
  "rebase elastic supply imbalance",
  "MEV validator censorship transaction ordering",
  "critical vulnerability exploit",
  "high severity finding",
  "medium severity finding",
  "low severity finding",
  "attack vector exploit path",
  "unauthorized access entrypoint",
  "incorrect validation input parsing",
  "integer truncation casting",
  "unit conversion decimals mismatch",
  "access control broken permission",
  "price oracle manipulation",
  "reentrancy vulnerable callback",
  "front-end signature phishing approval",
];

const SEVERITY_QUERIES = [
  "critical vulnerability protocol",
  "high severity protocol finding",
  "medium severity protocol finding",
  "low severity protocol finding",
];

// vocabulary mekanisme+protokol+bug_class (aturan corpus: query harus "source-linked mechanism or protocol") — dipakai agar cakupan serendah- mungkin mengikuti kosakata korpus, bukan stopword.
const VOCAB_QUERIES = [
  "uniswap", "aave", "compound", "curve", "balancer", "maker", "lido", "stETH",
  "uniswap v2 pool reserve", "curve pool invariant", "compound cToken interest",
  "aave pool collateral", "erc4626 vault share", "ERC721 approval",
  "USDC decimals", "WETH wrap", "permit EIP-2612", "EIP-712 domain",
  "tx.origin msg.sender", "block.timestamp deadline", "ecrecover signature malleability",
  "merkle proof verification", "commit reveal scheme", "nonce replay",
  "approval race allowance", "infinite approval", "donation attack",
  "bad debt liquidation", "borrow cap supply cap", "isolated market borrowing",
  "oracle latency staleness", "sequencer censorship", "proof verification bridge",
  "staking rewards emission", "NAV share price", "vault withdrawal queue",
  "access-control", "price-oracle-manipulation", "flashloan", "mev-sandwich",
  "precision-loss", "proxy-delegatecall", "governance-takeover", "reserve-manipulation",
  "business-logic-flaw", "slippage", "reentrancy", "signature",
  "wallet custody key rotation", "frontend spoofing", "phishing signature",
  "cross margin liquidation", "funding rate", "perpetual oracle",
  "NFT floor price oracle", "ERC1155 batch transfer", "royalty enforcement",
  "DAO proposal execution", "timelock bypass", "treasury sweep",
  "upgradeable beacon proxy", "implementation initialization",
  "storage gap inheritance", "diamond facet replacement",
  "vault inflation attack", "first deposit attack", "share dilution",
  "flash mint atomic arbitrage", "price impact slippage tolerance",
  "rebase distribution", "elastic token supply",
  "unauthorized mint burn", "paused contract bypass",
  "input validation bounds", "integer overflow solidity",
  "unchecked block wraparound", "assembly memory corruption",
];

const QUERIES = [...new Set([...MECHANISM_QUERIES, ...SEVERITY_QUERIES, ...VOCAB_QUERIES])];

const sevNorm = (label, title) => {
  const x = `${label || ""} ${title || ""}`.toLowerCase();
  if (x.includes("critical")) return "critical";
  if (x.includes("high") || x.includes("major")) return "high";
  if (x.includes("medium") || x.includes("moderate")) return "medium";
  if (x.includes("low") || x.includes("minor") || x.includes("insight") || x.includes("informational") || x.includes("info ")) return "low";
  if (x.includes("gas")) return "low";
  return "unknown";
};
const claimKindOf = (negative, sev) =>
  negative ? "corpus_negative" : `corpus_finding_${["critical", "high", "medium", "low"].includes(sev) ? sev : "info"}`;

const sha = (s) => crypto.createHash("sha256").update(s).digest("hex");
const loadJson = (p, d) => {
  try { return JSON.parse(fs.readFileSync(p, "utf8")); } catch { return d; }
};
const saveJson = (p, v) => fs.writeFileSync(p, JSON.stringify(v));

function extractBodyText(raw) {
  try {
    const parsed = JSON.parse(raw);
    const strings = [];
    const walk = (v, d) => {
      if (d > 6) return;
      if (typeof v === "string") strings.push(v);
      else if (Array.isArray(v)) v.forEach((x) => walk(x, d + 1));
      else if (v && typeof v === "object") Object.values(v).forEach((x) => walk(x, d + 1));
    };
    walk(parsed, 0);
    if (strings.length) return strings.join("\n");
  } catch { /* raw */ }
  return raw;
}

// ── persist helper (idempoten per record) ──
function insertRecord(repo, db, auditId, sourceId, rec) {
  const contentHash = sha(`${rec.file}:${rec.line}:${rec.record_sha256 || rec.title}`);
  const exists = db
    .prepare("SELECT id FROM knowledge_claims WHERE audit_id = ? AND content_hash = ?")
    .get(auditId, contentHash);
  if (exists) return { inserted: false, contentHash, claimId: String(exists.id) };

  const excerpt =
    `file=${rec.file}:${rec.line}\n` +
    `severity_label=${rec.severity_label || "?"}\nseverity=${rec.severity}\n` +
    `source_tier=${rec.source_tier || "?"}\nfirm=${rec.firm}\nref=${rec.ref}\n` +
    `bug_class=${rec.bug_class || ""}\nloss=${rec.loss || ""}\npoc=${rec.poc || ""}\n` +
    `url=${rec.url || ""}\nnegative=${rec.negative ? "true" : "false"}\n` +
    `record_sha256=${rec.record_sha256 || ""}\nmatched=${rec.matched || ""}\n` +
    `title=${rec.title}\n` +
    (rec.body ? `body:\n${rec.body}\n` : "") +
    `synced=${new Date().toISOString()}`;

  const docId = newId();
  db.prepare(
    `INSERT INTO source_documents (id, audit_id, source_id, excerpt, page_title, fetched_at, content_hash, byte_size)
     VALUES (?,?,?,?,?,?,?,?)`,
  ).run(docId, auditId, sourceId, excerpt, String(rec.title).slice(0, 200), new Date().toISOString(), contentHash, Buffer.byteLength(excerpt));

  const claimId = newId();
  db.prepare(
    `INSERT INTO knowledge_claims (id, audit_id, source_id, doc_id, claim_text, claim_kind, authority_class, status, content_hash, created_at)
     VALUES (?,?,?,?,?,?,?,'active',?,?)`,
  ).run(
    claimId,
    auditId,
    sourceId,
    docId,
    `${rec.severity} :: ${String(rec.title).slice(0, 440)} [${rec.file}:${rec.line}]`,
    claimKindOf(rec.negative, rec.severity),
    "D",
    contentHash,
    new Date().toISOString(),
  );

  db.prepare(
    `INSERT INTO fts_index (artifact_id, audit_id, kind, title, body) VALUES (?,?,?,?,?)`,
  ).run(
    `${rec.file}:${rec.line}`,
    auditId,
    claimKindOf(rec.negative, rec.severity),
    String(rec.title).slice(0, 300),
    [rec.severity, rec.bug_class, rec.firm, rec.title, rec.body ? rec.body.slice(0, 6000) : "", rec.snippet || ""]
      .filter(Boolean)
      .join(" · ")
      .slice(0, 7000),
  );
  return { inserted: true, contentHash, claimId };
}
let idc = 0;
function newId() {
  return `kc_${Date.now().toString(36)}${(idc++).toString(36)}${Math.random().toString(36).slice(2, 8)}`;
}

// ══ PHASE 1: enumerasi metadata ══
const seen = loadJson(STATE, {}); // key -> record meta
if (Object.keys(seen).length === 0) {
  try {
    const prior = JSON.parse(fs.readFileSync("/tmp/opencode/corpus-meta-final.json", "utf8"));
    for (const r of prior) {
      const key = `${r.file}:${r.line}`;
      seen[key] = {
        file: r.file,
        line: r.line,
        severity_label: r.severity || "",
        severity: ["critical", "high", "medium", "low"].includes(r.severity) ? r.severity : "unknown",
        source_tier: "",
        firm: r.firm || "",
        ref: r.ref || "",
        bug_class: r.bug_class || "",
        loss: r.loss || "",
        poc: "",
        url: r.url || "",
        negative: false,
        record_sha256: "",
        body_sha256: "",
        matched: r.matched || "",
        title: r.title || "",
        snippet: r.snippet || "",
      };
    }
  } catch (e) { /* fresh start */ }
}
log(`PHASE1 start seed=${Object.keys(seen).length} queries=${QUERIES.length} audit=${AUDIT}`);

const cursors = loadJson("/tmp/opencode/full-ingest-cursors.json", {});
let globalPages = 0;
let round = 0;
let stagnantRounds = 0;

while (round < 220 && stagnantRounds < 3) {
  round++;
  let newThisRound = 0;
  for (const q of QUERIES) {
    if (!cursors[q]) cursors[q] = { offset: 0, snapshot: null };
    const cur = cursors[q];
    if (cur.done) continue;
    let r;
    try {
      r = corpusSearch(q, 100, "auto", cur.snapshot ? { offset: cur.offset, snapshot: cur.snapshot } : { offset: cur.offset });
    } catch (e) {
      // restart@0 sesuai aturan corpus kalau snapshot basi
      cursors[q] = { offset: 0, snapshot: null, retries: (cur.retries || 0) + 1 };
      if ((cursors[q].retries || 0) > 3) cursors[q].done = true;
      log(`ERR ${q.slice(0, 40)} :: ${String(e).slice(-120).replace(/\n/g, " | ")}`);
      continue;
    }
    if (!r.hits || !r.hits.length) {
      cursors[q].done = true;
      saveJson("/tmp/opencode/full-ingest-cursors.json", cursors);
      continue;
    }
    for (const h of r.hits) {
      const o = h.record || h.obj || {};
      const key = `${h.index || h.index_file}:${h.index_line}`;
      if (seen[key]) {
        const rec = seen[key];
        let changed = false;
        for (const [f, v] of Object.entries({
          record_sha256: h.record_sha256 || "",
          body_sha256: h.body_sha256 || "",
          source_tier: h.source_tier || "",
          severity_label: h.recorded_severity_label || o.severity || o.severity_tag || "",
          negative: isNegativeRecord(o),
        })) {
          if (!rec[f] && v) {
            rec[f] = v;
            changed = true;
          }
        }
        if (changed) newThisRound++;
        continue;
      }
      newThisRound++;
      seen[key] = {
        file: h.index || h.index_file,
        line: h.index_line,
        severity_label: h.recorded_severity_label || o.severity || o.severity_tag || "",
        severity: sevNorm(h.recorded_severity_label || o.severity, o.title || h.title),
        source_tier: h.source_tier || "",
        firm: o.firma || o.comp || o.source || h.source || "",
        ref: o.ref || o.report_id || "",
        bug_class: o.bug_class || "",
        loss: o.loss || "",
        poc: o.poc || "",
        url: o.url || o.issue_url || "",
        negative: isNegativeRecord(o),
        record_sha256: h.record_sha256 || "",
        body_sha256: h.body_sha256 || "",
        matched: (h.matched_terms || []).join(" "),
        title: o.title || o.title_clean || h.title || "",
        snippet: h.body_match && h.body_match.text ? String(h.body_match.text).slice(0, 600) : "",
      };
    }
    globalPages++;
    if (globalPages % 20 === 0) {
      saveJson(STATE, seen);
      saveJson("/tmp/opencode/full-ingest-cursors.json", cursors);
      log(`PROGRESS records=${Object.keys(seen).length} pages=${globalPages} round=${round} new/round=${newThisRound}`);
    }
    if (r.next_offset === null || r.next_offset === undefined || r.next_offset === cur.offset || !r.snapshot) {
      cursors[q].done = true;
    } else {
      cursors[q] = { offset: r.next_offset, snapshot: r.snapshot, retries: 0 };
    }
  } // end for queries
  saveJson("/tmp/opencode/full-ingest-cursors.json", cursors);
  if (newThisRound === 0) stagnantRounds++;
  else stagnantRounds = 0;
  log(`ROUND ${round} new=${newThisRound} total=${Object.keys(seen).length} stagnant=${stagnantRounds}`);
  if (Object.keys(seen).length >= 29600) break;
} // end while rounds
saveJson(STATE, seen);
log(`PHASE1 done records=${Object.keys(seen).length} pages=${globalPages} rounds=${round}`);

// ══ persist metadata → DB (audit target) ══
const { repo } = await runtimeForCli();
const db = repo.db;
const sourceId = (() => {
  const existing = db
    .prepare("SELECT id FROM external_sources WHERE audit_id = ? AND canonical_url LIKE 'agentmemory://corpus-full/%'")
    .get(AUDIT);
  if (existing) return String(existing.id);
  const id = `src_${Date.now().toString(36)}`;
  db.prepare(
    "INSERT INTO external_sources (id, audit_id, kind, canonical_url, publisher, title, authority_class, accessed_at, content_hash) VALUES (?,?, 'agent_memory', ?, 'agentmemory', ?, 'D', ?, ?)",
  ).run(id, AUDIT, `agentmemory://corpus-full/${new Date().toISOString().slice(0, 10)}`, "Agent Memory full corpus ingest (metadata+body)", new Date().toISOString(), sha("corpus-full"));
  return id;
})();
let inserted = 0, existing = 0;
const records = Object.values(seen);
for (const rec of records) {
  const res = insertRecord(repo, db, AUDIT, sourceId, rec);
  if (res.inserted) inserted++;
  else existing++;
}
log(`PHASE2-metadata persist inserted=${inserted} existing=${existing}`);

// Ringkasan per severity (aturan korpus: label resmi + normalisasi)
const bySev = {};
for (const r of records) bySev[r.severity] = (bySev[r.severity] || 0) + 1;
log(`severity distribution ${JSON.stringify(bySev)}`);

// ══ PHASE 3: isi file (body) via corpus_read,8 konkuren ══
const missingBody = records.filter((r) => !r.bodyFetched && (r.file || "").length && r.line !== undefined && r.line !== null);
log(`PHASE3 body target=${missingBody.length}`);
let bodyDone = 0, bodyFail = 0;
await withAgentMemoryServer(async (call) => {
  const CONC = 8;
  let idx = 0;
  async function worker() {
    while (idx < missingBody.length) {
      const i = idx++;
      const rec = missingBody[i];
      try {
        const raw = await call("audit_memory_search", {
          mode: "corpus_read",
          index: rec.file,
          index_line: rec.line,
          record_sha256: rec.record_sha256,
          body_sha256: rec.body_sha256 || undefined,
          start: 1,
          limit: 160,
        });
        const body = extractBodyText(raw).slice(0, 6000);
        rec.body = body;
        rec.bodyFetched = true;
        // update dokumen + FTS body (content_hash sama → update by hash)
        const contentHash = sha(`${rec.file}:${rec.line}:${rec.record_sha256 || rec.title}`);
        const doc = db
          .prepare("SELECT id FROM source_documents WHERE audit_id = ? AND content_hash = ?")
          .get(AUDIT, contentHash);
        if (doc) {
          const excerpt =
            (() => {
              try {
                const row = db.prepare("SELECT excerpt FROM source_documents WHERE id = ?").get(String(doc.id));
                return String(row.excerpt).replace(/\nbody:\n[\s\S]*$/, "");
              } catch { return ""; }
            })() +
            `\nbody:\n${body}\n`;
          db.prepare("UPDATE source_documents SET excerpt = ?, byte_size = ? WHERE id = ?")
            .run(excerpt, Buffer.byteLength(excerpt), String(doc.id));
        }
        db.prepare("UPDATE fts_index SET body = ? WHERE artifact_id = ? AND audit_id = ?").run(
          [rec.severity, rec.bug_class, rec.firm, rec.title, body].filter(Boolean).join(" · ").slice(0, 7000),
          `${rec.file}:${rec.line}`,
          AUDIT,
        );
        bodyDone++;
      } catch (e) {
        bodyFail++;
        if (bodyFail % 25 === 0) log(`body errors=${bodyFail} last=${String(e).slice(-100).replace(/\n/g, " | ")}`);
      }
      if (bodyDone % 200 === 0) log(`BODY progress done=${bodyDone} fail=${bodyFail} of=${missingBody.length}`);
    }
  }
  await Promise.all(Array.from({ length: CONC }, () => worker()));
});
saveJson(STATE, seen);
log(`PHASE3 done body_done=${bodyDone} body_fail=${bodyFail}`);
log(`FULL_INGEST_OK records=${records.length} inserted=${inserted} bodies=${bodyDone}`);
const probe = searchLocalKnowledge(repo, AUDIT, "reentrancy", 3);
log(`local probe rows=${probe.rows.length}`);
console.log("FULL_INGEST_OK");
process.exit(0);
