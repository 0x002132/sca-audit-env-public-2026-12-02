#!/usr/bin/env node
/**
 * sca-stage.mjs — Standalone, harness-agnostic CLI dispatcher over the
 * SMART_CONTRACT_AUDIT plugin modules (10 stages / 90 actions + learn).
 *
 * Single source of truth: imports /root/SMART_CONTRACT_AUDIT/plugins/dsh-* directly
 * without requiring a DSH host, without duplicating gate logic, and without adding
 * files under /root/SMART_CONTRACT_AUDIT/scripts/ (keeps Rule 28 env_contract green).
 */
import { appendFileSync, existsSync, mkdirSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const BASE = process.env.DSH_AUDIT_ROOT || "/root/SMART_CONTRACT_AUDIT";
const RUNNER = process.env.SCA_RUNNER || "cli";
process.env.DSH_AUDIT_ROOT = BASE;

const MODULES = [
  "dsh-audit-guard",
  "dsh-audit-tools",
  "dsh-blind-guard",
  "dsh-claim-gates",
  "dsh-codebook",
  "dsh-directive",
  "dsh-program-terms",
  "dsh-repo-graph",
  "dsh-rule-runner",
  "dsh-skill-author",
  "dsh-skill-forge",
  "dsh-skip-guard",
  "dsh-target-map",
  "dsh-team",
  "dsh-technique",
  "dsh-thinking",
];

const STAGES = {
  map: ["target_map", "role_map", "lane_plan", "codebook_build", "codebook_label", "codebook_stats", "codebook_ingest", "repo_graph", "group_status", "actor_census", "site_order_audit", "sight_pack"],
  eye: ["atlas", "slice", "slice_packet", "codebook_find", "codebook_explain", "codebook_areas", "relation"],
  think: ["think_reuse", "think_protocol", "think_hard", "think_check", "think_era", "hunt_chain", "compose_pairs", "findings_logic", "fault_implications", "corpus_digest", "upgrade_diff", "patch_archaeology"],
  ax: ["axiom_report"],
  run: ["rule_run", "fixture_index", "fixture_scaffold", "poc_lint"],
  claim: ["claim_judge", "severity_guard", "novelty_gate", "design_gate", "impact_chain", "by_design_check", "privilege_closure", "prior_shapes", "submitted_marks"],
  close: ["eval_rows", "skip_guard", "close_guard", "gate_canary", "line_attention", "blind_guard", "run_origin_guard", "run_check", "knowledge_forge"],
  next: ["group_next", "team_register", "team_claim", "team_board", "team_inbox", "team_status", "team_dispatch", "technique_ledger", "directive_normalize", "loop_step", "audit_state"],
  env: ["plugin_install_audit", "plugin_usage", "env_contract", "env_prune", "doc_hygiene", "prose_guard", "db_independence", "rule_list", "rule_map", "rule_enforcement", "guard_status", "impact_check", "skill_factory", "skill_research", "skill_scaffold", "skill_invariant_check", "skill_gate", "skill_list", "skill_read", "skill_check", "skill_link", "lead_review"],
  web: ["external_fact", "program_terms", "research_grow"],
  learn: ["add", "ingest_lessons", "ingest_pairs", "list", "score", "promote", "prune", "stats", "playbook", "assess", "effect"],
};

const STAGE_PURPOSE = {
  map: "branch 1 — type, map, lanes and groups",
  eye: "branch 2 — index-first reading (atlas, slice, codebook, relation)",
  think: "branch 3 — hypothesis, corpus reuse, mechanism family, derived pairs",
  ax: "branch 4 — target axioms (coupling, windows, unbound recipients, destinations)",
  run: "branch 5 — execution (gate scripts, fixtures, poc_lint)",
  claim: "branch 6 — claim reportability, severity, novelty, design gates",
  close: "branch 8 — close checks (eval_rows, skip/close/blind/origin guards)",
  next: "branch 9 — unit/team coordination, board, locks, technique, loop_step",
  env: "environment — rules, skills, usage, hygiene, impact_check, env_contract",
  web: "external — quote-verified external_fact, program_terms, research_grow",
  learn: "cross-session learning ledger (playbook, ingest_lessons, ingest_pairs, effect)",
};

const ACTION_TO_MODULE = {
  severity_guard: "dsh-audit-guard", run_origin_guard: "dsh-audit-guard", claim_judge: "dsh-audit-guard",
  axiom_report: "dsh-audit-guard", skill_factory: "dsh-audit-guard", env_prune: "dsh-audit-guard",
  prose_guard: "dsh-audit-guard", skill_research: "dsh-audit-guard", plugin_install_audit: "dsh-audit-guard",
  plugin_usage: "dsh-audit-guard", db_independence: "dsh-audit-guard", doc_hygiene: "dsh-audit-guard",
  site_order_audit: "dsh-audit-guard", guard_status: "dsh-audit-guard", eval_rows: "dsh-audit-guard",
  gate_canary: "dsh-audit-guard",
  loop_step: "dsh-audit-tools", audit_state: "dsh-audit-tools", knowledge_forge: "dsh-audit-tools",
  fixture_scaffold: "dsh-audit-tools", sight_pack: "dsh-audit-tools", run_check: "dsh-audit-tools",
  poc_lint: "dsh-audit-tools", research_grow: "dsh-audit-tools", lead_review: "dsh-audit-tools",
  blind_guard: "dsh-blind-guard", actor_census: "dsh-blind-guard",
  design_gate: "dsh-claim-gates", novelty_gate: "dsh-claim-gates", impact_check: "dsh-claim-gates",
  by_design_check: "dsh-claim-gates", fixture_index: "dsh-claim-gates", impact_chain: "dsh-claim-gates",
  upgrade_diff: "dsh-claim-gates", patch_archaeology: "dsh-claim-gates",
  codebook_build: "dsh-codebook", codebook_label: "dsh-codebook", codebook_find: "dsh-codebook",
  codebook_explain: "dsh-codebook", codebook_areas: "dsh-codebook", codebook_ingest: "dsh-codebook",
  findings_logic: "dsh-codebook", corpus_digest: "dsh-codebook", fault_implications: "dsh-codebook",
  codebook_stats: "dsh-codebook",
  directive_normalize: "dsh-directive", line_attention: "dsh-directive",
  program_terms: "dsh-program-terms", external_fact: "dsh-program-terms",
  repo_graph: "dsh-repo-graph", group_status: "dsh-repo-graph", group_next: "dsh-repo-graph",
  rule_list: "dsh-rule-runner", rule_map: "dsh-rule-runner", rule_run: "dsh-rule-runner",
  rule_enforcement: "dsh-rule-runner",
  skill_scaffold: "dsh-skill-author", skill_invariant_check: "dsh-skill-author", skill_gate: "dsh-skill-author",
  skill_list: "dsh-skill-forge", skill_read: "dsh-skill-forge", skill_check: "dsh-skill-forge",
  skill_link: "dsh-skill-forge",
  skip_guard: "dsh-skip-guard", close_guard: "dsh-skip-guard",
  target_map: "dsh-target-map", role_map: "dsh-target-map", lane_plan: "dsh-target-map",
  relation: "dsh-target-map", privilege_closure: "dsh-target-map", atlas: "dsh-target-map",
  slice: "dsh-target-map", slice_packet: "dsh-target-map",
  team_register: "dsh-team", team_board: "dsh-team", team_inbox: "dsh-team",
  team_status: "dsh-team", team_dispatch: "dsh-team", team_claim: "dsh-team",
  technique_ledger: "dsh-technique",
  think_reuse: "dsh-thinking", think_protocol: "dsh-thinking", think_hard: "dsh-thinking",
  think_check: "dsh-thinking", think_era: "dsh-thinking", env_contract: "dsh-thinking",
  submitted_marks: "dsh-thinking", prior_shapes: "dsh-thinking", hunt_chain: "dsh-thinking",
  compose_pairs: "dsh-thinking",
};

const GATE_ACTIONS = new Set([
  "eval_rows", "claim_judge", "severity_guard", "novelty_gate", "design_gate",
  "impact_chain", "by_design_check", "blind_guard", "skip_guard", "close_guard",
  "run_origin_guard", "poc_lint", "axiom_report", "compose_pairs", "gate_canary",
  "env_contract", "doc_hygiene", "prose_guard", "skill_gate", "skill_invariant_check",
  "plugin_install_audit", "site_order_audit", "rule_run", "team_register",
]);

function firstLine(text, max = 140) {
  const s = String(text ?? "").replace(/\s+/g, " ").trim();
  const cut = s.split(/(?<=\.)\s/)[0];
  return (cut.length > max ? cut.slice(0, max - 1) + "…" : cut) || "(no description)";
}

function requiredOf(def) {
  const params = def?.parameters ?? {};
  if (Array.isArray(params.required)) return [...params.required];
  if (params.properties && typeof params.properties === "object") {
    return Object.entries(params.properties)
      .filter(([, spec]) => spec && spec.required)
      .map(([k]) => k);
  }
  return Object.entries(params)
    .filter(([, spec]) => spec && spec.required)
    .map(([k]) => k);
}

function propSpecOf(def, key) {
  const params = def?.parameters ?? {};
  if (params.properties && params.properties[key]) return params.properties[key];
  if (params[key] && typeof params[key] === "object") return params[key];
  return null;
}

function coerceValue(raw, spec) {
  if (raw === undefined || raw === null) return raw;
  const t = spec?.type;
  if (t === "boolean") {
    if (typeof raw === "boolean") return raw;
    if (raw === "true" || raw === "1") return true;
    if (raw === "false" || raw === "0") return false;
  }
  if (t === "number" || t === "integer") {
    const n = Number(raw);
    if (!Number.isNaN(n)) return t === "integer" ? Math.trunc(n) : n;
  }
  if (t === "array" || t === "object") {
    if (typeof raw === "string") {
      try { return JSON.parse(raw); } catch { return raw; }
    }
  }
  return raw;
}

async function captureModules(modNames) {
  const defs = new Map();
  const errors = [];
  const toolsProxy = new Proxy({}, {
    get(_target, key) {
      if (key === "register") {
        return (definition) => {
          defs.set(definition.name, definition);
          return () => {};
        };
      }
      // Critical fix over dsh-stage: allow cross-tool lookup (e.g. claim_judge -> poc_lint, program_terms)
      if (key === "get") {
        return (toolName) => defs.get(toolName);
      }
      return () => {};
    },
  });
  // Deliberately omit systemPrompt & on so no prompt-section receipts or DSH hooks fire during CLI execution
  const sandbox = {
    tools: toolsProxy,
    effect: (fn) => { if (typeof fn === "function") fn(); return () => {}; },
    inject: (_deps, cb) => (typeof cb === "function" ? cb(sandbox) : undefined),
    get: () => undefined,
    emit: () => {},
    logger: { info() {}, warn() {}, error() {}, debug() {} },
  };
  for (const mod of modNames) {
    try {
      const candidates = ["index.js", "lib/index.js"].map((rel) => join(BASE, "plugins", mod, rel));
      const entry = candidates.find((p) => existsSync(p));
      if (!entry) {
        errors.push(`${mod}: no entry (index.js or lib/index.js)`);
        continue;
      }
      const imported = await import(pathToFileURL(entry).href);
      if (typeof imported.apply !== "function") {
        errors.push(`${mod}: no apply export`);
        continue;
      }
      const cfg = mod === "dsh-learn"
        ? { root: BASE, max_chars: 3200, top_n: 10, auto_capture: false }
        : { root: BASE };
      await imported.apply(sandbox, cfg);
    } catch (error) {
      errors.push(`${mod}: ${error.message}`);
    }
  }
  return { defs, errors };
}

function parseCliArgs(argv) {
  const positional = [];
  const flags = {};
  for (let i = 0; i < argv.length; i += 1) {
    const tok = argv[i];
    if (tok.startsWith("--")) {
      const eq = tok.indexOf("=");
      if (eq !== -1) {
        flags[tok.slice(2, eq)] = tok.slice(eq + 1);
      } else {
        const key = tok.slice(2);
        const next = argv[i + 1];
        if (next === undefined || next.startsWith("--")) {
          flags[key] = true;
        } else {
          flags[key] = next;
          i += 1;
        }
      }
    } else if (tok.includes("=") && positional.length >= 2) {
      const eq = tok.indexOf("=");
      flags[tok.slice(0, eq)] = tok.slice(eq + 1);
    } else {
      positional.push(tok);
    }
  }
  return { positional, flags };
}

function recordUsage(toolName, ok) {
  try {
    const dir = join(BASE, ".state");
    if (!existsSync(dir)) mkdirSync(dir, { recursive: true });
    appendFileSync(
      join(dir, "plugin-usage.jsonl"),
      `${JSON.stringify({ ts: new Date().toISOString(), tool: String(toolName).slice(0, 64), ok: ok ? 1 : 0, runner: RUNNER })}\n`,
    );
  } catch { /* telemetry must never break execution */ }
}

async function maybeCaptureGateRefusal(action, output) {
  if (!GATE_ACTIONS.has(action)) return;
  try {
    const learnMod = await import(pathToFileURL(join(BASE, "plugins", "dsh-learn", "index.js")).href);
    const ioMod = await import(pathToFileURL(join(BASE, "plugins", "dsh-thinking", "io.js")).href);
    const line = typeof learnMod.refusalLine === "function" ? learnMod.refusalLine(output) : null;
    if (!line) return;
    const { createHash } = await import("node:crypto");
    const { readFileSync } = await import("node:fs");
    const ledgerPath = join(BASE, ".dsh", "audit-env", "learn", "ledger.jsonl");
    const lessonText = `gate ${action} refused: ${line}`;
    const id = `L-${createHash("sha1").update(`${action}\0${lessonText}`).digest("hex").slice(0, 8)}`;
    await ioMod.withLock("learn.ledger", { root: BASE, agent: RUNNER }, async () => {
      if (existsSync(ledgerPath) && readFileSync(ledgerPath, "utf8").includes(`"id":"${id}"`)) return;
      ioMod.appendLine(ledgerPath, {
        id,
        at: new Date().toISOString(),
        kind: "gate-refusal",
        scope: "gate",
        level: "hidden",
        area: action,
        lesson: lessonText,
        evidence: `tool:${action}`,
        weight: 0,
        hits: 0,
        session: RUNNER,
      });
    });
  } catch { /* capture must never fail caller */ }
}

async function main() {
  const { positional, flags } = parseCliArgs(process.argv.slice(2));
  const [stage, action] = positional;

  if (!stage || stage === "list" || stage === "help" || stage === "--help") {
    const lines = ["sca-stage — universal runner over SMART_CONTRACT_AUDIT plugin gates (11 stages):"];
    for (const [st, acts] of Object.entries(STAGES)) {
      lines.push(`  ${st.padEnd(6)} (${String(acts.length).padStart(2)})  ${STAGE_PURPOSE[st]}`);
    }
    lines.push("\nUsage: node sca-stage.mjs <stage> <action|list|stage_status> [--args '{...}'] [--key value ...]");
    process.stdout.write(`${lines.join("\n")}\n`);
    return;
  }

  if (!STAGES[stage]) {
    process.stderr.write(`REFUSED exit=2: unknown stage "${stage}". Valid: ${Object.keys(STAGES).join(", ")}\n`);
    process.exit(2);
  }

  if (action === "stage_status") {
    const { defs, errors } = await captureModules([...MODULES, "dsh-learn"]);
    const missing = [];
    for (const [st, names] of Object.entries(STAGES)) {
      if (st === "learn") {
        if (!defs.has("learn")) missing.push("learn:learn");
        continue;
      }
      for (const n of names) if (!defs.has(n)) missing.push(`${st}:${n}`);
    }
    const out = [
      `sca-stage status (root=${BASE})`,
      `modules_captured=${MODULES.length + 1 - errors.length}/${MODULES.length + 1}`,
      `tools_captured=${defs.size}`,
      `tools_get_wired=${defs.has("poc_lint") && defs.has("program_terms") ? "yes" : "no"}`,
      missing.length ? `missing=${missing.join(",")}` : "missing=none",
      errors.length ? `errors:\n- ${errors.join("\n- ")}` : "errors=none",
    ].join("\n");
    process.stdout.write(`${out}\n`);
    if (errors.length || missing.length) process.exit(1);
    return;
  }

  if (!action || action === "list" || action === "help") {
    if (stage === "learn") {
      process.stdout.write(`stage learn (${STAGES.learn.length} actions): ${STAGES.learn.join(", ")}\n`);
      return;
    }
    const neededMods = [...new Set(STAGES[stage].map((a) => ACTION_TO_MODULE[a]).filter(Boolean))];
    const { defs } = await captureModules(neededMods);
    const lines = [`stage ${stage} (${STAGES[stage].length} actions) — ${STAGE_PURPOSE[stage]}:`];
    for (const name of STAGES[stage]) {
      const def = defs.get(name);
      if (!def) { lines.push(`  - ${name} (MISSING)`); continue; }
      const req = requiredOf(def);
      lines.push(`  - ${name}${req.length ? ` (requires: ${req.join(", ")})` : ""} — ${firstLine(def.description)}`);
    }
    process.stdout.write(`${lines.join("\n")}\n`);
    return;
  }

  // Build merged args from --args JSON + individual --key flags
  let extra = {};
  if (flags.args !== undefined) {
    try {
      const parsed = JSON.parse(String(flags.args));
      if (parsed && typeof parsed === "object") extra = parsed;
    } catch (err) {
      process.stderr.write(`REFUSED exit=2: invalid --args JSON: ${err.message}\n`);
      process.exit(2);
    }
  }
  const merged = {};
  for (const [k, v] of Object.entries(flags)) {
    if (k === "args") continue;
    merged[k] = v;
  }
  const rawArgs = { ...merged, ...extra };

  if (stage === "learn") {
    if (!STAGES.learn.includes(action)) {
      process.stderr.write(`REFUSED exit=2: unknown learn action "${action}". Valid: ${STAGES.learn.join(", ")}\n`);
      process.exit(2);
    }
    const { defs, errors } = await captureModules(["dsh-learn"]);
    if (errors.length || !defs.has("learn")) {
      process.stderr.write(`REFUSED exit=3: failed to load dsh-learn: ${errors.join("; ")}\n`);
      process.exit(3);
    }
    const def = defs.get("learn");
    const callArgs = { action };
    for (const [k, v] of Object.entries(rawArgs)) {
      callArgs[k] = coerceValue(v, propSpecOf(def, k));
    }
    const result = await def.execute(callArgs, {});
    const text = typeof result === "string" ? result : JSON.stringify(result, null, 2);
    recordUsage(`learn:${action}`, !/^REFUSED\b/m.test(text));
    process.stdout.write(`${text}\n`);
    return;
  }

  const ownerMod = ACTION_TO_MODULE[action];
  const loadList = ownerMod
    ? (action === "claim_judge" ? ["dsh-audit-guard", "dsh-audit-tools", "dsh-program-terms"] : [ownerMod])
    : MODULES;
  const { defs, errors } = await captureModules(loadList);
  const definition = defs.get(action);
  if (!definition) {
    process.stderr.write(
      `REFUSED exit=2: action "${action}" not found in stage "${stage}".` +
      (errors.length ? ` Load errors: ${errors.join("; ")}` : ` Known: ${STAGES[stage].join(", ")}`) + "\n",
    );
    process.exit(2);
  }

  const args = {};
  for (const [k, v] of Object.entries(rawArgs)) {
    args[k] = coerceValue(v, propSpecOf(definition, k));
  }

  // Normalize bare run slug to audits/<slug> (matches dsh-stage/index.js:234-241)
  if (typeof args.run === "string" && args.run.trim()) {
    const raw = args.run.trim();
    if (!raw.startsWith("audits/") && !raw.startsWith("/") && !raw.startsWith("./")) {
      const direct = join(BASE, raw);
      const under = join(BASE, "audits", raw);
      if (!existsSync(direct) && existsSync(under)) args.run = `audits/${raw}`;
    }
  }

  // Default codebook out dir when run is named (matches dsh-stage/index.js:260-263)
  if (args.out === undefined && args.run && /^codebook_/.test(action)) {
    const book = join(BASE, String(args.run), "codebook");
    if (existsSync(join(book, "index.json"))) args.out = book;
  }

  // Validate required fields before dispatch
  const need = requiredOf(definition);
  const absent = need.filter((k) => args[k] === undefined);
  if (absent.length) {
    process.stderr.write(
      `REFUSED exit=3: ${action} requires ${absent.join(", ")}. Pass as --${absent[0]} <val> or --args '{"${absent[0]}": ...}'.\n`,
    );
    process.exit(3);
  }

  try {
    const result = await definition.execute(args, {});
    const text = typeof result === "string" ? result : JSON.stringify(result, null, 2);
    const failed = /^(?:REFUSED|FAIL\s+\d+\s+defect|COLLISION|stop:)/m.test(text) || /\bexit=[1-9]\d*\b/.test(text);
    recordUsage(action, !failed);
    await maybeCaptureGateRefusal(action, text);
    process.stdout.write(`${text}\n`);
  } catch (error) {
    recordUsage(action, false);
    process.stderr.write(`REFUSED exit=1: ${stage}:${action} failed: ${error.message}\n`);
    process.exit(1);
  }
}

main().catch((err) => {
  process.stderr.write(`REFUSED exit=1: sca-stage fatal: ${err?.message ?? err}\n`);
  process.exit(1);
});
