#!/usr/bin/env node
/**
 * Stop hook for sca-audit (Antigravity).
 * Two jobs, strictly scoped to /root/SMART_CONTRACT_AUDIT (or SCA_AUDIT_FORCE=1):
 *   1. Self-improvement loop (automatic on every stop):
 *      Detects changed audits/<active-run>/{LESSONS.md,PAIRS.tsv}, ingests new kill-rules
 *      and derived composition pairs into .dsh/audit-env/learn/ledger.jsonl using the
 *      canonical dsh-learn schema + lock, so PreInvocation injects the refreshed
 *      learned-playbook on the very next turn with zero manual tool calls.
 *   2. Continuous non-stopping audit loop (when .state/continuous-audit is armed):
 *      Prevents premature stops on NO_TOOL_CALL while target findings / open pairs /
 *      untriaged rows remain, while ALWAYS honoring USER_CANCELED, ERROR, MAX_*,
 *      fullyIdle === false (active subagents), and a hard continuation cap.
 */
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const AUDIT_ROOT = process.env.DSH_AUDIT_ROOT || "/root/SMART_CONTRACT_AUDIT";
const HARD_MAX_CONTINUATIONS = 12;

function readStdin() {
  try { return JSON.parse(readFileSync(0, "utf8") || "{}"); } catch { return {}; }
}

function isAuditWorkspace(payload) {
  if (process.env.SCA_AUDIT_FORCE === "1") return true;
  const cwd = String(payload?.cwd ?? "");
  if (cwd === AUDIT_ROOT || cwd.startsWith(`${AUDIT_ROOT}/`)) return true;
  const paths = Array.isArray(payload?.workspacePaths) ? payload.workspacePaths : [];
  return paths.some((p) => {
    const s = String(p ?? "");
    return s === AUDIT_ROOT || s.startsWith(`${AUDIT_ROOT}/`);
  });
}

