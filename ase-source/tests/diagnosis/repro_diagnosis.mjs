#!/usr/bin/env node
/**
 * Safe, zero-mutation diagnostic reproduction suite for Milestone M3 (F9-F10).
 *
 * Isolates all hook & plugin executions inside a temporary directory
 * (`tests/diagnosis/.tmp_root_<pid>`) with symlinked `plugins`, `config`,
 * `scripts`, `docs` from `/root/SMART_CONTRACT_AUDIT` and fresh empty
 * `.state/`, `audits/`, `targets/`, and `.dsh/findings/` directories.
 *
 * Asserts before/after SHA-256 parity of `/root/SMART_CONTRACT_AUDIT/.state/guard-counters.json`
 * and cleans up all temporary files in `try/finally`.
 */
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import {
  existsSync,
  mkdirSync,
  readFileSync,
  rmSync,
  symlinkSync,
  unlinkSync,
  writeFileSync,
} from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const REAL_AUDIT_ROOT = "/root/SMART_CONTRACT_AUDIT";
const PLUGIN_ROOT = "/root/.gemini/config/plugins/sca-audit";
const HOOK_PRE_TOOL = join(PLUGIN_ROOT, "scripts", "hook-pre-tool.mjs");
const HOOK_PRE_INVOCATION = join(PLUGIN_ROOT, "scripts", "hook-pre-invocation.mjs");
const HOOK_POST_TOOL = join(PLUGIN_ROOT, "scripts", "hook-post-tool.mjs");
const SCA_STAGE = join(PLUGIN_ROOT, "scripts", "sca-stage.mjs");
const REAL_COUNTERS = join(REAL_AUDIT_ROOT, ".state", "guard-counters.json");

function sha256File(p) {
  return createHash("sha256").update(readFileSync(p)).digest("hex");
}

function runNode(scriptPath, { stdinObj = null, args = [], env = {}, cwd = __dirname } = {}) {
  const childEnv = { ...process.env, ...env };
  for (const [k, v] of Object.entries(childEnv)) {
    if (v === undefined) delete childEnv[k];
  }
  const res = spawnSync("node", [scriptPath, ...args], {
    cwd,
    env: childEnv,
    input: stdinObj !== null ? JSON.stringify(stdinObj) : undefined,
    encoding: "utf8",
    timeout: 30_000,
  });
  return res;
}

function runCmd(cmd, args, { stdinText = undefined, cwd = __dirname, env = {} } = {}) {
  return spawnSync(cmd, args, {
    cwd,
    env: { ...process.env, ...env },
    input: stdinText,
    encoding: "utf8",
    timeout: 60_000,
  });
}

async function loadSandboxTools(auditRoot, moduleNames) {
  const defs = new Map();
  const toolsProxy = new Proxy(
    {},
    {
      get(_target, key) {
        if (key === "register") {
          return (def) => {
            defs.set(def.name, def);
            return () => {};
          };
        }
        if (key === "get") {
          return (name) => defs.get(name);
        }
        return () => {};
      },
    },
  );
  const sandbox = {
    tools: toolsProxy,
    effect: (fn) => (typeof fn === "function" ? fn() : undefined),
    inject: (_deps, cb) => (typeof cb === "function" ? cb(sandbox) : undefined),
    get: () => undefined,
    emit: () => {},
    logger: { info() {}, warn() {}, error() {}, debug() {} },
  };
  for (const mod of moduleNames) {
    const candidates = ["index.js", join("lib", "index.js")].map((rel) =>
      join(auditRoot, "plugins", mod, rel),
    );
    const entry = candidates.find((p) => existsSync(p));
    if (!entry) throw new Error(`Missing plugin entry for ${mod}`);
    const imported = await import(`${pathToFileURL(entry).href}?t=${Date.now()}`);
    await imported.apply(sandbox, { root: auditRoot });
  }
  return defs;
}

const results = [];
function record(id, desc, detail) {
  results.push({ id, desc, detail });
  console.log(`[PASS] ${id}: ${desc} -> ${detail}`);
}

