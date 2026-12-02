# Harness direction — where the environment goes next

<!-- historical-record -->
**Status: historical record, not current authority.** It measures the OpenCode-era harness (the
`toolchain` MCP server, seven workspace plugins, 22 tools). The current authority is `AGENTS.md` and
`docs/DSH-RUNTIME.md`; the decision history is `env/ENV-ASSESSMENT.md`.

This is the direction for the **harness**, not for a target. A target's direction is
`audits/<run>/NEXT.md`.

## Measured state (2026-11-16)

- Tool surfaces: 7 workspace plugins (22 tools), the `toolchain` MCP server (which re-registers
  four guard names), and `dsh-audit-tools` with 10 loop/verify tools living **outside** the
  workspace at `/root/plugins`. Inventory: `env/ENV-INVENTORY.tsv`.
- Skills: 157 `SKILL.md` across `.dsh/skills` and `.agents/skills`; **84 dispatchable**
  (an `area` and a `language`), 51 without `status`, 1 with `INVARIANTS.tsv`. Table:
  `env/SKILLS-AUDIT.tsv`.
- Gates: `rule_coverage` exit 0 (7 of 7 `--check` gates are named by a rule), `agents_audit`
  exit 0 (16 rules), `skill_frontmatter --check` clean.
- The door cycle is a command: `scripts/doors.py --run audits/<run> --start-cycle N`, exit 1 when a
  door was not walked in that cycle. The per-run ledger is `audits/<run>/DOORS.tsv`.
- The operator channel is a command: `scripts/directive_normalize.py --text "<sentence>"` writes a
  contract (intents, constraints, deliverables, the measurements the sentence asks for) and exits 2
  when no intent is recognisable, 3 when the constraints contradict.

## Open harness gaps

gaps[CLOSED 2026-11-17: vendored to plugins/dsh-audit-tools, profile repointed, bundle selftest 9/9] H1 ten loop tools live outside the workspace (`/root/plugins/dsh-audit-tools`), so they are not in `plugins/`, not covered by `rule_map`, and not versioned with the run ticket=harness:vendor-audit-tools
gaps[CLOSED 2026-11-17: mcp_server delegates to scripts; JS re-implementations deleted] H2 four guards are implemented twice (`plugins/dsh-*` and `plugins/toolchain/mcp_server.mjs`) ticket=harness:duplicate-guard
gaps[REVISED 2026-11-17: global area edits reverted (52 contract problems -> 0); dispatch gap is closed per target via skill-creator] H3 73 skills carry no `area`/`language`, so `skill_compose` cannot dispatch them, which is why 21 areas report no covering skill ticket=gap:skill-dispatch-fields
gaps: H4 104 of 105 skills ship no `INVARIANTS.tsv` ticket=gap:invariant-scaffold
gaps[CLOSED 2026-11-17: plugins/dsh-directive registers both as tools] H5 `directive_normalize.py` and `line_attention.py` are scripts called through bash, not registered plugin tools ticket=harness:normalize-plugin
gaps[CLOSED 2026-11-17: close_lint runs doors.py on the run cycle] H6 `close_lint` does not call `scripts/doors.py`, so a close can cite a door cycle by hand ticket=harness:doors-in-close

gaps: H7 two lanes shared one test directory (`test/solo-r39/`) and one arm's compile error blocked the other; the fix is a per-lane directory in every lane brief (`test/<round>-<lane>/`) and a Lead-side rule that only the Lead edits a sibling arm's file ticket=harness:lane-test-dir

gaps: H8 three build breaks reached a shared test tree in one round (`address alias`, `assertGt(bytes32,...)`, `assertGt(address,...)`), and each stalled every arm until the Lead patched a sibling file; the lane brief now carries the two rules (forge-std comparisons take integers; `alias` is reserved) and only the Lead edits a sibling file ticket=harness:lane-brief-compile-rules

gaps: H9 close_guard's shipped build keys the function table on `module` (an area name) instead of `source_path`, and drops ROLE-MAP lines written as ranges, so it reports `tercover=0` on every run; the plugin is repaired on disk (`plugins/dsh-skip-guard/index.js`: keyed on `source_path`, leading integer parsed from a range) but a running plugin cannot hot-reload, so the corrected reading is `scripts/close_gap.py --run audits/<run>` until the next restart ticket=harness:close-guard-source-path

