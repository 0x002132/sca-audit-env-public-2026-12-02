# Report granularity: merge or split — the fix test (policy, 2026-11-17)

Question this answers: two findings with the same root cause, slightly different roots, or a
composition (follow-on impact) — one report or two?

## The decision rule: the FIX test, not the symptom

**One patch line, one report. Two patch lines, two reports.** The venue pays per root cause
(config/venue-rejections.tsv VR-09: "duplicate reports are not eligible for payout; only the
original reporter receives the reward"). The root cause is identified by the fix that removes
it, not by the surface it appears on or the symptom it produces.

## Decision table

| Situation | Decision | Reason |
|---|---|---|
| Same root, same fix, several instances (e.g. same missing constraint in two entries) | ONE report; list every instance in it | one patch fixes all; two reports = VR-09 duplicate of the weaker one |
| Same root, but the COMPOSITION of the instances moves the impact CLASS (each link survivable alone, confiscation together) | ONE report = the chain; the single-link reports become evidence inside it and a link-level fallback on file | the chain is the finding (skill `chained-multi-defect`); its novelty boundary is the combination |
| Slightly different roots that ONE fix removes (same patch line closes both) | ONE report; the variants are instances | the fix test: one patch |
| Different roots, different fix lines (arithmetic vs authorization vs accrual logic) | TWO reports | independent patches, independent bounties |
| Follow-on impact where defect B only exists because defect A left state behind, and fixing A removes B | ONE report, A as root, B as the consequence chain | one patch |
| Follow-on impact where both defects need their own patch | TWO reports, cross-referenced | two patches |

## Submission order when roots overlap

1. The chain / highest band carrying the root first (it covers every instance and the composition).
2. Independent roots in any order.
3. Single-link report stays on file as the fallback if the venue requests a per-instance split.

## Receipt from this run (audits/1inch-20261117/ROOT-MAP.md)

- Reports 1 and 2 share root A (rescue entries bind no mint). Same fix: one constraint line on
  two account structs. Decision: ONE submission = report 2 (chain, CRITICAL, carries both
  entries); report 1 held as the single-link fallback.
- Reports 3 and 4 are roots B and C — fix lines are independent (a range check vs a retroactive
  enrollment). Decision: TWO submissions.
