import { existsSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { defineTool } from "@deepseek-ai/dsh-tools";

export const name = "stage";
export const inject = ["tools"];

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
};

const STAGE_PURPOSE = {
  map: "branch 1 — type, map, lanes and groups: which files exist, what each one is, who owns it",
  eye: "branch 2 — the index: read one slice, one packet, one definition, one call direction",
  think: "branch 3 — hypothesis, prior art, mechanism family, derived pairs",
  ax: "branch 4 — the target's own axioms: coupling, windows, unbound recipients, destinations",
  run: "branch 5 — execution: run a gate script or index the fixtures",
  claim: "branch 6 — the gates a claim must survive before it is a finding",
  close: "branch 8 — the close: rows, skips, gaps, provenance, canary",
  next: "branch 9 — the next unit: group, arm, board, inbox, technique",
  env: "environment — plugins, rules, skills, usage, hygiene, impact",
  web: "outside the repo — a quoted fact or the program's own payout framework",
};

function firstLine(text, max = 150) {
  const s = String(text ?? "").replace(/\s+/g, " ").trim();
  const cut = s.split(/(?<=\.)\s/)[0];
  return (cut.length > max ? cut.slice(0, max - 1) + "…" : cut) || "(no description)";
}

async function capture(base, errors) {
  const defs = new Map();
  const suppressed = [];
  for (const mod of MODULES) {
    try {
      const candidates = ["index.js", "lib/index.js"].map((rel) => join(base, "plugins", mod, rel));
      const entry = candidates.find((rel) => existsSync(rel));
      if (!entry) {
        errors.push(`${mod}: no entry (index.js or lib/index.js)`);
        continue;
      }
      const modPath = pathToFileURL(entry).href;
      const imported = await import(modPath);
      if (typeof imported.apply !== "function") {
        errors.push(`${mod}: no apply export`);
        continue;
      }
      const toolsProxy = new Proxy({}, {
        get(_target, key) {
          if (key === "register") {
            return (definition) => {
              defs.set(definition.name, definition);
              return () => {};
            };
          }
          return () => {};
        },
      });
      const sandbox = {
        tools: toolsProxy,
        systemPrompt: {
          section: (s) => { suppressed.push(`section:${s?.name}`); return () => {}; },
          context: (c) => { suppressed.push(`context:${c?.name}`); return () => {}; },
          variable: (v) => { suppressed.push(`variable:${v?.name}`); return () => {}; },
        },
        on: (event) => { suppressed.push(`on:${event}`); return () => {}; },
        once: (event) => { suppressed.push(`once:${event}`); return () => {}; },
        effect: (fn) => { if (typeof fn === "function") fn(); return () => {}; },
        inject: (deps, cb) => (typeof cb === "function" ? cb(sandbox) : undefined),
        get: () => undefined,
        emit: () => {},
        logger: { info() {}, warn() {}, error() {}, debug() {} },
      };
      await imported.apply(sandbox, { root: base });
    } catch (error) {
      errors.push(`${mod}: ${error.message}`);
    }
  }
  return { defs, suppressed };
}

