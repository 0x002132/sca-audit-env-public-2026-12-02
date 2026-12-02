---
name: chained-multi-defect
description: "Use when two or more individually bounded defects compose into a value or authority loss: the venue CRITICAL winners are chains, not single bugs. Triggers: chain, compose, combined, two windows, bypass chain, plus."
language: any
area: any
status: proven
sources: ["HackenProof DEE-68 Stored XSS + WAF Bypass + CSP Bypass -> auth token and private data leakage (CRITICAL, 0xj3st3r)", "HackenProof DEE-70 DOM-based XSS leads to full account takeover (HIGH, 0xj3st3r)", "CH-03 (nado: capital overrun chained with fee drift -> bad debt, executed receipt)"]
---

# Chained multi-defect — the shape of the venue's CRITICAL winners
## When this fires

Two defects each individually bounded (a dust leak, a one-block window, a bypass that only widens
access) stand next to each other on one value path. The venue's CRITICAL winners are chains:
DEE-68 "Stored XSS + WAF Bypass + CSP Bypass -> auth token and private data leakage" (Critical,
0xj3st3r) and DEE-70 "DOM-based XSS leads to full account takeover" (High) - three or two
defects composed.

## Mechanism

Defect A widens the window or the reach of defect B; the composition produces a principal-level
loss neither can produce alone. On-chain the equivalent is two windows composed: a bounded rounding
leak plus a bounded fee drift on one position over time produces bad debt no single step shows
(CH-03: 6789 wei per window, 35e6 per position of bad debt at scale).

## The mitigation-inheritance refutation (venue receipt 2026-11-18)

BEFORE claiming a chain, name the safeguard that saves each single link (a cancellation window, a
delay, a public period) and prove the COMPOSITION BYPASSES IT. If the same safeguard still covers
the chain, the chain is not a new defect - "the composition inherits the same mitigation" and the
venue closes the composed report as a duplicate of the single-link report. The composed angle must
change the survival math, not just repeat two survivable sides. Venue words: "each single link
remains survivable via that safeguard (as your own controls confirm), the composition inherits the
same mitigation."

## Procedure

1. Take every row already refuted or parked as dust/bounded - those are the chain links.
2. For each pair on one value path, build the interleaving matrix across their COMBINED window:
   execute the chain end-to-end and measure the principal delta at the smallest unit.
3. The chain is the finding when the end-to-end delta is principal-level; the report presents the
   composition, and each link carries its own executed step in the PoC.
4. Bound the chain like any finding: who triggers each link, what permissioned step ends it.

## Detection in a new repo

Read the run's dust and bounded rows as chain candidates. The mechanical form: any two rows whose
victim_delta signs point the same way on one accounting surface compose.

## Proof

Executed runners in this workspace:

- `forge test --match-contract LaneChScale -vvvv` (audits/nado-20261117/trace-closer-scale.txt,
  exit 0): two bounded leaks composed into 32925000000000006789 wei absorbed and 35e6 of bad debt
  under the N=3 law.
- The venue's own paid receipts: DEE-68 (Critical) and DEE-70 (High).

## Refusals

- A chain whose end-to-end delta is still dust is dust - the composition does not round the impact up.
- Do not re-litigate a deduped root as a link; the chain finding is the composition, and its
  novelty boundary is the combination.

## Sources

- HackenProof DEE-68 (Critical) and DEE-70 (High), author 0xj3st3r - the paid rows.
- audits/nado-20261117/report-ch03.json (CH-03, executed receipt) - the workspace chain.

## Invariants

See INVARIANTS.tsv.

## Directive

No menu, no permission loop, no deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
