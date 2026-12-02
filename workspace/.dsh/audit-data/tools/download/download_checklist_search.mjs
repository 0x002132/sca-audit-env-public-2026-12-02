#!/usr/bin/env node
// Execute the 2 Solodit SEARCH references in the checklist and record which
// findings they point at. Everything else in `references` is an external
// reading link (blog/docs/EIP/SWC), which stays a link by design.
//
// The tRPC payload packs a shared value pool; slot 2 is `keywords`, slot 6 is
// the impact list, so we rewrite only those and keep the rest verbatim.

import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";

const ORIGIN = "https://solodit.cyfrin.io";
const PATH = "/api/trpc/trialRouter.get,findings.get";
const TEMPLATE =
  "%7B%220%22%3A%22-1%22%2C%221%22%3A%22%5B%7B%5C%22filters%5C%22%3A1%2C%5C%22page%5C%22%3A16%7D%2C%7B%5C%22keywords%5C%22%3A2%2C%5C%22firms%5C%22%3A3%2C%5C%22tags%5C%22%3A4%2C%5C%22forked%5C%22%3A5%2C%5C%22impact%5C%22%3A6%2C%5C%22user%5C%22%3A-1%2C%5C%22protocol%5C%22%3A-1%2C%5C%22reported%5C%22%3A11%2C%5C%22reportedAfter%5C%22%3A-1%2C%5C%22protocolCategory%5C%22%3A14%2C%5C%22languages%5C%22%3A15%2C%5C%22minFinders%5C%22%3A2%2C%5C%22maxFinders%5C%22%3A2%2C%5C%22rarityScore%5C%22%3A16%2C%5C%22qualityScore%5C%22%3A16%2C%5C%22bookmarked%5C%22%3A17%2C%5C%22read%5C%22%3A18%2C%5C%22unread%5C%22%3A18%2C%5C%22sortField%5C%22%3A19%2C%5C%22sortDirection%5C%22%3A20%7D%2C%5C%22%5C%22%2C%5B%5D%2C%5B%5D%2C%5B%5D%2C%5B7%2C8%2C9%2C10%5D%2C%5C%22HIGH%5C%22%2C%5C%22MEDIUM%5C%22%2C%5C%22LOW%5C%22%2C%5C%22GAS%5C%22%2C%7B%5C%22label%5C%22%3A12%2C%5C%22value%5C%22%3A13%7D%2C%5C%22All%20time%5C%22%2C%5C%22alltime%5C%22%2C%5B%5D%2C%5B%5D%2C1%2Cfalse%2Ctrue%2C%5C%22Recency%5C%22%2C%5C%22Desc%5C%22%5D%22%7D";

const baseInput = JSON.parse(decodeURIComponent(TEMPLATE));
const basePool = JSON.parse(baseInput["1"]);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function urlFor(term, impacts) {
  const pool = basePool.map((x) => JSON.parse(JSON.stringify(x)));
  pool[2] = term;                                  // keywords
  if (impacts.length) pool[6] = impacts;           // impact list
  pool[0].page = pool.length;
  pool.push(1);
  return ORIGIN + PATH + "?batch=1&input=" +
    encodeURIComponent(JSON.stringify({ "0": baseInput["0"], "1": JSON.stringify(pool) }));
}

const db = new DatabaseSync("solodit.db");
const slugs = new Set(
  db.prepare("SELECT slug FROM findings WHERE slug IS NOT NULL AND slug<>''").all().map((r) => r.slug)
);
const urls = db.prepare(
  "SELECT DISTINCT url FROM checklist_references WHERE kind='solodit_search'"
).all().map((r) => r.url);

console.log(`search references to execute: ${urls.length}`);
const hits = {};
for (const u of urls) {
  const q = new URL(u).searchParams;
  const term = q.get("s") || "";
  const impacts = (q.get("i") || "").split(",").filter(Boolean);
  console.log(`\nsearch "${term}" impacts=${impacts.join(",") || "(all)"}`);
  for (let a = 0; a < 8; a++) {
    const res = await fetch(urlFor(term, impacts), {
      headers: { Origin: ORIGIN, Referer: ORIGIN + "/", accept: "application/json" },
    });
    const text = await res.text();
    if (res.status !== 200 || text.includes("Too many")) {
      console.log(`  throttled; backoff ${20 * (a + 1)}s`);
      await sleep(20000 * (a + 1));
      continue;
    }
    const env = JSON.parse(text);
    const raw = env?.[1]?.result?.data;
    if (!raw || raw === "null") { hits[u] = []; break; }
    const payload = (0, eval)("(" + raw + ")");
    const found = (payload.findings || []).map((f) => f.slug).filter((s) => slugs.has(s));
    hits[u] = found;
    console.log(`  server count=${payload.count}  slugs we hold: ${found.length}`);
    for (const s of found.slice(0, 5)) console.log(`    - ${s.slice(0, 90)}`);
    break;
  }
  await sleep(15000);
}
writeFileSync("_raw/checklist_search_hits.json", JSON.stringify(hits, null, 2));
db.close();
console.log(`\nwritten -> _raw/checklist_search_hits.json`);