export async function apply(ctx, config) {
  const base = config?.root ?? process.env.DSH_AUDIT_ROOT ?? "/root/SMART_CONTRACT_AUDIT";
  const errors = [];
  const { defs, suppressed } = await capture(base, errors);
  const missing = [];
  for (const [stage, names] of Object.entries(STAGES)) {
    for (const toolName of names) if (!defs.has(toolName)) missing.push(`${stage}:${toolName}`);
  }
  const disposers = [];
  for (const [stage, names] of Object.entries(STAGES)) {
    const present = names.filter((toolName) => defs.has(toolName));
    // A stage whose description lists only the action names leaves the caller to discover each
    // action's required arguments by being refused: "missing required property out/query/path" was the
    // most common refusal in the four lanes (measured 2026-11-26). Name the required arguments inline.
    const requiredOf = (toolName) => {
      const params = defs.get(toolName)?.parameters ?? {};
      // A tool built with a JSON-Schema object keeps its required list beside the properties; a tool
      // built per-parameter carries `required: true` on the parameter itself. Read both.
      if (Array.isArray(params.required)) return [...params.required];
      if (params.properties && typeof params.properties === "object") {
        return Object.entries(params.properties)
          .filter(([, spec]) => spec && spec.required)
          .map(([key]) => key);
      }
      return Object.entries(params)
        .filter(([, spec]) => spec && spec.required)
        .map(([key]) => key);
    };
    const actionList = present
      .map((toolName) => {
        const need = requiredOf(toolName);
        return `${toolName}${need.length ? ` (requires: ${need.join(", ")})` : ""} — ${firstLine(defs.get(toolName).description)}`;
      })
      .join("\n");
    const description =
      `Stage ${stage}: ${STAGE_PURPOSE[stage]}. Call with action=<one of ${present.length}> and args={…} — ` +
      `the action's own arguments, unchanged from the tool it replaces. Actions:\n${actionList}\n` +
      `action=list returns this list; action=stage_status reports capture errors and missing tools.`;
    const tool = defineTool({
      name: stage,
      description,
      parameters: {
        action: {
          type: "string",
          required: true,
          description: present.length ? `one of: ${present.join(", ")}, list` : "list",
        },
        run: { type: "string", description: "run directory under audits/, passed through to the action" },
        package: { type: "string", description: "finding package directory, passed through to the action" },
        rows: { type: "string", description: "ledger path, passed through to the action" },
        file: { type: "string", description: "in-scope file, passed through to the action" },
        symbol: { type: "string", description: "definition name, passed through to the action" },
        out: { type: "string", description: "output directory for a passthrough action that writes or reads a book (codebook_*), defaulting to <run>/codebook when a run is named" },
        args: {
          type: "string",
          description:
            'any other arguments as a JSON object string, e.g. {"write":true,"limit":5}; merged over the named parameters above. A property the action requires but this list does not name MUST travel here.',
        },
        // The property names below are the ones the 90 actions ask for most often. They exist as
        // named parameters for one measured reason (2026-11-26, four lanes): the harness drops a
        // property the stage schema does not name BEFORE execute() runs, so `claim action=severity_guard
        // claim=...` reported "missing required property claim" while the argument had been passed.
        claim: { type: "string", description: "claim record (severity_guard, claim_judge, novelty_gate, design_gate, impact_chain) — JSON object string" },
        text: { type: "string", description: "text to lint (prose_guard)" },
        path: { type: "string", description: "file or directory path (poc_lint, impact_check, env_prune, by_design_check)" },
        problem: { type: "string", description: "problem sentence (impact_chain)" },
        command: { type: "string", description: "command or sub-command the action takes (findings_logic, fault_implications, corpus_digest)" },
        name: { type: "string", description: "name (fixture_scaffold, skill_*, codebook_explain)" },
        url: { type: "string", description: "reference URL (codebook_ingest, external_fact)" },
        query: { type: "string", description: "search text (codebook_find)" },
        old: { type: "string", description: "old source tree (upgrade_diff)" },
        new: { type: "string", description: "new source tree (upgrade_diff)" },
        repo: { type: "string", description: "repository path (patch_archaeology)" },
        mechanism: { type: "string", description: "mechanism id (impact_chain)" },
        asset: { type: "string", description: "asset that moves (impact_chain)" },
        direction: { type: "string", description: "impact direction, e.g. U->U (impact_chain)" },
        limit: { type: "number", description: "row limit (list-style actions)" },
        write: { type: "boolean", description: "write the artefact instead of printing it (default true for most writers)" },
      },
      output: {
        schema: { type: "string" },
        render: (_args, value) => [{ type: "text", text: typeof value === "string" ? value : JSON.stringify(value, null, 2) }],
      },
      async execute(params) {
        const action = String(params?.action ?? "").trim();
        if (!action || action === "list" || action === "help") {
          return `stage ${stage} (${present.length} actions):\n${actionList}`;
        }
        if (action === "stage_status") {
          return [
            `stage=<build> ${stage}`,
            `modules_captured=${MODULES.length - errors.length}/${MODULES.length}`,
            `tools_captured=${defs.size}`,
            `side_effects_suppressed=${suppressed.length}`,
            suppressed.length ? `suppressed=${[...new Set(suppressed)].slice(0, 12).join(",")}` : "suppressed=none",
            missing.length ? `missing=${missing.join(",")}` : "missing=none",
            errors.length ? `errors:\n- ${errors.join("\n- ")}` : "errors=none",
          ].join("\n");
        }
        const definition = defs.get(action);
        if (!definition) {
          return `stage ${stage}: "${action}" is not one of this stage's actions. Known: ${present.join(", ")}`;
        }
        const extra = (() => {
          const raw = params?.args;
          if (raw && typeof raw === "object") return raw;
          if (!raw) return {};
          try {
            const parsed = JSON.parse(String(raw));
            return parsed && typeof parsed === "object" ? parsed : {};
          } catch {
            return {};
          }
        })();
        const named = {};
        for (const key of ["run", "package", "rows", "file", "symbol", "out", "claim", "text", "path", "problem", "command", "name", "url", "query", "old", "new", "repo", "mechanism", "asset", "direction", "limit", "write"]) {
          if (params?.[key] !== undefined && params[key] !== "") named[key] = params[key];
        }
        const args = { ...named, ...extra };
        // A run is a directory under audits/, and the briefs name it bare (`run=<slug>`) while each
        // action joins the path itself; measured 2026-11-26: atlas/prior_shapes printed
        // "no IN-SCOPE.txt under <root>/<slug>" for a run that exists. Normalise once, here, where
        // every action passes through, and leave an already-relative or absolute path alone.
        if (typeof args.run === "string" && args.run.trim()) {
            const raw = args.run.trim();
            if (!raw.startsWith("audits/") && !raw.startsWith("/") && !raw.startsWith("./")) {
                const direct = join(base, raw);
                const under = join(base, "audits", raw);
                if (!existsSync(direct) && existsSync(under)) args.run = `audits/${raw}`;
            }
        }
        // Refuse before the action runs, naming the exact invocation. A property the schema does not
        // name is dropped by the harness, so the action then reports "missing required property X"
        // and the caller spends its budget guessing; measured 2026-11-26 in four lanes (severity_guard,
        // prose_guard, fixture_scaffold). The refusal has to say where the property must travel.
        const need = requiredOf(action);
        const absent = need.filter((key) => args[key] === undefined);
        if (absent.length) {
          return [
            `REFUSED exit=3: ${action} requires ${absent.join(", ")} and the stage did not receive it.`,
            `Pass it as args={"${absent[0]}": ...} — a property this stage's schema does not name is dropped before execute() runs.`,
            `Named stage parameters: run, package, rows, file, symbol, out, claim, text, path, problem, command, name, url, query, old, new, repo, mechanism, asset, direction, limit, write; everything else belongs in args.`,
          ].join("\n");
        }
        // A passthrough action declares `out` as required (codebook_find / codebook_explain read a book
        // directory). The stage never named it, so a run that HAD a book at <run>/codebook was refused
        // "missing required property out" and its arms fell back to raw reads (measured 2026-11-26 on
        // the v4lend window arm). Default it only for the book actions: a tool that writes its own
        // markdown (fixture_index) joined the injected path again and wrote outside the run.
        if (args.out === undefined && args.run && /^codebook_/.test(action)) {
          const book = join(base, String(args.run), "codebook");
          if (existsSync(join(book, "index.json"))) args.out = book;
        }
        try {
          const result = await definition.execute(args, {});
          return typeof result === "string" ? result : JSON.stringify(result, null, 2);
        } catch (error) {
          return `stage ${stage}: ${action} failed: ${error.message}`;
        }
      },
    });
    try {
      disposers.push(ctx.tools.register(tool));
    } catch (error) {
      errors.push(`register ${stage}: ${error.message}`);
    }
  }
  const oldNames = [...defs.keys()];
  const hidden = [];
  ctx.on("agent/created", ({ agent }) => {
    try {
      agent.ctx.inject(["tools"], (scoped) => {
        try {
          scoped.tools.restrict({ deny: oldNames });
          hidden.push(agent.id ?? "agent");
        } catch (error) {
          errors.push(`restrict ${agent.id ?? "agent"}: ${error.message}`);
        }
      });
    } catch (error) {
      errors.push(`agent/created: ${error.message}`);
    }
  });
  return () => {
    for (const dispose of disposers) dispose();
  };
}
