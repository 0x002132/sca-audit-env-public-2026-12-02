# Target type, code maps, and the vault blind spot

The default audit answers "what does this public function do?" It does not answer
"what is this system, which actor is harmed, and where does the parameter stop
being checked?" For a vault the second question is the whole audit. This file
defines the two artefacts that force it — a target-type card and a code map —
and the gate that refuses a run without them.

## 1. Why type first

A DEX, a CEX settlement contract and a vault fail in different ways:

| type | what pays | what the default audit does instead |
|---|---|---|
| `dex` (AMM, order book, router) | price manipulation, path/route mismatch, fee accounting, MEV extraction, callback reentrancy | lists swap functions, says "has slippage check" |
| `cex` (custody, settlement, deposit/withdraw) | balance ledger mismatch, withdrawal authorisation, deposit crediting before finality, hot-wallet limits | describes the custody model from NatSpec |
| `vault` (ERC4626 and async variants) | share accounting, donation/inflation, rounding direction, fee-on-transfer, queue/parking state, cap interaction, pause asymmetry | checks `deposit`/`withdraw` against OpenZeppelin, misses the accounting move |
| `lending` | collateral/liquidation bounds, oracle staleness, interest index, bad-debt socialisation | checks the health factor formula |
| `bridge` | message replay, chain-id binding, finality assumption, mint/burn symmetry | checks the validator set |
| `oracle` | stale/free/manipulable answer, decimals, sequencer downtime, forward-feed bounds | checks the aggregator call |
| `perps` | funding sign, liquidation ordering, ADL, mark vs index | checks the position struct |
| `staking` | reward debt, share price manipulation, cooldown/exit ordering | checks APY maths |
| `governance` | proposal lifecycle, timelock bypass, voting snapshot, quorum edge | checks `onlyGovernance` |
| `payments` | refund/chargeback state, idempotency, amount rounding, escrow release | checks the transfer call |

A vault is not an attacker problem first. It is a **logic mismatch**: two parts
of the system disagree about what a share is worth, who owns a pending deposit,
or which check runs before which state change. The exploit is often a legal
sequence of user calls, not a break.

## 2. The map contract

`scripts/code_map.py --root targets/<repo> --out maps/<name>` writes four files:

- `MAP.md` — file, purpose, contracts, entrypoints, views, state vars, event count.
  The purpose column is a hint; a hint is not a purpose. Rewrite it.
- `PATHS.tsv` — one row per function: file, line, contract, name, visibility,
  mutability, params, modifiers, external calls, state writes, guards.
- `VIEWS.tsv` — every view/pure function and the state it reads. Views are where
  an attacker learns the accounting model for free; an audit that skips views
  guesses the model instead of reading it.
- `PARAMS.tsv` — every parameter, its type, and whether the body mentions it in a
  guard. `guard_in_body=no` is a question, not a finding.

`map_gate.py` refuses a run whose map is missing, empty, or still has
`purpose not stated`, and refuses a source file that has no MAP row.

`PURPOSE.tsv` is the one hand-written file in the map directory (`file<TAB>purpose`);
`code_map.py` applies it after the heuristics, so a verified purpose survives
regeneration. Heuristics guess from NatSpec, `//` comments and filenames — a guess
in the purpose column is the same class of error as a guess in a finding.

## 3. Vault mismatch catalogue (start here, not at the public function)

