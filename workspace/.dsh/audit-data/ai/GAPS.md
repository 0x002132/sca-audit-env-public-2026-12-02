# Corpus Retrieval Gaps

_Generated from the read-only `audit_brain.py stats` inventory. This is metadata coverage, not a semantic review of report bodies._

- Findings: **73,863**; FTS rows: **73,863**.
- Findings without vulnerability tags: **20,455** (27.7%).
- Critical/High/Medium findings: **32,421**; untagged C/H/M: **6,565** (20.2%).

| Impact | Findings | Untagged | Retrieval risk |
|---|---:|---:|---|
| CRITICAL | 1,043 | 232 | Tag-constrained `lookup` cannot retrieve these untagged rows; use `prior-art` full-FTS search. |
| HIGH | 10,602 | 2,079 | Tag-constrained `lookup` cannot retrieve these untagged rows; use `prior-art` full-FTS search. |
| MEDIUM | 20,776 | 4,254 | Tag-constrained `lookup` cannot retrieve these untagged rows; use `prior-art` full-FTS search. |

## Interpretation limits

- `lookup` is tag-filtered and returns a bounded top-N bundle; its output is not a census of all matching findings.
- `prior-art` searches all FTS rows without tag filtering and reports exact lexical match counts plus bounded general/C-H-M examples. Lexical retrieval does not classify semantic duplicates, validity, or novelty.
- A no-match search means only `not_observed_in_scope`; it does not prove novelty.
- This inventory does not measure report-body quality, executable PoC prevalence, per-language completeness, or whether the 73k reports were semantically reviewed. Do not reuse older claims for those metrics without a dedicated measured source.
- Local databases remain read-only. Generated output: `.opencode/audit-data/ai/GAPS.md`.
