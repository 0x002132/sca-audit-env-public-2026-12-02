---
name: hunt-interaction-timing
description: "Hunt findings that per-bounds probes cannot see — value or authority that moves in the WINDOW between two steps of another actor's flow, or in the disagreement between two components about when state becomes final. Use when a round has exhausted single-function probes and found only fail-closed guards; when the question is where a critical/high hides; when two modules share one state. Triggers: interaction timing, window, interleaving, ordering, stale, between, two components one state."
status: proven
area: any
language: any
sources: "audits/ember-20261117/report.json (T-18), audits/nado-20261117/report.json (T-15)"
---

# Hunt the interaction timing

## When this fires

A per-bounds probe asks "does this function check its inputs?" and every function says yes.
The two valid findings this workspace produced came from neither function being wrong: they
came from the GAP BETWEEN TWO STEPS. T-18: a deposit lands between the moment a rate becomes
stale and the moment it is rewritten. T-15: a nonce-consuming transfer lands between the fast
payout and the settlement that would reimburse it. Both are invisible to a bounds probe and
both transfer value from an actor who signs nothing.

## Mechanism

1. **The observation-write window.** One actor reads state, plans, and writes later (a rate
   correction, a price update, a settlement batch). Anyone who acts INSIDE that window is
   priced by the old value and settled by the new one. Probe: list every write that a
   privileged actor performs late, and ask what an unprivileged actor can do in between.
2. **The reservation gap.** One flow pays first and is made whole later (the fast withdrawal).
   The second step needs a resource (a nonce, an id, a slot) that ANY of the payer's own
   ordinary actions can consume. Probe: name every resource the second step needs, and who
   else can spend it.
3. **Two components, one state.** Two modules both claim authority over one value and
   disagree about when it is final (a table vs a table, a cache vs storage, a digest vs a
   decoder). Probe: diff the two definitions and find the state where they disagree — then
   execute that state.

## Procedure

- Build the interleaving matrix before reading more code: two flows, their steps, and every
  legal ordering (`scripts/interaction_matrix.py` prints the matrix). A row where one order
  transfers value and the reverse order does not is the finding-shaped cell — that is exactly
  the T-18 control (correction before deposit: zero delta).
- The critical-path filter decides whether the cell is worth execution: only four shapes can
  be critical (steal, permanent lock, bad debt, protection loss). A cell that cannot reach
  one of the four is a row, not a hunt.
- Prove the cell with the honest trigger: the privileged actor does its routine job and the
  harm still lands on an actor who signs nothing. The control reverses one ordering.

## Detection in a new repo

Same three probes everywhere: name the late write and the window in front of it; name the resource a second step needs and who can spend it; diff two definitions of one state and execute the disagreement. The matrix prints the cells; the reversal is the control.

## Proof

One matrix cell at -vvvv with the reversed ordering as the control. The trace must show the value
moving in the window ordering and stopping in the reversed one — an argument without the pair is
a draft. Executed runners for both shapes:

- `forge test --match-contract JitLaw -vvvv` (targets/ember/test/solo-20261117-2/JitLaw.t.sol, 15/15
  pass, trace audits/ember-20261117/trace-lane-ember-2.txt): the window cell (correction after the
  deposit) pays the depositor 1000e21 wei from the holder, and the reversed cell (correction before
  the deposit) pays 0 — the matrix rows 5 and 1 executed both ways.
- `forge test --match-contract LaneNado2 -vvvv` (targets/nado-contracts/test/solo-20261117-2/LaneNado2.t.sol,
  3/3 pass, trace audits/nado-20261117/trace-lane-nado-2.txt): the reservation-gap cell (nonce move
  between payout and settlement) leaves the pool 35e6 short, and the unspent-nonce control reimburses.

## Refusals (measured, do not re-chase)

- A window that only exists because a privileged actor attacks its own users is centralization,
  not a permissionless delta (the sequencer-gated digest gaps are this).
- A disagreement where every divergent branch reverts before value moves is fail-closed,
  not a finding (the opcode tables are this).