function activeRunRel(root, overrideRun) {
  let raw = String(overrideRun ?? "").trim();
  if (!raw) {
    try { raw = readFileSync(join(root, ".state", "active-run"), "utf8").trim(); } catch { raw = ""; }
  }
  const rel = raw.replace(/^\.?\//, "").replace(/^audits\//, "");
  return /^[A-Za-z0-9._-]+$/.test(rel) ? rel : "";
}

function sha1(text) {
  return createHash("sha1").update(text).digest("hex");
}

function lessonId(area, lesson) {
  return `L-${sha1(`${area}\u0000${lesson}`).slice(0, 8)}`;
}

function inspectRun(root, rel) {
  const dir = join(root, "audits", rel);
  const res = { exists: existsSync(dir), rows: 0, converted: 0, refuted: 0, analysed: 0, untriaged: 0, pairsTotal: 0, pairsOpen: 0 };
  if (!res.exists) return res;

  const covPath = join(dir, "COVERAGE.tsv");
  if (existsSync(covPath)) {
    const lines = readFileSync(covPath, "utf8").split("\n").slice(1).filter((l) => l.trim().length > 0);
    for (const line of lines) {
      const cols = line.split("\t");
      if (cols.length < 14) continue;
      res.rows += 1;
      const v = cols[11].trim().toLowerCase();
      if (v === "converted") res.converted += 1;
      else if (v === "refuted") res.refuted += 1;
      else if (v === "analysed") res.analysed += 1;
      else res.untriaged += 1;
    }
  }

  const pairsPath = join(dir, "PAIRS.tsv");
  if (existsSync(pairsPath)) {
    const lines = readFileSync(pairsPath, "utf8").split("\n").slice(1).filter((l) => l.trim().length > 0);
    for (const line of lines) {
      const cols = line.split("\t");
      if (cols.length < 7 || !/^P-\d+/.test(cols[0])) continue;
      res.pairsTotal += 1;
      if ((cols[6] ?? "").includes("<fill:")) res.pairsOpen += 1;
    }
  }
  return res;
}

async function syncSelfImprovement(root, rel, convId) {
  if (!rel) return { synced: 0, changed: false };
  const dir = join(root, "audits", rel);
  const lessonsPath = join(dir, "LESSONS.md");
  const pairsPath = join(dir, "PAIRS.tsv");
  const lessonsText = existsSync(lessonsPath) ? readFileSync(lessonsPath, "utf8") : "";
  const pairsText = existsSync(pairsPath) ? readFileSync(pairsPath, "utf8") : "";
  if (!lessonsText && !pairsText) return { synced: 0, changed: false };

  const digest = sha1(`${lessonsText}\u0000${pairsText}`);
  const stateDir = process.env.PLUGIN_DATA || join(homedir(), ".gemini", "antigravity", "scratch", "sca-audit-state");
  mkdirSync(stateDir, { recursive: true });
  const syncMarker = join(stateDir, `sca-learn-sync-${sha1(`${root}:${rel}`).slice(0, 12)}.json`);
  try {
    const prev = JSON.parse(readFileSync(syncMarker, "utf8"));
    if (prev?.digest === digest) return { synced: 0, changed: false };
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
      const ioMod = await import(pathToFileURL(join(root, "plugins", "dsh-thinking", "io.js")).href);
      const ledgerPath = join(root, ".dsh", "audit-env", "learn", "ledger.jsonl");
      const sessionsPath = join(root, ".dsh", "audit-env", "learn", "sessions.jsonl");
      await ioMod.withLock("learn.ledger", { root, agent: "antigravity-stop", waitMs: 3000 }, async () => {
        const seen = new Set();
        if (existsSync(ledgerPath)) {
          for (const l of readFileSync(ledgerPath, "utf8").split("\n")) {
            if (!l.trim()) continue;
            try { seen.add(JSON.parse(l).id); } catch {}
          }
        }
        const now = new Date().toISOString();
        for (const cand of candidates) {
          const id = lessonId(cand.area, cand.lesson);
          if (seen.has(id)) continue;
          seen.add(id);
          ioMod.appendLine(ledgerPath, {
            id,
            at: now,
            kind: "ingested",
            hits: 0,
            session: convId,
            ...cand,
          });
          synced += 1;
        }
      });
      if (synced > 0) {
        ioMod.appendLine(sessionsPath, {
          at: new Date().toISOString(),
          kind: "self-improve-sync",
          session: convId,
          runner: "antigravity",
          run: rel,
          synced,
        });
      }
    } catch { /* never break stop hook */ }
  }

  try { writeFileSync(syncMarker, JSON.stringify({ digest, synced, at: new Date().toISOString() })); } catch {}
  return { synced, changed: true };
}

function readContinuousConfig(root) {
  const cfgPath = join(root, ".state", "continuous-audit");
  if (!existsSync(cfgPath)) return null;
  const raw = readFileSync(cfgPath, "utf8").trim();
  if (!raw || /^(?:0|false|off|disabled)$/i.test(raw)) return null;
  if (/^(?:1|true|on|enabled)$/i.test(raw)) {
    return { enabled: true, target: "", run: "", minConverted: 1, maxContinuations: 6, requireAllClosed: false, done: false };
  }
  try {
    const parsed = JSON.parse(raw);
    if (!parsed || parsed.enabled === false || parsed.done === true) return null;
    return {
      enabled: true,
      target: String(parsed.target ?? ""),
      run: String(parsed.run ?? ""),
      minConverted: Math.max(0, Number(parsed.minConverted ?? 1)),
      maxContinuations: Math.min(HARD_MAX_CONTINUATIONS, Math.max(1, Number(parsed.maxContinuations ?? 6))),
      requireAllClosed: Boolean(parsed.requireAllClosed ?? false),
      done: Boolean(parsed.done ?? false),
    };
  } catch {
    return null;
  }
}

