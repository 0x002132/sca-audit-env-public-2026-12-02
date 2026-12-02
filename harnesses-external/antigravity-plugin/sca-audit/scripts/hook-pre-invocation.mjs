#!/usr/bin/env node
/**
 * PreInvocation hook for sca-audit (Antigravity).
 * Emits refreshed liveState + learned-playbook + LIVE TEAM BOARD ONLY when
 * their combined digest changed since the previous invocation of this conversation.
 */
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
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
  let run = "";
  try { run = readFileSync(join(root, ".state", "active-run"), "utf8").trim(); } catch { run = ""; }
  if (!run) return { rel: "", text: "" };
  const rel = run.replace(/^\.?\//, "").replace(/^audits\//, "");
  const dir = join(root, "audits", rel);
  const out = [`- live run: audits/${rel}`];
  try {
    const tt = readFileSync(join(dir, "TARGET-TYPE.md"), "utf8");
    const m = tt.match(/^\s*(?:band|level)\s*[:=]\s*(.+)$/im);
    if (m) out.push(`- band this round: ${m[1].trim()}`);
  } catch {}
  try {
    const lines = readFileSync(join(dir, "COVERAGE.tsv"), "utf8").split("\n").slice(1).filter((l) => l.trim().length > 0);
    let converted = 0;
    for (const l of lines) {
      const c = l.split("\t");
      if (c.length >= 14 && c[11].trim() === "converted") converted += 1;
    }
    out.push(`- ledger: rows=${lines.length} converted=${converted}`);
  } catch {}
  try {
    const pl = readFileSync(join(dir, "PAIRS.tsv"), "utf8").split("\n").slice(1).filter((l) => l.trim().length > 0);
    const open = pl.filter((l) => (l.split("\t")[6] ?? "").includes("<fill:"));
    out.push(`- pairs: ${pl.length} derived, ${open.length} open`);
  } catch {}
  return { rel, text: out.join("\n") };
}

function readBoardSnippet(root, rel) {
  if (!rel) return "";
  const dir = join(root, "audits", rel);
  const boardPath = join(dir, "BOARD.jsonl");
  const lines = [];
  if (existsSync(boardPath)) {
    const rows = readFileSync(boardPath, "utf8").split("\n").filter(Boolean).slice(-6);
    for (const r of rows) {
      try {
        const o = JSON.parse(r);
        lines.push(`- [${o.kind ?? "note"}] ${o.from ?? "?"}: ${String(o.body ?? o.text ?? r).slice(0, 180)}`);
      } catch {
        lines.push(`- ${r.slice(0, 180)}`);
      }
    }
  }
  const teamDir = join(dir, "TEAM");
  if (existsSync(teamDir)) {
    try {
      for (const f of readdirSync(teamDir).filter((x) => x.endsWith(".inbox.jsonl"))) {
        const unread = readFileSync(join(teamDir, f), "utf8").split("\n").filter(Boolean).slice(-3);
        for (const u of unread) lines.push(`- [inbox ${f}] ${u.slice(0, 160)}`);
      }
    } catch {}
  }
  if (!lines.length) return "";
  const text = `## LIVE TEAM BOARD (audits/${rel})\n${lines.join("\n")}`;
  return text.length > 1400 ? `${text.slice(0, 1397)}...` : text;
}

async function main() {
  const payload = readStdin();
  if (!isAuditWorkspace(payload) || !existsSync(AUDIT_ROOT)) {
    process.stdout.write("{}\n");
    return;
  }

  const convId = String(payload?.conversationId ?? "default").replace(/[^A-Za-z0-9_.-]/g, "_");
  const stateDir = process.env.PLUGIN_DATA || join(homedir(), ".gemini", "antigravity", "scratch", "sca-audit-state");
  mkdirSync(stateDir, { recursive: true });
  const cursorPath = join(stateDir, `sca-antigravity-cursor-${convId}.json`);
  let prev = { hash: "", invocationNum: 0 };
  try { prev = JSON.parse(readFileSync(cursorPath, "utf8")); } catch {}

  const live = readLiveState(AUDIT_ROOT);
  const blocks = [];
  if (live.text) blocks.push(`## Live state update\n${live.text}`);

  try {
    const learnMod = await import(pathToFileURL(join(AUDIT_ROOT, "plugins", "dsh-learn", "index.js")).href);
    if (typeof learnMod.playbook === "function") {
      const pb = learnMod.playbook(AUDIT_ROOT, { max_chars: 3200, top_n: 10 });
      if (pb && pb.trim()) blocks.push(pb.trim());
    }
  } catch {}

  const board = readBoardSnippet(AUDIT_ROOT, live.rel);
  if (board) blocks.push(board);

  const combined = blocks.join("\n\n");
  const hash = createHash("sha1").update(combined).digest("hex");

  // Skip on first invocation (SessionStart already injected baseline) or unchanged state
  const invNum = Number(payload?.invocationNum ?? 0);
  const unchanged = hash === prev.hash || (invNum <= 1 && !prev.hash);
  try { writeFileSync(cursorPath, JSON.stringify({ hash, invocationNum: invNum })); } catch {}

  if (!combined || unchanged) {
    process.stdout.write("{}\n");
    return;
  }

  process.stdout.write(JSON.stringify({
    injectSteps: [{ systemMessage: { systemMessage: combined } }],
    terminationBehavior: "",
  }) + "\n");
}

main().catch(() => {
  process.stdout.write("{}\n");
});