- A gap whose only victim is the actor who created the state is a configuration requirement
  (the venue closes these Out of scope).

## Sources

- audits/ember-20261117/report.json (T-18, the observation-write window)
- audits/nado-20261117/report.json (T-15, the reservation gap)
- scripts/interaction_matrix.py (the matrix)

## Invariants

See INVARIANTS.tsv: every hunt names the asset, the actor who signs nothing, and the ordering
whose reversal removes the harm.


## Before any probe: model where harm can even exist (2026-11-17, empty-pass lesson)

A first pass that returns nothing is data about the DIRECTION, not the code. Three checks
before probing again:

1. **Map the architecture's harm-routing.** A shared-accounting surface (pool, vault,
   accumulator) has third-party victims by construction; a maker-signed surface (order
   settlement, escrow per maker) routes every harm to a signer by construction. On the second
   kind, a consent-gate pile-up is predictable before probing - the hunt must then target
   where the architecture breaks its own signer-routing (a shared fee or surplus pool, a
   resolver inventory, a cross-order state) instead of re-proving the routing.
2. **Model the money flows first.** Who earns, who pays, and where two flows share state.
   The probes are then placed on the flow crossings, not on the function boundaries.
3. **Study what this venue has PAID as critical**, not only what it rejected. The rejection
   patterns prevent wasted submissions; the paid history is the target model of a finding.
   Without it, sharpness measures the hunter's own definition.

The unmodeled actor after a clean sweep is the one behind the inputs: the price/oracle feed
(DIAG-03) and the fee/surplus flows are the standard residue on a settlement surface.

## The paid-finding model (corpus study, 2026-11-17)

The high-impact rows in the settlement/dex corpus are three shapes, none of them a wrong
require: (1) fee-incidence crossings - "seller pays buyer's trade fee" (who bears a fee vs
whose order priced it); (2) boundary-time checkpoints - a settled state rewritten at its own
edge; (3) flow crossings - deposit-withdraw immediately draining a shared fee pool. Hunt the
money's path across components and time, then place the probe where two flows share one pot.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.

## The venue's OWN paid findings (HackenProof leaderboard harvest, 2026-11-17)

Harvested from the public report pages of the top-ranked hackers (0xj3st3r, maketer, kodyvim
among them) via the disclosed-report index. What the venue actually PAYS, by shape:

1. **Accounting corruption through deletion/reset flows** (HIGH, maketer): "Liquidity Accounting
   Vulnerability: any user quota deletion leads to ..."; "enterLiquidity() accounting corruption:
   user fund loss + LP reward ..." — the class to hunt: a deletion, reset or removal path that
   leaves the accounting summing a state that no longer exists.
2. **First-depositor / ERC-4626 inflation** (HIGH, maketer): "cUSDO ERC4626 First Depositor
   Inflation Attack: griefing vector ..." — the share-price ownership class; hunt it on every
   share-priced surface before any other class.
3. **Redemption slippage against price/fee movement** (MEDIUM, maketer): "Redemption Slippage:
   no protection against price/fee changes" — the quote-vs-execution window on the fee axis.
4. **Oracle price validation gaps** (MEDIUM, kodyvim): "Incorrect oracle price validation would
   result in protocol ingesti[ng] ..." — the price-input actor (DIAG-03) is a PAID class here.
5. **Chained multi-stage** (CRITICAL, 0xj3st3r): "Stored XSS + WAF Bypass + CSP Bypass -> auth
   token and private data leakage" — the critical winner was a CHAIN of three defects, not one
   bug; on smart contracts the equivalent chain is two windows composed (T-18/CH-03's shape).
6. **Duplicate entries from state reset** (LOW, zcai): duplicate array entries after a quota
   reset — the collection class.

Hunt-order rule from the paid corpus: accounting corruption via delete/reset paths and
first-depositor inflation are the two HIGH shapes; price/oracle inputs and quote-execution
windows are the MEDIUM shapes that compound into HIGH when chained. Check these FIRST.
