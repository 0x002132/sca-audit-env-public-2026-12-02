# External evidence: "position opened one block before an accrual tick pays the whole window" + JIT harvest

Claim under test: "a position opened one second (or one block) before a funding/accrual tick pays
the entire window's funding, and a JIT position can harvest the whole window." Question: is it
REALISTIC and has it HAPPENED in real DeFi?

Method: web_search tool was broken this session (endpoint `https://tokenharbor.ai/v1/messages`
returns "no web_search_tool_result blocks"); DuckDuckGo/Mojeek/Google are unreachable or
captcha-gated from this host and Bing returns poisoned results. Evidence was therefore collected
by direct fetch of primary sources (official docs, protocol source code on GitHub raw/API) and
from the local Solodit prior-art corpus (`scripts/audit_brain.py prior-art`, real contest findings
with report links). Every row below carries the URL actually fetched.

## 1. JIT liquidity on Uniswap V3

| # | Source (URL) | Quote / fact | Verdict |
|---|---|---|---|
| 1.1 | https://uniswap.org/blog/jit-liquidity (Uniswap Labs research, Austin Adams & Xin Wan, 2022-09-09) | "JIT liquidity is a special form of liquidity provision where an LP mints and burns a concentrated position immediately before and after a swap." | SUPPORTS (JIT is a defined, real strategy) |
| 1.2 | same | "there were a little over 8,000 JIT transactions between May 2021 and July 2022, and JIT liquidity accounts for a fraction of a percent of Uniswap v3's total liquidity provided." | SUPPORTS existence (it happened, measured), CHALLENGES magnitude |
| 1.3 | same | "all three transactions happened in the same block Block 13733864, and they are all sequential. The JIT liquidity provider bundled the three transactions and sent them through Flashbots." | SUPPORTS (a real one-block mint/swap/burn instance, Flashbots bundle) |
| 1.4 | same | "Over 95% of JIT liquidity was supplied by one single account... successful JIT liquidity provided just over $2bn dollars of liquidity to traders... JIT liquidity filled ~0.3% of all liquidity demand." | SUPPORTS profitability at scale; CHALLENGES "common" perception |
| 1.5 | same | "the fee they earn will be proportional to the amount of liquidity they supplied against traders' order flows during the period in which their liquidity was deposited" | SUPPORTS (fee accrual is exactly per-liquidity-present; a one-block LP harvests the entire fee of the swap it covers) |
| 1.6 | https://github.com/Uniswap/uniswap-v3-core/blob/main/contracts/libraries/Position.sol | natspec "fee growth per unit of liquidity as of the last update"; `update()` credits `mulDiv(feeGrowthInside - feeGrowthInsideLast, liquidity, Q128)` | SUPPORTS (source-level per-liquidity fee attribution, snapshot pattern) |
| 1.7 | https://github.com/saucepoint/jitterbug | "A suite of Uniswap v4 contracts for automated JIT liquidity from any capital source"; `JITHook.sol` "create positions in beforeSwap and close positions in afterSwap" | SUPPORTS (working one-swap JIT tooling exists) |
| 1.8 | https://github.com/oleggolev/JIT-Liquidity-Strategy | "Creating a Just-in-time ('JIT') liquidity bot on top of the Ethereum pending transaction stream"; README links Dune dashboards "Uniswap v3 JIT Liquidity MEV Transactions" (https://dune.com/embeds/233623/437572/9faacc71-4cf9-40c9-be35-985f78d0d00c) and "MEV Transactions Cost" (https://dune.com/embeds/233623/438791/46e30aae-9af5-4ff3-a0d7-f9754d356e5b) | SUPPORTS (bots + on-chain measurement dashboards) |
| 1.9 | https://github.com/JNP777/Quantifying-JIT-liquidity-Uni_v3 | "assess JIT (just-in-time) liquidity operations in any uniswap_v3 pools covers by TheGraph data" | SUPPORTS (independent quantification tooling) |
| 1.10 | https://github.com/scaraven/jit-liquidity-rust | "Rust Bot for providing Just-In-Time (JIT) Liquidity on Ethereum" | SUPPORTS |
| 1.11 | https://github.com/imbue-bit/no_JIT (244 stars) | "A Game-Theoretic Defense for Uniswap v4 LPs ... makes JIT attacks economically non-viable" + academic paper in repo | SUPPORTS (JIT is a recognized attack class with active defenses) |

