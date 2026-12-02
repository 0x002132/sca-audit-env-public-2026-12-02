# Critical findings → skills (measured 2026-11-13)

What the corpus actually contains on the critical band, and which of it is now a
skill rather than a paragraph.

## Method

`scripts/mine_critical.py` queries `audit_brain.py prior-art` once per term
(`--runtime evm --mode all --limit 1`), records `match_count` and
`impact_counts.CRITICAL`, and maps the term to a mechanism id from
`config/defi-mechanisms.tsv` or marks it a gap. No raw SQL. Output:
`docs/data/critical-terms.tsv` (32 terms, 33 lines with header).

## Totals

- CRITICAL findings in `solodit.db`: **1,043**
- tagged with a vulnerability label: **811**
- terms mined: **32**
- terms with **≥20 critical** and no mechanism row: **16**

## Where the critical mass sits

| term | total | critical | mechanism | state |
|---|---:|---:|---|---|
| chain id | 8,533 | 504 | M19 | covered |
| initialization | 12,237 | 456 | — | gap |
| mint | 10,128 | 357 | M26 | covered |
| access control | 2,924 | 232 | — | gap |
| integration | 3,786 | 223 | — | gap |
| signature | 4,388 | 221 | — | gap |
| fee-on-transfer | 4,115 | 180 | M15 | covered |
| liquidation | 8,469 | 176 | M11 | covered |
| transfer hook | 949 | 154 | — | gap |
| upgrade | 4,635 | 152 | M22 | covered |
| rounding | 3,609 | 146 | M07 | covered |
| invariant | 1,948 | 139 | — | gap |
| frozen funds | 663 | 136 | — | gap |
| decimals | 4,372 | 134 | — | gap |
| permit | 1,573 | 97 | M18 | covered |

Full table: `docs/data/critical-terms.tsv`.

## Rule for turning a gap into a skill

A gap becomes a skill only when **three independent findings share one invariant**.
Two findings with the same root cause are a variant note inside the first skill; one
finding is `refuted`/`blocked` evidence, not a skill. The three sources go into the
skill's `sources:` block as finding ids.

## Created

| skill | mechanism | sources |
|---|---|---|
| `critical-path` | four critical shapes (steal, permanent lock, bad debt, protection loss); the filter every claim passes | `docs/target-type-and-maps.md`, `config/defi-mechanisms.tsv` |
| `proxy-initialization` | initializer front-run, double-init across upgrades, implementation left uninitialised | 36402, 49100, 64050 |
| `signature-replay` | five missing bindings (chain id, verifying contract, nonce, action params, signer set), malleability | 2105, 7110, 1535 |
| `eoa-boundary` | EOA boundary assumptions: tx.origin authorization, code.length/extcodesize gates, EOA admin, EIP-7702 delegation, ERC-4337 validation (66 rows: 8 HIGH, 19 MEDIUM, 37 LOW, 0 CRITICAL) | 2185, 8021, 9023 |

## Two templates, and the choice a new skill makes

Both live in `.dsh/skills/`, and mixing them is what produces a skill that
belongs to neither:

| | generated `crit-*` | authored mechanism skill |
|---|---|---|
| owner | `scripts/critical_skills.py` | a person or an agent |
| frontmatter | `status: critical-corpus`, `findings`, `corpus_ids` | `status: draft`, `sources: [finding ids, docs]` |
| `CORPUS.tsv` | required, 5 columns | optional, evidence only |
| sections | When this applies · shape · seeds · evidence · refutation · corpus rows · gate | When this fires · mechanism · procedure · detection · proof · refusals · sources · directive |
| gate | `critical_skills.py --check` (exit 1 on stale, missing, extra, duplicate, or a below-floor family) | `hedge_lint.py`, `directive_lint.py`, and the row counts in frontmatter |

Rules that follow, and that a hand-written `crit-*` skill breaks:

- A name in `crit-*` is a claim: the family was generated from the CRITICAL index
  and every row in it is a finding. `coverage()` globs `crit-*/CORPUS.tsv`, so a
  hand-added directory there fails the generator gate.
- A family below three findings is not a skill; it is a variant note inside the
  skill that does own the mechanism.
- Whole-report rows are excluded from the corpus before grouping: a Cantina PDF
  converted to text is one row per report, its `impact='CRITICAL'` describes the
  report's contents, and `protocol='report cli'` marks it. 157 such rows sit in
  the index; row 54496 (a Coinbase report carrying low=34, medium=20, high=10 and
  no critical finding) was the only row behind `crit-storage-collision`.

To read or validate a skill the moment its files exist, without waiting for the
session skill catalog, use the `dsh-skill-forge` plugin's tools: `skill_list`,
`skill_read`, `skill_check`, `skill_link`.

## Still open (≥20 critical each)

access control 232 · ~~integration 223~~ (covered: `integration-lock-bypass`) · ~~transfer hook 154~~ (covered: `transfer-hook-callback-reentrancy`) · invariant 139 ·
frozen funds 136 · decimals 134 · overflow 83 · replay 60 · reentrancy 35 ·
oracle manipulation 30 · delegatecall 29 · unbounded loop 26 · rebasing 20 ·
mev 20 · flash loan 17 · erc777 5

Each one needs its three findings pulled and one invariant stated before a skill
file exists. Until then the mechanism catalogue row (if any) is the only coverage,
and `docs/mechanism-coverage.md` is where the honest gap is recorded.

## Limit

`prior-art` is an FTS query over titles and bodies; `match_count` counts rows that
match the term, not distinct root causes, so 456 "initialization" rows are not 456
bugs. The counts order the work; they do not measure coverage.
