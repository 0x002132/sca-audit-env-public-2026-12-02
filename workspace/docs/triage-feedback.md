# Triage feedback is knowledge, not a repair

A triage email is the highest-value evidence this workspace receives: the project
team states the mechanism, the permissioned step, and the design intent. That is
knowledge about a **mechanism**, not a note about one finding. This document is the
loop that turns a rejection into a rule that binds every later target.

## The failure this replaces

The first reaction to the rejection was to patch the finding. That is the wrong
artifact. The finding is disposable; deleting it is correct and expected. If the
lesson lives in the finding, deleting the finding deletes the lesson.

The lesson must therefore be anchored to a mechanism id in
`config/defi-mechanisms.tsv`, and the rule text must not name the target, the file,
the run or the finding id. A rule that cannot survive `rm -rf findings/<name>/` was
never a rule.

## The loop

1. **Receive.** Paste the triage text into a note. Do not summarise it away; the
   team's sentence about the generic type argument is the load-bearing part.
2. **Name the mechanism.** Pick or create the row in `config/defi-mechanisms.tsv`
   (`id, area, mechanism, invariant, exploit, control, test, types, corpus_term`).
   If no row fits, adding a row is the work.
3. **Record the rule.**
   `python3 scripts/triage_ingest.py add --program <p> --decision <d> --mechanism M<n>
   --rule "<target-independent rule>" --source "<file:line or quoted sentence>"`.
   The tool refuses an unknown mechanism, a rule under 60 characters, a rule that
   names the target or a finding id, and a missing source.
4. **Bind the gates.** A mechanism that can be stated must be checkable:
   `mechanism=M<n>` is now required on every converted coverage row
   (`audits/<run>/eval.py`) and on every `report.json`
   (`scripts/report_generator.py` `lint_report`). A claim that cannot name its
   mechanism is a claim about nothing.
5. **Delete the finding if it is wrong.** The row becomes `refuted` with
   `defeat=<file:line>`; the report folder is removed; the lesson stays.
6. **Verify.** `scripts/triage_ingest.py check` must pass, and the rule must remain
   after the finding folder is gone.

## Why the Cetus report was wrong (the mechanism, stated generally)

A revert proves a precondition, not a lock. `finalize_exit` asserting an empty
reward bag says "convert the reward first", not "the principal can never leave".
The claim was made about a generic helper (`take_harvest_asset_by_amount<CoinType,
T>`, `flash_loan_all`, `flash_loan_v2`) after reading its call sites instead of its
signature: the call site used the vault's two coins, the signature accepts any coin.
The instantiated recovery (`flash_loan_all<RewardCoin, PoolCoin>` then
`repay_flash_loan`, then `finalize_exit`, then `exit_vault`) returns exit 0, so the
harm does not survive a documented permissioned step.

Stated as a rule that binds any target: *before claiming a state cannot be emptied,
enumerate every function that can empty it with the claim's own type argument
instantiated (`removers=`), then run the documented next step once (`recovery=`);
if it succeeds, the row is `refuted` or `analysed`, never `converted`.*

## Artefacts

| artefact | role |
|---|---|
| `config/defi-mechanisms.tsv` | the mechanism catalogue; `M27 precondition-vs-lock` |
| `config/triage-lessons.tsv` | one row per triage event: programme, decision, mechanism, rule, source |
| `scripts/triage_ingest.py` | `add` / `list` / `check`; refuses a target-bound rule |
| `audits/<run>/eval.py` | refuses a converted row without `mechanism=M<n>` |
| `scripts/report_generator.py` | refuses a report without a known `mechanism` |
| `AGENTS.md` rule 23, rule 24 | precondition is not a finding; the mechanism is named |

## Limit

The loop captures what a team chose to tell us. A rejection with no mechanism
sentence produces a rule with a weak source, and that is recorded as weak: the
`--source` field is quoted, not paraphrased, so a later reader can tell the
difference between "the team said the helper is generic" and "we assumed it".