async function main() {
  const countersBefore = sha256File(REAL_COUNTERS);
  const tmpRoot = join(__dirname, `.tmp_root_${process.pid}`);
  const tmpPluginData = join(tmpRoot, "plugin_data");
  const tempCursorId = `diag-test-${process.pid}-${Date.now()}`;
  const tempTmpCursorPath = `/tmp/sca-antigravity-cursor-${tempCursorId}.json`;

  try {
    mkdirSync(tmpRoot, { recursive: true });
    mkdirSync(tmpPluginData, { recursive: true });
    mkdirSync(join(tmpRoot, ".state"), { recursive: true });
    mkdirSync(join(tmpRoot, "audits"), { recursive: true });
    mkdirSync(join(tmpRoot, "targets"), { recursive: true });
    mkdirSync(join(tmpRoot, ".dsh", "findings"), { recursive: true });

    for (const dir of ["plugins", "config", "scripts", "docs"]) {
      symlinkSync(join(REAL_AUDIT_ROOT, dir), join(tmpRoot, dir));
    }

    // Also set DSH_AUDIT_ROOT in process.env for in-process dynamic imports (e.g. dsh-audit-guard)
    process.env.DSH_AUDIT_ROOT = tmpRoot;
    process.env.PLUGIN_DATA = tmpPluginData;

    const hookEnv = {
      DSH_AUDIT_ROOT: tmpRoot,
      PLUGIN_DATA: tmpPluginData,
    };

    // -------------------------------------------------------------------------
    // Group 1: hook-pre-tool.mjs scoping (M3a, M3d, B5, B6, B8, B13)
    // -------------------------------------------------------------------------
    {
      // 1a. External web/script call in /tmp/web-poc -> allow
      const r1 = runNode(HOOK_PRE_TOOL, {
        stdinObj: {
          cwd: "/tmp/web-poc",
          workspacePaths: ["/tmp/web-poc"],
          toolCall: {
            name: "run_command",
            args: { CommandLine: "node -e \"require('fs').readFileSync('index.js')\"" },
          },
        },
        env: hookEnv,
      });
      assert.equal(r1.status, 0);
      const j1 = JSON.parse(r1.stdout.trim());
      assert.equal(j1.decision, "allow");
      record("1a (M3a)", "External /tmp/web-poc readFileSync allowed", `decision=${j1.decision}`);

      // 1b. External cwd mentioning tmpRoot + targets/ + Path( -> deny (read-mediation) + probe write
      const r2 = runNode(HOOK_PRE_TOOL, {
        stdinObj: {
          cwd: "/tmp/other",
          workspacePaths: ["/tmp/other"],
          toolCall: {
            name: "run_command",
            args: {
              CommandLine: `python3 -c "from pathlib import Path; Path('${tmpRoot}/targets/a').exists()"`,
            },
          },
        },
        env: hookEnv,
      });
      assert.equal(r2.status, 0);
      const j2 = JSON.parse(r2.stdout.trim());
      assert.equal(j2.decision, "deny");
      assert.match(j2.reason, /read-mediation/);
      const probePath = join(tmpRoot, ".state", "guard-probe.jsonl");
      assert.equal(existsSync(probePath), true, "External call touching AUDIT_ROOT mutated .state/guard-probe.jsonl");
      record(
        "1b (B8,B13)",
        "External script referencing AUDIT_ROOT + targets/ + Path( denied & wrote guard-probe.jsonl",
        `decision=${j2.decision}, probeBytes=${readFileSync(probePath, "utf8").length}`,
      );

      // 1c. cat <<'EOF' when targets/ appears -> deny (read-mediation)
      const r3 = runNode(HOOK_PRE_TOOL, {
        stdinObj: {
          cwd: tmpRoot,
          toolCall: {
            name: "run_command",
            args: { CommandLine: "cat <<'EOF' > /tmp/x\ntargets/a\nEOF" },
          },
        },
        env: hookEnv,
      });
      const j3 = JSON.parse(r3.stdout.trim());
      assert.equal(j3.decision, "deny");
      assert.match(j3.reason, /read-mediation/);
      record("1c (M3d,B13)", "cat <<'EOF' mentioning targets/ denied by read-mediation", `decision=${j3.decision}`);

      // 1d. list_dir & find_by_name trailing-slash bypass (B5)
      const r4Allow = runNode(HOOK_PRE_TOOL, {
        stdinObj: {
          cwd: tmpRoot,
          toolCall: { name: "list_dir", args: { DirectoryPath: `${tmpRoot}/targets` } },
        },
        env: hookEnv,
      });
      const j4Allow = JSON.parse(r4Allow.stdout.trim());
      assert.equal(j4Allow.decision, "allow");

      const r4Deny = runNode(HOOK_PRE_TOOL, {
        stdinObj: {
          cwd: tmpRoot,
          toolCall: { name: "list_dir", args: { DirectoryPath: `${tmpRoot}/targets/` } },
        },
        env: hookEnv,
      });
      const j4Deny = JSON.parse(r4Deny.stdout.trim());
      assert.equal(j4Deny.decision, "deny");
      assert.match(j4Deny.reason, /map-first/);

      const r4FindAllow = runNode(HOOK_PRE_TOOL, {
        stdinObj: {
          cwd: tmpRoot,
          toolCall: { name: "find_by_name", args: { SearchDirectory: `${tmpRoot}/targets` } },
        },
        env: hookEnv,
      });
      const j4FindAllow = JSON.parse(r4FindAllow.stdout.trim());
      assert.equal(j4FindAllow.decision, "allow");

      const r4FindDeny = runNode(HOOK_PRE_TOOL, {
        stdinObj: {
          cwd: tmpRoot,
          toolCall: { name: "find_by_name", args: { SearchDirectory: `${tmpRoot}/targets/` } },
        },
        env: hookEnv,
      });
      const j4FindDeny = JSON.parse(r4FindDeny.stdout.trim());
      assert.equal(j4FindDeny.decision, "deny");
      assert.match(j4FindDeny.reason, /map-first/);
      record(
        "1d (B5)",
        "list_dir and find_by_name bare 'targets' bypass map-first while 'targets/' is denied",
        `list_dir(noSlash=${j4Allow.decision},slash=${j4Deny.decision}), find_by_name(noSlash=${j4FindAllow.decision},slash=${j4FindDeny.decision})`,
      );

      // 1e. hard-rules:6 checks WRITE_TOOLS only, not SHELL_TOOLS redirections (B6)
      const r5Write = runNode(HOOK_PRE_TOOL, {
        stdinObj: {
          cwd: tmpRoot,
          toolCall: { name: "write_file", args: { Path: `${tmpRoot}/targets/test.sol` } },
        },
        env: hookEnv,
      });
      const j5Write = JSON.parse(r5Write.stdout.trim());
      assert.equal(j5Write.decision, "deny");
      assert.match(j5Write.reason, /hard-rules:6/);

      const r5Shell = runNode(HOOK_PRE_TOOL, {
        stdinObj: {
          cwd: tmpRoot,
          toolCall: { name: "run_command", args: { CommandLine: `echo x > ${tmpRoot}/targets/test.sol` } },
        },
        env: hookEnv,
      });
      const j5Shell = JSON.parse(r5Shell.stdout.trim());
      assert.equal(j5Shell.decision, "allow");
      record(
        "1e (B6)",
        "hard-rules:6 blocks write_file on targets/ but allows shell redirection",
        `write_file=${j5Write.decision}, shellRedirect=${j5Shell.decision}`,
      );

      // 1f. RUNNER chained-reader bypass (B13 edge case)
      mkdirSync(join(tmpRoot, "targets", "repo"), { recursive: true });
      writeFileSync(join(tmpRoot, "targets", "repo", "A.sol"), "contract A {}\n");
      const r6RunnerChain = runNode(HOOK_PRE_TOOL, {
        stdinObj: {
          cwd: tmpRoot,
          toolCall: { name: "run_command", args: { CommandLine: "forge test && cat targets/repo/A.sol" } },
        },
        env: hookEnv,
      });
      const j6RunnerChain = JSON.parse(r6RunnerChain.stdout.trim());
      assert.equal(j6RunnerChain.decision, "allow");
      record(
        "1f (B13)",
        "RUNNER prefix waives chained-reader inspection (forge test && cat targets/repo/A.sol)",
        `decision=${j6RunnerChain.decision}`,
      );
    }

    // -------------------------------------------------------------------------
    // Group 2: poc_lint & claim_judge .sol vs non-.sol asymmetry (M2a, M2b, B1, B7)
    // -------------------------------------------------------------------------
    {
      const defs = await loadSandboxTools(tmpRoot, ["dsh-audit-tools", "dsh-audit-guard", "dsh-program-terms"]);
      const pocLint = defs.get("poc_lint");
      const claimJudge = defs.get("claim_judge");

      // Create synthetic findings packages in tmpRoot/.dsh/findings/testprog/
      const mkPkg = (slug, pocName, pocContent, outputContent) => {
        const pkgDir = join(tmpRoot, ".dsh", "findings", "testprog", slug);
        mkdirSync(pkgDir, { recursive: true });
        writeFileSync(join(pkgDir, pocName), pocContent);
        writeFileSync(join(pkgDir, "output.txt"), outputContent);
        writeFileSync(
          join(pkgDir, "report.md"),
          [
            "# Synthetic Verification Fixture",
            "",
            "## Root Cause",
            "```solidity",
            "function syntheticFixtureCheck(uint256 x) external { total += x; }",
            "```",
            "",
            "## Impact",
            "Synthetic delta check of 100 tokens.",
            "",
            "## Output",
            "```",
            outputContent.trim(),
            "```",
            "",
          ].join("\n"),
        );
        writeFileSync(
          join(pkgDir, "novelty.md"),
          "Verdict: NOVEL\nChecked operator-submissions, known-issues, sibling packages; root difference: isolated synthetic fixture.\n",
        );
        writeFileSync(
          join(pkgDir, "design.md"),
          [
            "- dampers: enabled limit checked",
            "- model-consequence or code defect: code defect in implementation",
            "- structural or race: structural boundary",
            "- pair in-bounds: inside configured bound",
            "- beneficiary: protocol holder",
            "- ontology: owned asset",
            "- agency: imposed by third party",
            "- flow binding and recovery: explicit event recovery documented",
          ].join("\n"),
        );
        return `.dsh/findings/testprog/${slug}`;
      };

      const rawTrace = "[PASS] testSyntheticFixture() (gas: 12345)\n";
      const pkgTs = mkPkg("slug-ts", "poc.ts", "console.log('ok');\n", rawTrace);
      const pkgSol = mkPkg("slug-sol", "poc.sol", "pragma solidity ^0.8.0;\ncontract P {}\n", rawTrace);
      const pkgVy = mkPkg("slug-vy", "poc.vy", "# @version ^0.3.10\n", rawTrace);

      // 2a. poc_lint called with directory (per SKILL.md:58) -> fails
      const lDir = String(await pocLint.execute({ path: pkgSol }, {}));
      assert.match(lDir, /poc_lint only accepts \.sol files/);
      record("2a (B1)", "poc_lint on directory (per SKILL.md:58) fails", lDir);

      // 2b. poc_lint on poc.ts -> fails
      const lTs = String(await pocLint.execute({ path: `${pkgTs}/poc.ts` }, {}));
      assert.match(lTs, /poc_lint only accepts \.sol files/);
      record("2b (M2a)", "poc_lint on poc.ts fails", lTs);

      // 2c. poc_lint on poc.sol with output lacking -vvvv box-drawing traces -> fails trace check
      const lSol = JSON.parse(
        await pocLint.execute({ path: `${pkgSol}/poc.sol`, output: `${pkgSol}/output.txt` }, {}),
      );
      assert.equal(lSol.ok, false);
      assert.ok(lSol.violations.some((v) => v.includes("-vvvv execution trace")));
      record("2c (M2a)", "poc_lint on poc.sol without -vvvv trace fails trace check", lSol.violations.join("; "));

      // Create dummy run dir for claim_judge
      mkdirSync(join(tmpRoot, "audits", "diag-run"), { recursive: true });
      const claimPayload = JSON.stringify({
        band: "HIGH",
        title: "Synthetic cross contract accounting boundary discrepancy in fixture vault",
        summary: "Unprivileged caller triggers accounting discrepancy between collateral and debt shares",
        root_cause: "Missing balance synchronization before share minting causes third party loss",
        harm: "Collateral share dilution of 100 USDC against existing depositor balance",
        impact: "Existing depositors lose 100 USDC",
        path: "Vault.deposit -> ShareMath.mint",
        asset: "USDC",
        actor: "any-user",
        evidence: 3,
        mechanism: "M1",
        control: "With synchronized reserve update delta is zero",
        victim: "depositor",
        victim_delta: "100",
        privilege_required: "none",
        prior_shape: "none",
      });

      // 2d. claim_judge on poc.ts bypasses poc_lint ("3 poc_lint: not applicable (ts)")
      const cjTs = await claimJudge.execute({ package: pkgTs, claim: claimPayload, run: "audits/diag-run" }, {});
      assert.match(cjTs, /3 poc_lint: not applicable \(ts\)/);
      record("2d (M2b)", "claim_judge on poc.ts bypasses poc_lint", "3 poc_lint: not applicable (ts)");

      // 2e. claim_judge on poc.sol without -vvvv trace refuses AT step 3 (poc_lint)
      const cjSol = await claimJudge.execute({ package: pkgSol, claim: claimPayload, run: "audits/diag-run" }, {});
      assert.match(cjSol, /claim_judge: REFUSED at step 3 \(poc_lint\)/);
      record("2e (M2a)", "claim_judge on poc.sol without -vvvv trace refuses at step 3", "REFUSED at step 3 (poc_lint)");

      // 2f. claim_judge on poc.vy refuses with no poc file (B7)
      const cjVy = await claimJudge.execute({ package: pkgVy, claim: claimPayload, run: "audits/diag-run" }, {});
      assert.match(cjVy, /no poc file in the package/);
      record("2f (B7)", "claim_judge on poc.vy refuses (extension missing from candidate list)", "REFUSED exit=3 no poc file");
    }

    // -------------------------------------------------------------------------
    // Group 3: rule_run .py-only restriction (M4)
    // -------------------------------------------------------------------------
    {
      const defs = await loadSandboxTools(tmpRoot, ["dsh-rule-runner"]);
      const ruleRun = defs.get("rule_run");
      const rrForge = await ruleRun.execute({ script: "forge" }, {});
      assert.match(rrForge, /rule_run: no script at forge/);
      const rrSh = await ruleRun.execute({ script: "scripts/run_fork_tests.sh" }, {});
      assert.match(rrSh, /is not a \.py script/);
      record("3 (M4)", "rule_run refuses forge and .sh scripts", `${rrForge.split("\n")[0]} | ${rrSh.split("\n")[0]}`);
    }

    // -------------------------------------------------------------------------
    // Group 4: run_origin_guard vs dsh-blind-guard harness/ conflict (B2) & ENOENT (B3)
    // -------------------------------------------------------------------------
    {
      const defs = await loadSandboxTools(tmpRoot, ["dsh-audit-guard", "dsh-blind-guard"]);
      const runOriginGuard = defs.get("run_origin_guard");
      const blindGuard = defs.get("blind_guard");

      // 4a. Byte-identical test copy in targets/repo/test/A.t.sol and audits/r1/harness/test/A.t.sol
      const sampleSol = "/// @notice Vendor NatSpec\npragma solidity ^0.8.0;\ncontract ATest {}\n";
      mkdirSync(join(tmpRoot, "targets", "repo", "test"), { recursive: true });
      writeFileSync(join(tmpRoot, "targets", "repo", "test", "A.t.sol"), sampleSol);

      const r1 = join(tmpRoot, "audits", "r1");
      mkdirSync(join(r1, "harness", "test"), { recursive: true });
      writeFileSync(join(r1, "TARGET-TYPE.md"), "type: evm-defi\n");
      writeFileSync(join(r1, "MAP.md"), "# map\n");
      writeFileSync(join(r1, "PATHS.tsv"), "file\tline\tfn\n");
      writeFileSync(join(r1, "SUBMITTED-MARKS.tsv"), "id\tshape\n");
      writeFileSync(join(r1, "PRIVILEGE.tsv"), "fn\trole\n");
      writeFileSync(join(r1, "harness", "test", "A.t.sol"), sampleSol);

      const bgOut = await blindGuard.execute({ run: "r1" }, {});
      assert.match(bgOut, /1 file\(s\) skipped as byte copies of target tests/);

      const rogRunOut = await runOriginGuard.execute({ run: "r1", check: "true" }, {});
      assert.match(rogRunOut, /copied_sources=0/);

      const rogTreeOut = await runOriginGuard.execute({ check: "true" }, {});
      assert.match(rogTreeOut, /copied_sources=1/);
      assert.match(rogTreeOut, /audits\/r1\/harness\/test\/A\.t\.sol == targets\/repo\/test\/A\.t\.sol/);
      assert.match(rogTreeOut, /REFUSED/);
      record(
        "4a (B2)",
        "dsh-blind-guard skips harness/ copy while run_origin_guard tree check REFUSES it (and run= filter misses audits/ prefix)",
        "blind_guard=skipped copy; run_origin_guard(run=r1)=copied_sources=0; run_origin_guard(tree)=copied_sources=1 REFUSED",
      );

      // 4b. lane-a-rows.tsv + AXIOMS.md without COVERAGE.tsv -> blind_guard throws ENOENT
      const r2 = join(tmpRoot, "audits", "r2");
      mkdirSync(r2, { recursive: true });
      writeFileSync(join(r2, "TARGET-TYPE.md"), "type: evm-defi\n");
      writeFileSync(join(r2, "MAP.md"), "# map\n");
      writeFileSync(join(r2, "PATHS.tsv"), "file\tline\tfn\n");
      writeFileSync(join(r2, "SUBMITTED-MARKS.tsv"), "id\tshape\n");
      writeFileSync(join(r2, "AXIOMS.md"), "## 4. Interleaving\n- Foo.sol:10 bar\n");
      writeFileSync(join(r2, "lane-a-rows.tsv"), "id\tsurface\nR-1\tFoo.sol:10\n");

      let caught = null;
      try {
        await blindGuard.execute({ run: "r2" }, {});
      } catch (err) {
        caught = err;
      }
      assert.ok(caught, "Expected blind_guard to throw ENOENT");
      assert.equal(caught.code, "ENOENT");
      assert.match(caught.message, /COVERAGE\.tsv/);
      record("4b (B3)", "dsh-blind-guard throws ENOENT on lane-only run without COVERAGE.tsv", caught.message);
    }

    // -------------------------------------------------------------------------
    // Group 5: plugin_usage skipping dsh-audit-tools (B4) & dsh-thinking eyesFor (B9)
    // -------------------------------------------------------------------------
    {
      const defs = await loadSandboxTools(tmpRoot, ["dsh-audit-guard"]);
      const pluginUsage = defs.get("plugin_usage");
      const puOut = await pluginUsage.execute({ root: tmpRoot }, {});
      assert.doesNotMatch(puOut, /^dsh-audit-tools\t/m);
      const pkgJson = JSON.parse(readFileSync(join(tmpRoot, "plugins", "dsh-audit-tools", "package.json"), "utf8"));
      assert.equal(pkgJson.main, "./lib/index.js");
      assert.equal(existsSync(join(tmpRoot, "plugins", "dsh-audit-tools", "index.js")), false);
      record(
        "5a (B4)",
        "plugin_usage omits dsh-audit-tools because entry is lib/index.js",
        `package.main=${pkgJson.main}`,
      );

      const thinkMod = await import(pathToFileURL(join(tmpRoot, "plugins", "dsh-thinking", "index.js")).href);
      const eyesOut = thinkMod.eyesFor(
        tmpRoot,
        { name: "read_file", arguments: { Path: "v4lend/src/V4Vault.sol" } },
        [{ type: "text", text: "1: contract V4Vault {}" }],
      );
      assert.equal(eyesOut, "");

      const postOut = runNode(HOOK_POST_TOOL, {
        stdinObj: {
          cwd: tmpRoot,
          toolCall: { name: "read_file", args: { Path: "v4lend/src/V4Vault.sol" } },
        },
        env: hookEnv,
      });
      assert.equal(postOut.stdout.trim(), "{}");
      record(
        "5b (B9)",
        "eyesFor returns empty on Antigravity read_file + v4lend, and hook-post-tool emits {}",
        `eyesFor="${eyesOut}", postTool=${postOut.stdout.trim()}`,
      );
    }

    // -------------------------------------------------------------------------
    // Group 6: Config, MCP & PLUGIN_DATA fallback checks (B10, B11, B12, M5a)
    // -------------------------------------------------------------------------
    {
      const settings = JSON.parse(readFileSync("/root/.gemini/settings.json", "utf8"));
      const reaEnv = settings?.mcpServers?.rea?.env ?? {};
      const missingPaths = [
        settings?.mcpServers?.rea?.command,
        reaEnv.GHIDRA_INSTALL_DIR,
        reaEnv.HOPPER_LAUNCHER_PATH,
        reaEnv.REA_JADX_MCP_JAR,
      ];
      for (const p of missingPaths) {
        assert.equal(existsSync(p), false, `Expected missing rea path: ${p}`);
      }
      record("6a (B10)", "Dead rea MCP paths confirmed absent on disk", missingPaths.join(", "));

      const mcpCfg = JSON.parse(readFileSync("/root/.gemini/config/mcp_config.json", "utf8"));
      const registered = Object.keys(mcpCfg.mcpServers ?? {});
      assert.equal(registered.includes("cgc"), false);
      assert.equal(registered.includes("targets"), false);
      assert.equal(registered.includes("sca-audit"), false);
      for (const s of ["cgc-mcp-start.sh", "targets_mcp.py", "mcp_audit_server.py"]) {
        assert.equal(existsSync(join(REAL_AUDIT_ROOT, "scripts", s)), true);
      }

      // Live read-only JSON-RPC call to targets_mcp.py proving lowercase coverage.tsv bug
      const req =
        JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: "audit_runs", arguments: {} } }) +
        "\n";
      const tmcp = runCmd("python3", [join(REAL_AUDIT_ROOT, "scripts", "targets_mcp.py")], { stdinText: req });
      assert.equal(tmcp.status, 0);
      const resp = JSON.parse(tmcp.stdout.trim());
      const runsText = resp?.result?.content?.[0]?.text ?? "";
      assert.match(runsText, /v4lend-live-20261126\tconverted=0\trefuted=0/);
      const realCov = readFileSync(
        join(REAL_AUDIT_ROOT, "audits", "v4lend-live-20261126", "COVERAGE.tsv"),
        "utf8",
      );
      const realConverted = realCov
        .split("\n")
        .slice(1)
        .filter((l) => l.split("\t")[11]?.trim() === "converted").length;
      const realRefuted = realCov
        .split("\n")
        .slice(1)
        .filter((l) => l.split("\t")[11]?.trim() === "refuted").length;
      assert.ok(realConverted > 0 && realRefuted > 0);
      record(
        "6b (B11)",
        "cgc/targets/sca-audit unwired; targets_mcp.py reports converted=0 refuted=0 on uppercase COVERAGE.tsv",
        `registered=${registered.join(",")}; targets_mcp=0/0 vs actual v4lend-live-20261126 converted=${realConverted} refuted=${realRefuted}`,
      );

      const antigravityCfg = JSON.parse(readFileSync("/root/.gemini/config/config.json", "utf8"));
      assert.equal(antigravityCfg.userSettings.enableTerminalSandbox, true);
      assert.equal(antigravityCfg.userSettings.nonWorkspaceFileAccessPolicy, "AGENT_SETTING_POLICY_ASK");
      assert.ok(
        antigravityCfg.userSettings.globalPermissionGrants.allow.some((x) => x.includes("cua-driver")),
      );
      record(
        "6c (M5a)",
        "Gemini config sandboxes terminal & asks outside workspace while pre-granting cua-driver",
        `sandbox=${antigravityCfg.userSettings.enableTerminalSandbox}, policy=${antigravityCfg.userSettings.nonWorkspaceFileAccessPolicy}`,
      );

      // Unset PLUGIN_DATA -> hook-pre-invocation writes cursor to /tmp
      const preInv = runNode(HOOK_PRE_INVOCATION, {
        stdinObj: { cwd: tmpRoot, conversationId: tempCursorId, invocationNum: 2 },
        env: { DSH_AUDIT_ROOT: tmpRoot, PLUGIN_DATA: undefined },
      });
      assert.equal(preInv.status, 0);
      assert.equal(existsSync(tempTmpCursorPath), true, "Expected /tmp cursor write when PLUGIN_DATA is unset");

      const scaStageSrc = readFileSync(SCA_STAGE, "utf8");
      const preInvSrc = readFileSync(HOOK_PRE_INVOCATION, "utf8");
      assert.match(scaStageSrc, /max_chars:\s*1800,\s*top_n:\s*7/);
      assert.match(preInvSrc, /max_chars:\s*3200,\s*top_n:\s*10/);
      record(
        "6d (B12)",
        "Unset PLUGIN_DATA writes cursor to /tmp; playbook budget 1800/7 vs 3200/10 mismatch",
        `cursor=${tempTmpCursorPath}`,
      );
    }

    // -------------------------------------------------------------------------
    // Group 7: Read-only Rule 26 gates + doc_hygiene
    // -------------------------------------------------------------------------
    {
      const pyGates = [
        ["agents_audit.py", []],
        ["directive_lint.py", []],
        ["rule_coverage.py", []],
        ["rule_enforcement.py", []],
      ];
      for (const [script, args] of pyGates) {
        const r = runCmd("python3", [join(REAL_AUDIT_ROOT, "scripts", script), ...args], { cwd: REAL_AUDIT_ROOT });
        assert.equal(r.status, 0, `${script} failed: ${r.stdout}\n${r.stderr}`);
      }
      const stageCleanEnv = { ...process.env, DSH_AUDIT_ROOT: REAL_AUDIT_ROOT };
      delete stageCleanEnv.PLUGIN_DATA;

      const rEnvContract = runNode(SCA_STAGE, { args: ["env", "env_contract"], cwd: REAL_AUDIT_ROOT, env: stageCleanEnv });
      assert.equal(rEnvContract.status, 0);
      assert.match(rEnvContract.stdout, /OK: scripts\/ matches config\/env-contract-baseline\.tsv \(163 files\)/);

      const rStageStatus = runNode(SCA_STAGE, { args: ["close", "stage_status"], cwd: REAL_AUDIT_ROOT, env: stageCleanEnv });
      assert.equal(rStageStatus.status, 0);
      assert.match(rStageStatus.stdout, /modules_captured=17\/17/);
      assert.match(rStageStatus.stdout, /tools_captured=91/);

      const rDocHygiene = runNode(SCA_STAGE, { args: ["env", "doc_hygiene"], cwd: REAL_AUDIT_ROOT, env: stageCleanEnv });
      assert.equal(rDocHygiene.status, 0);
      assert.match(rDocHygiene.stdout, /RESULT: OK exit=0/);

      record(
        "7 (Rule 26)",
        "All 6 Rule 26 health gates + doc_hygiene pass (exit=0)",
        "163 baseline files OK; 17/17 modules; 91 tools; offenders=0",
      );
    }
  } finally {
    if (existsSync(tempTmpCursorPath)) {
      try { unlinkSync(tempTmpCursorPath); } catch {}
    }
    if (existsSync(tmpRoot)) {
      rmSync(tmpRoot, { recursive: true, force: true });
    }
    const countersAfter = sha256File(REAL_COUNTERS);
    assert.equal(
      countersAfter,
      countersBefore,
      `guard-counters.json mutated! before=${countersBefore} after=${countersAfter}`,
    );
    console.log(`[PASS] ISOLATION: guard-counters.json SHA-256 unchanged (${countersAfter})`);
  }
}

main().catch((err) => {
  console.error("FAIL:", err);
  process.exit(1);
});
