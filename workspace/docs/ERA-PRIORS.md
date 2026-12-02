# Era priors — what each generation of code actually loses money to

The operator's question (m02079): judge findings **generation to generation**, per program type,
because a 2021 setting and a 2026 setting are not the same. This file is the data answer, and the
table it describes is `config/era-classes.tsv` (served by the `think_era` tool in
`plugins/dsh-thinking`).

Two datasets, both public, both downloaded and kept in the workspace:

| file | source | licence | measured_at |
|---|---|---|---|
| `.dsh/audit-data/external/defillama-hacks-20261122.json` | `https://api.llama.fi/hacks`, 1373 recorded hacks, 2011-06-19 .. 2026-11-21 | public API | 2026-11-22 |
| `.dsh/audit-data/external/decurity-audits-20261122.json` | `https://www.decurity.io/data/audits.json`, 146 engagements / 62 orgs / 1356 findings / 56 public reports (`generated: 2026-10-27`) | CC BY 4.0 | 2026-11-22 |

Both are prior art, never evidence about a target. A rate here says where the money went in a
window; it does not say a target contains that defect.

## 1. Class share of recorded hacks, by generation

Share of all hacks recorded in the window (`defillama-hacks`; 173 / 382 / 365 / 365 events).

| class | 2020-21 | 2022-23 | 2024-25 | 2026 | drift (2026 vs 2020-21) | momentum (vs 2024-25) | status |
|---|---|---|---|---|---|---|---|
| Reentrancy | 8.1% | 7.3% | 4.7% | 0.5% | -7.5pp | -4.1pp | closing |
| Rugpull | 4.6% | 4.7% | 3.6% | 0.3% | -4.4pp | -3.3pp | closing |
| Social Engineering | 4.0% | 5.8% | 7.4% | 1.4% | -2.7pp | -6.0pp | closing |
| Access Control | 11.0% | 18.1% | 20.3% | 15.3% | +4.4pp | -4.9pp | closing |
| Token & Share Accounting | 14.5% | 8.9% | 12.6% | **16.7%** | +2.3pp | +4.1pp | **rising** |
| Bridge & Cross-Chain | 4.6% | 1.6% | 1.1% | **10.1%** | +5.5pp | +9.0pp | **rising** |
| Governance | 0.6% | 2.4% | 0.5% | 3.0% | +2.4pp | +2.5pp | rising |
| Protocol Logic | 15.0% | 10.7% | 15.6% | 16.4% | +1.4pp | +0.8pp | stable |
| Key Compromise | 12.1% | 8.6% | 12.1% | 11.5% | -0.6pp | -0.5pp | stable |
| Oracle Manipulation | 14.5% | 13.9% | 11.2% | 11.5% | -2.9pp | +0.3pp | stable |
| Frontend & Infrastructure | 6.9% | 9.9% | 5.5% | 6.3% | -0.6pp | +0.8pp | stable |
| Input Validation | 3.5% | 6.8% | 4.9% | 6.0% | +2.6pp | +1.1pp | stable |
| Market Manipulation | 0.6% | 1.3% | 0.5% | 0.5% | 0.0pp | 0.0pp | stable |

Status = momentum against the 2024-25 window (`status` column in `config/era-classes.tsv`):
rising when the 2026 share is at least 2pp above 2024-25, closing when at least 2pp below,
stable otherwise. Closing means **past its peak**, not gone: Access Control is still 15.3% of 2026
hacks, it simply stopped growing.

Reading it as generations:

- **2020-21 generation**: reentrancy and oracle manipulation were the money. Reentrancy is now
  0.5% of recorded hacks — the guard (checks-effects-interactions, nonReentrant) is standard, so a
  reentrancy-shaped candidate is a *legacy* class: it pays only when the guard is bypassed in a
  composition, never as "there is an external call before a write".
- **2022-24 generation**: access control and oracle manipulation peaked. Access control is still
  15.3% of 2026 hacks but its momentum is negative (-4.9pp vs 2024-25): a missing or wrong caller
  check pays only when the capability is obtainable (the privilege-closure question, already
  mechanical in this workspace), not as a bare "no modifier" observation.
