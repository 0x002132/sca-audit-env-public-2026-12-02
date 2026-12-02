---
name: unit-row-contract
description: 'Use when writing coverage rows for a hunt unit (any language, any area) or dispatching a unit: the eval.py row contract and the unit workflow that keeps the ledger honest. Triggers: row contract, COVERAGE row, lane-rows, eval.py --rows, unit dispatch, pre attempt verdict, guard file:line.'
language: any
area: any
status: draft
sources: ["audits/1inch-20261117/NEXT.md (U33/U34/Q8/U35 row repairs)", "scripts/eval.py (the gate of record)"]
---

# The row contract and unit workflow every hunt arm must write to

One sentence: a verdict is only as good as the row that carries it, and eval.py --rows is the
gate that decides whether the row exists at all.

## When this fires

- Before writing any row to lane-rows-*.tsv or COVERAGE.tsv: scripts/eval.py --rows is the gate
  of record and its contract is exact (scripts/eval.py:100-150).
- When registering a unit: scripts/lead_state.py add and the arm dispatch must happen in the same
  action (receipt: U36 sat in .state/UNITS.tsv with no arm from 2026-11-18 03:30 to 04:40).
- When closing a unit: only that unit's own row may flip to done (receipt: U42's row was flipped
  to done by a sibling close while its arm was still running, 2026-11-18 04:33).

## Mechanism

- The contract, verbatim from the gate: a refuted row needs `attempt=` + `defeat=<file:line>` in
  claim=, and the `pre` word-set must EQUAL the `attempt` word-set (scripts/eval.py:118-124);
  an analysed row needs `actor= path= guard= why=` with guard=<file:line> (scripts/eval.py:125-127);
  a converted row needs victim+victim_delta, evidence carrying a count >= 3, `[PASS]` and `log=`
  in claim=, a file:line, and mechanism=M<n> from config/defi-mechanisms.tsv (scripts/eval.py:128-150).
- `surface` must be exactly one source file:line (scripts/eval.py:104) - a multi-path narrative
  fails even when every path is real (receipt: Q8-02's surface listed six trees and was refused).
- The four failure shapes this run actually produced: (a) values shifted one column left of the
  headers so verdict landed in evidence (lane-rows-u33.tsv, 5 rows), (b) pre="none" with narrative
  in attempt (lane-rows-u34.tsv, 14 rows), (c) `gate=` written where the gate wants `guard=`
  (lane-rows-q8.tsv, 4 rows), (d) pre and attempt written as different texts (lane-rows-u35.tsv,
  10 rows). Every one was repaired by moving text the row already carried - no analysis was lost.

## Procedure

- Write the row, then run `python3 scripts/eval.py --rows <lane file>` and show exit 0 BEFORE
  handing the unit back. A row file that fails the gate is unfinished work, not a finding.
- For refuted rows write `pre` and `attempt` as the SAME semicolon-separated condition list - the
  cell executed IS the cell measured (the passing shape is lane-rows-u30.tsv row U30-01).
- Keep the verdict word in the verdict column. Sanity-check one row end-to-end after writing:
  if verdict is empty and evidence holds a verdict word, the columns shifted.
- Dispatch discipline: `lead_state.py add --id <U>` and the arm spawn in the same turn; verify
  with `list_agents` that every active unit has a running arm; a unit row flips to done only from
  its own arm's close.

## Detection in a new repo

- Run `python3 scripts/eval.py --rows <the run's row file>` on every lane file before the close;
  the failure classes above are all mechanical and all caught by that one command.
- Run `python3 scripts/lead_state.py check --min 3` and cross-check with `list_agents`: a ledger
  that says active with no arm is an idle hunt wearing a unit's name.

## Proof

- The gate refuses the broken shapes: `python3 scripts/eval.py --rows audits/1inch-20261117/lane-rows-u34.tsv`
  exited 1 with "attempt holds [...] which is not in pre" and "refuted at coverage 0.00" before the
  repair, exit 0 after (receipts in audits/1inch-20261117/NEXT.md, 2026-11-18 entries).
- The mechanism registry read is part of the contract: scripts/eval.py known_mechanisms() silently
  returned an empty set until its workspace-root resolution was fixed (root fix 2026-11-18); a
  converted row then validates its mechanism id against config/defi-mechanisms.tsv.

## Refusals

- Refused: a row handed back without an eval.py --rows exit code in the same message as the claim
  that the rows are valid.
- Refused: registering a unit without dispatching its arm in the same turn, and flipping another
  unit's row to done.
- Refused: inventing row content to satisfy the shape - the repair contract is MOVE the text the
  row already carries into the columns the gate reads.

## Sources

- scripts/eval.py:100-150 (the contract), scripts/lead_state.py (the ledger),
  audits/1inch-20261117/NEXT.md (the repair receipts), .state/UNITS.tsv (the workflow state).

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause.
