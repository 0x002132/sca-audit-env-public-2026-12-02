#!/usr/bin/env node
// Fetch every Immunefi audit-competition report as markdown.
// Index comes from reports.immunefi.com/llms.txt; GitBook serves each page as
// text/markdown by appending .md, so no API key and no HTML scraping is needed.

import { readFileSync, writeFileSync, existsSync, appendFileSync } from "node:fs";

const BASE = "https://reports.immunefi.com";
const INDEX = `${BASE}/llms.txt`;
const OUT = "_raw/immunefi.jsonl";
const STATE = "_raw/immunefi_state.json";
const CONCURRENCY = 6;
const GAP_MS = 200;
const MAX_TRIES = 5;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function parseIndex(text) {
  const out = [];
  const seen = new Set();
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    if (!line.includes(".md)")) continue;
    const m = /\]\((https:\/\/reports\.immunefi\.com\/([^/\s)]+)\/([^/\s)]+?)\.md)\)/.exec(line);
    if (!m) continue;                       // README / protocol index pages
    const slug = m[3];
    if (/readme$/i.test(slug) || seen.has(slug)) continue;
    seen.add(slug);
    const sev = (/(?:^|-)(critical|high|medium|low|insight)(?:-|$)/i.exec(slug) || [])[1];
    const close = line.lastIndexOf("](");
    const title = line.slice(line.indexOf("[") + 1, close).replace(/\\/g, "").trim();
    out.push({
      protocol: m[2],
      slug,
      url: m[1],
      severity: (sev || "unknown").toLowerCase(),
      index_title: title,
    });
  }
  return out;
}

// Pull the structured fields GitBook renders at the top of each report.
function parseReport(md) {
  const grab = (label) => {
    const re = new RegExp(`\\*\\*${label}:\\*\\*\\s*([^\\n]*)`);
    const m = re.exec(md);
    return m ? m[1].trim().replace(/^<|>$/g, "").trim() : "";
  };
  const id = (/Report ID:\*\*\s*#?(\d+)/.exec(md) || [])[1] || "";
  const sevM = /Report severity:\*\*\s*([A-Za-z]+)/.exec(md);
  const subM = /Submitted on\s+([^(]+?)\s+by\s+(?:\*\*)?@?([^\s*]+)\s*(?:\*\*)?for/i.exec(md)
    || /Submitted on\s+([^(]+?)\s+by\s+(?:\*\*)?(@?[^\s*]+)\s*(?:\*\*)?for/i.exec(md);
  const programM = /for\s+\[\*\*([^\]]+)\*\*\]/.exec(md) || /for\s+\[([^\]]+)\]/.exec(md);
  // Body = everything after the first horizontal rule that closes the metadata block.
  const parts = md.split(/\n---\n/);
  const body = parts.length > 1 ? parts.slice(1).join("\n---\n").trim() : md.trim();
  return {
    immunefi_id: id ? Number(id) : null,
    severity: sevM ? sevM[1].toLowerCase() : "",
    report_type: grab("Report Type"),
    target: grab("Target"),
    submitted_on: subM ? subM[1].trim() : "",
    submitted_by: subM ? subM[2].replace(/^@/, "").trim() : "",
    program: programM ? programM[1].trim() : "",
    impacts: (() => {
      const i = /\*\*Impacts:\*\*([\s\S]*?)(?:\n\*\*|\n---|\n## )/.exec(md);
      return i ? i[1].trim().replace(/\n\s*\*\s*/g, " | ").replace(/\s+/g, " ") : "";
    })(),
    body,
  };
}

async function fetchOne(entry) {
  for (let attempt = 1; attempt <= MAX_TRIES; attempt++) {
    try {
      const res = await fetch(entry.url, { headers: { accept: "text/markdown" } });
      if (res.status === 429 || res.status >= 500) {
        await sleep(1500 * attempt);
        continue;
      }
      if (res.status !== 200) return { ...entry, error: `HTTP ${res.status}` };
      const md = await res.text();
      const parsed = parseReport(md);
      return {
        source: "immunefi",
        report_id: parsed.immunefi_id,
        protocol: entry.protocol,
        slug: entry.slug,
        title: parsed.body.match(/^#\s+(.+)$/m)?.[1]?.trim() || entry.index_title,
        impact: (parsed.severity || entry.severity).toUpperCase(),
        content: md,
        body: parsed.body,
        report_type: parsed.report_type,
        target: parsed.target,
        submitted_on: parsed.submitted_on,
        submitted_by: parsed.submitted_by,
        program: parsed.program,
        impacts: parsed.impacts,
        url: entry.url.replace(/\.md$/, ""),
        tags: parsed.report_type,
        firm_name: "Immunefi",
        origin: "immunefi-gitbook",
      };
    } catch {
      await sleep(1000 * attempt);
    }
  }
  return { ...entry, error: "max-retries" };
}

async function main() {
  const text = await (await fetch(INDEX)).text();
  const index = parseIndex(text);
  console.log(`indexed ${index.length.toLocaleString()} Immunefi reports across ${new Set(index.map((x) => x.protocol)).size} protocols`);

  const done = new Set();
  if (existsSync(OUT)) {
    for (const line of readFileSync(OUT, "utf8").split(/\r?\n/)) {
      if (!line.trim()) continue;
      try { done.add(JSON.parse(line).slug); } catch { /* skip torn line */ }
    }
  }
  console.log(`already fetched: ${done.size}`);

  const todo = index.filter((e) => !done.has(e.slug));
  console.log(`to fetch: ${todo.length}`);

  let cursor = 0;
  let ok = 0;
  let failed = 0;
  const buf = [];
  const started = Date.now();

  async function worker() {
    while (true) {
      const i = cursor++;
      if (i >= todo.length) return;
      const rec = await fetchOne(todo[i]);
      if (rec.error) {
        failed++;
      } else {
        ok++;
        buf.push(JSON.stringify(rec));
      }
      if (buf.length >= 40) {
        appendFileSync(OUT, buf.join("\n") + "\n");
        buf.length = 0;
      }
      const doneN = ok + failed;
      if (doneN % 100 === 0) {
        const secs = (Date.now() - started) / 1000;
        process.stdout.write(
          ` ${doneN}/${todo.length} ok=${ok} fail=${failed} ${(doneN / secs).toFixed(1)}/s\n`
        );
        writeFileSync(STATE, JSON.stringify({ done: doneN, ok, failed }));
      }
      await sleep(GAP_MS);
    }
  }

  await Promise.all(Array.from({ length: CONCURRENCY }, () => worker()));
  if (buf.length) appendFileSync(OUT, buf.join("\n") + "\n");

  const mins = ((Date.now() - started) / 60000).toFixed(1);
  console.log(`done: ok=${ok} failed=${failed} in ${mins} min -> ${OUT}`);
}

await main();
