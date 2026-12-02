#!/usr/bin/env node
// Crawl Code4rena contest findings from GitHub, unauthenticated (60 req/hour).
//
// Rate limiting is handled from the response headers, not from guessing: we read
// x-ratelimit-remaining / x-ratelimit-reset and sleep until reset when exhausted,
// so a retry storm can never burn the quota or extend a lockout.
//
// Raw candidates go to _raw/code4rena_raw.jsonl with NO dedupe applied here.
// Dedupe happens at ingest time against the wall (see tools/ingest_wall.py).

import { readFileSync, writeFileSync, appendFileSync, existsSync } from "node:fs";

const ORG = "code-423n4";
const RAW = "_raw/code4rena_raw.jsonl";
const STATE = "_raw/code4rena_state.json";
const LIST_STATE = "_raw/code4rena_repos.json";
const GH = { Accept: "application/vnd.github+json", "User-Agent": "solodit-corpus-builder" };

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function gh(url) {
  for (let attempt = 0; attempt < 40; attempt++) {
    const res = await fetch(url, { headers: GH });
    const remaining = Number(res.headers.get("x-ratelimit-remaining") ?? "999");
    const reset = Number(res.headers.get("x-ratelimit-reset") ?? "0");

    if (res.status === 403 && remaining <= 0) {
      const wait = Math.max(reset * 1000 - Date.now(), 30000);
      console.log(`  rate limit exhausted; sleeping ${Math.round(wait / 60000)} min`);
      await sleep(wait);
      continue;
    }
    if (res.status === 403 || res.status === 429) {
      const back = Math.min(60000 * (attempt + 1), 600000);
      console.log(`  ${res.status}; backing off ${Math.round(back / 1000)}s`);
      await sleep(back);
      continue;
    }
    if (res.status >= 500) { await sleep(20000); continue; }
    if (res.status === 409 || res.status === 204) return { data: null, remaining, reset };
    if (res.status !== 200) return { data: null, status: res.status, remaining, reset };
    const link = res.headers.get("link") || "";
    return { data: await res.json(), remaining, reset, hasNext: /rel="next"/.test(link) };
  }
  return { data: null, status: "gave-up" };
}

function loadRepos() {
  if (existsSync(LIST_STATE)) return JSON.parse(readFileSync(LIST_STATE, "utf8"));
  return null;
}

async function listRepos() {
  const out = [];
  for (let page = 1; page <= 10; page++) {
    const r = await gh(`https://api.github.com/orgs/${ORG}/repos?per_page=100&page=${page}&type=public&sort=full_name`);
    if (!Array.isArray(r.data) || r.data.length === 0) break;
    for (const x of r.data) out.push(x.full_name);
    if (r.data.length < 100) break;
    await sleep(2000);
  }
  writeFileSync(LIST_STATE, JSON.stringify(out));
  return out;
}

function parseIssue(repo, it) {
  // Code4rena issues are structured markdown with these headings.
  const body = it.title && it.body ? it.body : "";
  const grab = (h) => {
    const m = new RegExp(`^#+\\s*${h}\\s*$([\\s\\S]*?)(?=^#+\\s|\\Z)`, "m").exec(body);
    return m ? m[1].trim() : "";
  };
  const labels = (it.labels || []).map((l) => l.name).filter(Boolean);
  const severity = labels.find((l) =>
    /^(high|medium|low|critical|gas|qa|informational|h\s*-\s*\d|m\s*-\s*\d|l\s*-\s*\d|g\s*-\s*\d)$/i.test(l)
  ) || (/\[(H|M|L|G|C)[-\s]?\d/i.exec(it.title || "") || [])[1] || "";
  return {
    source: "code4rena",
    native_id: `${repo}#${it.number}`,
    contest: repo.split("/")[1],
    repo,
    issue_number: it.number,
    title: (it.title || "").trim(),
    impact: severity.toUpperCase(),
    handle: grab("Handle"),
    content: body,
    labels: labels.join(", "),
    report_date: (it.created_at || "").slice(0, 10),
    firm_name: "Code4rena",
    protocol_name: repo.split("/")[1].replace(/^\d{4}-\d{2}-/, ""),
    source_link: it.html_url,
    origin: "github-issues",
  };
}

async function main() {
  let repos = loadRepos();
  if (!repos) {
    console.log("listing repos...");
    repos = await listRepos();
    console.log(`repos: ${repos.length}`);
  } else {
    console.log(`repos from cache: ${repos.length}`);
  }

  let done = 0, issues = 0, failed = 0;
  if (existsSync(STATE)) {
    const s = JSON.parse(readFileSync(STATE, "utf8"));
    done = s.done || 0;
    issues = s.issues || 0;
    console.log(`resuming at repo ${done}/${repos.length}, ${issues} issues so far`);
  }

  for (; done < repos.length; done++) {
    const repo = repos[done];
    const lines = [];
    for (let page = 1; page <= 15; page++) {
      const r = await gh(`https://api.github.com/repos/${repo}/issues?state=all&per_page=100&page=${page}`);
      if (!Array.isArray(r.data) || r.data.length === 0) break;
      for (const it of r.data) {
        if (it.pull_request) continue;               // PRs are not findings
        lines.push(JSON.stringify(parseIssue(repo, it)));
        issues++;
      }
      if (!r.hasNext) break;
      await sleep(1500);
    }
    if (lines.length) appendFileSync(RAW, lines.join("\n") + "\n");

    if ((done + 1) % 25 === 0) {
      writeFileSync(STATE, JSON.stringify({ done: done + 1, issues }));
      console.log(`  repo ${done + 1}/${repos.length} | issues=${issues} | rate_left=${"?"} | ${repo}`);
      await sleep(2000);
    }
  }
  writeFileSync(STATE, JSON.stringify({ done: repos.length, issues, finished: true }));
  console.log(`\ndone: ${repos.length} repos, ${issues} issues -> ${RAW}`);
}

await main();
