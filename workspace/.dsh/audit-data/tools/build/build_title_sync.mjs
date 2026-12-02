#!/usr/bin/env node
// Recover titles (and slugs) that were truncated at export time.
//
// The upstream xlsx export truncated 22 Solodit rows mid-string; the truncation
// reaches the slug too, so those rows 404 on the live site. The public tRPC
// endpoint's `keywords` filter can locate the real finding by a distinctive
// fragment, and the full title + slug come back in the payload.
//
// Immunefi truncation is NOT recoverable here: its title is truncated at the
// GitBook source (<title>, og:title and <h1> are all identically cut).

import { DatabaseSync } from "node:sqlite";
import { readFileSync, writeFileSync, appendFileSync, existsSync } from "node:fs";

const ORIGIN = "https://solodit.cyfrin.io";
const PATH = "/api/trpc/trialRouter.get,findings.get";
const INPUT =
  "%7B%220%22%3A%22-1%22%2C%221%22%3A%22%5B%7B%5C%22filters%5C%22%3A1%2C%5C%22page%5C%22%3A16%7D%2C%7B%5C%22keywords%5C%22%3A2%2C%5C%22firms%5C%22%3A3%2C%5C%22tags%5C%22%3A4%2C%5C%22forked%5C%22%3A5%2C%5C%22impact%5C%22%3A6%2C%5C%22user%5C%22%3A-1%2C%5C%22protocol%5C%22%3A-1%2C%5C%22reported%5C%22%3A11%2C%5C%22reportedAfter%5C%22%3A-1%2C%5C%22protocolCategory%5C%22%3A14%2C%5C%22languages%5C%22%3A15%2C%5C%22minFinders%5C%22%3A2%2C%5C%22maxFinders%5C%22%3A2%2C%5C%22rarityScore%5C%22%3A16%2C%5C%22qualityScore%5C%22%3A16%2C%5C%22bookmarked%5C%22%3A17%2C%5C%22read%5C%22%3A18%2C%5C%22unread%5C%22%3A18%2C%5C%22sortField%5C%22%3A19%2C%5C%22sortDirection%5C%22%3A20%7D%2C%5C%22%5C%22%2C%5B%5D%2C%5B%5D%2C%5B%5D%2C%5B7%2C8%2C9%2C10%5D%2C%5C%22HIGH%5C%22%2C%5C%22MEDIUM%5C%22%2C%5C%22LOW%5C%22%2C%5C%22GAS%5C%22%2C%7B%5C%22label%5C%22%3A12%2C%5C%22value%5C%22%3A13%7D%2C%5C%22All%20time%5C%22%2C%5C%22alltime%5C%22%2C%5B%5D%2C%5B%5D%2C1%2Cfalse%2Ctrue%2C%5C%22Recency%5C%22%2C%5C%22Desc%5C%22%5D%22%7D";

const GAP_MS = 15000;
const OUT = "_raw/title_sync.jsonl";
const baseInput = JSON.parse(decodeURIComponent(INPUT));
const basePool = JSON.parse(baseInput["1"]);

function urlFor(term) {
  const pool = basePool.map((x) => JSON.parse(JSON.stringify(x)));
  pool[2] = term;                       // keywords slot
  pool[0].page = pool.length;
  pool.push(1);
  return ORIGIN + PATH + "?batch=1&input=" +
    encodeURIComponent(JSON.stringify({ "0": baseInput["0"], "1": JSON.stringify(pool) }));
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function search(term) {
  for (let attempt = 0; attempt < 8; attempt++) {
    const res = await fetch(urlFor(term), {
      headers: { Origin: ORIGIN, Referer: ORIGIN + "/", accept: "application/json" },
    });
    const text = await res.text();
    if (text.includes("Too many") || res.status !== 200) {
      await sleep(20000 * (attempt + 1));
      continue;
    }
    const env = JSON.parse(text);
    const raw = env?.[1]?.result?.data;
    if (!raw || raw === "null" || text.includes('"error"')) return null;
    // Node can evaluate the devalue/uneval payload directly.
    return (0, eval)("(" + raw + ")");
  }
  return null;
}

const db = new DatabaseSync("solodit.db");
const rows = db.prepare(
  `SELECT id, title, slug, protocol_name FROM findings
   WHERE source='solodit' AND (title LIKE '%...' OR length(title) < 6)
   ORDER BY id`
).all();

console.log(`truncated solodit titles found: ${rows.length}`);
const done = new Set();
if (existsSync(OUT)) {
  for (const l of readFileSync(OUT, "utf8").split(/\r?\n/)) {
    if (!l.trim()) continue;
    try { done.add(JSON.parse(l).id); } catch {}
  }
}

let recovered = 0, unmatched = 0, throttled = 0;
for (const row of rows) {
  if (done.has(row.id)) continue;
  // Distinctive fragment: the head of the truncated title, minus the marker.
  const frag = row.title.replace(/\.\.\.$/, "").trim();
  if (frag.length < 12) { unmatched++; continue; }
  const payload = await search(frag);
  if (!payload) { throttled++; console.log(`  id ${row.id}: throttled/failed`); continue; }

  const exact = (payload.findings || []).find(
    (f) => String(f.id) === String(row.id)
  );
  if (!exact) { unmatched++; console.log(`  id ${row.id}: no exact match`); }
  else {
    const rec = {
      id: row.id,
      old_title: row.title,
      new_title: exact.title,
      old_slug: row.slug,
      new_slug: exact.slug,
      protocol: exact.protocol_name,
    };
    appendFileSync(OUT, JSON.stringify(rec) + "\n");
    recovered++;
    console.log(`  id ${row.id}: "${exact.title.slice(0, 80)}"`);
  }
  await sleep(GAP_MS);
}

console.log(`\nrecovered=${recovered} unmatched=${unmatched} throttled=${throttled}`);
db.close();
