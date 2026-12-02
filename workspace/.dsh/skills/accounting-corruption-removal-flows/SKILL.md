---
name: accounting-corruption-removal-flows
description: "Use when a surface has a deletion, reset, removal or re-initialization path that touches a summed accounting state. The venue paid HIGH for exactly this: a removal path that leaves the sum describing a state that no longer exists. Triggers: delete, remove, reset, clear, close, revoke, quota, liquidity accounting, rewards accounting, sum, total."
language: any
area: any
status: proven
sources: ["HackenProof OPENEDCA-98 Liquidity Accounting Vulnerability: Any User Quota Deletion Leads to fund loss (paid, maketer)", "HackenProof RAINCAPV-604 enterLiquidity() Accounting Corruption: User Fund Loss + LP Reward (paid, maketer)", "CH-02 (nado zero-weight zombie debt, executed receipt)"]
---

# Accounting corruption through deletion/reset flows — the venue's paid HIGH shape
## When this fires

A function deletes, resets, clears or removes an entry (user, quota, position, hook, liquidity
line) and other code still sums, averages or counts over the collection. The paid findings are
this exact shape: OPENEDCA-98 "any user quota deletion leads to fund loss" and RAINCAPV-604
"enterLiquidity() accounting corruption: user fund loss + LP reward misaccounting".

## Mechanism

The accounting invariant is sum(entries) == pool state. A removal path updates the collection
but not every derived sum (or vice versa). From then on every consumer of the sum pays or receives
the difference: the pool's share price, the reward-per-share accumulator, or the debt total. The
actor is anyone who can trigger the removal (often the entry's own owner or a quota holder), and
the victim is the third party whose claim is priced from the corrupted sum.

## Procedure

1. List every state variable that is a sum, count or average over a collection.
2. List every path that removes, resets or duplicates an element of that collection.
3. For each pair (sum, removal), build the interleaving matrix row: remove-then-consume vs
   consume-then-remove. Execute one ordering where the sum is wrong and the reversed control
   where it is right; the delta in the smallest unit is the row.
4. State who can trigger the removal and who holds the corrupted claim - if they are the same
   actor, the row is consent, not a finding.

## Detection in a new repo

grep for the removal words (delete, remove, reset, clear, pop, close, revoke) adjacent to
anything named total, sum, count, share, reward, debt. Every hit is a candidate pair. The
duplicates sibling: a reset that lets the same element be pushed twice.

## Proof

Executed runners in this workspace:

- `forge test --match-contract LaneChConfigChange -vvvv`
  (audits/nado-20261117/trace-closer-config.txt, exit 0): a state left at zero weight still owed
  71e18; claims after the zero-weight window froze while the weighted-product control cleared the
  debt to 0 - the sum described positions that no longer existed.
- The venue's own paid receipts: OPENEDCA-98 (High) and RAINCAPV-604 (Low) - same root, two programs.

## Refusals

- A removal that removes from the sum atomically with the element is not this class.
- The removal trigger is usually the victim's own action; the finding is only the THIRD PARTY
  whose claim is priced from the corrupted sum. Without that party the row is consent.
- A blocked sequence after the corruption is a precondition (rule 23), not the harm: the harm is
  the value delta the corrupted sum hands out.

## Sources

- HackenProof OPENEDCA-98 (High, maketer) and RAINCAPV-604 (Low, maketer) - the paid rows.
- audits/nado-20261117/report-ch02.json (CH-02, executed receipt) - the workspace row.

## Invariants

See INVARIANTS.tsv.

## Directive

No menu, no permission loop, no deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