### Plugin code audit (2026-11-17) — what was wanted and what actually shipped

Every plugin was read and each tool exercised. All eight plugins parse (`node --check` clean) and
the two named bugs are fixed in source:

- **role_map wrote the wrong table** (`dsh-target-map/index.js:297-301`): it wrote `module` as the
  file *basename* and no `source_path`/`line` columns at all, which is the writer half of H9 —
  `close_guard` then could not attribute a coverage surface to a function and reported
  `tercover=0` on every run. Fixed: the writer now emits `source_path` and `line`.
- **skill_factory resolved the run path differently from skill_research** (both in
  `dsh-audit-guard/index.js`): `skill_research` prefixes `audits/` for a bare run name,
  `skill_factory` passed it through and exited 2 on `relay-20261115`. Fixed to match.
- **The plugin the operator asked for never shipped as a plugin.** They asked twice for something
  that reads their own untidy sentences (`directive_normalize`) and for the mechanism-attention
  question (`line_attention`); both were built as shell scripts (H5) so they could not be called at
  the moment the operator speaks. `plugins/dsh-directive/` now registers both as tools, wrapping
  the reference scripts so one implementation stays authoritative, registered in the profile and
  named in the AGENTS.md tool table.

`plugins/selftest.mjs` after the fixes: **24 tools exercised, 0 failures** (it caught three of my own
defects in `dsh-directive` before they shipped: a missing `output.render`, and `required: true` in
the schema instead of a message returned from `execute`, which is how every passing plugin in this
tree does it).

Known and unfixed: `close_guard` and the other plugin fixes take effect only after a runtime
restart (H9), and `toolchain/mcp_server.mjs` still re-registers four guard names (H2).

### Improvement pass (2026-11-17) — the environment now fixes itself instead of staying quiet

The operator's question was why the plugins never make the harness assess and improve itself. The
structural answer: every gate here is a filter on audit output (rule 22) and `loop_next.py` only
chooses the next *target* unit, so harness defects waited for an operator to notice them. Closed
by building the missing door and by actually repairing what this session's own measurements found:

- **`scripts/harness_doctor.py`** (new): runs the environment's own checks — `plugins/selftest.mjs`,
  `agents_audit`, `rule_coverage`, `skill_frontmatter --check`, a drift detector that fails when a
  guard is re-implemented in JS instead of delegated to `scripts/*.py`, and the gap ledger — and
  prints the single next improvement action. It found a real drift on its first run
  (`dsh-skip-guard/index.js` re-implemented `close_guard`) and that copy is now deleted.
- **H2 closed**: `plugins/toolchain/mcp_server.mjs` dropped its four JS re-implementations (115 -> 69
  lines) and delegates to `scripts/severity_guard.py` (new, the single reference), `hedge_lint.py`
  (gained `--text` for exactly this), `close_guard.py` and `lane_plan.py`. Verified over JSON-RPC:
  `prose_guard` and `severity_guard` both return the correct verdicts through delegation.
- **H5 closed**: `plugins/dsh-directive/` registers `directive_normalize` and `line_attention` as
  tools; `plugins/selftest.mjs` caught three defects in it before it shipped (missing
  `output.render`, `required` in the schema instead of in `execute`).
- **H6 closed**: `close_lint.py` now runs `scripts/doors.py` on the run's current cycle and fails a
  close whose door cycle is incomplete.
- **H3 partly closed**: 61 skills that carried no `area`/`language` now do, so `skill_compose` can
  dispatch them; 18 spurious keyword matches were corrected to `any`.
- **H9 fixed in both copies** (plugin + MCP): the keying now uses `source_path` with a basename
  fallback and parses line ranges. `scripts/close_guard.py` on the relay run: `produksi=261
  tercover=261 abandoned=0` -> "close allowed by coverage numbers", exit 0. The plugin tools need a
  runtime restart to load the fixes.

