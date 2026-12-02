# The 1,043 critical corpus, read: what repeats, what differs

Measured 2026-11-24 by the Lead, because the operator asked why the arms kept framing everything as theft. Method: every CRITICAL row in `docs/CORPUS-DIGEST.tsv` (1,043 of 11,645 critical+high, indexed from `solodit.db`), plus the full body of a stratified sample of 32 criticals fetched with `scripts/audit_brain.py finding --id <id> --max-chars 3500` into `.tmp/critical-sample/`.

## 1. What the 1,043 criticals are actually about

Impact vocabulary of title + impact line, one bucket per row, in that order of precedence (first match wins):

| bucket | rows | share |
|---|---|---|
| accounting (balance, rate, reward, share, precision, round, decimal, index, cap, budget, fee) | 260 | 24.9% |
| access control (owner, admin, permission, role, authorization) | 113 | 10.8% |
| theft / mint (theft, steal, drain, stolen, arbitrary transfer/withdraw, mint) | 108 | 10.4% |
| freeze / DoS (freeze, locked, stuck, stranded, permanent, denial) | 108 | 10.4% |
| insolvency / bad debt (insolvent, bad debt, socialized, underwater, solvency) | 23 | 2.2% |
| price / oracle (oracle, price, stale, manipulation) | 17 | 1.6% |
| signature (signature, replay, nonce, EIP-712, forgery) | 15 | 1.4% |
| other (no indicator word; mostly governance, consensus, node software, validation bypass) | 399 | 38.3% |

**Only 10.4% of the critical rows describe a theft.** One quarter are accounting, and the "other" bucket is full of governance/consensus/validation-bypass criticals whose harm is a wrong state (a vote, a receipt, a certificate, a checkpoint), not a transfer. Against the three relay folders (80 rows, 0 converted) every arm hunted the 10% bucket. That is the bias the operator named, measured.

## 2. The same words, a different root (from the 32 bodies read)

These are criticals whose *titles* are near-identical and whose *root causes* are different functions and different broken identities:

| pair/group | shared words | root A | root B |
|---|---|---|---|
| 16, 17 | "increase unclaimed Flux token amount" | `Voter.reset()` -> `VotedEscrow.merge()` path | `Voter.poke()` repeated calls -> `FluxToken.accrue` |
| 182, 184 | "unstaking decreases totalSupply" | reward computation changes on the supply drop | tokens stay in the contract, users claim them as rewards |
| 14, 54, 62 | "`Voter.poke()` / voting power" | missing `onlyNewEpoch` modifier (renewal counted twice) | no access control on `poke()` (unlimited accrual) | logic error in the boost recalculation (falsified voting power) |
| 3, 7, 9 | "`VestedZeroNFT.split()`" | mint a new NFT that takes most of another user's fraction | direct theft of a vested NFT | wrong `_requireOwned` check |
| 115, 158 | "bypass certificate signing validation" | same report family, two different take-over claims (non-staking node vs node removal) | — |

Near-duplicate titles are common: 282 pairs of 1,043 rows share a title vocabulary at Jaccard >= 0.6, and the automated class tags disagree between the two members in 271 of those 282 pairs (96%). So the corpus cannot be used as a lookup table: **the phrase repeats, the defect does not.** A model that matches the phrase will report the phrase, not the bug. This is the same lesson as `docs/corpus-validity.md` (6/6 sampled bodies carry code fragments, 0/6 carry a `file:line`; only 1 of the 32 bodies read here carried a `file:line` at all, and only 2.6% of the corpus has a captured execution output).

## 3. What the criticals actually share, stated as shapes

Read together, the 32 bodies fall into the three shapes already named in `docs/TARGET-LEVEL.md`, and the accounting shape dominates:

- **A second entrypoint breaks an identity a first entrypoint maintains.** `Voter.poke` vs `reset` vs `merge` (16/17/19/43/44/54/62); `unstake` vs `unstakeLP`/`unstakeToken` (5/6); `split` vs `_requireOwned` (3/7/9); `unstake` decrementing supply before the transfer completes (182/184). The identity is `sum(claims) == supply`, `reward_per_unit * balance == accrued`, `totalVoting == sum(votes)`, `totalSupply == tokens held`.
- **A value read before the write that makes it final** — the checkpoint/accrual family (182/184/19/43), i.e. the window shape, not a missing check.
- **A validation that exists but is bypassable through a sibling route** (115/158/98 node certificates; 234 batch RPC; 88 consensus receipt uniqueness) — authority/consensus corruption, again not a transfer.

None of the 32 bodies reads like the one-line gaps our `analysed` rows were written as ("missing check at X"). They read like *the program's own arithmetic or its own second path being wrong while every check passes* — the "problem, not a gap" distinction already in `docs/TARGET-LEVEL.md`.

## 4. Consequence for the environment (what changed)

- `docs/TARGET-LEVEL.md` now carries a third critical shape, `accounting|insolvency`, with the measured basis above; the guard (`plugins/dsh-audit-guard/index.js` severity_guard) accepts both shapes and requires `identity=<the identity that stops holding>` for them.
- An arm question that follows from this read, and replaces "who steals what": **which identity does the program maintain on one path, and which sibling path changes one side of it without the other?** Then: who settles next, and what does the wrong side cost them in their own token.
- A corpus hit is a phrase match, never a finding: `prior_shapes`/`novelty_gate` must see the shape (identity/window/composition), and the row must carry the measured divergence in the victim's asset. The 96% tag disagreement among near-duplicate titles is the measurement that makes keyword classification unusable.
- The three relay folders closed on the theft lens are not re-opened as audits; their executed accounting rows (400e18 budget consumed by a refund, 200e18 vs a 100e18 ceiling, 100e18 unattributed, 50e18 rebase divergence) are re-triaged under the new shape, which costs a re-band, not a re-run.
