#!/usr/bin/env node
/**
 * PostToolUse hook for sca-audit (Antigravity).
 * Appends compact usage telemetry to /root/SMART_CONTRACT_AUDIT/.state/plugin-usage.jsonl
 * when operating inside SMART_CONTRACT_AUDIT. Always emits `{}` per Antigravity contract.
 */
import { appendFileSync, existsSync, mkdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const AUDIT_ROOT = process.env.DSH_AUDIT_ROOT || "/root/SMART_CONTRACT_AUDIT";

function readStdin() {
  try { return JSON.parse(readFileSync(0, "utf8") || "{}"); } catch { return {}; }
}

function isAuditWorkspace(payload) {
  if (process.env.SCA_AUDIT_FORCE === "1") return true;
  const cwd = String(payload?.cwd ?? "");
  if (cwd === AUDIT_ROOT || cwd.startsWith(`${AUDIT_ROOT}/`)) return true;
  const ws = Array.isArray(payload?.workspacePaths) ? payload.workspacePaths : [];
  return ws.some((p) => { const s = String(p ?? ""); return s === AUDIT_ROOT || s.startsWith(`${AUDIT_ROOT}/`); });
}

try {
  const payload = readStdin();
  if (payload?.toolCall && isAuditWorkspace(payload) && existsSync(AUDIT_ROOT)) {
    const dir = join(AUDIT_ROOT, ".state");
    if (!existsSync(dir)) mkdirSync(dir, { recursive: true });
    appendFileSync(
      join(dir, "plugin-usage.jsonl"),
      `${JSON.stringify({
        ts: new Date().toISOString(),
        tool: String(payload.toolCall.name ?? "unknown").slice(0, 64),
        ok: payload.error ? 0 : 1,
        runner: "antigravity",
      })}\n`,
    );
  }
} catch { /* telemetry never blocks */ }

process.stdout.write("{}\n");
