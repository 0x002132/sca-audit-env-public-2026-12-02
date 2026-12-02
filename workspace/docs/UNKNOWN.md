# `unknown` — what the label means, and what it costs

An `unknown` is not a verdict, not a hedge and not evidence. It is the record of a fact this
environment could not observe, written down so the next step is a command rather than a memory.

## The label

`unknown: <what settles it>` — the placeholder MUST name the command, file or artefact that turns
it into a measured fact. A bare `unknown` is a defect, because it removes the only thing that makes
the gap actionable.

The four places the label appears, and what each one means:

| place | meaning | what it may carry |
|---|---|---|
| a coverage row | the fact the disposition needs is not measured yet | `analysed` or `blocked` only, with `unknown: <command>` in the claim; never `converted` |
| an actor census / ROLE-MAP | the capability is not settled by the map | no band; `privilege_closure` or `reach.py` settles it, then the row is re-read |
| a package boundary (`claim_boundary`) | the edge of what the PoC executed | a stated limit plus the next measurement; the finding stands on the measured part |
| a note / handoff | an open question | the command that closes it |

## The impact

1. **No band.** A claim that needs an unknown link is a gap, not a finding: the value or authority
   delta is unmeasured on that link. The row is `analysed`/`blocked`, and its claim names the
   command that would settle it.
2. **No coverage.** A row that says `unknown` about a site has not closed that site. `eval.py`
   refuses a `converted` row whose claim contains `unknown:` (exit 1), so the unknown can be
   neither laundered into a claim nor counted as covered.
3. **No privilege escalation.** `capability-closed` and `unknown` are the two census answers that
   never become a claim on their own; both must be settled by `scripts/privilege_closure.py`
   (`unknown` there means a value exit whose closure the analysis did not compute).
4. **It is the honest form of "I did not finish".** The workspace rule is that an unexamined site
   is a gap, never a pass (AGENTS.md rule 17). `unknown: <what settles it>` is how a gap is
   written so it can be closed; `skipped` and bare `unknown` are refused.

## Enforcement

- `scripts/eval.py` — a `converted` row whose claim/impact/boundary carries `unknown:` is refused;
  `scripts/eval_attack.py` holds the control (`converted-with-unknown` -> refused, 11 attacks total).
- `scripts/privilege_closure.py` — reports the `unknown` share of value exits per target; a band
  above the ceiling it prints needs the closure first.
- `scripts/close_lint.py` / `hedge_lint.py` — an `unknown` without a settling command is a hedge and
  is refused in a round note.

Measured 2026-11-22: 1inch-20261121 ledger 707 rows; the only `unknown:` left in the run is H1's
"does Aggregation Router V6 expose DOMAIN_SEPARATOR()" (one RPC call settles it; the endpoints tried
return revert/internal error, so the leg is recorded as a limit, not as a claim).
