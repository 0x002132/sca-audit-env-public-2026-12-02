#!/usr/bin/env node
// Measure overlap between Code4rena GitHub findings and what Solodit already
// gave us, before spending hours ingesting a source we may already hold.
import { DatabaseSync } from "node:sqlite";

const GH = { Accept: "application/vnd.github+json", "User-Agent": "research" };
const db = new DatabaseSync("solodit.db");

const existing = new Set(
  db.prepare("SELECT lower(title) FROM findings WHERE source='solodit'").all()
    .map((r) => String(r[0] || "").trim().toLowerCase())
);
console.log(`solodit titles indexed: ${existing.size.toLocaleString()}`);

const code4 = db.prepare(
  "SELECT COUNT(*) n FROM findings WHERE lower(firm_name) LIKE '%code4rena%'"
).get().n;
console.log(`code4rena findings already in corpus: ${code4.toLocaleString()}`);

// Sample a spread of contests and check their issue titles against the corpus.
const repos = await (await fetch(
  "https://api.github.com/orgs/code-423n4/repos?sort=updated&per_page=30&type=public", { headers: GH })).json();

let checked = 0, matched = 0, issuesSeen = 0, rate = null;
const perRepo = [];
for (const repo of (Array.isArray(repos) ? repos : [])) {
  if (checked >= 8) break;
  const r = await fetch(
    `https://api.github.com/repos/${repo.full_name}/issues?state=all&per_page=100&labels=`, { headers: GH });
  if (r.status === 403) { rate = "rate-limited"; break; }
  if (r.status !== 200) continue;
  const list = await r.json();
  let hit = 0;
  for (const it of list) {
    if (!it.title) continue;
    issuesSeen++;
    if (existing.has(it.title.trim().toLowerCase())) { hit++; matched++; }
  }
  perRepo.push({ repo: repo.full_name.split("/")[1], issues: list.length, matched: hit });
  checked++;
  console.log(`  ${repo.full_name}: ${list.length} issues, ${hit} already in corpus`);
}

console.log(`\nsampled issues: ${issuesSeen}`);
console.log(`already present in Solodit corpus: ${matched} (${issuesSeen ? Math.round(matched*100/issuesSeen) : 0}%)`);
console.log(`per-repo:`, JSON.stringify(perRepo));
if (rate) console.log(`NOTE: ${rate} - GitHub unauthenticated limit is 60 req/hour`);
db.close();
