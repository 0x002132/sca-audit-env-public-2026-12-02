---
name: housekeeping-exit-missing-bounds
description: "Use on any maintenance path (rescue, sweep, recover, drain, claim-extras, cleanup, refund) that can move tokens: check it against the bounds every principal-moving sibling carries. The housekeeping exit is where the bounds are forgotten because 'it only moves stray tokens'. Triggers: rescue, sweep, recover, drain, cleanup, refund, stray, leftover, housekeeping, emergency."
language: any
area: any
status: proven
sources: ["the escrow rescue finding (rescue_funds_for_escrow: the ONE exit carrying neither the mint binding every sibling has nor a gate; executed harm+control 2/2, severity_guard HIGH-ALLOW)", "corpus 20967 Concurrent Oracle Fulfillments Overwrite (maintenance-path accounting class)", "corpus M-10 Drained oracle fees from market by depositing and withdrawing immediately (housekeeping drain shape)"]
---

# The housekeeping exit missing its siblings' bounds — rescue/sweep/recover paths that move principal

## When this fires

A contract has a housekeeping path: rescue_funds, sweep, recover, drainLeftover, refund, cleanup.
Its stated purpose is to move STRAY tokens - value the contract does not account for. Because of
that purpose, it is written without the bounds the principal-moving entries carry. If the path can
also address the principal's own token account, the housekeeping path becomes a principal exit
with no bounds at all.

## Mechanism

The finding this skill is drawn from: `rescue_funds_for_escrow` in 1inch solana-crosschain-protocol
takes a caller-chosen `mint` and derives the escrow ATA FROM that mint - so naming the escrow's own
token addresses the principal account. Every other principal exit carries
`constraint = mint.key() == escrow.token` (withdraw, public_withdraw, cancel_escrow,
public_cancel_escrow); the rescue entry carries NEITHER the mint exclusion NOR a fresh gate. The
gate map (executed trace): create_escrow requires the taker's whitelist PDA, the rescue call itself
requires only the taker signature the PDA seeds bind. Result: after RESCUE_DELAY (691200s) the
taker calls ONE function with the escrow's mint and rescue_amount = full balance, and 100% of the
maker's escrowed principal moves out with no secret and no destination-side payment.

## Duplication and design-basis receipts (2026-11-18, the rescue family)

The unbound-mint rescue family (rescue reads the mint from the caller and never excludes the
escrow's own token) is FILED - 1inchSC-192 (Noahdhunter01) covers rescue_funds_for_order and the
escrow sibling; a fresh report on that root is a duplicate and pays zero. The family was ALSO
assessed Informative on a documented audit assumption: RESCUE_DELAY significantly larger than the
cancellation deltas, and the public cancellation periods before the rescue delay are the intended
safeguard. Two rules: (1) check the program's filed-report history before writing a rescue-family
claim; (2) read the vendor audit's stated assumptions - a behaviour a documented audit assumption
covers is a design basis, and the claim must show the assumption FAILS (delay reachable shorter
than the deltas) to survive.

## Procedure

1. Enumerate every exit that moves tokens: principal exits AND housekeeping exits.
2. Build the BOUND TABLE: for each exit list its constraints (asset binding, amount cap, beneficiary
   binding, caller gate). The finding is the row where a housekeeping exit carries FEWER bounds than
   its principal siblings while reaching the same state.
3. Execute: the housekeeping call with the principal's own asset/amount vs the sibling's normal
   path (the control) - full-wei pair, the same shape as the rescue run (harm 100000->0 to the
   caller, control returns 100000 to the owner, the late call refused 3012).
4. BAND (the related problem, learned the hard way): the trigger here needs a role/delay = a
   PRECONDITION, so the band is HIGH (skill `precondition-band-high`), not a refusal. Run
   severity_guard at CRITICAL first; when it refuses naming preconditions, re-band to HIGH and
   re-run - the venue's matrix prices loss-with-preconditions at High (Probable tier 12000).

## Detection in a new repo

grep rescue|sweep|recover|drain|cleanup|refund|stray|leftover. For each hit, diff its account
struct/constraints against the nearest principal-moving entry (withdraw/transfer/claim). A missing
constraint line in that diff is the finding candidate.

## Proof

Executed runners in this workspace:

- `cargo test --test rescue_window -- --nocapture` (the rescue report's output.txt, 2/2):
  harm 100000 of 100000 moved with no secret (output.txt:466 RescueFundsForEscrow -> :474
  TransferChecked -> :482 CloseAccount), control returns 100000 (output.txt:491), the late rescue
  refused with 3012. severity_guard: HIGH - ALLOW.
- The bound that should have caught it: `constraint = mint.key() == escrow.token` at
  programs/cross-chain-escrow-src/src/lib.rs:855-860 - carried by every principal exit and absent
  at :1041-1077.

## Refusals

- A housekeeping exit that cannot reach the principal's asset/beneficiary is genuinely housekeeping.
- A path whose trigger is the operator moving protocol-owned value is VR-18 (not eligible).
- The delay alone is not the defence: the bound table is. A delayed exit with no asset binding is
  still a principal exit.

## Sources

- The executed rescue finding (report + poc.rs + output.txt in .opencode/findings/the-escrow-rescue-path-...).
- corpus 20967 and the M-10 housekeeping-drain row.

## Invariants

See INVARIANTS.tsv.

## Directive

No menu, no permission loop, no deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