async function main() {
  const payload = readStdin();
  if (!isAuditWorkspace(payload) || !existsSync(AUDIT_ROOT)) {
    process.stdout.write("{}\n");
    return;
  }

  const convId = String(payload?.conversationId ?? "default").replace(/[^A-Za-z0-9_.-]/g, "_");
  const contCfg = readContinuousConfig(AUDIT_ROOT);
  const rel = activeRunRel(AUDIT_ROOT, contCfg?.run);

  // 1. Always run self-improvement sync quietly on turn end
  const sync = await syncSelfImprovement(AUDIT_ROOT, rel, convId);

  // 2. Continuous audit gate — strictly safe against infinite loops and user cancels
  const reason = String(payload?.terminationReason ?? "");
  const fullyIdle = payload?.fullyIdle !== false;
  const continuationActive = Boolean(payload?.continuationActive);

  if (!contCfg || reason !== "NO_TOOL_CALL" || !fullyIdle) {
    process.stdout.write("{}\n");
    return;
  }

  const stateDir = process.env.PLUGIN_DATA || join(homedir(), ".gemini", "antigravity", "scratch", "sca-audit-state");
  mkdirSync(stateDir, { recursive: true });
  const statePath = join(stateDir, `sca-stop-state-${convId}.json`);
  let count = 0;
  let noProgressStreak = 0;
  let prevProgressHash = "";
  if (continuationActive) {
    try {
      const prev = JSON.parse(readFileSync(statePath, "utf8"));
      count = Number(prev?.count ?? 0);
      noProgressStreak = Number(prev?.noProgressStreak ?? 0);
      prevProgressHash = String(prev?.progressHash ?? "");
    } catch { count = 0; }
  }

  if (count >= contCfg.maxContinuations) {
    try { writeFileSync(statePath, JSON.stringify({ count, noProgressStreak, progressHash: prevProgressHash, stoppedAt: new Date().toISOString() })); } catch {}
    process.stdout.write("{}\n");
    return;
  }

  const stats = rel ? inspectRun(AUDIT_ROOT, rel) : { exists: false, rows: 0, converted: 0, untriaged: 0, pairsTotal: 0, pairsOpen: 0 };
  const progressHash = sha1(JSON.stringify({ rel, rows: stats.rows, converted: stats.converted, refuted: stats.refuted, analysed: stats.analysed, pairsOpen: stats.pairsOpen, synced: sync.synced }));
  if (count > 0 && progressHash === prevProgressHash) {
    noProgressStreak += 1;
    if (noProgressStreak >= 2) {
      try { writeFileSync(statePath, JSON.stringify({ count, noProgressStreak, progressHash, stalledAt: new Date().toISOString() })); } catch {}
      process.stdout.write("{}\n");
      return;
    }
  } else {
    noProgressStreak = 0;
  }

  const goalMet =
    stats.converted >= contCfg.minConverted &&
    (!contCfg.requireAllClosed || (stats.untriaged === 0 && stats.pairsOpen === 0));

  if (goalMet) {
    process.stdout.write("{}\n");
    return;
  }

  const nextCount = count + 1;
  try { writeFileSync(statePath, JSON.stringify({ count: nextCount, noProgressStreak, progressHash, updatedAt: new Date().toISOString(), run: rel })); } catch {}

  const targetTag = contCfg.target ? ` target=${contCfg.target}` : "";
  const syncTag = sync.synced > 0 ? ` self_improve=+${sync.synced}_lessons` : "";
  const msg = [
    `CONTINUOUS AUDIT ACTIVE (pass ${nextCount}/${contCfg.maxContinuations}${targetTag}${syncTag}).`,
    rel
      ? `Run audits/${rel}: rows=${stats.rows}, converted=${stats.converted}/${contCfg.minConverted}, untriaged=${stats.untriaged}, open_pairs=${stats.pairsOpen}/${stats.pairsTotal}.`
      : "No active run set in .state/active-run yet.",
    "Do not stop while the audit target is unmet: pick the next highest-yield untouched surface or open pair, read source code directly, verify invariants/guards, update COVERAGE.tsv/LESSONS.md, or set {\"enabled\":false} in .state/continuous-audit only when all scoped surfaces are exhausted.",
  ].join(" ");

  process.stdout.write(JSON.stringify({ decision: "continue", reason: msg }) + "\n");
}

main().catch(() => {
  process.stdout.write("{}\n");
});
