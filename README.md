# Smart Contract Audit Environment (`sca-audit-env-complete-2026-12-02`)

Sanitized public snapshot of the Smart Contract Audit environment (rules, procedures, plugins, scripts, gates, skills, external harness mirrors, and `ase` source), captured `2026-12-02`.

## Directory Layout

| Path | Restore Target | Contents |
|---|---|---|
| `workspace/` | `/root/SMART_CONTRACT_AUDIT/` | Core rules (`AGENTS.md`, `AGENTS-PROCEDURE.md`, `AGENTS-FLOW.md`), `bin/` (`ase`, `sca-stage.mjs`, `prior-art-check.mjs`), `config/` (mechanism tables, categories, baselines, program-terms, triage lessons — without private submission logs), `docs/`, `env/` (schemas & catalogs — without target-specific logs), `plugins/` (19 `dsh-*` plugins + selftests), `prompts/`, `scripts/` (163 audit scripts & gates), `harnesses/`, `knowledge/`, `.agents/`, `.claude/`, `.zcode/config.json`, and `.dsh/skills/` (126 skills) + public `.dsh/audit-data/` refs |
| `harnesses-external/antigravity-plugin/sca-audit/` | `~/.gemini/config/plugins/sca-audit/` | Antigravity plugin bundle (`plugin.json`, `hooks.json`, `rules/AGENTS.md`, `scripts/`, `skills/`) |
| `harnesses-external/zcode/` | `~/.zcode/` | ZCode user spine (`AGENTS.md`) and hook scripts (`sca-audit/`) |
| `harnesses-external/dsh-profile-web/` | `~/.dsh/profiles/web/` | DSH web profile manifests (`package.json`, `cordis.patch.yml`) |
| `ase-source/` | Optional (`all-seeing-eyes`) | Source, engine, defensive analyzer, docs, and tests for `bin/ase` (without private claim fixtures) |

## Excluded Intentionally (Security, Privacy & Size)

- **Undisclosed findings & private audit records:** `.dsh/findings/`, `config/operator-submissions.tsv`, `config/known-issues-*.md`, `config/novelty-prior-claims.tsv`, `.dsh/audit-env/`, `env/ENV-ASSESSMENT.md`, `.dsh/audit-data/analysis.db`, and `ase-source/defensive/claims/*.json`.
- **Large Solodit corpus dumps:** `.dsh/audit-data/solodit.db` (`1.4 GB`), `solodit.db-shm`/`-wal`, `_raw/`, and `solodit/`.
- **Secrets & credentials:** `.env`, `.aws/`, `.freebuff/`.
- **Cloned targets & scratch:** `targets/`, `audits/`, `maps/`, `codebook/`, `.state/`, `.tmp/`, `datasets/`, `tools/`, `node_modules/`, `__pycache__/`, `*.pyc`, and `all-seeing-eyes/benchmarks/`.
