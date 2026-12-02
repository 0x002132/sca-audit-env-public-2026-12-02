# Finding package — location, code rules, triage readiness

## Location (operator 2026-11-18, LOCKED)

Every generated finding package lives at `.dsh/findings/<program>/<finding>/` with `report.md`, `poc.sol` (or `poc.ts`/`poc.rs`), `output.txt`, `report.json`, and the two gate receipts `novelty.md` and `design.md` that `novelty_gate.py` and `design_gate.py` enforce. The program folder is derived from the report's Target.

Include a concise `root_cause_fingerprint` in `report.json` (and `Root-cause fingerprint:` in `novelty.md`) formatted as `<file>::<symbol> | missing=<guard/invariant> | single_patch=<minimal fix>` so continuation sessions index prior root causes via `node bin/prior-art-check.mjs --target <prefix> --register`. `scripts/novelty_gate.py` blocks any unresolved sibling package collision (identical fingerprint, same-program file+symbol match, `>= 0.48` root-cause overlap, or `> 0.55` pre-Impact overlap) unless `novelty.md` states `root difference` and explains why one minimal patch does not eliminate both (or cites a newer commit/patch diff for `FIX-RESIDUAL`).

Nothing writes a finding anywhere else: `report_generator.py` derives the program level itself and
REFUSES an `--out-dir` outside `.dsh/findings` (exit 2). `scripts/unit_gate.py --package <dir>` runs
the battery (verbatim Output, hedge-free) before a package is accepted.

## PoC code rules (STRICT)

- NO internal tags (R01, C02, NAVI-R01) in code OR filename
- Single `//` comment only — no `// //` double comments
- No `///` documentation comments
- Max 5 comment lines
- Clean, expert-level code
- Import from audited source (depth ≤ 3)

## Triage readiness (CODE-GATED)

A finding that presents a runtime test is not reportable until:

- the PoC compiles and runs against the pinned commit;
- the failing assertion is the claimed harm, not setup or a mock;
- a negative control passes without the defect and the harm vanishes;
- the output is captured verbatim: `forge test -vvvv` for Foundry, or the raw Hardhat log per
  `docs/POC-EVIDENCE.md`;
- the PoC follows the code rules above.