| # | mismatch | the two parts that disagree | test |
|---|---|---|---|
| V1 | share price includes a balance it should not | `totalAssets()` vs actual custody | donate 1 wei, read `convertToAssets(1)` |
| V2 | first depositor sets the price | deposit rounding vs donation | 1 wei deposit, donate, second deposit mints 0 |
| V3 | rounding always favours the user | `mulDiv` direction vs protocol invariant | deposit then immediate withdraw in one tx; compare balances |
| V4 | fee-on-transfer asset | nominal amount vs received amount | transfer-fee token, deposit, withdraw |
| V5 | pending deposit counted as assets | queue state vs `totalAssets` | deposit into parking lot, read share price |
| V6 | cap checked before the queue moves | `maxTVL` vs parked amount | fill cap, park, unpark, deposit |
| V7 | pause asymmetry | deposits paused vs withdrawals allowed vs strategy unwind | pause deposits only, withdraw |
| V8 | withdrawal fee exemption | exempt list vs caller identity | exempt account withdraws on behalf of another |
| V9 | oracle/rate staleness | last rate update vs `block.timestamp` | warp past interval, deposit/withdraw |
| V10 | upgrade/migration | old share decimals vs new accounting | initialise v2 on v1 storage |
| V11 | cross-chain adapter accounting | local mint vs remote escrow | send, fail remote leg, read local supply |
| V12 | ETH/WETH aliasing | msg.value vs wrapped balance | deposit ETH, withdraw WETH path |
| V13 | permit replay / signature domain | nonce vs chain-id vs spender | replay a permit across forks or contracts |
| V14 | operator role scope | operator vs admin vs rate manager | operator sets a parameter only admin should |
| V15 | deposit path vs exit path | deposit allowed, withdraw unreachable | funds frozen by a pause, cap or wrong token branch |
| V16 | owner power list | timelock vs instant owner | owner upgrades to a drain implementation or pauses exits |
| V17 | signed payload domain | nonce vs chain id vs verifying contract | signature replayed on another chain or after a reset |
| V18 | iteration bound | list length vs block gas limit | withdrawal loops over all users and stops working |
| V19 | accrual order | balance mutated before interest | deposit and claim in one block captures unearned interest |
| V20 | token behaviour | assumed transfer vs measured delta | fee-on-transfer or rebasing token drifts the internal ledger |
| V21 | decimal scale | 6 vs 18 decimals in one comparison | health factor off by 1e12, wrong liquidations |
| V22 | liquidation incentive | bonus vs gas cost vs backstop | no liquidator acts, protocol carries bad debt |
| V23 | external dependency | oracle/DEX healthy vs stale or zero | stale feed liquidates healthy users |
| V24 | mint authority | minter role vs cap vs event | unbacked mint dilutes holders or backs bad debt |

Each row becomes one `coverage.tsv` site with `actor=`, `path=`, `guard=`,
`why=`. The mechanism behind a row is in `config/defi-mechanisms.tsv` (26 rows:
invariant, exploit, control, test, target types, corpus term); `scripts/mechanisms.py
check` refuses a row without a control and a test, and `verify` asks the corpus
whether the term exists. A row that says "checked, looks fine" is not a row.

## 4. Procedure

1. Classify the target into one type (or two, and say which part is which).
2. Write `maps/<name>/TARGET-TYPE.md` with `type:`, `pays:`, `default_blind:`,
   `identity:`, `impact_directions:`, `mismatch_rows:`. `identity:` names the accounting identity the
   folder must maintain in the program's own arithmetic — `sum(balances)==balanceOf(pool)`,
   `cap==consumed`, `rate*time==refill`, `totalVoting==sum(votes)`,
   `reward_per_unit*balance==accrued` — so the first question is which sibling path
   changes one side without the other, not "who can steal". Measured basis: of the
   775 finding-shaped corpus criticals accounting is 30% and theft 13%, and
   near-duplicate titles disagree on root in 96% of pairs
   (`docs/CRITICAL-CORPUS-READ.md`). `impact_directions:` names, for each of the five directions
   (`P->U`, `U->U`, `U->P`, `U->{U,P}`, `A->U{impact U,P}`), the value exit in this folder that would
   carry it, with `none-yet: <the unit that would create it>` for a direction the folder cannot reach
   (`docs/IMPACT-DIRECTIONS.md`); a direction left off the list is a gap at close, not a disposition.
3. Generate the map; rewrite every heuristic purpose.
4. Read `VIEWS.tsv` before `PATHS.tsv`; the views state the model.
5. Enumerate V-rows (or the type's equivalent) as coverage sites.
6. Only then hypothesise an exploit, and only from a site that has an actor and
   a harmed owner.

## 5. What this does not do

It does not prove a bug, and it does not replace target evidence. It removes the
most common way a real bug is missed: the auditor never built the model the
contract checks against, so the disagreement had nothing to disagree with.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause. Deleting that sentence is a defect.
