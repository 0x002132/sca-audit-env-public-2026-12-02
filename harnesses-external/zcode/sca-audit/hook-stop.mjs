#!/usr/bin/env node
/**
 * Stop hook for ZCode on SMART_CONTRACT_AUDIT.
 * Syncs changed audits/<active-run>/{LESSONS.md,PAIRS.tsv} into the shared
 * .dsh/audit-env/learn/ledger.jsonl with zero stdout noise.
 */
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const AUDIT_ROOT = process.env.DSH_AUDIT_ROOT || "/root/SMART_CONTRACT_AUDIT";

function readStdin() {
  try { return JSON.parse(readFileSync(0, "utf8") || "{}"); } catch { return {}; }
}

function isAuditWorkspace(payload) {
  if (process.env.SCA_AUDIT_FORCE === "1") return true;
  const candidates = [
    payload?.cwd,
    process.env.ZCODE_PROJECT_DIR,
    process.env.CLAUDE_PROJECT_DIR,
    process.cwd(),
  ].map((v) => String(v ?? ""));
  return candidates.some((p) => p === AUDIT_ROOT || p.startsWith(`${AUDIT_ROOT}/`));
}

function sha1(text) {
  return createHash("sha1").update(text).digest("hex");
}

function activeRunRel(root) {
  let raw = "";
  try { raw = readFileSync(join(root, ".state", "active-run"), "utf8").trim(); } catch { raw = ""; }
  const rel = raw.replace(/^\.?\//, "").replace(/^audits\//, "");
  return /^[A-Za-z0-9._-]+$/.test(rel) ? rel : "";
}

async function main() {
  const payload = readStdin();
  if (!isAuditWorkspace(payload) || !existsSync(AUDIT_ROOT)) return;
  const rel = activeRunRel(AUDIT_ROOT);
  if (!rel) return;

  const dir = join(AUDIT_ROOT, "audits", rel);
  const lessonsPath = join(dir, "LESSONS.md");
  const pairsPath = join(dir, "PAIRS.tsv");
  const lessonsText = existsSync(lessonsPath) ? readFileSync(lessonsPath, "utf8") : "";
  const pairsText = existsSync(pairsPath) ? readFileSync(pairsPath, "utf8") : "";
  if (!lessonsText && !pairsText) return;

  const stateDir = join(homedir(), ".zcode", "sca-audit", "state");
  mkdirSync(stateDir, { recursive: true });
  const digest = sha1(`${lessonsText}\u0000${pairsText}`);
  const syncMarker = join(stateDir, `learn-sync-${sha1(`${AUDIT_ROOT}:${rel}`).slice(0, 12)}.json`);
  try {
    const prev = JSON.parse(readFileSync(syncMarker, "utf8"));
    if (prev?.digest === digest) return;
  } catch {}

  const candidates = [];
  if (lessonsText) {
    const claimOf = new Map();
    const covPath = join(dir, "COVERAGE.tsv");
    if (existsSync(covPath)) {
      for (const l of readFileSync(covPath, "utf8").split("\n").slice(1)) {
        const c = l.split("\t");
        if (c.length >= 14) claimOf.set(c[0].trim(), c[13]);
      }
    }
    for (const line of lessonsText.split("\n")) {
      const m = line.match(/^- `([^`]+)` defeat=`([^`]+)` - (.*)$/);
      if (!m) continue;
      const [, id, defeat, rest] = m;
      const claim = claimOf.get(id) ?? rest;
      const mech = (claim.match(/mechanism=(M\d+)/) ?? (rest.match(/mechanism=(M\d+)/) ?? []))[1] ?? "";
      const why = (claim.match(/why=(.+?)(?=\s+[a-z_]+=|$)/) ?? [])[1] ?? rest.slice(0, 90);
      candidates.push({
        area: "kill-rule",
        scope: "discovery",
        level: "hidden",
        weight: 0.45,
        lesson: `kill rule: ${id} refuted at ${defeat}${mech ? ` (${mech})` : ""} — ${why.slice(0, 100)}`,
        evidence: `audits/${rel}/COVERAGE.tsv#${id}`,
      });
    }
  }

  if (pairsText) {
    for (const line of pairsText.split("\n").slice(1)) {
      const c = line.split("\t");
      if (c.length < 8 || !/^P-\d+/.test(c[0])) continue;
      candidates.push({
        area: "pair",
        scope: "discovery",
        level: "critical-extreme",
        weight: 0.25,
        lesson: `candidate ${c[0]} (${c[1]}): ${c[2]} x ${c[3]} share ${c[4]} — order=${String(c[5]).slice(0, 80)}`,
        evidence: `audits/${rel}/PAIRS.tsv#${c[0]}`,
      });
    }
  }

  let synced = 0;
  if (candidates.length) {
    try {
      const ioMod = await import(pathToFileURL(join(AUDIT_ROOT, "plugins", "dsh-thinking", "io.js")).href);
      const ledgerPath = join(AUDIT_ROOT, ".dsh", "audit-env", "learn", "ledger.jsonl");
      const sessionsPath = join(AUDIT_ROOT, ".dsh", "audit-env", "learn", "sessions.jsonl");
      const sessionId = String(payload?.session_id ?? payload?.sessionId ?? process.env.CLAUDE_SESSION_ID ?? "zcode");
      await ioMod.withLock("learn.ledger", { root: AUDIT_ROOT, agent: "zcode-stop", waitMs: 3000 }, async () => {
        const seen = new Set();
        if (existsSync(ledgerPath)) {
          for (const l of readFileSync(ledgerPath, "utf8").split("\n")) {
            if (!l.trim()) continue;
            try { seen.add(JSON.parse(l).id); } catch {}
          }
        }
        const now = new Date().toISOString();
        for (const cand of candidates) {
          const id = `L-${sha1(`${cand.area}\u0000${cand.lesson}`).slice(0, 8)}`;
          if (seen.has(id)) continue;
          seen.add(id);
          ioMod.appendLine(ledgerPath, { id, at: now, kind: "ingested", hits: 0, session: sessionId, ...cand });
          synced += 1;
        }
      });
      if (synced > 0) {
        ioMod.appendLine(sessionsPath, {
          at: new Date().toISOString(),
          kind: "self-improve-sync",
          session: sessionId,
          runner: "zcode",
          run: rel,
          synced,
        });
      }
    } catch {}
  }

  try { writeFileSync(syncMarker, JSON.stringify({ digest, synced, at: new Date().toISOString() })); } catch {}
}

main().catch(() => {});
