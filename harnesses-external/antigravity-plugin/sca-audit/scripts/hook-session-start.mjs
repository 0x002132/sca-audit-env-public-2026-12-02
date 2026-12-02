#!/usr/bin/env node
/**
 * SessionStart hook for sca-audit (Antigravity).
 * Scoped strictly to /root/SMART_CONTRACT_AUDIT (or SCA_AUDIT_FORCE=1).
 * Injects live run state, compact map digest, and learned-playbook directly from
 * the workspace's canonical data stores without duplicating any DSH logic.
 */
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const AUDIT_ROOT = process.env.DSH_AUDIT_ROOT || "/root/SMART_CONTRACT_AUDIT";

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

function readLiveState(root) {
  const out = [];
  let run = "";
  try { run = readFileSync(join(root, ".state", "active-run"), "utf8").trim(); } catch { run = ""; }
  if (!run) return "- live: no .state/active-run pointer; set it before writing the first row (map -> eyes -> claim).";
  const rel = run.replace(/^\.?\//, "").replace(/^audits\//, "");
  const dir = join(root, "audits", rel);
  out.push(`- live run: audits/${rel}`);
  let band = "";
  try {
    const tt = readFileSync(join(dir, "TARGET-TYPE.md"), "utf8");
    const m = tt.match(/^\s*(?:band|level)\s*[:=]\s*(.+)$/im);
    if (m) band = m[1].trim();
  } catch {}
  out.push(band ? `- band this round: ${band}` : "- band this round: not stated in TARGET-TYPE.md");
  try {
    const lines = readFileSync(join(dir, "COVERAGE.tsv"), "utf8").split("\n").slice(1).filter((l) => l.trim().length > 0);
    let converted = 0;
    for (const l of lines) {
      const c = l.split("\t");
      if (c.length >= 14 && c[11].trim() === "converted") converted += 1;
    }
    out.push(`- ledger: rows=${lines.length} converted=${converted}`);
  } catch {
    out.push("- ledger: no COVERAGE.tsv yet");
  }
  try {
    const pl = readFileSync(join(dir, "PAIRS.tsv"), "utf8").split("\n").slice(1).filter((l) => l.trim().length > 0);
    const open = pl.filter((l) => (l.split("\t")[6] ?? "").includes("<fill:"));
    out.push(`- pairs: ${pl.length} derived, ${open.length} open`);
  } catch {
    out.push("- pairs: none derived yet");
  }
  return out.join("\n");
}

async function main() {
  const payload = readStdin();
  if (!isAuditWorkspace(payload) || !existsSync(AUDIT_ROOT)) {
    process.stdout.write("{}\n");
    return;
  }

  const blocks = [];
  blocks.push(`## Live state of this round\n${readLiveState(AUDIT_ROOT)}`);

  let lessonCount = 0;
  try {
    const learnMod = await import(pathToFileURL(join(AUDIT_ROOT, "plugins", "dsh-learn", "index.js")).href);
    if (typeof learnMod.playbook === "function") {
      const pb = learnMod.playbook(AUDIT_ROOT, { max_chars: 3200, top_n: 10 });
      if (pb && pb.trim()) blocks.push(pb.trim());
    }
    const ledgerPath = join(AUDIT_ROOT, ".dsh", "audit-env", "learn", "ledger.jsonl");
    if (existsSync(ledgerPath)) {
      lessonCount = readFileSync(ledgerPath, "utf8").split("\n").filter(Boolean).length;
    }
  } catch { /* degrade cleanly */ }

  try {
    const thinkMod = await import(pathToFileURL(join(AUDIT_ROOT, "plugins", "dsh-thinking", "index.js")).href);
    if (typeof thinkMod.mapDigest === "function") {
      const md = thinkMod.mapDigest(AUDIT_ROOT);
      if (md && md.trim()) blocks.push(md.trim());
    }
  } catch { /* degrade cleanly */ }

  // Log session-start to durable learning ledger (mirrors dsh-learn agent/created hook)
  try {
    const ioMod = await import(pathToFileURL(join(AUDIT_ROOT, "plugins", "dsh-thinking", "io.js")).href);
    ioMod.appendLine(join(AUDIT_ROOT, ".dsh", "audit-env", "learn", "sessions.jsonl"), {
      at: new Date().toISOString(),
      kind: "session-start",
      session: String(payload?.conversationId ?? "antigravity"),
      runner: "antigravity",
      lessons: lessonCount,
    });
  } catch { /* telemetry never blocks startup */ }

  const message = blocks.filter(Boolean).join("\n\n");
  if (!message) {
    process.stdout.write("{}\n");
    return;
  }
  process.stdout.write(JSON.stringify({
    injectSteps: [{ systemMessage: { systemMessage: message } }],
  }) + "\n");
}

main().catch(() => {
  process.stdout.write("{}\n");
});
