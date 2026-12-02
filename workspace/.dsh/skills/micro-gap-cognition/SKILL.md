---
name: micro-gap-cognition
description: "The thinking that finds super-small gaps: state claims in the smallest unit, output a differential pair, enumerate the edges, hunt tautologies and sentinel collisions, and treat the small gap as a signal of a broken assumption rather than as the impact. Use when a round finds nothing, when numbers are quoted rounded, or when the question is why one party is favoured by the math. Triggers: wei, dust, rounding direction, off-by-one, truncation, sentinel, tautology, boundary."
status: proven
area: any
language: any
sources: audits/nado-20261117 (2107-wei drift; 3000-wei rounding favouring the holder), audits/1inch-20261117 (1-wei ceil rounding; uint8 255 ceiling; 289-vs-256 byte cap), audits/relay-20261115 (feeX18>=0 tautology; uint128 truncation)
---

# Micro-gap cognition — hard thinking that outputs a simple artifact

## When this fires

A round reports numbers rounded, a sweep returns nothing, or the question is "who does the
math favour". The super-small gaps (1 wei, dust, one byte, one boundary tick) are where broken
assumptions leave their fingerprints.

## Mechanism

Four movements, and one product rule:

1. **Precision to the smallest unit.** Every claim is stated in wei, every delta read at full
    precision. The 3000-wei rounding that favoured the *holder* was visible only because the
    assertion compared exact wei. Rounding is where small gaps die.
2. **The differential pair is the output.** Harm vs control, before vs after, ordering vs
    reversed. A number without its pair is unverifiable; the 6789-wei dust only meant anything
    against the control's 0.
3. **Edge enumeration.** Every parameter at 0, 1, max, max+1 (the 65535/65535 fee pair, the
    uint8 ceiling 255, the 2^128 cast). A boundary is a claim about who the math favours.
4. **Tautology and sentinel hunting.** A check that passes trivially (`feeX18 >= 0`) and a
    sentinel value that collides with a real count (0xFF docked vs 255 tokens) are the two
    classic invisible gaps.

**Product rule: hard thinking must emit a SIMPLE, checkable artifact** — a table row, a
formula, a wei pair, a control pair. The difficulty is spent building the artifact; the
artifact makes the answer a five-second read.

## Procedure

- Write the loss in the smallest unit before writing any other case.
- Ask "which direction does the rounding go, and who does it favour" for every division.
- Probe each numeric parameter at 0 / 1 / max / max+1 and each flag at every value the type
  allows.
- Subtract: expected minus actual at full precision; name the sign of the remainder.
- Convert the hard question into the artifact (matrix row / formula / pair) and check the
  artifact, not the narrative.

## Detection in a new repo

grep for the small-gap classes: unchecked downcasts (`uint\d+\(` without SafeCast),
ceil-then-sum patterns, `>= 0` checks on unsigned values, boundary comparisons (`<=` vs `<`),
packed structs with sentinel values, accumulators with no reader. Each hit is a row; the
differential pair is what upgrades it.

## Proof

One executed pair at full precision: the harm ordering's wei delta and the reversed control's
wei delta, in one trace. Executed runners in this workspace:

- `forge test --match-contract LaneChScale -vvvv` (audits/nado-20261117/trace-closer-scale.txt,
  exit 0): the harm ordering absorbs 32925000000000006789 wei and the reversed control absorbs
  0 - the pair is the proof; the 6789-wei dust above the 3x gap is only visible at full precision.
- `forge test --match-contract LaneChConfigChange -vvvv`
  (audits/nado-20261117/trace-closer-config.txt, exit 0): 30e18 extracted against a -50e18
  surviving debt, with the weighted-product control clearing the debt to 0.

## Refusals

- A dust gap is not a finding by itself — it is the SIGNATURE of a broken assumption; the
  finding is the assumption (who the math favours, which unit diverged), and the venue's dust
  gate still applies to the impact.
- A rounded number is not evidence; re-run at full precision or write `unknown: <the run that
  settles it>`.
- A single number without its differential pair is a draft.

## Sources

- audits/nado-20261117/COVERAGE.tsv (the wei-drift and rounding rows)
- audits/1inch-20261117/lane-grp2.tsv GRP2-28 area (the 1-wei ceil cell)
- audits/relay-20261115/COVERAGE.tsv MO-ORD rows (2107-wei drift; the tautology rows)

## Invariants

See INVARIANTS.tsv.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
