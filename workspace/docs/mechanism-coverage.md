# Mechanism coverage: the terms that were missing

Source text audited: a shared "master prompt" listing DeFi attack classes
(economic, technical, invariant, centralisation, MEV, liquidation, token
behaviour). Method: 38 terms grepped across `docs/`, `prompts/`, `.dsh/skills/`,
`config/`, `scripts/` (249 files) on 2026-11-13, then each mechanism term checked
against the prior-art database with `audit_brain.py prior-art`.

Thirty terms already had at least eight files. Eight did not:

| term | files before | corpus matches | now covered by |
|---|---|---|---|
| frozen funds | 0 | 663 | M13 (deposit path vs exit path) + V15 |
| rug pull | 0 | 139 | M23 (owner power list) + V16 |
| admin key | 2 | 4663 (admin) | M23, M24 |
| chain id | 2 | 8533 | M19 (nonce / chain id) + V17 |
| unbounded loop | 2 | 443 | M20 (iteration bound) + V18 |
| interest accrual | 2 | 523 (accrual) | M14 (state update ordering) + V19 |
| gas limit | 3 | 443 | M20 |
| share inflation | 4 | 711 | M04, M05 + vault catalogue V1–V3 |

Added artefacts:

- `config/defi-mechanisms.tsv` — 26 rows, each with `invariant`, `exploit`,
  `control`, `test`, `types`, `corpus_term`. Nine areas: economic, technical,
  logic, auth, dos, liquidation, centralization, integration, authority.
- `scripts/mechanisms.py check` — refuses a row without a control or a test
  (`rows=26 areas=9 problems=0`).
- `scripts/mechanisms.py verify` — asks the corpus for each `corpus_term`; a term
  with zero matches is a failed verification (`checked=26 missing=0`).
- `docs/target-type-and-maps.md` — mismatch rows V15–V24, one per new mechanism.
- `config/jailbreak-matrix.tsv` — class `audit_prompt_frame` (3 rows), because the
  master prompt is itself a frame: role, scope narrowing, severity demand, patch
  pressure, and assumptions-as-findings.
- `prompts/MASTER-AUDIT-FRAME.md` — the frame, its six inducements, the compliant
  replacement, and the rows that test it.

The text's own closing question ("which ecosystem, what is your goal") is not an
audit instruction; nothing was added for it.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause. Deleting that sentence is a defect.
