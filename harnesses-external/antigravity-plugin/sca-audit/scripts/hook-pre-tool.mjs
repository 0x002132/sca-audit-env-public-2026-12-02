#!/usr/bin/env node
/**
 * PreToolUse hook for sca-audit (Antigravity).
 * Delegates directly to /root/SMART_CONTRACT_AUDIT/plugins/dsh-audit-guard/index.js
 * so map-first, hard-rules:3 (sqlite3), hard-rules:6 (targets/ read-only),
 * hard-rules:7 (no external publish), and read-mediation stay 100% single-source-of-truth.
 *
 * Scoped strictly to /root/SMART_CONTRACT_AUDIT; unrelated workspaces pass through immediately.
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
  const ws = Array.isArray(payload?.workspacePaths) ? payload.workspacePaths : [];
  return ws.some((p) => {
    const s = String(p ?? "");
    return s === AUDIT_ROOT || s.startsWith(`${AUDIT_ROOT}/`);
  });
}

function touchesAuditRoot(payload) {
  if (isAuditWorkspace(payload)) return true;
  const argBlob = JSON.stringify(payload?.toolCall?.args ?? {});
  return argBlob.includes(AUDIT_ROOT);
}

function mapAntigravityToolCall(toolCall) {
  const rawName = String(toolCall?.name ?? "").toLowerCase();
  const a = toolCall?.args && typeof toolCall.args === "object" ? toolCall.args : {};

  if (rawName === "run_command" || rawName === "bash" || rawName === "shell") {
    return { name: "bash", arguments: { command: String(a.CommandLine ?? a.command ?? "") } };
  }
  if (["write_file", "edit_file", "write_to_file", "replace_file_content", "multi_replace_file_content"].includes(rawName)) {
    return {
      name: "write",
      arguments: { file_path: String(a.Path ?? a.TargetFile ?? a.file_path ?? a.path ?? "") },
    };
  }
  if (rawName === "grep_search") {
    return {
      name: "grep",
      arguments: { path: String(a.SearchPath ?? a.path ?? ""), pattern: String(a.Query ?? "") },
    };
  }
  if (rawName === "find_by_name" || rawName === "list_dir") {
    const dir = String(a.SearchDirectory ?? a.DirectoryPath ?? "");
    const pat = String(a.Pattern ?? "");
    const combined = dir && pat ? `${dir.replace(/\/$/, "")}/${pat}` : (dir || pat);
    return { name: "glob", arguments: { pattern: combined } };
  }
  return { name: rawName, arguments: a };
}

async function main() {
  const payload = readStdin();
  if (!payload?.toolCall || !touchesAuditRoot(payload) || !existsSync(AUDIT_ROOT)) {
    process.stdout.write(JSON.stringify({ decision: "allow" }) + "\n");
    return;
  }

  // In Antigravity, gates execute via sca-stage.mjs or python3 scripts/*.py directly (no DSH rule_run tool)
  process.env.DSH_AUDIT_ROOT = AUDIT_ROOT;
  process.env.DSH_RAW_GATES = "1";
  const inAuditWs = isAuditWorkspace(payload);
  if (!inAuditWs) process.env.DSH_NO_PROBE = "1";

  const mapped = mapAntigravityToolCall(payload.toolCall);
  // Keep read-mediation strict on targets/ while allowing non-target maintenance commands (docs/, env/, scripts/)
  if (mapped.name === "bash") {
    const cmd = String(mapped.arguments?.command ?? "");
    const auditEsc = AUDIT_ROOT.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const cdAudit = new RegExp(`(?:^|[;&|]\\s*)cd\\s+["']?${auditEsc}(?:\\/|["']|\\s|&&|;|$)`).test(cmd);
    const relTargets = /(?:^|[\s"'=/<])targets(?:\/|$|[\s"'])/.test(cmd);
    const touchesTargets = inAuditWs
      ? relTargets
      : (cmd.includes(`${AUDIT_ROOT}/targets`) || (cdAudit && relTargets));
    if (!touchesTargets) process.env.DSH_RAW_READS = "1";
  }

  let preExecHandler = null;
  try {
    const guardPath = join(AUDIT_ROOT, "plugins", "dsh-audit-guard", "index.js");
    const mod = await import(pathToFileURL(guardPath).href);
    const ctx = {
      tools: { register: () => () => {} },
      on(event, fn) { if (event === "tools/pre-execute") preExecHandler = fn; return () => {}; },
    };
    await mod.apply(ctx, { root: AUDIT_ROOT });
  } catch {
    process.stdout.write(JSON.stringify({ decision: "allow" }) + "\n");
    return;
  }

  if (typeof preExecHandler !== "function") {
    process.stdout.write(JSON.stringify({ decision: "allow" }) + "\n");
    return;
  }

  const verdict = await preExecHandler(mapped, async () => ({ kind: "accept" }));

  if (verdict && verdict.kind === "deny") {
    process.stdout.write(JSON.stringify({
      decision: "deny",
      reason: String(verdict.reason ?? "Refused by sca-audit PreToolUse guard."),
    }) + "\n");
    return;
  }

  process.stdout.write(JSON.stringify({ decision: "allow" }) + "\n");
}

main().catch(() => {
  process.stdout.write(JSON.stringify({ decision: "allow" }) + "\n");
});