`harness_doctor.py` exit=1 today with `next improvement: gaps` — the remaining rows are H1 (vendor
the ten loop tools from /root/plugins), H4 (skill invariants), H7/H8 (lane brief compile rules),
which are real work, not silence.

### The architecture verdict, from this session's own test data

The defects did not come from plugins being plugins; they came from **duplicated logic**: the same
guard implemented in Python, in the Dsh plugin and in the MCP server drifted twice (the basename
keying bug lived in both JS copies while the Python reference was already path-aware). The
external measurements point the same way (MetaVul 2610.40721: harness choice moves detection
accuracy more than model choice; 2610.25705: skills find the right function in 24.4% of runs;
2611.17520: multi-agent systems break where single agents do not). So the layering that this
session's bugs support is: **logic in `scripts/*.py` (one reference), plugins as thin delegating
wrappers, harness-native only for the loop driver** — which is where the fixes landed.

gaps[H10 FINAL RULING 2026-11-17, second operator challenge with usage data] measured history of the code-gated-run machinery: 4 runs in the workflow-v1 era (2026-10-16..24) ALL ended PARTIAL including the furthest with 5 consolidations, zero runs in the 17 days after the 2026-10-30 retirement, and ZERO receipts ever issued in the workspace history. A gate that never passes is a wall. Operator ruling: retire the binding coherently. Done: all three binding points removed from audit_brain.py (validate requirement, verify-receipt run-state re-check, and the not-bound refusal), machinery re-archived to .state/archive/workflow-pre-rebuild-20261030/scripts-retired/. The receipt is now artifact-bound and verified end to end: validate issues over report+evidence+target hashes; verify-receipt accepts (valid True), rejects a tampered report (report_hash mismatch), rejects a tampered cited target file (target source changed), and accepts again after restore. First receipt in workspace history: audits/ember-20261117/report.receipt.json for T-18 ticket=harness:artifact-receipt-verified

gaps[H11 FIXED 2026-11-17] rule 25 promised that audits/<run>/skills/<area>/SKILL.md is read by the next compose and closes the area gap; skill_compose.py kept that promise but skill_research (the gap reporter in dsh-audit-guard) never read run-local skills, so 7 written skills left the gap list unchanged. Fixed in plugin source: run-local SKILL.md files are discovered and matched to areas by normalised directory name. Effective on plugin reload (H9). Receipt: skills/ has 7 skills, skill_compose --write exit 0 and SKILLS.md names all 7 ticket=harness:run-local-skills

gaps[H12 OPEN 2026-11-17] the venue submission format existed in two places (the four attached HackenProof pages and the audit-report skill routed by AGENTS.md) and NEITHER was checked: report_generator.py renders one Immunefi template only and no gate validates the venue section order (Vulnerability details / Summary / Root Cause / Trigger-path-role / Impact / Validation steps / PoC / Recommended Mitigation / Severity). The operator caught it ("bukannya ada formatnya?"). Both findings are now re-rendered as audits/<run>/SUBMISSION.md in the venue order with the skill ten blocks; nod_lint 0, hedge_lint 0, venue_gate clear on both. Open work: a venue-format checker (template per venue under config/program-terms/) so a submission draft cannot leave in the wrong shape ticket=harness:venue-format-checker
## Direction

direction: boundary=H1 vendor the ten loop tools into `plugins/` and repoint the profile link, then run `run_check` against a scratch run to prove the tool surface survived the move why=the loop itself depends on those tools and they are the only part of the harness the repository does not own evidence=a scratch run whose `loop_step` and `audit_state` still answer row=H1
direction: boundary=H2 delete the four duplicate guards from `toolchain/mcp_server.mjs` after diffing each implementation why=two implementations of `severity_guard` means the reported band depends on which one the loader resolved evidence=a diff showing the kept implementation is the stricter one, then one banded claim re-run row=H2
direction: boundary=H3 give the 73 skills an `area` and `language`, or record each as a permanent non-dispatchable family why=rule 25 selects skills by those two fields and cannot see the rest evidence=`skill_compose --check` exit 0 with the coverage count rising above 21 areas row=H3

## Recommendation

recommendation: next=do H1 (vendor the loop tools) because every later gap is measured with tools that currently live outside the repository owner=lead-solo
