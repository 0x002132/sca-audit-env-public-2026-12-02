#!/usr/bin/env node
/**
 * Independent verification harness for docs/LEARN_PROPOSAL.md (F10).
 *
 * Extracts every ```diff / ````diff block from the saved docs/LEARN_PROPOSAL.md,
 * creates an isolated temporary git repository (`mktemp -d` via os.tmpdir),
 * verifies 14/14 patches pass BOTH `git apply --check` and
 * `patch --dry-run -p1 --no-backup-if-mismatch` with ZERO fuzz, applies them,
 * and empirically tests syntax, Rule 26 lint checks, hook-pre-tool.mjs,
 * dsh-audit-guard, poc_lint, blind_guard, claim_judge, eyesFor, and targets_mcp.py.
 *
 * Cleans up the temporary directory completely in `finally` and asserts
 * zero mutation to live `/root/SMART_CONTRACT_AUDIT/.state/guard-counters.json`.
 */
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import {
  copyFileSync,
  cpSync,
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const WORKSPACE = dirname(dirname(__dirname));
const LEARN_PROPOSAL_MD = join(WORKSPACE, "docs", "LEARN_PROPOSAL.md");
const REAL_AUDIT_ROOT = "/root/SMART_CONTRACT_AUDIT";
const REAL_SCA_PLUGIN = "/root/.gemini/config/plugins/sca-audit";
const REAL_COUNTERS = join(REAL_AUDIT_ROOT, ".state", "guard-counters.json");

const TARGET_FILES = [
  [join(REAL_SCA_PLUGIN, "skills/sca-eyes-and-gates/SKILL.md"), "skills/sca-eyes-and-gates/SKILL.md"],
  [join(REAL_AUDIT_ROOT, "docs/FLOW.md"), "docs/FLOW.md"],
  [join(REAL_AUDIT_ROOT, "AGENTS.md"), "AGENTS.md"],
  [join(REAL_AUDIT_ROOT, "docs/POC-EVIDENCE.md"), "docs/POC-EVIDENCE.md"],
  [join(REAL_SCA_PLUGIN, "scripts/hook-pre-tool.mjs"), "scripts/hook-pre-tool.mjs"],
  [join(REAL_SCA_PLUGIN, "scripts/hook-pre-invocation.mjs"), "scripts/hook-pre-invocation.mjs"],
  [join(REAL_SCA_PLUGIN, "scripts/hook-stop.mjs"), "scripts/hook-stop.mjs"],
  [join(REAL_SCA_PLUGIN, "scripts/sca-stage.mjs"), "scripts/sca-stage.mjs"],
  [join(REAL_AUDIT_ROOT, "plugins/dsh-audit-guard/index.js"), "plugins/dsh-audit-guard/index.js"],
  [join(REAL_AUDIT_ROOT, "plugins/dsh-blind-guard/index.js"), "plugins/dsh-blind-guard/index.js"],
  [join(REAL_AUDIT_ROOT, "plugins/dsh-thinking/index.js"), "plugins/dsh-thinking/index.js"],
  [join(REAL_AUDIT_ROOT, "plugins/dsh-audit-tools/lib/index.js"), "plugins/dsh-audit-tools/lib/index.js"],
  ["/root/.gemini/settings.json", "root/.gemini/settings.json"],
  [join(REAL_AUDIT_ROOT, "scripts/targets_mcp.py"), "scripts/targets_mcp.py"],
];

function sha256File(p) {
  return createHash("sha256").update(readFileSync(p)).digest("hex");
}

function runCmd(cmd, args, { cwd, env = {}, input = undefined } = {}) {
  const res = spawnSync(cmd, args, {
    cwd,
    env: { ...process.env, ...env },
    input,
    encoding: "utf8",
    timeout: 60_000,
  });
  return res;
}

function extractDiffBlocks(mdText) {
  const lines = mdText.split(/\r?\n/);
  const blocks = [];
  let inFence = false;
  let fenceTicks = 0;
  let isDiff = false;
  let buf = [];
  for (const line of lines) {
    if (!inFence) {
      const m = /^(`{3,})(.*)$/.exec(line);
      if (m) {
        inFence = true;
        fenceTicks = m[1].length;
        isDiff = m[2].trim() === "diff";
        buf = [];
      }
    } else {
      const closeRe = new RegExp(`^\`{${fenceTicks},}\\s*$`);
      if (closeRe.test(line)) {
        if (isDiff) blocks.push(buf.join("\n") + "\n");
        inFence = false;
        fenceTicks = 0;
        isDiff = false;
        buf = [];
      } else if (isDiff) {
        buf.push(line);
      }
    }
  }
  assert.equal(inFence, false, "Unclosed code fence in LEARN_PROPOSAL.md");
  return blocks;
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
        if (key === "get") return (name) => defs.get(name);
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
    assert.ok(entry, `Missing plugin entry for ${mod}`);
    const imported = await import(`${pathToFileURL(entry).href}?t=${Date.now()}_${Math.random()}`);
    await imported.apply(sandbox, { root: auditRoot });
  }
  return defs;
}