## 2. Perpetual funding-rate accrual and front-running around accrual events

| # | Source (URL) | Quote / fact | Verdict |
|---|---|---|---|
| 2.1 | https://docs.dydx.xyz/concepts/trading/funding | "We charge funding rates every hour... The funding rate is calculated at the end of each hour and is based on the average of premiums collected over the last 60 minutes." | window = 1 hour (tick semantics) |
| 2.2 | https://github.com/dydxprotocol/v4-chain/blob/main/protocol/x/perpetuals/keeper/perpetual.go (`MaybeProcessNewFundingTickEpoch`) | `fundingIndexDelta := funding.GetFundingIndexDelta(perp, marketPrice, bigFundingRatePpm, fundingTickEpochInfo.Duration)` with comment "use funding-tick duration as `timeSinceLastFunding`" — the entire hour's delta applied at the tick | SUPPORTS (whole-window delta lands in one tick) |
| 2.3 | https://github.com/dydxprotocol/v4-chain/blob/main/protocol/x/perpetuals/funding/funding.go | "indexDelta = fundingRatePpm * (time / realizationPeriod) * quoteQuantumsPerBaseQuantum" | SUPPORTS (cumulative index; moves only when tick fires) |
| 2.4 | https://github.com/dydxprotocol/v4-chain/blob/main/protocol/x/perpetuals/lib/lib.go (`GetSettlementPpmWithPerpetual`) | settlement = `-((perpetual.FundingIndex - index) * quantums)` — position size x (market index - position's cached index) | SUPPORTS (hold time inside the window is not weighted) |
| 2.5 | https://github.com/dydxprotocol/v4-chain/blob/main/protocol/x/subaccounts/lib/updates.go | on position create/update the cached index is snapshotted: `FundingIndex: perpInfo.Perpetual.FundingIndex` | SUPPORTS: opened one block before the tick -> pays (or receives) the full hour's index jump. Mechanism is symmetric: a position on the receiving side opened just before the tick harvests the whole window |
| 2.6 | https://hyperliquid.gitbook.io/hyperliquid-docs/trading/funding | "The funding rate on Hyperliquid is paid every hour. The funding rate is added or subtracted from the balance of contract holders at the funding interval." and "the funding payment at the end of the interval is position_size * oracle_price * funding_rate" | SUPPORTS (interval attribution to holders at the interval; whole-interval payment on position size) |
| 2.7 | https://github.com/aoki-h-jp/funding-rate-arbitrage (315 stars) | "Funding rate arbitrage on cryptocurrency." | SUPPORTS (funding harvesting is a mature practice) |
| 2.8 | https://github.com/50shadesofgwei/funding-rate-arbitrage (186 stars) | "Delta-neutral funding rate arbitrage searcher" | SUPPORTS |
| 2.9 | https://github.com/pendle-finance/arbitrage-with-crossex (92 stars) | Pendle official tool "for running Funding Rate Arbitrage with CrossEx and Boros" | SUPPORTS (first-party tooled funding arb) |
| 2.10 | explicit public incident of funding-TICK front-running on dYdX/GMX/Hyperliquid | not observed in this scope | unknown: targeted Flashbots collective + Dune search (search endpoints blocked this session) |

## 3. Reward-accumulator checkpoint timing (MasterChef / Synthetix style)