- **2025-26 generation**: the loss moved into **accounting and logic on shares, and into
  cross-chain settlement**: Token & Share Accounting 16.7% (+4.1pp momentum) and Bridge &
  Cross-Chain 10.1% (+9.0pp; 54 bridge-flagged hacks in 2026 versus 7 in 2024) are the only
  rising classes that carry funds, with Protocol Logic steady at 16.4%. This is exactly the class
  the current row contract measures (victim delta in a share/asset conversion, a settlement that
  declares done without the dependent step), and it is where a novel, non-family finding still
  exists.
- **Closed-as-new**: Rugpull (0.3%), Reentrancy (0.5%), Social Engineering (1.4%) and Access
  Control as a bare shape (past its peak) are not the current generation. A row there is
  `novelty=prior-art:<ref>` unless the claim shows the standard mitigation itself failing.

## 2. What the current generation actually does (2026 techniques)

Counts among the 365 hacks recorded in 2026:

| technique | n |
|---|---|
| Spot Price Manipulation | 32 |
| Improper Access Control | 31 |
| Incorrect Share Accounting | 23 |
| Private Key Compromised | 21 |
| Withdrawal Logic Flaw | 14 |
| Arithmetic Error | 14 |
| Missing Input Validation | 13 |
| Swap Logic Flaw | 12 |
| Bridge Logic Flaw | 11 |
| Malicious Proposal | 10 |
| Forged Proof | 9 |

`Incorrect Share Accounting`, `Withdrawal Logic Flaw`, `Arithmetic Error` and `Swap Logic Flaw`
are the *code* faces of the two rising classes; `Spot Price Manipulation` is the surviving oracle
face; `Bridge Logic Flaw` and `Forged Proof` are the cross-chain face.

## 3. Where audit findings concentrate, per program type

From the Decurity public dataset (133 recorded engagements, 1356 findings): critical+high per
engagement, and critical+high share of findings.

| program type | engagements | findings | critical+high | crit+high per engagement | share |
|---|---|---|---|---|---|
| lending | 11 | 187 | 41 | **3.73** | 21.9% |
| staking | 7 | 93 | 18 | 2.57 | 19.4% |
| bridge | 22 | 126 | 28 | 1.27 | 22.2% |
| nft | 2 | 33 | 2 | 1.00 | 6.1% |
| dex | 36 | 261 | 17 | 0.47 | 6.5% |

Lending and staking carry the highest critical/high density per engagement; dex has the most
engagements and the lowest density (the AMM invariant is well covered by now). The audit-year
severity mix (all recorded engagements) is 2022 24/127 (18.9%), 2023 35/327 (10.7%), 2024
107/487 (22.0%), 2025 33/356 (9.3%), 2026 8/57 (14.0%) — the 2024 spike is one large engagement,
so the per-engagement density column is the stable statistic, not the yearly share.

## 4. How this becomes a hunt rule (not trivia)

1. A candidate in a **closing** class is legacy: it needs the standard mitigation to be *bypassed*
   (mitigation inheritance), otherwise it is `novelty=prior-art:<ref>` and is not raised again.
2. A candidate in a **rising** class is the current generation: it is where a novel, non-family
   finding lives, and it must carry the victim half (a measured third-party delta) because the
   loss is accounting-shaped, not attacker-gain-shaped.
3. The **technique** column names the shape to test this generation: share accounting, withdrawal
   logic, arithmetic, swap logic, proof verification, bridge logic.
4. Per program type, the density column says where to spend the first hour: lending and staking
   before dex.
5. A rate is prior art. Every claim still needs `file:line`, an executed path, a victim delta and a
   negative control; `unknown:` still refuses a converted row.

## 5. Limits

- The hack dataset records *reported* incidents; protocol teams under-report and some drains are
  private. Shares are floors, not truth.
- The Decurity dataset excludes NDA work, researcher names and repo URLs by policy (146 is a
  floor); its severity counts are the audited vendor's tracker, not an independent judge.
- Windows are coarse (2 years); a class that "closed" in aggregate can still be open in one
  protocol generation.
- The 2026 window is partial (to 2026-11-21).
