# Self-improvement loop — how a session develops itself

Two questions this page answers with data: why other agent ecosystems keep growing while this one is
barely used, and what makes a session here start from what the previous session paid for.

## 1. What the research says (fetched, quoted, recorded)

Each row was fetched through `external_fact`, which verifies the quote appears in the fetched text and
writes `<run>/SOURCES/<id>.md` with url, bytes and sha256. Records: `audits/self-improve-20261125/SOURCES/`.

| source | quote (verified) | what it settles | bytes / sha256 |
|---|---|---|---|
| [Anthropic — Equipping agents with Agent Skills](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills) | "of every installed skill into its system prompt" (the sentence: at startup the agent pre-loads the `name` and `description` of every installed skill into its system prompt) | Discoverability is **automatic**: metadata is in context every turn, and only the body loads on use (`progressive disclosure`) | 185,931 / `a6da96fe9032…` |
| [Claude Code — Plugins overview](https://docs.claude.com/en/docs/claude-code/plugins) | "An enabled plugin is part of every session, not only the sessions where you use it." | A plugin's components are session-wide: skills/agents metadata every turn, **hooks fire at lifecycle events**, so the mechanism runs without the model choosing it | 270,259 / `9d7f068fa1ba…` |
| [Darwin Gödel Machine (arXiv:2505.22954)](https://arxiv.org/abs/2505.22954) | "empirically validates each change using coding benchmarks" | A self-improving system keeps an **archive** of variants and admits a change only on measured performance, not on intent | 44,091 / `30ff41b60abf…` |
| [Self-Refine (arXiv:2303.17651)](https://arxiv.org/abs/2303.17651) | "Self-Refine does not require any supervised training data, additional training, or reinforcement learning" | A loop can generate and score its own revision with **no human labels**, which is why a lesson here is scored by whether its cited evidence resolves; a self-score with no external check is the weakest form, so the external check is the gate's exit code, never the model's agreement | 3,477 fetched / `289c0591929c...` |

The same page records the install ladder for Claude Code: a plugin is a directory with a manifest
(`.claude-plugin/plugin.json`), a marketplace lists it, and before it works it must be present at three
layers — *settings* (enabled list), *disk* (`~/.claude/plugins/`), *session* (loaded at startup or on
reload). Two consequences quoted from that page and true here as well: an enabled plugin's component
metadata costs context on every turn, and the honest measurement of a plugin is "is it used", not "is
it installed" (`/plugin` lists *Not used recently*).

## 2. Why this environment looked stagnant, measured

`plugin_usage` over `/root/SMART_CONTRACT_AUDIT/.state/plugin-usage.jsonl` (2026-11-25):

- `logged_calls=27279 distinct_tools=152 declared_tools=82 plugin_tools_used=80 plugin_calls=2835 ad_hoc_calls=24444 plugin_share=10.4%`
- session log: `calls=4394 via_workspace_plugins=696 share=15.8%`, `bash=2068 share=47.1%`, env-mediated share 25.6%
- `session_eyes total=61 share=1.4%` against `session_readers total=3205` → "eyes/readers = 1.9% - at this ratio the index is decoration"
- `tools_never_called (2 of 82)`: `learn`, `team_claim`

So the environment is not unused because it is bad; it is unused because **every limb of it is a tool
the model must elect to call**. 47% of the traffic is ad-hoc bash, and the index (the eyes) is 1.4%.
The other ecosystems do not rely on election: their metadata is in context every turn and their hooks
fire by event. That is the structural difference, and it is measurable in the same log.

## 3. The loop that runs without a call (`plugins/dsh-learn/`)

Two automatic limbs and one curation tool. Build `c1748ef0e6d8`; `node --check` OK; peers resolve from
`node_modules/@deepseek-ai/*` (symlinks into `plugins/dsh-team/node_modules`, as every plugin here does).

1. **`systemPrompt.section { name: "learned-playbook", order: 300 }` whose `text` is a FUNCTION.**
   The harness type is `PromptSection.text: string | ((context: AssembleContext) => string)`
   (`dsh-system-prompt/lib/types/index.d.ts:46-72`), so the section is re-evaluated at every assembly:
   content changes need no restart, only the plugin code does. The function reads
   `.dsh/audit-env/learn/ledger.jsonl` (durable tree — `.state/` is prune-eligible scratch, `docs/PLUGIN-CHANNELS.md`),
   drops rows that are captured output rather than lessons (`isLesson`), sorts `discovery` first, then
   weight, then measured effect, caps three lines per area, and fills a byte budget
   (`max_chars`, default 6000; the old 1800 with a 600-char header showed ~2 of 55 discovery lines).
   Measured 2026-11-26 after the junk prune: `bytes=5941`, 116 lessons, 6,000-byte budget.
2. **`tools/post-execute` hook.** A refusal becomes a lesson only when a **gate tool produced it**: the
   hook checks the answering tool against `GATE_TOOLS` (the ten stage names plus the legacy gate names)
   and extracts the refusal line with `refusalLine` (`REFUSED…` / `stop: …` / `FAIL n defect…`), so
   `bash`, `grep`, `read`, a skill body or a nonzero exit from a probe is never captured. Measured
   2026-11-26: the old text rule had put 56 such rows in a 176-row ledger (bash 37, skill 6, grep 5,
   compress 4, other 4), including one whose "lesson" was this plugin's own source text because the
   grep output contained `REFUSED`; `learn action=prune` dropped all 56 and kept 116.
3. **`agent/created` hook** appends one line to `.dsh/audit-env/learn/sessions.jsonl`.
4. **`learn` tool** — the curation surface: `add | ingest_lessons | ingest_pairs | list | score | promote | prune | stats | playbook | assess | effect`.
   Everything it writes goes through `plugins/dsh-thinking/io.js` (`appendLine`, `atomicWrite`, `withLock`),
   so two agents cannot tear a line. `add` records the five fields the operator's no-human scoring asks
   for: `area` (code area), `lesson`, `evidence` (the file:line or measured number), `problem` (the
   measured defect or wrong judgement) and `source` (where it was observed).

## 4. The no-human score (`learn action=assess` and `action=effect`)

The operator's constraint: there is no human rating, so the rating is data. Two measurements, because
"is it cited" and "did it pay" are different questions.

**`assess` — is the lesson cited?** A lesson is **SUPPORTED** when a later artefact carries its evidence
token — a call line in `.state/plugin-usage.jsonl` or a row in `audits/*/COVERAGE.tsv` — and
**UNSUPPORTED** otherwise, which keeps it a candidate. The report carries the fields the mandate names:
id, verdict, `uses`, `citations`, `sessions_after`, `area`, `problem` (the row's own `problem=`, else its
kind) and `source` (the row's own `source=`, else the matched token).

**`effect` — did it pay?** The old implementation baked one confound into every line: it took every run
whose `COVERAGE.tsv` mtime was after the lesson, so a lesson written yesterday was credited with the yield
of every run that closed today — measured 2026-11-26, all top rows read `d=+0.41`, and the relay batch
`+0.00`, which cannot distinguish a good lesson from a lucky timestamp. The replacement:

- cohorts runs by the run **directory's creation time**, not the ledger file's mtime (a run still being
  written moves its mtime, not its birth);
- attributes a lesson to **the code site it names** (`siteOf` → `targets|src|packages|contracts|programs|crates|test`
  path, compared on the last three segments so `targets/relay-settlement/.../RelayHub.sol` matches a
  surface written as `contracts/RelayHub.sol:493`), never to a run artefact: `audits/<run>/COVERAGE.tsv`
  is evidence about a ledger, and counting it matched 24 unrelated rows;
- never counts a mechanism id: `M12` alone appears in 24 unrelated relay rows;
- reports `delta` only with five or more matched rows, and `n/a` otherwise — a lesson with no later row
  is **unmeasured**, not paid.

Read it by lesson kind: for a **kill rule**, `matched=0` in later runs is the intended effect (the dead
site was not re-hunted) and `matched>0, converted=0` is the lesson failing to land; for a **claim or
pair** lesson, `converted>0` is the lesson paying. Measured 2026-11-26 on 41 runs / 8,580 rows
(61 converted, 0.71% baseline): 116 lessons, of which the ingest-derived kill rules show `runs_after=1,
matched=0` — no run has yet started after the lesson that re-touched those sites, which is a fact about
the sample, not a verdict on the lesson.

## 5. The correct install, both branches

**A. If the capability is a plugin (this workspace's rule 28 says it is).** The workspace plugin is a
bundle: `package.json` carries `"dsh": {"bundle": {"patch": "./cordis.patch.yml"}}`, the patch inserts one
row (`id`, `name`, `config`), and the install is one call —
`plugin_manager install_bundle target=link:/root/SMART_CONTRACT_AUDIT/plugins/<name>`. After that the
bundle sits in the profile's `dsh.profile.bundles` list (`/root/.dsh/profiles/web/package.json:30-59`,
ordered) and its tools/sections exist **after a restart**: a `link:` plugin whose files changed after
startup answers `{"application":"restart-required","restartReason":"unmanaged-plugin"}`. Every gate result
must therefore quote the `(build <sha1-12>)` line, because importing the module in a probe proves the
code, never that the session runs it.

**B. What lives in DSH itself rather than in a plugin.** The harness already owns the primitive this loop
needs: a `PromptSection`/`PromptContext` whose `text` is a provider re-evaluated at assembly
(`dsh-system-prompt/lib/types/index.d.ts:46-88`), plus the lifecycle events a hook can subscribe to
(`dsh-tools`: `tools/pre-execute`, `tools/execute`, `tools/post-execute`, `tools/result`;
`dsh-agent`: `agent/created`, `agent/pre-step`, `agent/turn-stopping`, `agent/disposed`;
`dsh-session`: `session/created`, `session/event`, `session/flush`). No harness change is needed, and no
new script is written: the plugin registers into those primitives.

**HMR, stated as measured, not as hope.** `dsh-hmr` recomposes on profile-patch and profile-manifest
changes and replaces plugins whose loaded files below the profile directory changed; without HMR every
change applies on restart (`dsh-hmr/README.md`). This profile's patch has no `hmr` row
(`/root/.dsh/profiles/web/cordis.patch.yml`), and a changed `link:` plugin has answered
`restart-required` in practice, so the working rule here is: **install, then restart, then quote the
build**. A profile patch that adds `dsh-hmr` is the next experiment, not a claim.

## 5a. What the loop learns, and the target it serves (measured)

The loop carries two kinds of line, and only one of them makes a hidden critical easier to see:

| `scope` | where it comes from | what it buys | weight |
|---|---|---|---|
| `discovery` | `ingest_lessons run=<run>` (one line per `defeat=` site of a refuted row) and `ingest_pairs run=<run>` (one line per row of `PAIRS.tsv`) | a **kill rule** on this surface (do not re-derive a dead site) and a **composition candidate** (which two defects share which state) | 0.45 / 0.25 |
| `gate` | the `tools/post-execute` hook, every `REFUSED`/`FAIL n defect`/`stop:`/nonzero exit | how to pass a check — compliance, never discovery | 0 |

The playbook sorts `discovery` first and says so in its own header, and `learn action=stats` reports the
share so the mixture is a number instead of a claim.

Measured 2026-11-25 on `.state/learn/ledger.jsonl`, before and after the two ingest actions (history —
the ledger has since moved to `.dsh/audit-env/learn/ledger.jsonl`):

```
before: lessons=17 discovery=0  gate=17 discovery_share=0.0%
after : lessons=57 discovery=38 gate=19 discovery_share=66.7%
  kill-rule/ingested  n=18 w=8.10   pair/ingested n=20 w=5.00
  claim/gate-refusal   n=7 w=0.00   web/gate-refusal n=3 ...
yield : rows=8498 converted=56 (0.66%) — CE=5 CH=6 HH=4
section: bytes=1680 under max_chars=1800, 5 discovery lines before any gate line
```

Re-measured 2026-11-26 after the capture/prune/effect repair (the numbers the current code produces):

```
ledger : 176 rows → 116 lessons after prune (56 junk = captured output, 4 more from compress/todo)
mix    : discovery=55 (47.4%) gate=61; kill-rule 30, pair 20, claim/manual 3, accounting 2
yield  : rows=8580 converted=61 (0.71%) — CE=8 (0.09%) CH=6 (0.07%) HH=6 (0.07%)
section: bytes=5941 under max_chars=6000, 3 lines/area cap, discovery before gate
effect : per-site, runs_after=1 for the newest batch, matched=0 (no later run re-touched those sites)
```

The five discovery lines that reach the prompt are refutations the next session no longer repeats:
`LR-01 refuted at RelayHub.sol:259 (M12) — allowance read and decremented before the book move …`,
`LR-02 … ERC20View written only inside _createERC20View`, `LR-05/LR-06 … onlyRole(OPERATOR_ROLE) …`.
That is the "makin lama makin mudah" mechanism in its honest form: **the search space shrinks**, the
kill rules arrive for free, and the remaining unit is the unopened component — not another reading of
a dead site. The pair lines do the same for the composition level: `P-01 _pullOrderFunds × AW-10`
arrives as a candidate with its shared state already named.


Limits, measured rather than wished away:

- The candidate capture has no model in it: it records a gate's refusal line, not the lesson behind it. A
  candidate becomes knowledge only through `score`/`promote` or a human-free `assess`/`effect` that finds
  it cited or paid.
- A lesson learned inside the run it came from cannot pay in that run: `effect` cohorts on runs created
  later, so the honest verdict for a fresh kill rule is `matched=0`, "unmeasured", never "paid".
- `sessions.jsonl` is written by `agent/created`; a session that never fires the hook (an older build)
  leaves it empty, and `sessions_after` reads 0.
- The playbook is capped by characters and area, not by relevance to the current task: it is a static
  top-N, so a lesson about a target you are not auditing costs context. `max_chars` is the damper.
- `effect` proves the lesson's *site* produced converted rows later; it does not prove the lesson caused
  them. Causation would need the same run replayed with the lesson removed — the ledger cannot do that.

### The effect score (learn action=effect, measured 2026-11-26)

`assess` answers "is this lesson cited anywhere". `effect` answers the harder question the
operator asked for: did the runs that closed AFTER the lesson convert more than the runs before it.

    baseline = converted rows / rows over every audits/*/COVERAGE.tsv in the workspace
    delta(lesson) = yield of the runs whose COVERAGE.tsv mtime is >= the lesson's at - baseline

Measured in this workspace with 117 lessons and 41 runs: baseline 0.71 % (61/8580). The 18 relay
kill rules ingested at 2026-11-25T20:18 show `d=+0.00` because every run predates them; the v4lend
lessons ingested at 2026-11-25T20:24 show `d=+3.64` because the v4lend run closed after them and
converted 3 of 69 rows (4.35 %). `playbook()` prints that delta per line and sorts discovery rows by
weight, then by delta, so a line that paid outranks an equally weighted line that did not.

The limit is stated rather than hidden: the attribution unit is a BATCH, not a line. Lessons ingested
in the same batch share one delta, so `effect` separates batches and cannot yet separate two lessons
from one batch. The fix that would separate them is a per-lesson counter incremented by the branch
that consumed it; that counter does not exist, and no number here pretends it does.