| # | Source (URL) | Quote / fact | Verdict |
|---|---|---|---|
| 3.1 | Solodit corpus row 4631, TempleGold contest (query via `scripts/audit_brain.py prior-art --query "rewardPerToken"`), HIGH | "Future stakers are always vested rewards using the total rewardPerToken without deducting how much rewardPerToken has already been accumulated before they stake... a user who hasn't been staking from the beginning will be rewarded the same as a user who has been staking since the beginning... It also opens an attack path where a user can steal unclaimed rewards even when there are no new rewards added." | SUPPORTS (audit-acknowledged HIGH: a position opened later is credited the whole window's accrual) |
| 3.2 | https://www.rareskills.io/post/staking-algorithm (cited by 3.1) | "The MasterChef and Synthetix staking algorithms distribute a fixed reward pool among stakers according to their time-weighted contributions to a pool." Section "What if someone hasn't been staking from the beginning?" | CHALLENGES (the canonical pattern is time-weighted with per-entry snapshot; the bug class is a MISSED entry snapshot, not the pattern itself) |
| 3.3 | https://github.com/code-423n4/2023-02-ethos-findings/issues/728#issuecomment-1460451373 (Ethos Reserve, ReaperVaultV2) | "a malicious user (it should be a pool) can front run deposit() with huge amounts before lockedProfitDegradation is changed and charge most of the new rewards(=50)" | SUPPORTS (JIT deposit before an accrual-state change captures released rewards; judge raised severity to High, final Medium after vendor precondition pushback — comment-1476200592) |
| 3.4 | https://code4rena.com/reports/2024-12-bakerfi-invitational (H-02, HIGH, confirmed + mitigated PR-15) | "users can front-run the rebalance call or regularly call harvest to avoid paying protocol fees on interest. This allows users to receive more interest than they should." | SUPPORTS (harvest-timing front-running acknowledged and fixed) |
| 3.5 | Solodit 14082 (Pickle Finance, "Harvesting Potential Front-Run"), 55667 (yAxis, "Harvest can be frontrun"), 57484 (Badger-Vested-Aura: "We do use Private Transactions to Harvest (reduce chance of front-run)") | harvest front-running repeatedly identified across contests; teams mitigate with private transactions | SUPPORTS (class is known and priced) |
| 3.6 | https://github.com/SunWeb3Sec/DeFiHackLabs/blob/main/past/2021/README.md ("20210804 Popsicle - Repeated Reward Claim - Logic Flaw ... Lost: 20M USD"), analysis https://blocksecteam.medium.com/the-analysis-of-the-popsicle-finance-security-incident-9d9d5a3045c1 | real loss: USD 20M in a fee-reward accumulator | SUPPORTS realism of reward-accounting losses at scale; BOUNDARY: repeated-claim flaw, not a one-block tick front-run |
| 3.7 | public quantified loss from pure "stake one block before the checkpoint" MEV | not observed in this scope | unknown: rekt.news/SlowMist ledgers partially unreachable (rekt 500, SlowMist repo 404); DeFiHackLabs lists Popsicle only for this class |

## 4. Correct designs as contrast (hold-duration weighting)

| # | Source (URL) | Quote / fact | Verdict |
|---|---|---|---|
| 4.1 | https://docs.gmx.io/docs/trading/fees.md | "Funding fees accrue continuously using per-second arithmetic... fundingUsd = sizeOfPayingSide x durationInSeconds x fundingFactorPerSecond" | CHALLENGES claim for GMX v2 (per-second accrual: 1-second position pays 1 second) |
| 4.2 | same | "Per-position settlement uses a checkpoint pattern. Each position stores a fundingFeeAmountPerSize value recorded at the time the position was last updated... positionFundingFeeAmount = positionSizeInUsd x (latestFundingAmountPerSize - position.fundingFeeAmountPerSize)" (borrow fees: cumulativeBorrowingFactor - positionBorrowingFactor) | CHALLENGES (time-weighted cumulative index per position) |
| 4.3 | Uniswap V3 Position.sol + uniswap.org/blog/jit-liquidity | fees accrue per swap, pro-rata to liquidity actually in range at swap time | CHALLENGES "window funding" (there is no window in Uniswap); SUPPORTS one-block JIT harvest of swap fees |
| 4.4 | dYdX (2.2-2.5) vs GMX (4.1-4.2) | both use a cumulative index-delta settlement; dYdX moves the index in one hourly jump, GMX accrues per second | SUPPORTS (the claim is TRUE exactly when the index moves in discrete jumps: same settlement family, different cadence) |
| 4.5 | https://www.rareskills.io/post/staking-algorithm | Synthetix/MasterChef canonical: `userRewardPerTokenPaid` snapshot at entry + cumulative `rewardPerTokenStored` | CHALLENGES when implemented correctly (time-weighted); the audited bugs are missing-entry-snapshot variants |

## 5. Audits naming funding-window attribution / accrual checkpoint timing

| # | Source (URL) | Quote / fact | Verdict |
|---|---|---|---|
| 5.1 | https://code4rena.com/reports/2025-08-gte-perps-and-launchpad (M-11) | "Funding Mis-Accrual Due to Missing Time Normalization in _calcFundingIndex... cumulative funding no longer depends only on elapsed time and price path, but also on settlement frequency... If settlement frequency can be influenced, actors can deliberately amplify or dampen funding to their advantage." | SUPPORTS (funding attribution timing is an acknowledged perps audit class) |
| 5.2 | Solodit 49771 (Accountable Pr) | "writes new penalty parameters before accruing, mispricing the p[enalty]... charges the entire proposal-to-acceptance window at the new higher rate" | SUPPORTS ("entire window charged" shape is treated as a bug) |
| 5.3 | Solodit 1315/1339/1279 (Firelight audit competition, HIGH) | "same block period start withdrawal retroactively changes committed collateral", "backrunning the period start allocation commitment erases the capacity it was valued [against]" | SUPPORTS (period-boundary timing adjudicated HIGH) |
| 5.4 | verbatim "funding payment attributed to full window" as a bug in a perps report | not observed in this scope | note: dYdX/Hyperliquid attribute the full interval BY DESIGN (documented settlement), so audits flag the mis-accrual variants (5.1) and missing-checkpoint variants (3.1/3.3/3.4), not the design itself |

## Verdict table

| Claim component | Verdict | Source count |
|---|---|---|
| "position opened 1s/1 block before a tick pays the entire window's funding" | SUPPORTED where settlement is an interval-jumped cumulative index (dYdX v4: source-verified 2.2-2.5; Hyperliquid: docs-verified 2.6); CHALLENGED where accrual is per-second cumulative (GMX 4.1-4.2) or per-swap pro-rata (Uniswap 4.3). Design-dependent, not universal | 6 supporting (incl. 4 source files), 2 challenging |
| "a JIT position can harvest the whole window" | SUPPORTED as a real measured phenomenon for swap fees (8,000+ txs, one block 13733864 Flashbots example, $2bn supplied, 5 bot/defense repos, 2 Dune dashboards) and structurally true on dYdX/Hyperliquid for funding (receiving side at the tick collects the full window) | 11 supporting |
| "has it happened in real DeFi" | SUPPORTED for JIT swap-fee harvesting (Uniswap Labs measurements); funding-tick attribution is live by design on dYdX/Hyperliquid; explicit published funding-tick front-run incident: not observed in this scope (unknown: Flashbots/Dune targeted search) | 10 supporting, 1 unknown |
| "reward checkpoint timing causes real loss" | SUPPORTED as an audit-acknowledged class (TempleGold HIGH, Ethos #728 High->Medium, BakerFi H-02 HIGH fixed, Pickle/yAxis); real loss number for pure tick MEV: not observed in this scope; nearest real loss Popsicle USD 20M (repeated reward claim, boundary noted) | 6 supporting (1 with loss figure) |
| "established perps weight by hold duration" | SUPPORTED (GMX per-second + per-position checkpoint; Uniswap per-liquidity-present) — the contrast that makes the claim design-dependent | 4 sources |

Boundary on all rows: this is external static evidence (docs + source + audit reports). No PoC was
executed in this session; the dYdX attribution conclusion is a source-code reading of
perpetual.go / funding.go / lib.go / updates.go at main as fetched 2026-11-18.
