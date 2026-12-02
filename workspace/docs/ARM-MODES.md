# Arm modes — the instrument, not a label

An arm is not "another auditor on another file". An arm is **one epistemic instrument applied to a surface**. Two arms in the same mode produce the same negatives from the same reasoning, and a run of six execution arms is one arm run six times — measured on `audits/cetus-bounty-20261123`: six arms, 60 rows, one instrument (build a scenario, run it, compare numbers), zero claims. The code may well have been clean, but that run cannot tell the difference between "clean" and "looked at the same way six times".

`team_register` therefore takes `mode=` and **refuses a second live arm in a mode that is already held**, and refuses a mode name it does not know. The refusal text names the alternatives, so the fix is a different instrument, never a relabelled one.

## The seven instruments

| mode | the question it can answer | the artefact it must produce | what it is blind to |
|---|---|---|---|
| `execution` | does this path do what it claims when I run it? | harness + verbatim log with the compared numbers | anything the fixture does not construct, and every window across transactions |
| `differential` | do two implementations of one computation disagree? | field/value table: same input, two outputs, the exact first divergence | a defect present identically in both sides (a shared assumption) |
| `invariant` | does a property hold for the whole domain, not one example? | property list + either an exhaustive bound or a counterexample | properties nobody stated; it proves what you asked, not what you missed |
| `window` | does value move between two steps of another actor's flow? | two-actor timeline, state rebuilt between steps, entitlement/backing table per step | ordering the production path cannot produce (a constructed ordering pays nothing) |
| `history` | what did a fix leave open, and where is the same shape unfixed? | patch table: commit, kind of fix, state touched, sibling writers not patched | defects with no history and no upstream sibling |
| `capability` | who can actually reach this writer, and what band does that allow? | capability closure per value exit: owner/role/cap, grant path, band ceiling | value that moves without a reachable writer (data/derivation defects) |
| `quote` | where does the smallest unit of the math favour one side? | differential pair at the smallest unit (wei/base unit), with the direction named | anything larger than arithmetic: ordering, authority, cross-component state |

## Composition rules

1. **A run with three or more arms carries at least two instruments.** The three-band goal (critical-extreme, hidden critical, hidden high) cannot be reached by execution alone: the window class is invisible to it by construction.
2. **A mode owns its artefact, not its files.** Two arms may read the same file in different modes; the file-ownership refusal exists to stop duplicate rows, and the mode refusal exists to stop duplicate reasoning. Both are enforced by `team_register`.
3. **The Lead does not hunt in an arm's mode.** The Lead's own rows are the instrument nobody else is using, so the run's coverage is a set of instruments rather than a set of files.
4. **A mode that produced nothing says what it could not construct.** A `window` arm with no finding records the ordering it could not build; an `invariant` arm records the property it could not state. That record is the next unit, not a closed door.
5. **The mode is the question, not a ban on executing.** Every mode may and should run a focused harness once it has a candidate: `differential` builds the two paths and prints both numbers, `window` rebuilds the state between the two steps, `capability` executes the grant path. A row reaches `evidence=3` only when something ran with a compared pair in its log, so a non-`execution` arm that stops at reading writes `analysed` rows with `band_ceiling=` and names the execution it did not perform (measured 2026-11-26 on `audits/v4lend-live-20261126`: the differential lane closed nine rows at `evidence=2` because its brief forbade a harness, so the strongest row, `src/vault/LiquidationEscrow.sol:23`, kept `band_ceiling=high-hidden` although the vault's own `test/utils/` already shipped the fee-on-transfer double it needed). "My mode does not execute" is a brief defect, never a property of the instrument.

## Why this is a plugin rule and not a paragraph

A paragraph is advisory. `team_register` refusing `exit=2` on a duplicate mode is the mechanism: measured controls on `audits/mode-probe` — the same mode twice → `REFUSED exit=2` naming the holder and the alternatives; a different mode → accepted with `live_modes=execution,window` printed; an unknown mode name → `REFUSED exit=2` listing the seven. The refusal survives the session because it reads `TEAM/ARMS.jsonl`, not memory.

## What the seven replace

The default arm brief was one template: map → fixture → scenario → row → gate. That template is the `execution` mode with paperwork. It is the right instrument for "does this function do what it says", and it is the wrong instrument for every claim that pays: the window between two steps, the divergence between two components, the assumption nobody wrote down, and the residue a fix left behind. Those are the modes a run must staff on purpose.
