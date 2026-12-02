---
name: audit-report
description: Decide whether a finding is reportable and write the report a triager can verify without leaving the page — exposure (is it deployed / SDK-referenced), consent (is the only victim the signer), novelty (already reported, or declared intentional) checked BEFORE the write-up, then the vulnerable source verbatim, the bound that should have caught it, the sibling that does it right, the executed test and the numbers, impact as a formula, and the boundary. Use when producing report.json/report.md, when a claim needs to be checked against a program's payout rules, or while auditing to capture what the report will need. Not for deciding whether a bug is real; that is fp-check plus execution.
status: active
language: any
---

# Audit report — the report must carry its own evidence

A triager reads the report once. If the source, the failing bound, the executed
test and the numbers are not on the page, the report is a claim and gets triaged
as one. Evidence is necessary and **not sufficient**: a perfectly evidenced
report on a component nobody deploys, or whose only victim is the signer, closes
as `informational` or `out of scope`. Blocks 1–7 build the evidence; blocks 8–10
and the gate below decide whether the evidence is reportable at all.

## The ten blocks

1. **Vulnerable source, verbatim.** Not a description of it — the code, with a
   `// path:lines` comment above each snippet. Copied from the pinned tag, never
   retyped from memory. If the line does not survive a diff against the target,
   it does not go in.
2. **The bound that should have caught it.** The guard, the flag, the check, the
   caller that was supposed to constrain the value — quoted, with why it does not
   apply in this path. A reader must see the defence and see it miss.
3. **The sibling that does it right.** The neighbouring function in the same repo
   that validates, forwards or bounds the same value. One line of contrast does
   more than a paragraph of argument (e.g. an ERC-1155 proxy forwards `amount`
   while an ERC-721 proxy discards it). A difference is only a defect when the
   same doc/interface does **not** declare the difference intentional — check the
   comment above the function before writing the contrast.
4. **The executed test, at assertion level.** The test body that produces the
   numbers, plus the two assertions that are the harm. Full file is attached;
   the report shows the part a reader must check.
5. **Why the trigger is reachable — and by whom.** How an ordinary participant
   reaches the state without a self-inflicted misconfiguration; and where the
   repo itself invites it (a comment, a doc line, an example). The invitation is
   **not** a plus on its own: if the same doc also names the supported
   alternative (`NO_PARTIAL_FILLS`, `makingAmount == 1`), the doc is evidence of
   a configuration requirement, and block 9 turns it into a minus.
6. **Impact as a formula, not one example.** `loss = (n-1)/n` beats "we measured
   99%". Give the scaling, the measured points, and the bound (what caps the
   loss: `remainingMakingAmount`, one tokenId, gas).
7. **The boundary.** One paragraph stating what is *not* claimed: no third-party
   funds, no protocol TVL, no FoT assets, no mainnet tx. A negation in the
   boundary is what keeps a triager from reading more into the claim.
8. **Production exposure.** Name what actually runs: is the contract deployed,
   imported by the protocol's SDK/backend, or listed in the deployment table —
   or is it a helper that exists only if a user deploys it? Quote the deployment
   entry or the SDK import. A defect in a component with no deployment and no
   SDK reference is at most informational, and the report must say so instead of
   letting the triager say it (`component's non-production status`).
9. **Consent / self-harm test.** State who must misconfigure for the state to
   exist, and who is harmed. If the only party harmed is the party who signed
   the parameter or ran the call — maker writes `makingAmount > 1`, distributor
   restarts a farm mid-flight — the venue treats it as a configuration
   requirement, not a protocol bug, and closes it out of scope. Two consequences
   for the write-up: the actor is the *signer*, never "the protocol", and a
   documented alternative route counts against reportability.