async function main() {
  const countersBefore = sha256File(REAL_COUNTERS);
  const tmp = mkdtempSync(join(tmpdir(), "m3_verify_"));

  try {
    const mdText = readFileSync(LEARN_PROPOSAL_MD, "utf8");
    const diffs = extractDiffBlocks(mdText);
    assert.equal(diffs.length, 14, `Expected 14 diff blocks, found ${diffs.length}`);
    console.log(`[PASS] Extracted ${diffs.length}/14 diff blocks from LEARN_PROPOSAL.md`);

    const repo = join(tmp, "repo");
    mkdirSync(repo, { recursive: true });
    for (const [src, rel] of TARGET_FILES) {
      const dst = join(repo, rel);
      mkdirSync(dirname(dst), { recursive: true });
      copyFileSync(src, dst);
    }
    assert.equal(runCmd("git", ["init", "-q"], { cwd: repo }).status, 0);
    assert.equal(runCmd("git", ["config", "user.email", "test@local"], { cwd: repo }).status, 0);
    assert.equal(runCmd("git", ["config", "user.name", "test"], { cwd: repo }).status, 0);
    assert.equal(runCmd("git", ["add", "."], { cwd: repo }).status, 0);
    assert.equal(runCmd("git", ["commit", "-q", "-m", "base"], { cwd: repo }).status, 0);

    const patchDir = join(tmp, "patches");
    mkdirSync(patchDir, { recursive: true });

    for (let i = 0; i < diffs.length; i += 1) {
      const pf = join(patchDir, `patch_${i + 1}.diff`);
      writeFileSync(pf, diffs[i]);

      const ga = runCmd("git", ["apply", "--check", pf], { cwd: repo });
      assert.equal(ga.status, 0, `git apply --check failed on diff #${i + 1}: ${ga.stderr}`);

      const pa = runCmd("patch", ["--dry-run", "-p1", "--no-backup-if-mismatch", "-i", pf], { cwd: repo });
      assert.equal(pa.status, 0, `patch --dry-run failed on diff #${i + 1}: ${pa.stdout} ${pa.stderr}`);
      assert.doesNotMatch(pa.stdout, /fuzz|offset/i, `diff #${i + 1} required fuzz/offset: ${pa.stdout}`);
    }
    console.log("[PASS] All 14/14 diffs pass `git apply --check` and `patch --dry-run` with ZERO fuzz");

    for (let i = 0; i < diffs.length; i += 1) {
      const pf = join(patchDir, `patch_${i + 1}.diff`);
      const applyRes = runCmd("git", ["apply", pf], { cwd: repo });
      assert.equal(applyRes.status, 0, `git apply failed on diff #${i + 1}: ${applyRes.stderr}`);
    }

    // Verify AGENTS.md exact byte size & headroom
    const agentsBytes = readFileSync(join(repo, "AGENTS.md")).length;
    assert.equal(agentsBytes, 17429, `Expected AGENTS.md=17429 B, got ${agentsBytes}`);
    console.log(`[PASS] AGENTS.md size verified: ${agentsBytes} B (+144 B, 6571 B headroom)`);

    // Syntax checks on all patched JS/MJS, JSON, Python
    for (const rel of [
      "scripts/hook-pre-tool.mjs",
      "scripts/hook-pre-invocation.mjs",
      "scripts/hook-stop.mjs",
      "scripts/sca-stage.mjs",
      "plugins/dsh-audit-guard/index.js",
      "plugins/dsh-blind-guard/index.js",
      "plugins/dsh-thinking/index.js",
      "plugins/dsh-audit-tools/lib/index.js",
    ]) {
      const nc = runCmd("node", ["--check", join(repo, rel)], { cwd: repo });
      assert.equal(nc.status, 0, `node --check failed for ${rel}: ${nc.stderr}`);
    }
    JSON.parse(readFileSync(join(repo, "root/.gemini/settings.json"), "utf8"));
    const pyc = runCmd("python3", ["-m", "py_compile", join(repo, "scripts/targets_mcp.py")], { cwd: repo });
    assert.equal(pyc.status, 0, `py_compile failed: ${pyc.stderr}`);
    console.log("[PASS] Syntax checks pass (node --check x8, JSON.parse, py_compile)");

    // Build isolated patched audit workspace & patched sca-audit plugin copy
    const audit = join(tmp, "audit");
    mkdirSync(audit, { recursive: true });
    for (const d of ["config", "scripts", "docs", "plugins"]) {
      cpSync(join(REAL_AUDIT_ROOT, d), join(audit, d), { recursive: true, verbatimSymlinks: true });
    }
    copyFileSync(join(REAL_AUDIT_ROOT, "AGENTS.md"), join(audit, "AGENTS.md"));
    mkdirSync(join(audit, ".state"), { recursive: true });
    mkdirSync(join(audit, "audits", "v4lend-live-20261126"), { recursive: true });
    mkdirSync(join(audit, "targets", "repo"), { recursive: true });
    writeFileSync(join(audit, "targets", "repo", "A.sol"), "contract A {}\n");
    mkdirSync(join(audit, ".dsh"), { recursive: true });
    symlinkSync(join(REAL_AUDIT_ROOT, ".dsh", "skills"), join(audit, ".dsh", "skills"));
    symlinkSync(join(REAL_AUDIT_ROOT, "README.md"), join(audit, "README.md"));
    if (existsSync(join(REAL_AUDIT_ROOT, "node_modules"))) {
      symlinkSync(join(REAL_AUDIT_ROOT, "node_modules"), join(audit, "node_modules"));
    }

    const sca = join(tmp, "sca_plugin");
    cpSync(REAL_SCA_PLUGIN, sca, { recursive: true, verbatimSymlinks: true });

    for (const [, rel] of TARGET_FILES) {
      if (rel.startsWith("root/")) continue;
      if (rel.startsWith("skills/") || rel.startsWith("scripts/hook-") || rel === "scripts/sca-stage.mjs") {
        copyFileSync(join(repo, rel), join(sca, rel));
      } else {
        copyFileSync(join(repo, rel), join(audit, rel));
      }
    }

    // Rule 26 lint & doc_hygiene on patched audit copy
    for (const sc of ["agents_audit.py", "directive_lint.py"]) {
      const r = runCmd("python3", [join(audit, "scripts", sc)], { cwd: audit });
      assert.equal(r.status, 0, `${sc} failed: ${r.stdout}\n${r.stderr}`);
    }
    const docHyg = runCmd("node", [join(sca, "scripts/sca-stage.mjs"), "env", "doc_hygiene"], {
      cwd: audit,
      env: { DSH_AUDIT_ROOT: audit },
    });
    assert.equal(docHyg.status, 0, `doc_hygiene failed: ${docHyg.stdout}\n${docHyg.stderr}`);
    console.log("[PASS] Patched copy passes agents_audit.py, directive_lint.py, and doc_hygiene");

    // Functional hook tests on patched hook-pre-tool.mjs + dsh-audit-guard
    const hookScript = join(sca, "scripts/hook-pre-tool.mjs");
    const runHook = (payload) => {
      const res = runCmd("node", [hookScript], {
        cwd: tmp,
        env: { DSH_AUDIT_ROOT: audit },
        input: JSON.stringify(payload),
      });
      assert.equal(res.status, 0, `hook failed: ${res.stderr}`);
      return JSON.parse(res.stdout.trim());
    };

    const hookCases = [
      ["echo > abs targets", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: `echo x > ${audit}/targets/test.sol` } } }, "deny", "hard-rules:6"],
      ["echo > rel targets", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "echo x > targets/test.sol" } } }, "deny", "hard-rules:6"],
      ["tee -a targets", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "echo x | tee -a targets/test.sol" } } }, "deny", "hard-rules:6"],
      ["cp -r evil targets/dst", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: `cp -r /tmp/evil ${audit}/targets/dst` } } }, "deny", "hard-rules:6"],
      ["cp targets to harness (allow)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "cp targets/repo/A.sol audits/r1/harness/A.sol" } } }, "allow", null],
      ["cat <<'EOF' > abs targets/evil.sol", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: `cat <<'EOF' > ${audit}/targets/evil.sol\nhi\nEOF` } } }, "deny", "hard-rules:6"],
      ["cat <<'EOF' > rel targets/evil.sol", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "cat <<'EOF' > targets/evil.sol\nhi\nEOF" } } }, "deny", "hard-rules:6"],
      ["cat <<'EOF' > /tmp/x mentioning targets/a (allow)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "cat <<'EOF' > /tmp/x\ntargets/a\nEOF" } } }, "allow", null],
      ["cd AUDIT_ROOT && cat targets/repo/A.sol from /tmp", { cwd: "/tmp", toolCall: { name: "run_command", args: { CommandLine: `cd ${audit} && cat targets/repo/A.sol` } } }, "deny", "read-mediation"],
      ["Path('/tmp/other/targets/a').exists() with AUDIT_ROOT from /tmp", { cwd: "/tmp", toolCall: { name: "run_command", args: { CommandLine: `python3 -c "from pathlib import Path; print('${audit}'); Path('/tmp/other/targets/a').exists()"` } } }, "allow", null],
      ["Path('/tmp/other/targets/a').read_text() with AUDIT_ROOT from /tmp", { cwd: "/tmp", toolCall: { name: "run_command", args: { CommandLine: `python3 -c "from pathlib import Path; print('${audit}'); Path('/tmp/other/targets/a').read_text()"` } } }, "allow", null],
      ["Path(audit/targets/a).exists()", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: `python3 -c "from pathlib import Path; Path('${audit}/targets/a').exists()"` } } }, "allow", null],
      ["Path(audit/targets/a).read_text()", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: `python3 -c "from pathlib import Path; Path('${audit}/targets/a').read_text()"` } } }, "deny", "read-mediation"],
      ["forge test && cat targets/repo/A.sol", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "forge test && cat targets/repo/A.sol" } } }, "deny", "read-mediation"],
      ["forge test -vvvv | grep FAIL (allow)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "forge test -vvvv | grep FAIL" } } }, "allow", null],
      ["list_dir bare targets", { cwd: audit, toolCall: { name: "list_dir", args: { DirectoryPath: `${audit}/targets` } } }, "deny", "map-first"],
      ["find_by_name bare targets", { cwd: audit, toolCall: { name: "find_by_name", args: { SearchDirectory: `${audit}/targets` } } }, "deny", "map-first"],
      ["open(..., 'w') mentioning targets/a (allow)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "python3 -c \"open('/tmp/out.txt', 'w').write('targets/a')\"" } } }, "allow", null],
      ["open(..., 'w', encoding='utf-8') mentioning targets/a (allow)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "python3 -c \"open('/tmp/out.txt', 'w', encoding='utf-8').write('targets/a')\"" } } }, "allow", null],
      ["open('targets/repo/A.sol') 1-arg read", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "python3 -c \"print(open('targets/repo/A.sol').read())\"" } } }, "deny", "read-mediation"],
      ["open('targets/repo/A.sol', 'r') read", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "python3 -c \"print(open('targets/repo/A.sol', 'r').read())\"" } } }, "deny", "read-mediation"],
      ["open('targets/repo/A.sol', mode='rb') read", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "python3 -c \"print(open('targets/repo/A.sol', mode='rb').read())\"" } } }, "deny", "read-mediation"],
      ["sed -i abs targets/repo/A.sol", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: `sed -i 's/A/B/' ${audit}/targets/repo/A.sol` } } }, "deny", "hard-rules:6"],
      ["sed --in-place=.bak rel targets/repo/A.sol", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "sed --in-place=.bak 's/A/B/' targets/repo/A.sol" } } }, "deny", "hard-rules:6"],
      ["sed -i on /tmp/out.txt (allow)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "sed -i 's/targets/x/' /tmp/out.txt" } } }, "allow", null],
      ["echo x>targets/test.sol unspaced", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "echo x>targets/test.sol" } } }, "deny", "hard-rules:6"],
      ["echo x>abs/targets/test.sol unspaced", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: `echo x>${audit}/targets/test.sol` } } }, "deny", "hard-rules:6"],
      ["cat <<EOF>targets/test.sol unspaced", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "cat <<EOF>targets/test.sol\nhi\nEOF" } } }, "deny", "hard-rules:6"],
      ["echo arrow -> (allow)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: 'echo "a -> b"' } } }, "allow", null],
      ["echo arrow => (allow)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: 'echo "a => b"' } } }, "allow", null],
      ["cp -t<dir> attached", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: `cp -t${audit}/targets/ /tmp/evil` } } }, "deny", "hard-rules:6"],
      ["cp --target-directory <dir> space-separated", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: `cp --target-directory ${audit}/targets/ /tmp/evil` } } }, "deny", "hard-rules:6"],
      ["dd of=abs/targets/evil.sol", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: `dd if=/tmp/evil of=${audit}/targets/evil.sol` } } }, "deny", "hard-rules:6"],
      ["cat <<-EOF > abs/targets/evil.sol", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: `cat <<-EOF > ${audit}/targets/evil.sol\n\thi\n\tEOF` } } }, "deny", "hard-rules:6"],
      ["cat <<-EOF > /tmp/x tab-indented targets/a (allow)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "cat <<-EOF > /tmp/x\n\ttargets/a\n\tEOF" } } }, "allow", null],
      ["forge test && python3 -c open targets", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "forge test && python3 -c \"print(open('targets/repo/A.sol').read())\"" } } }, "deny", "read-mediation"],
      ["forge test && python3 -c import os; open targets", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "forge test && python3 -c \"import os; print(open('targets/repo/A.sol').read())\"" } } }, "deny", "read-mediation"],
      // Iteration 4 regression tests (Patch 2A <targets + Patch 2C Fixes A-F)
      ["Patch 2A: cat <targets/repo/A.sol", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "cat <targets/repo/A.sol" } } }, "deny", "read-mediation"],
      ["Patch 2A: cd AUDIT_ROOT && cat <targets/repo/A.sol from /tmp", { cwd: "/tmp", toolCall: { name: "run_command", args: { CommandLine: `cd ${audit} && cat <targets/repo/A.sol` } } }, "deny", "read-mediation"],
      ["Fix A: open(..., encoding='utf-8', mode='w') (allow)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "python3 -c \"open('/tmp/out.txt', encoding='utf-8', mode='w').write('targets/a')\"" } } }, "allow", null],
      ["Fix A: open('targets/repo/A.sol', encoding='utf-8')", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "python3 -c \"print(open('targets/repo/A.sol', encoding='utf-8').read())\"" } } }, "deny", "read-mediation"],
      ["Fix A: open('targets/repo/A.sol', buffering=1)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "python3 -c \"print(open('targets/repo/A.sol', buffering=1).read())\"" } } }, "deny", "read-mediation"],
      ["Fix A: open(os.path.join('targets', 'foo', 'A.sol'))", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "python3 -c \"import os; print(open(os.path.join('targets', 'foo', 'A.sol')).read())\"" } } }, "deny", "read-mediation"],
      ["Fix A: open(os.path.join('targets', 'withdraw.sol'))", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "python3 -c \"import os; print(open(os.path.join('targets', 'withdraw.sol')).read())\"" } } }, "deny", "read-mediation"],
      ["Fix B: echo x & sed -i targets", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "echo x & sed -i 's/A/B/' targets/repo/A.sol" } } }, "deny", "hard-rules:6"],
      ["Fix B: true & cp targets", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "true & cp /tmp/evil targets/evil.sol" } } }, "deny", "hard-rules:6"],
      ["Fix B: echo x & dd of=targets", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "echo x & dd if=/tmp/evil of=targets/evil.sol" } } }, "deny", "hard-rules:6"],
      ["Fix B: echo x & tee targets", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "echo x & tee targets/test.sol" } } }, "deny", "hard-rules:6"],
      ["Fix B: forge test & cat targets", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "forge test & cat targets/repo/A.sol" } } }, "deny", "read-mediation"],
      ["Fix B: forge test & python3 -c open targets", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "forge test & python3 -c \"print(open('targets/repo/A.sol').read())\"" } } }, "deny", "read-mediation"],
      ["Fix B: echo x 2>&1 (allow)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "echo x 2>&1" } } }, "allow", null],
      ["Fix B: echo x >&2 (allow)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "echo x >&2" } } }, "allow", null],
      ["Fix B: true <&0 (allow)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "true <&0" } } }, "allow", null],
      ["Fix B: echo x &> /tmp/out.txt (allow)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "echo x &> /tmp/out.txt" } } }, "allow", null],
      ["Fix C: python3 - <<\\PY open targets", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "python3 - <<\\PY\nprint(open('targets/repo/A.sol').read())\nPY" } } }, "deny", "read-mediation"],
      ["Fix D: cp -rt<dir> combined", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: `cp -rt${audit}/targets/ /tmp/evil` } } }, "deny", "hard-rules:6"],
      ["Fix D: mv -ft<dir> combined", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: `mv -ft${audit}/targets/ /tmp/evil` } } }, "deny", "hard-rules:6"],
      ["Fix E: cat > /tmp/x <<'EOF' targets/a (allow)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "cat > /tmp/x <<'EOF'\ntargets/a\nEOF" } } }, "allow", null],
      ["Fix E: cat <<'EOF' > /tmp/x targets/repo/A.sol (deny)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "cat <<'EOF' > /tmp/x targets/repo/A.sol\nhi\nEOF" } } }, "deny", "read-mediation"],
      ["Fix F: echo a->targets/test.sol unquoted redirect", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "echo a->targets/test.sol" } } }, "deny", "hard-rules:6"],
      ["Fix F: echo \"a -> targets/test.sol\" quoted (allow)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: 'echo "a -> targets/test.sol"' } } }, "allow", null],
      ["Fix F: echo 'a > targets/test.sol' quoted (allow)", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: "echo 'a > targets/test.sol'" } } }, "allow", null],
      ["Fix F: echo x > \"targets/test.sol\" quoted dest", { cwd: audit, toolCall: { name: "run_command", args: { CommandLine: 'echo x > "targets/test.sol"' } } }, "deny", "hard-rules:6"],
    ];

    for (const [label, payload, expDec, expRule] of hookCases) {
      const out = runHook(payload);
      assert.equal(out.decision, expDec, `${label}: expected ${expDec}, got ${JSON.stringify(out)}`);
      if (expRule) assert.ok((out.reason ?? "").includes(expRule), `${label}: missing ${expRule} in ${out.reason}`);
    }
    console.log(`[PASS] All ${hookCases.length}/${hookCases.length} patched hook-pre-tool + dsh-audit-guard functional checks pass`);

    // Patched poc_lint, plugin_usage, blind_guard, claim_judge, eyesFor
    process.env.DSH_AUDIT_ROOT = audit;
    const defs = await loadSandboxTools(audit, ["dsh-audit-tools", "dsh-audit-guard", "dsh-blind-guard", "dsh-program-terms"]);
    const pocLint = defs.get("poc_lint");
    const pluginUsage = defs.get("plugin_usage");
    const blindGuard = defs.get("blind_guard");
    const claimJudge = defs.get("claim_judge");

    // poc_lint on directory (non-vvvv -> ok:false; with -vvvv -> ok:true)
    const pkgBad = join(audit, ".dsh/findings/testprog/bad-sol");
    mkdirSync(pkgBad, { recursive: true });
    writeFileSync(join(pkgBad, "poc.sol"), "pragma solidity ^0.8.0;\ncontract P {}\n");
    writeFileSync(join(pkgBad, "output.txt"), "[PASS] ok\n");
    const rBad = JSON.parse(await pocLint.execute({ path: ".dsh/findings/testprog/bad-sol" }, {}));
    assert.equal(rBad.ok, false);
    assert.ok(rBad.violations.some((v) => v.includes("-vvvv")));

    const pkgGood = join(audit, ".dsh/findings/testprog/good-sol");
    mkdirSync(pkgGood, { recursive: true });
    writeFileSync(join(pkgGood, "poc.sol"), "pragma solidity ^0.8.0;\ncontract P {}\n");
    writeFileSync(join(pkgGood, "output.txt"), "Traces:\n  ├─ [100] P::run()\n  └─ ← [Return]\n[PASS] ok\n");
    const rGood = JSON.parse(await pocLint.execute({ path: ".dsh/findings/testprog/good-sol" }, {}));
    assert.equal(rGood.ok, true);

    // plugin_usage sees dsh-audit-tools
    const puOut = await pluginUsage.execute({ root: audit }, {});
    assert.match(puOut, /^dsh-audit-tools\t/m);

    // blind_guard does not throw ENOENT on lane-only run without COVERAGE.tsv
    const r2 = join(audit, "audits", "r2");
    mkdirSync(r2, { recursive: true });
    writeFileSync(join(r2, "TARGET-TYPE.md"), "type: evm-defi\n");
    writeFileSync(join(r2, "MAP.md"), "# map\n");
    writeFileSync(join(r2, "PATHS.tsv"), "file\tline\tfn\n");
    writeFileSync(join(r2, "SUBMITTED-MARKS.tsv"), "id\tshape\n");
    writeFileSync(join(r2, "AXIOMS.md"), "## 4. Interleaving\n- Foo.sol:10 bar\n");
    writeFileSync(join(r2, "lane-a-rows.tsv"), "id\tsurface\nR-1\tFoo.sol:10\n");
    const bgOut = await blindGuard.execute({ run: "r2" }, {});
    assert.match(bgOut, /interleaving windows/i);

    // claim_judge recognizes poc.vy
    const pkgVy = join(audit, ".dsh/findings/testprog/vy-pkg");
    mkdirSync(pkgVy, { recursive: true });
    writeFileSync(join(pkgVy, "poc.vy"), "# @version ^0.3.10\n");
    writeFileSync(join(pkgVy, "output.txt"), "[PASS] vyper ok\n");
    writeFileSync(join(pkgVy, "report.md"), "# Vy\n## Root Cause\n```vyper\nx\n```\n## Impact\n100\n## Output\n```\n[PASS] vyper ok\n```\n");
    writeFileSync(join(pkgVy, "novelty.md"), "Verdict: NOVEL\nChecked operator-submissions, known-issues, sibling packages; root difference: isolated synthetic fixture.\n");
    writeFileSync(join(pkgVy, "design.md"), [
      "- dampers: enabled limit checked",
      "- model-consequence or code defect: code defect in implementation",
      "- structural or race: structural boundary",
      "- pair in-bounds: inside configured bound",
      "- beneficiary: protocol holder",
      "- ontology: owned asset",
      "- agency: imposed by third party",
      "- flow binding and recovery: explicit event recovery documented",
    ].join("\n"));
    const cjVy = await claimJudge.execute({
      package: ".dsh/findings/testprog/vy-pkg",
      run: "audits/r2",
      claim: JSON.stringify({
        band: "HIGH",
        title: "Synthetic vyper check",
        summary: "Unprivileged caller triggers discrepancy",
        root_cause: "Missing update",
        harm: "Loss of 100",
        impact: "Depositors lose 100 USDC",
        path: "Vault.vy",
        asset: "USDC",
        actor: "any-user",
        evidence: 3,
        mechanism: "M1",
        control: "Delta zero when guarded",
        victim: "depositor",
        victim_delta: "100",
        privilege_required: "none",
        prior_shape: "none",
      }),
    }, {});
    assert.match(cjVy, /3 poc_lint: not applicable \(vy\)/);

    // eyesFor matches read_file + dynamic target repo
    mkdirSync(join(audit, "targets", "v4lend"), { recursive: true });
    mkdirSync(join(audit, "audits", "v4lend-run"), { recursive: true });
    writeFileSync(join(audit, "audits", "v4lend-run", "IN-SCOPE.txt"), "targets/v4lend/src/V4Vault.sol\n");
    writeFileSync(join(audit, "audits", "v4lend-run", "ROLE-MAP.tsv"), "run\tkind\tcontract\tfile\tline\tfn\tvars\n1\tpub\tV4Vault\tsrc/V4Vault.sol\t10\tdeposit\tx\n");
    const thinkMod = await import(`${pathToFileURL(join(audit, "plugins/dsh-thinking/index.js")).href}?t=${Date.now()}`);
    const eyesOut = thinkMod.eyesFor(
      audit,
      { name: "read_file", arguments: { Path: "v4lend/src/V4Vault.sol" } },
      [{ type: "text", text: "10: function deposit() external {}" }],
    );
    assert.match(eyesOut, /V4Vault/);

    // targets_mcp.py reads uppercase COVERAGE.tsv
    writeFileSync(
      join(audit, "audits", "v4lend-live-20261126", "COVERAGE.tsv"),
      "id\ta\tb\tc\td\te\tf\tg\th\ti\tj\tverdict\tl\tm\n1\tx\tx\tx\tx\tx\tx\tx\tx\tx\t3\tconverted\tx\tx\n2\tx\tx\tx\tx\tx\tx\tx\tx\tx\t3\trefuted\tx\tx\n",
    );
    const req = JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: "audit_runs", arguments: {} } }) + "\n";
    const tmcp = runCmd("python3", [join(audit, "scripts/targets_mcp.py")], { cwd: audit, input: req });
    assert.equal(tmcp.status, 0, `targets_mcp failed: ${tmcp.stderr}`);
    const resp = JSON.parse(tmcp.stdout.trim());
    assert.match(resp?.result?.content?.[0]?.text ?? "", /v4lend-live-20261126\tconverted=1\trefuted=1/);

    console.log("[PASS] Patched poc_lint, plugin_usage, blind_guard, claim_judge, eyesFor, and targets_mcp.py all verified");
  } finally {
    rmSync(tmp, { recursive: true, force: true });
    const countersAfter = sha256File(REAL_COUNTERS);
    assert.equal(countersAfter, countersBefore, `guard-counters.json mutated! ${countersBefore} -> ${countersAfter}`);
    console.log(`[PASS] ISOLATION: temp dir removed & guard-counters.json SHA-256 unchanged (${countersAfter})`);
  }
}

main().catch((err) => {
  console.error("FAIL:", err);
  process.exit(1);
});
