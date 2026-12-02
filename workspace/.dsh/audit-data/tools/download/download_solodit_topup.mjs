#!/usr/bin/env node
// Top up missing Solodit findings via the site's own public tRPC endpoint.
//
// The endpoint batches two procedures; response payload is devalue/uneval JS,
// so we eval it in parens (plain form starts with '{' and would otherwise parse
// as a block statement). Requires an Origin header or the server answers 403.

import { readFileSync, writeFileSync, existsSync, appendFileSync } from "node:fs";

const BASE = "https://solodit.cyfrin.io";
const PATH = "/api/trpc/trialRouter.get,findings.get";
// Packed reference-pool input captured from the site's own request.
const INPUT =
  "%7B%220%22%3A%22-1%22%2C%221%22%3A%22%5B%7B%5C%22filters%5C%22%3A1%2C%5C%22page%5C%22%3A16%7D%2C%7B%5C%22keywords%5C%22%3A2%2C%5C%22firms%5C%22%3A3%2C%5C%22tags%5C%22%3A4%2C%5C%22forked%5C%22%3A5%2C%5C%22impact%5C%22%3A6%2C%5C%22user%5C%22%3A-1%2C%5C%22protocol%5C%22%3A-1%2C%5C%22reported%5C%22%3A11%2C%5C%22reportedAfter%5C%22%3A-1%2C%5C%22protocolCategory%5C%22%3A14%2C%5C%22languages%5C%22%3A15%2C%5C%22minFinders%5C%22%3A2%2C%5C%22maxFinders%5C%22%3A2%2C%5C%22rarityScore%5C%22%3A16%2C%5C%22qualityScore%5C%22%3A16%2C%5C%22bookmarked%5C%22%3A17%2C%5C%22read%5C%22%3A18%2C%5C%22unread%5C%22%3A18%2C%5C%22sortField%5C%22%3A19%2C%5C%22sortDirection%5C%22%3A20%7D%2C%5C%22%5C%22%2C%5B%5D%2C%5B%5D%2C%5B%5D%2C%5B7%2C8%2C9%2C10%5D%2C%5C%22HIGH%5C%22%2C%5C%22MEDIUM%5C%22%2C%5C%22LOW%5C%22%2C%5C%22GAS%5C%22%2C%7B%5C%22label%5C%22%3A12%2C%5C%22value%5C%22%3A13%7D%2C%5C%22All%20time%5C%22%2C%5C%22alltime%5C%22%2C%5B%5D%2C%5B%5D%2C1%2Cfalse%2Ctrue%2C%5C%22Recency%5C%22%2C%5C%22Desc%5C%22%5D%22%7D";

const OUT = "_raw/topup.jsonl";
const STATE = "_raw/topup_state.json";
const GAP_MS = 15000;          // respect Solodit's hard rate limit (429 on faster pacing)
const IDLE_STOP = 80;          // stop after this many consecutive pages with nothing new
const MAX_PAGES = 900;
const HEADERS = {
  Origin: BASE,
  Referer: BASE + "/",
  accept: "application/json",
};

const baseInput = JSON.parse(decodeURIComponent(INPUT));
const basePool = JSON.parse(baseInput["1"]);

function buildUrl(page) {
  const pool = basePool.map((x) => JSON.parse(JSON.stringify(x)));
  pool[0].page = pool.length;
  pool.push(page);
  return `${BASE}${PATH}?batch=1&input=` +
    encodeURIComponent(JSON.stringify({ "0": baseInput["0"], "1": JSON.stringify(pool) }));
}

