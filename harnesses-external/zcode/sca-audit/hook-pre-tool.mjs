#!/usr/bin/env node
/**
 * PreToolUse hook for ZCode on SMART_CONTRACT_AUDIT.
 * Delegates directly to /root/SMART_CONTRACT_AUDIT/plugins/dsh-audit-guard/index.js
 * so map-first, hard-rules:3/6/7, and read-mediation stay single-source-of-truth.
 * Exit 0 allows; exit 2 with stderr message blocks cleanly under ZCode's strict hook protocol.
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
  const candidates = [
    payload?.cwd,
    process.env.ZCODE_PROJECT_DIR,
    process.env.CLAUDE_PROJECT_DIR,
  ].map((v) => String(v ?? ""));
  return candidates.some((p) => p === AUDIT_ROOT || p.startsWith(`${AUDIT_ROOT}/`));
}

function extractToolCall(payload) {
  const name = payload?.tool_name ?? payload?.toolName ?? payload?.toolCall?.name ?? payload?.name ?? "";
  const input = payload?.tool_input ?? payload?.toolInput ?? payload?.toolCall?.args ?? payload?.arguments ?? {};
  return { name: String(name), input: input && typeof input === "object" ? input : {} };
}

function touchesAuditRoot(payload, input) {
  if (isAuditWorkspace(payload)) return true;
  return JSON.stringify(input).includes(AUDIT_ROOT);
}

function mapZCodeToolCall(name, a) {
  const raw = name.toLowerCase();
  if (raw === "bash" || raw === "shell" || raw === "run_command") {
    return { name: "bash", arguments: { command: String(a.command ?? a.cmd ?? "") } };
  }
  if (["write", "edit", "applypatch", "apply_patch", "multiedit", "notebookedit"].includes(raw)) {
    const filePath = String(a.file_path ?? a.filePath ?? a.path ?? a.target_file ?? "");
    const patch = String(a.patch ?? a.input ?? "");
    if (!filePath && patch) {
      const m = patch.match(/^\*\*\* (?:Add|Update|Delete) File:\s*(.+)$/m);
      if (m) return { name: "write", arguments: { file_path: m[1].trim() } };
    }
    return { name: "write", arguments: { file_path: filePath } };
  }
  if (raw === "grep" || raw === "search" || raw === "ripgrep") {
    return { name: "grep", arguments: { path: String(a.path ?? a.dir ?? ""), pattern: String(a.pattern ?? a.query ?? "") } };
  }
  if (raw === "glob" || raw === "ls" || raw === "list_dir") {
    const dir = String(a.path ?? a.dir ?? "");
    const pat = String(a.pattern ?? a.glob ?? "");
    const combined = dir && pat ? `${dir.replace(/\/$/, "")}/${pat}` : (dir || pat);
    return { name: "glob", arguments: { pattern: combined } };
  }
  return { name: raw, arguments: a };
}

async function main() {
  const payload = readStdin();
  const { name, input } = extractToolCall(payload);
  if (!name || !touchesAuditRoot(payload, input) || !existsSync(AUDIT_ROOT)) return;

  process.env.DSH_AUDIT_ROOT = AUDIT_ROOT;
  process.env.DSH_RAW_GATES = "1";
  const inAuditWs = isAuditWorkspace(payload);
  if (!inAuditWs) process.env.DSH_NO_PROBE = "1";

  const mapped = mapZCodeToolCall(name, input);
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
    return;
  }

  if (typeof preExecHandler !== "function") return;
  const verdict = await preExecHandler(mapped, async () => ({ kind: "accept" }));
  if (verdict && verdict.kind === "deny") {
    process.stderr.write(`${String(verdict.reason ?? "Refused by workspace audit guard.")}\n`);
    process.exit(2);
  }
}

main().catch(() => {});
