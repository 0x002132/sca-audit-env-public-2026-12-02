# Paid evidence — what the venues actually close and pay

Purpose: the environment hunts a band, so it must read the band from the venues that pay it, not
from the corpus alone. Every number on this page is quoted from a public page fetched on
2026-11-24 and named with its URL. A number without a URL is not on this page.

## 1. HackenProof platform, as published

- `400+` programmes, `$26,000,000+` paid out, `85,000+` reports received
  (`https://hackenproof.com/programs`).
- Monthly report volume and payout by severity, as published in the recaps:

| month | reports | Low | Medium | High | Critical | largest single payouts |
|---|---|---|---|---|---|---|
| 2026-08 | 4,172 | $30,418 | $160,254 | $136,812 | $174,235 | **$50,000** (moamenmahmodd), $30,000 (BoatmanKharon), $25,000 (Sagamore) |
| 2026-09 | 4,823 | $24,185 | $72,419 | $349,387 | $95,842 | $25,000 (mxuse), $15,000 (Essential), $10,000 (Artorias) |
| 2026-10 | 4,100 | $28,417 | $104,253 | $248,612 | $162,356 | — |

Sources: `https://hackenproof.com/bug-bounty-news/bug-bounty-payouts-august-2026`,
`…-september-2026`, `…-october-2026`.

Reading: **~4,000 reports a month** cross the platform and a High out-pays a Critical in one month
(August) and the reverse in the next (September). Band is decided by impact, not by label, and the
top of the market is a single report worth $50,000. A round that produces bounded pieces produces
nothing the venues pay.

## 2. The programmes in this workspace's queue

| programme | range | severity grid | paid to date | submissions |
|---|---|---|---|---|
| 1inch Smart Contract | $100 – $500,000 | Critical $30,000 – $500,000 · High $10,000 – $30,000 · Medium $2,000 – $10,000 · Low $100 – $2,000 | — | — |
| 1inch Aqua | up to $100,000 | — | $21,800 | 654 |
| Ember Protocol | up to $15,000 | — | $0 | 416 |
| Cetus | up to $10,000 | — | $3,370 | 193 |

Sources: `https://hackenproof.com/programs/1inch-smart-contract`,
`https://hackenproof.com/programs` (catalogue rows for Aqua, Ember, Cetus on pages 2–3).

1inch Smart Contract, in-scope classes as the programme states them: Reentrancy · Reordering ·
Overflows and underflows · Stealing or loss of funds · Unauthorized transaction · Transaction
manipulation · **Attacks on logic (behaviour of the code differs from the business description)**.
Every report must carry a PoC with real-world impact.

Programme rules that bind this environment:

- **"AI-generated reports will not be considered"** and **"Automated scanning results will not be
  considered"** — a report is a human expert's argument with a PoC, never a template filled from a
  corpus row.
- **"Non-production vulnerabilities are limited to High severity"** — a code path absent from the
  deployed release cannot be filed as Critical.
- **"The programme applies only to the latest tag/release"** — the deployed address decides, which
  is why `judge()` requires `deployment=live|not-applicable|latent`.
- Reward is proportional to potential damage and capped by the severity range.

## 3. What the 1inch Aqua programme actually closed and paid (H1 2026)

Quote: 217 researchers, 472 reports, **9 paid, 8 detailed** — 1 High, 1 Medium, 7 Low.
Source: `https://hackenproof.com/blog/1inch-bug-bounty-report-h1-2026`.

The eight paid classes, with the mechanism the write-up states:

1. **Inverted scale formula** in concentrated liquidity — the update moved the range the wrong way,
   so the AMM invariant drifted on every trade into a systematic arbitrage window (Medium).
2. **Dutch-auction decay truncation** — `decayFactor` declared `uint32` while the maths expected a
   `1e18` fixed-point value, so every decay curve became a flat line (Low).
3. **Non-functional balance instructions** — `_dutchAuctionBalanceIn1D` / `…Out1D` did nothing, so
   time-weighted orders were static limit orders (Low).
4. **Strategy hash collision** — two distinct makers collided, tripping the **global reentrancy
   lock** and halting atomic routing (Low).
5. **MakerTraits hook-flag mismatch** — encoding versus interpretation diverged, so a crafted hook
   redirected or stole maker funds (High, the only High of H1).
6. **TWAP unit mismatch** — the cap compared `amountIn` against available `amountOut`, two units and
   two tokens, so the whole TWAP stream drained in one transaction (Low).
7. **Storage-slot offset bug** — decay state written to one slot and read from another (Low).
8. **Gas-unit mismatch** in `BaseFeeAdjuster` — gas units against token amounts, making the gas
   compensation dead code (Low).

## 4. What that set says about an audit environment

The paid set is not made of exotic windows. Seven of the eight are **one line of arithmetic or one
field of a struct**, and each is paid because the *consequence* is unbounded:

- **Different units compared** (6, 8) or **a value truncated by its declared width** (2).
- **A serialization boundary** where encode and decode disagree (5, 3) — configuration read as code.
- **An offset between the writer and the reader of one state** (7).
- **One shared lock or key reached by two unrelated actors** (4).
- **A direction error** in an update formula (1).

Two consequences for this environment:

1. `docs/TARGET-LEVEL.md` ranks window/finality/composition first because those caps the band; the
   paid set adds a fourth family that reaches the same band from a single site: **a bounded line
   whose consequence is unbounded because the quantity it mis-computes is a *rate*, a *unit*, or a
   *key* shared with other actors**. Such a row is CRITICAL-shaped when the mis-computed quantity
   scales with the protocol's balance, and it needs `compose_with=` only when the harm needs a
   second step.
2. The corpus (`.dsh/audit-data/solodit.db`, 11,645 critical/high rows) is prior art about classes;
   this page is prior art about **prices**. A claim is judged against both.

## 5. Research loop that stays cited

- Programme catalogue and the programmes in the queue: `https://hackenproof.com/programs`
  (pagination `?page=N`), plus each programme page for its severity grid.
- Platform-level paid amounts and report volume: the monthly recap pages under
  `https://hackenproof.com/bug-bounty-news/`.
- Closed-and-paid write-ups with mechanisms: `https://hackenproof.com/blog` and the case studies
  under `https://hackenproof.com/case-studies`.
- Per-programme resolved reports are private on HackenProof; the public paid evidence is the
  aggregate plus the published write-ups, and this page states which is which.