10. **Prior-report gate.** Before writing, search the program's own submission
    history (the reporter's account), the vendor's audit list, and the repo docs
    for the same root cause **and** for a statement that the behaviour is
    intentional. A duplicate closes at zero even when the mechanism matches
    exactly ("only the original reporter receives the reward"), and a documented
    design decision is not a bug.

## Reportability gate (fail closed)

Run this before `report.json` is written, not after the triage answer:

| gate | fail condition | receipt (2026-11-12, both 1inch reports closed) |
|---|---|---|
| exposure | no deployment, no SDK import, no deployment-table entry | `RangeAmountCalculator` HIGH: *"resolved with a scoped reward tied to the component's non-production status — RangeAmountCalculator is not referenced by any 1inch SDK or deployment"* |
| consent | the only victim is the signer/operator | `ERC721Proxy` MEDIUM: *"maker-side configuration requirement rather than a protocol-level bug … the official usage example uses makingAmount = 1 … documented alternative is setting NO_PARTIAL_FILLS"* |
| novelty | same root cause already reported | `RangeAmountCalculator` HIGH: *"This maps to a previously-reported issue … Duplicate reports are not eligible for payout"* |

If any row fails, the finding is `analysed` in the ledger with the failing gate
named — not a submission. Filing anyway costs a triage cycle and teaches the
program that our reports are unvetted.

## Report-writer checklist (before delivery)

- `report_generator.py --lint-only` → `LINT OK: 0 errors, 0 warnings`.
- Code fences survive rendering: count fences in `report.md`, confirm
  `## Root Cause` carries the solidity block and `## Vulnerability Details` the
  test block. A fence that renders as prose means the text was escaped.
- Probe the rendered file for the exact strings a reader must find (the function
  signature, the `revert`, an assertion line, the formula). Missing probe = the
  paragraph did not land.
- One version set only: `report.json` + `poc.sol` + `output.txt` from the same
  run, `poc_commands` carrying `-vvvv`, `poc_output` holding the verbatim trace.
  Never mix a newer PoC with an older rendered report; record v1/v2 in
  `VERSIONS.md` when a submitted report is later extended.
- Attachments beside the report: `poc.sol`, `output.txt` (full `-vvvv`), and the
  short `-vv` view only inside the rendered `## Output` section.

## Audit-time capture (so the report writes itself)

While reading a function, keep a scratch file per site with six slots — the
report is assembled from it, not reconstructed later:

| slot | what to paste |
|---|---|
| `source` | the function body, verbatim, with `path:lines` |
| `bound` | every guard between the input and the effect, or `none` |
| `consumer` | the caller that uses the value and the check it skips |
| `sibling` | the function next door that handles the same value correctly |
| `numbers` | the arithmetic of one concrete case, integer-exact |
| `control` | the configuration or fixed code where the harm vanishes |

If a slot cannot be filled, the site is `analysed` at best — never a finding.
A claim without `consumer` is a reading; without `control` it is untested.

## Shapes that earn a band

- **Wrong amount computed** — show the formula, the rounding direction, the
  integer-exact over- or under-payment, and the contract's own curve (what it
  says the fill is worth) next to what it charged. Only counts when the
  component is deployed and the payer is not the signer (blocks 8–9).
- **Wrong asset moved** — show the field the maker signs, the field the callee
  receives, and the flag whose absence is the only bound. If the doc names that
  flag as the supported route, it is a configuration requirement.
- **Wrong actor paid** — show the balance deltas of both sides, not just the
  line that transfers.
- **Guard that never fires** — show the branch, the input that makes the branch
  unreachable, and the second bound that was supposed to compensate.

## Do not

- Do not paste code you have not diffed against the target.
- Do not quote a test assertion you have not executed.
- Do not let a screenshot, a market figure or a doc sentence stand where a
  number belongs.
- Do not inflate severity to make the write-up look complete; the boundary
  paragraph is the honest part that survives review.

## Receipts

- HIGH, `RangeAmountCalculator` over-receipt: source at `:95-103` + the consumer
  clamp at `OrderMixin.sol:315-322` that never fires in-regime + fixed-code
  control + repeat-fill cumulative loss. **Closed 2026-11-12 as a duplicate of an
  earlier report, with the component's non-production status as a second reason.**
  The evidence was sound; the exposure and novelty gates were not run.
- MEDIUM, ERC-721 proxy: proxy body with `uint256 /* amount */` + the ERC-1155
  sibling forwarding it + the `allowPartialFills` bound + the executed test that
  delivers the whole tokenId for `1e6` of a `100e6` price. **Closed 2026-11-12 as
  out of scope: maker-side configuration requirement, documented alternative
  `NO_PARTIAL_FILLS`.** Blocks 8–10 exist because of these two closures.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause. Deleting that sentence is a defect.