function loadExisting() {
  const ids = new Set();
  for (const line of readFileSync("_raw/existing_ids.txt", "utf8").split(/\r?\n/)) {
    if (line.trim()) ids.add(Number(line.trim()));
  }
  return ids;
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function fetchPage(page) {
  let backoff = 30000;
  for (let attempt = 0; attempt < 12; attempt++) {
    const res = await fetch(buildUrl(page), { headers: HEADERS });
    const text = await res.text();
    if (text.includes("Too many") || res.status === 429) {
      process.stdout.write(` throttled, backing off ${(backoff / 1000) | 0}s`);
      await sleep(backoff);
      backoff = Math.min(backoff * 1.7, 180000);
      continue;
    }
    if (res.status !== 200) {
      await sleep(backoff);
      backoff = Math.min(backoff * 1.7, 180000);
      continue;
    }
    const env = JSON.parse(text);
    const raw = env?.[1]?.result?.data;
    if (!raw || raw === "null" || text.includes('"error"')) return null;
    // eval handles both the plain {findings:[...]} and the (function(a){...}(Array(n))) forms
    const payload = (0, eval)("(" + raw + ")");
    if (!payload || !Array.isArray(payload.findings)) return null;
    return payload;
  }
  return null;
}

function normalise(f) {
  const tags = (f.issues_issuetagscore || [])
    .map((t) => t?.tags_tag?.title)
    .filter(Boolean)
    .join(", ");
  const finders = (f.issues_issue_finders || [])
    .map((x) => x?.wardens_warden?.handle)
    .filter(Boolean)
    .join(", ");
  // Solodit carries protocol categories only inside the finding payload, so we
  // harvest them here to build a protocol->category map for backfilling.
  const cats = (f.protocols_protocol?.protocols_protocolcategoryscore || [])
    .map((s) => s?.protocols_protocolcategory?.title)
    .filter(Boolean);
  return {
    id: Number(f.id),
    slug: f.slug ?? "",
    title: f.title ?? "",
    impact: f.impact ?? "UNKNOWN",
    quality_score: f.quality_score ?? "",
    general_score: f.general_score ?? "",
    firm_name: f.firm_name ?? "",
    protocol_name: f.protocol_name ?? "",
    protocol_category: cats[0] ?? "",
    protocol_categories: cats,
    content: f.content ?? "",
    summary: f.summary ?? "",
    tags,
    finders,
    finders_count: f.finders_count ?? "",
    source_link: f.source_link ?? "",
    github_link: f.github_link ?? "",
    pdf_link: f.pdf_link ?? "",
    contest_link: f.contest_link ?? "",
    contest_prize_txt: f.contest_prize_txt ?? "",
    report_date: f.report_date ? String(f.report_date) : "",
    origin: "tRPC-topup",
  };
}

async function main() {
  const existing = loadExisting();
  console.log(`existing ids: ${existing.size.toLocaleString()}`);

  let page = 1;
  if (existsSync(STATE)) {
    page = JSON.parse(readFileSync(STATE, "utf8")).page || 1;
    console.log(`resuming at page ${page}`);
  }

  let newCount = 0;
  let idle = 0;
  const started = Date.now();

  for (; page <= MAX_PAGES && idle < IDLE_STOP; page++) {
    const payload = await fetchPage(page);
    if (!payload) {
      console.log(` page ${page}: failed after retries, stopping`);
      break;
    }
    let added = 0;
    const lines = [];
    for (const f of payload.findings) {
      const id = Number(f.id);
      if (existing.has(id)) continue;
      existing.add(id);
      lines.push(JSON.stringify(normalise(f)));
      added++;
    }
    if (added) {
      appendFileSync(OUT, lines.join("\n") + "\n");
      newCount += added;
      idle = 0;
    } else {
      idle++;
    }
    process.stdout.write(
      ` p${page} new=${added} total_new=${newCount} idle=${idle}\r`
    );
    writeFileSync(STATE, JSON.stringify({ page: page + 1, newCount }));

    if (page === 1) {
      console.log(
        `\n  server total=${payload.count} pages=${payload.pages}`
      );
    }
    await sleep(GAP_MS);
  }

  const mins = ((Date.now() - started) / 60000).toFixed(1);
  console.log(`\ndone: +${newCount} findings in ${mins} min -> ${OUT}`);
}

await main();
