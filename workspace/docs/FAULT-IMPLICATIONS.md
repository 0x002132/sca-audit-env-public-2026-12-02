# Fault implications — the code-shape half of the book

Generated 2026-11-23T17:31:48Z by `python3 scripts/fault_implication.py build`.

Each row is one code shape. `prior` is measured on the corpus through `scripts/audit_brain.py prior-art`: of the rows whose text matches the class's words, how many were priced CRITICAL or HIGH. It is a **prior**, not a probability that a target site is exploitable; the target evidence is still `file:line` plus an executed test.

## Precision, measured (2026-11-21, `targets/1inch` in-scope files)

`F01` fired at 10 sites in 5 files (`MultiFarmingHook.sol:97,118`, `CrosschainWhitelistRegistry.sol:61`, `WhitelistRegistry.sol:120`, `OrderMixin.sol:97`, `ERC20Hooks.sol:138,181`). All ten are refuted as F01: each array is calldata indexed in the same call, so an empty array is zero iterations and there is no committed state to lock. The class's real shape is **commit then index**: a hash or a stored collection written in one transaction and indexed in a later one (the `MajorityChoicePrompt` case, `src/prompt/MajorityChoicePrompt.sol:218-219`). A shape match is a candidate queue, and the commit test is the first thing a candidate must pass.

| id | class | areas | corpus rows | critical+high | share |
|---|---|---|---|---|---|
| F01 | unvalidated collection length indexed later | vault,staking,dex,lending,games,payments | 176 | 49 | 27.8% |
| F02 | finalization loop has no per-item escape | vault,staking,dex,lending | 126 | 45 | 35.7% |
| F03 | share price read from a live balance | vault,lending,staking | 213 | 84 | 39.4% |
| F04 | rounding taken in the caller direction | vault,lending,dex | 257 | 109 | 42.4% |
| F05 | stale or unvalidated oracle answer | lending,perps,oracle,dex | 320 | 50 | 15.6% |
| F06 | oracle price used inside one transaction | dex,oracle,lending | 187 | 82 | 43.9% |
| F07 | transfer return ignored | lending,vault,dex,payments | 808 | 143 | 17.7% |
| F08 | reentrancy against a half-updated state | vault,lending,dex | 865 | 220 | 25.4% |
| F09 | signature without nonce or chain binding | bridge,governance,payments,vault | 156 | 45 | 28.8% |
| F10 | missing or misdirected access control | vault,lending,dex,governance,payments | 277 | 22 | 7.9% |
| F11 | unbounded loop over a user-controlled set | vault,staking,dex,payments | 61 | 10 | 16.4% |
| F12 | fee-on-transfer or rebasing token accounting | vault,dex,lending,staking | 1874 | 571 | 30.5% |
| F13 | third-party code executed inside another actor's transaction | vault,hook,dex,lending,bridge | 55 | 16 | 29.1% |
| F14 | plan and execution disagree at a boundary | dex,vault,lending | 23 | 10 | 43.5% |
| F15 | value read before the call's own side effects | vault,lending,hook | 3 | 1 | 33.3% |
| F16 | value or NFT held by an intermediary mid-action | vault,hook,dex | 9 | 5 | 55.6% |
| F17 | repeated execution without a per-transaction record | hook,dex,vault | 120 | 50 | 41.7% |
| F18 | throttle window straddled by repeated small touches | staking,hook,dex | 35 | 15 | 42.9% |
| F19 | a guard validates the trigger but not the price the action's own follow-up swap settles at | dex,perps,vault,oracle,hook | 1 | 1 | 100.0% |
| F20 | a single-slot mutex keyed by the current id is overwritten and cleared by a nested call on another id | vault,lending,dex,staking,accounting | 34 | 2 | 5.9% |
| F21 | protective state removed before the action's success is known | hook,vault,lending | 2 | 1 | 50.0% |
| F22 | action input sized from a whole balance an outsider can enlarge | hook,vault,dex | 5 | 3 | 60.0% |
| F23 | two quantities in different units compared or combined | vault,dex,lending,staking,oracle | 8 | 1 | 12.5% |
| F24 | a serialization boundary where encode and decode disagree | vault,dex,bridge,periphery,hook | 10 | 1 | 10.0% |
| F25 | one state written at one offset and read at another | vault,dex,lending,staking,proxy | 8 | 2 | 25.0% |
| F26 | one shared key or lock reached by two unrelated actors | vault,dex,lending,bridge,periphery | 36 | 10 | 27.8% |

## Test obligations

### F01 — unvalidated collection length indexed later

- **shape**: `\w+\[\s*(?:selection|choice|chosen|index|idx|abi\.decode)`
- **prose words** (what the write-up says when it is this class): empty array|out of bounds|index out of|length is not validated|unvalidated array|choices[|cannot be finalized
- **areas**: vault,staking,dex,lending,games,payments
- **programs**: any contract that commits a parameter and indexes it in a later step
- **mechanism**: M11,M13
- **exploit**: a committed collection whose length was never checked (empty or short) is indexed at settlement or finalization, so every call that must complete the step reverts and the value it locks has no exit
- **test**: enumerate every committed parameter that is later indexed; require the length validated where it enters committed state and again where it is indexed; then require a refund or cancel path that does not depend on the stuck step
- **recovery**: a refund or cancel that empties the stuck state without the finalization step
- **corpus** (`empty array out of bounds index`): 176 rows, critical 34, high 15, share 27.8%, untagged 21

### F02 — finalization loop has no per-item escape

- **shape**: `for\s*\([^)]*\)[^}]{0,400}\b(finalize|finalized|resolve|settle|distribute)\w*\s*\(`
- **prose words** (what the write-up says when it is this class): permanently locked|locked forever|no refund|cannot withdraw|cannot be claimed|denial of service on withdrawal|stuck funds
- **areas**: vault,staking,dex,lending
- **programs**: auction, game session, batch settlement, distribution rounds
- **mechanism**: M13,M20
- **exploit**: one malformed or reverting item makes the whole finalize loop revert, so no item ever settles and the principal stays in the contract
- **test**: run the finalize loop with one item forced to revert; measure whether the other items and the refund path still complete
- **recovery**: skip-and-continue per item, or a cancel that refunds everyone
- **corpus** (`permanent lock of funds no refund`): 126 rows, critical 28, high 17, share 35.7%, untagged 18

### F03 — share price read from a live balance

- **shape**: `\b(totalAssets\s*\(\s*\)|balanceOf\s*\(\s*address\s*\(\s*this\s*\)\s*\))`
- **prose words** (what the write-up says when it is this class): share price|inflation|donation|convertToShares|totalAssets|first depositor
- **areas**: vault,lending,staking
- **programs**: ERC4626-style vaults, reward pools
- **mechanism**: M04,M05
- **exploit**: a donation or a direct transfer moves the share price, so the next depositor mints fewer shares and the first depositor or a donor takes the difference
- **test**: deposit, donate directly to the vault, then deposit again as a second account and measure the share delta against the first depositor
- **recovery**: price derived from stored totals, not from balanceOf(this)
- **corpus** (`share price from balanceOf totalAssets`): 213 rows, critical 23, high 61, share 39.4%, untagged 13

### F04 — rounding taken in the caller direction

- **shape**: `(?<![/\w.])\w*(?:share|asset|amount|value|price|rate|fee|reward|balance)\w*\s*/\s*\w+`
- **prose words** (what the write-up says when it is this class): rounding|rounds down|rounds in favour|truncat|precision loss|rounding error
- **areas**: vault,lending,dex
- **programs**: share and debt conversion, fee splits
- **mechanism**: M03
- **exploit**: a share or fee conversion rounds in the caller's favour, so repeated small operations extract dust from the pool until it is empty
- **test**: loop the smallest legal deposit and withdraw, and the smallest borrow and repay, then measure the pool total against the sum of user claims
- **recovery**: round in the pool's favour on both the entry and the exit
- **corpus** (`rounding direction deposit withdraw`): 257 rows, critical 57, high 52, share 42.4%, untagged 15

### F05 — stale or unvalidated oracle answer

- **shape**: `\b(latestRoundData|latestAnswer|getRate|peek|consult)\s*\(`
- **prose words** (what the write-up says when it is this class): stale|oracle|latestRoundData|price feed|heartbeat|updatedAt
- **areas**: lending,perps,oracle,dex
- **programs**: collateral valuation, liquidation, AMM pricing
- **mechanism**: M01
- **exploit**: an oracle answer with no updatedAt, round or bound check is consumed as a live price, so a stale or manipulated answer settles an unhealthy position at a healthy price
- **test**: read the feed at a timestamp older than the heartbeat and check whether the protocol still accepts the answer
- **recovery**: updatedAt, round id and bound checks before the answer is used
- **corpus** (`oracle stale price feed`): 320 rows, critical 21, high 29, share 15.6%, untagged 6

### F06 — oracle price used inside one transaction

- **shape**: `\b(getReserves\s*\(\s*\)|slot0\s*\(\s*\)|getAmountOut\s*\(|flashLoan\s*\()`
- **prose words** (what the write-up says when it is this class): flash loan|flashloan|manipulate the price|spot price|price manipulation
- **areas**: dex,oracle,lending
- **programs**: AMM spot pricing, collateral checks
- **mechanism**: M01,M02
- **exploit**: the price the protocol reads is movable inside a single transaction with borrowed capital, so the attacker buys the cheap side and settles at the moved price
- **test**: borrow, move the pool, exercise the pricing path, then repay inside the same transaction and measure the profit against the untouched balance
- **recovery**: TWAP or a delayed observation the borrower cannot move in one block
- **corpus** (`flash loan price manipulation`): 187 rows, critical 7, high 75, share 43.9%, untagged 5

### F07 — transfer return ignored

- **shape**: `(?<![\w.])(?:token|_token|reward|asset|\w*Token\w*)\s*\.\s*transfer\s*\(`
- **prose words** (what the write-up says when it is this class): returns false|return value|transfer() returns|unchecked
- **areas**: lending,vault,dex,payments
- **programs**: any ERC20 that returns false on failure
- **mechanism**: M06,M25
- **exploit**: a token whose transfer returns false is treated as a paid transfer, so the accounting credits a balance that never arrived
- **test**: run the path with a token that returns false, then compare the credited balance with the contract's real balance
- **recovery**: SafeERC20 or an explicit balance-before-and-after check
- **corpus** (`unchecked transfer return value`): 808 rows, critical 65, high 78, share 17.7%, untagged 110

### F08 — reentrancy against a half-updated state

- **shape**: `\.\s*call\s*\{[^}]*value`
- **prose words** (what the write-up says when it is this class): reentran|re-entran|callback|external call
- **areas**: vault,lending,dex
- **programs**: withdrawals, swaps, hooks, callbacks
- **mechanism**: M09,M14
- **exploit**: the external call runs before the balance or supply is written, so the callback re-enters the same path and withdraws twice
- **test**: run the withdrawal through a contract that re-enters once and measure its balance twice against the untouched control
- **recovery**: checks-effects-interactions, or a lock that covers the whole path
- **corpus** (`reentrancy state update after external call`): 865 rows, critical 34, high 186, share 25.4%, untagged 44

### F09 — signature without nonce or chain binding

- **shape**: `\b(ecrecover|isValidSignature|recover)\s*\(`
- **prose words** (what the write-up says when it is this class): replay|signature|nonce|chain id|domain separator|permit
- **areas**: bridge,governance,payments,vault
- **programs**: permit, order, withdrawal and bridge approvals
- **mechanism**: M18,M19
- **exploit**: the signed payload leaves out the nonce, the chain id or the verifying contract, so the same signature is accepted twice or on a sibling deployment
- **test**: submit the same signature twice and once on a second deployment with the same key, then measure the second state change
- **recovery**: domain separator with chain id and a per-signer nonce
- **corpus** (`replay signature nonce chain id`): 156 rows, critical 18, high 27, share 28.8%, untagged 8

### F10 — missing or misdirected access control

- **shape**: `\b(owner|admin|operator|resolver|governance|guardian)\s*=\s*(?![=>])`
- **prose words** (what the write-up says when it is this class): access control|onlyOwner|unauthorized|without permission|missing check|role
- **areas**: vault,lending,dex,governance,payments
- **programs**: any contract with a mutating entry point
- **mechanism**: M10,M23
- **exploit**: a state writer that moves value or authority has no caller check, or checks a role the documentation does not promise, so any address can write it
- **test**: call the writer from an address with no role and measure the value or role delta
- **recovery**: a named role and a check that matches the documented authority
- **corpus** (`missing onlyOwner access control`): 277 rows, critical 11, high 11, share 7.9%, untagged 14

### F11 — unbounded loop over a user-controlled set

- **shape**: `(for\s*\(\s*uint|while\s*\()`
- **prose words** (what the write-up says when it is this class): unbounded|gas limit|out of gas|loop over|arrays grow
- **areas**: vault,staking,dex,payments
- **programs**: reward distribution, cleanup, batch settlement
- **mechanism**: M20
- **exploit**: an attacker grows a set cheaply, then a loop over that set exceeds the block gas limit, so the cleanup or settlement path reverts for every user
- **test**: attach one entry per transaction until the loop reverts, then measure whether users can still exit and whether the entry cost was paid by the attacker
- **recovery**: bound the loop, page it, or make removal independent of the full scan
- **corpus** (`unbounded loop out of gas griefing`): 61 rows, critical 7, high 3, share 16.4%, untagged 3

### F12 — fee-on-transfer or rebasing token accounting

- **shape**: `\b(balanceOf\s*\(\s*(?:address\s*\(\s*this\s*\)|msg\.sender)\s*\))\s*[;)]`
- **prose words** (what the write-up says when it is this class): fee on transfer|fee-on-transfer|rebasing|deflationary|balanceOf
- **areas**: vault,dex,lending,staking
- **programs**: any pool that credits an amount it did not measure
- **mechanism**: M06,M07
- **exploit**: a token that charges a transfer fee or rebases makes the credited amount differ from the received amount, so the last withdrawer cannot be paid
- **test**: test with a token that deducts 1 percent on transfer and compare credited against received at deposit and at withdrawal
- **recovery**: credit the measured delta, or exclude the token class
- **corpus** (`fee on transfer token accounting`): 1874 rows, critical 151, high 420, share 30.5%, untagged 238

### F13 — third-party code executed inside another actor's transaction

- **shape**: `\bcall\{|call\(\s*gas|delegatecall|notifyModifyLiquidity|onERC721Received|_sendLeftoverTokens|uniswapV3FlashCallback|receive\(\s*\)\s*(?:external|payable)`
- **prose words** (what the write-up says when it is this class): callback|notify|gas|reentrancy|hook|flash|execution|mid-swap
- **areas**: vault,hook,dex,lending,bridge
- **programs**: any component that runs an owner- or third-party-chosen callback while another actor's funds are in flight
- **mechanism**: M09,M14
- **exploit**: the callback runs inside the victim's transaction (swap, liquidation, removal) and the caller's error handling contains reverts, not gas burned, deltas left open, or state the callback rewrites
- **test**: control: same path with the callback absent or benign. test: callback that consumes all gas / leaves a PoolManager delta open / drains the helper mid-callback, then assert the victim's proceeds or the transaction outcome changes
- **recovery**: the callback's funds are attributable only after the whole outer transaction commits; a mid-transaction balance is not the callback's to take
- **corpus** (`callback reentrancy another user transaction`): 55 rows, critical 9, high 7, share 29.1%, untagged 5

### F14 — plan and execution disagree at a boundary

- **shape**: `_solveInputOnQuote|calculateSamePool|calculateSimple|mulDiv\(\s*MAX_FEE|gross.?up|getLiquidityForAmounts|sqrtPriceLimitX96`
- **prose words** (what the write-up says when it is this class): rounding|boundary|dust|plan|precision|swap
- **areas**: dex,vault,lending
- **programs**: any planner that converts a holding into a swap plan and a consumer that mints or settles from the result
- **mechanism**: M03,M15
- **exploit**: the plan is derived in one rounding direction and executed in the other, or is only valid strictly inside a range while a price limit can land it exactly on the bound; the consumer then mints zero, or settles from a token it does not hold
- **test**: sweep the price at bound-1, bound, bound+1 and at 1 wei inside; assert the action's outcome (mint, trigger re-arm) for each, with the off-bound case as control
- **recovery**: a plan that cannot be executed is refused before any trigger or protective state is removed
- **corpus** (`rounding at boundary off by one dust`): 23 rows, critical 7, high 3, share 43.5%, untagged 1

### F15 — value read before the call's own side effects

- **shape**: `_checkLoanIsHealthy|getValue\(|getLiquidityForValue|balanceBefore|_sendPositionValue|pendingDonation|lastDripTime`
- **prose words** (what the write-up says when it is this class): health|snapshot|stale|valuation|before|drip
- **areas**: vault,lending,hook
- **programs**: any call that decides eligibility or payouts from a value that its own callback later changes
- **mechanism**: M14,M21
- **exploit**: the call checks health/value at entry, then its own callback credits or debits the position in the same transaction; the decision is never re-evaluated, so the actor pays a penalty the same call would have avoided
- **test**: run the same transaction twice from one snapshot: call the crediting function first vs the deciding function first; if the two orders disagree, the decision is stale
- **recovery**: an eligibility decision and the payout it authorises must see the same state
- **corpus** (`stale snapshot before update health valuation`): 3 rows, critical 1, high 0, share 33.3%, untagged 0

### F16 — value or NFT held by an intermediary mid-action

- **shape**: `safeTransferFrom\([^)]*instructions|onERC721Received|_getOwner\(|ownerOf\(tokenId\)|custod`
- **prose words** (what the write-up says when it is this class): custody|intermediary|owner|recipient|stranded
- **areas**: vault,hook,dex
- **programs**: any flow that hands an NFT or a balance to an intermediary contract for the duration of one transaction
- **mechanism**: M10,M13
- **exploit**: an action dispatched mid-transaction resolves the owner as the intermediary and pays or mints to it; the intermediary has no path to operate or return the position
- **test**: control: dispatch the same action with the owner out of custody; assert the recipient of the minted position and whether every recovery entry point reverts
- **recovery**: an intermediary that holds the position for one call never gains authority to operate it or receive its value
- **corpus** (`custody of position nft during operation`): 9 rows, critical 4, high 1, share 55.6%, untagged 1

### F17 — repeated execution without a per-transaction record

- **shape**: `_copyPositionConfig|_addPositionTriggers|block\.number|block\.timestamp|while \(|for \(uint256`
- **prose words** (what the write-up says when it is this class): repeat|again|transaction|per block|re-arm|loop
- **areas**: hook,dex,vault
- **programs**: any action that re-arms itself (triggers, allowances, limits) inside the same transaction
- **mechanism**: M14,M17
- **exploit**: the replacement state is armed immediately, so a caller can alternate two states and execute the same position many times in one transaction, each time paying a bounded per-step cost while the position realises the spread
- **test**: one transaction with N alternating calls; assert executions count and the victim's value against the same price path with automation off
- **recovery**: an action that re-arms itself must not be executable again in the transaction that armed it
- **corpus** (`repeated execution same block no rate limit`): 120 rows, critical 39, high 11, share 41.7%, untagged 20

### F18 — throttle window straddled by repeated small touches

- **shape**: `minDripSeconds|dripHorizon|lastDripTime|_addPending|pendingDonation|throttle`
- **prose words** (what the write-up says when it is this class): throttle|window|drip|park|accrual|rate
- **areas**: staking,hook,dex
- **programs**: any drip/throttle mechanism that parks value in a pending bucket and releases it on a clock
- **mechanism**: M14,M16
- **exploit**: each touch stays inside the documented per-touch bound, but repeating a minimal touch at the end of every window routes nearly all of each window's value into the slow stream, so the party that earned it is paid later and the party that parks it collects
- **test**: control: same activity with no parking. test: one minimal touch in the last second of every window for N windows, then a departure; compare the departing party's receipts
- **recovery**: value earned by a party is paid to that party at the pace of the fast stream, not the slow one
- **corpus** (`rate limit window bypass small amount`): 35 rows, critical 13, high 2, share 42.9%, untagged 4

### F19 — a guard validates the trigger but not the price the action's own follow-up swap settles at

- **shape**: `isExternalRoute|validateOracle|sqrtPriceLimit\s*=\s*TickMath\.(?:MIN|MAX)_SQRT_PRICE|amountOutMin\s*=\s*0|executeSwap\(`
- **prose words** (what the write-up says when it is this class): unvalidated swap|no slippage bound|without any bound|settles at the displaced|only the external route|action's own swap
- **areas**: dex,perps,vault,oracle,hook
- **programs**: dex, perps, vault, hook automations
- **mechanism**: M15,M17,M14
- **exploit**: A trigger fires inside a third party's swap; the action plans from the displaced spot and then settles through its own same-pool swap, which the oracle-window check does not cover; the settled price is the attacker-displaced one and the subscriber's proceeds drop.
- **test**: Two-actor timeline in one transaction: push the pool to the trigger, let the action run, measure the subscriber's delta against a control arm at identical state whose action does not run; repeat with the price source frozen at the pre-swap reference so the damper either refuses or the loss is real.
- **recovery**: none: the subscriber configured a trigger, not a price; the only recovery is a bound the design does not take
- **corpus** (`slippage bound applied to the external route only, internal swap unvalidated`): 1 rows, critical 1, high 0, share 100.0%, untagged 0

### F20 — a single-slot mutex keyed by the current id is overwritten and cleared by a nested call on another id

- **shape**: `(?:uint(?:8|16|32|64|128|256)|address|bytes32|PoolId)\s+(?:private\s+|internal\s+|public\s+)?(?:liquidating|current|active|executing|processing|inFlight|inflight|ongoing|busy)\w*(?:TokenId|Id|Key|Hash|Index)?\s*;`
- **prose words** (what the write-up says when it is this class): guard is lost|single-slot mutex|nested liquidation|overwrites the slot|reentrancy window
- **areas**: vault,lending,dex,staking,accounting
- **programs**: vault, lending
- **mechanism**: M09,M14
- **exploit**: One storage slot names the id currently being processed; a nested permissionless call on a different id passes the guard, overwrites the slot, and clears it on return, so the outer frame's remaining external calls run unguarded.
- **test**: Nest a permissionless call on a different id inside the outer call's payout callback (or a hook the caller controls), then invoke a guarded action on the outer id and assert whether a third party's value or authority moves. A lost guard whose reachable actions are all self-scoped is analysed, never a band.
- **recovery**: none: the outer action already paid out; the guard only protects the remainder of the same frame
- **corpus** (`reentrancy guard single storage slot current token id nested call`): 34 rows, critical 2, high 0, share 5.9%, untagged 0

### F21 — protective state removed before the action's success is known

- **shape**: `_removePositionTriggers|_removePositionTriggersWithConfig|_deactivatePosition|_disablePosition|HookActionFailed`
- **prose words** (what the write-up says when it is this class): trigger consumed|action failed|position unprotected|unmanaged|HookActionFailed|stop-loss lost|failed action
- **areas**: hook,vault,lending
- **programs**: any hook or automation that removes a protective entry (trigger, stop-loss, order, approval) before the action it guards commits
- **mechanism**: M14,M15,M13
- **exploit**: the action fails after its trigger is already removed, because a planner produced an unexecutable swap, a downstream closing check reverted, an outsider wrote a balance the action sized from, or the action's own swap reverted; the position stays unarmed while its config still advertises protection
- **test**: for each action (exit, range, lend, leverage) enumerate every failure mode; force each with an unprivileged actor and measure the trigger-list count, the position's protection, and the owner's cost to re-arm
- **recovery**: re-arm on failure, or consume the trigger only after the action succeeds; the failure must reach the owner as an actionable event, not a silent disarm
- **corpus** (`trigger consumed before action fails unprotected position`): 2 rows, critical 1, high 0, share 50.0%, untagged 1

### F22 — action input sized from a whole balance an outsider can enlarge

- **shape**: `_sweepableBalance|balanceOfSelf\(\)|_sendLeftoverTokens|_swapToLendToken|pendingDonation`
- **prose words** (what the write-up says when it is this class): whole balance|sweep|donation|unsolicited|balanceOf(this)|stray|leftover
- **areas**: hook,vault,dex
- **programs**: any action that treats the contract's whole token balance as its own swap or deposit input
- **mechanism**: M14,M15
- **exploit**: any address transfers tokens to the contract; the next action sizes its swap or repayment from the inflated balance, oversizing it past the deviation bound or paying out value the actor did not own
- **test**: donate the volatile and the lend token separately to the contract, run the next natural action, and compare swap size, failure and owner proceeds against the same action without the donation
- **recovery**: size the action from the balance the action itself produced (start-of-action baseline), not from balanceOf(this)
- **corpus** (`whole balance sweep donation inflates action input`): 5 rows, critical 3, high 0, share 60.0%, untagged 1

### F23 — two quantities in different units compared or combined

- **shape**: `(?:amountIn|amount_in|amountOut|amount_out|feeAmount|fee_amount|gasUnits|gas_units|gasCost|decayFactor|decay_factor)\b[^;\n]{0,80}(?:==|!=|<=|>=|<|>|\+|-|\*|/)[^;\n]{0,60}(?:amountIn|amount_in|amountOut|amount_out|feeAmount|fee_amount|gasUnits|gas_units|gasCost|decayFactor|decay_factor)`
- **prose words** (what the write-up says when it is this class): cross-unit|unit mismatch|amountIn|amountOut|gas units|decimals mismatch|fixed-point mismatch
- **areas**: vault,dex,lending,staking,oracle
- **programs**: any cap, bound, floor or decay term that compares or combines two quantities carried in different units (token in versus token out, gas versus token, fixed-point versus raw, one token's decimals versus another's)
- **mechanism**: M05,M12,M23,M20
- **exploit**: a rate limit, cap or floor is computed by comparing two different units, so the bound it enforces is wrong by the ratio of the units and the actor can consume the whole stream, skip the floor, or make the term inert
- **test**: build the two-unit pair the code compares, measure the bound at the deployed parameters, and show the actor consuming past it with the control that stops at the bound when both sides use one unit
- **recovery**: a bound compares one unit with one unit (both sides normalised at the boundary), and a decay or fee term is scaled by the same fixed-point factor on both sides
- **corpus** (`unit mismatch amountIn against amountOut`): 8 rows, critical 1, high 0, share 12.5%, untagged 0

### F24 — a serialization boundary where encode and decode disagree

- **shape**: `(?:abi\.encodePacked|abi\.decode|abi\.encode|bcs::to_bytes|bcs::from_bytes|to_le_bytes|from_le_bytes|pack\(|unpack\(|serialize|deserialize)`
- **prose words** (what the write-up says when it is this class): serialization|encode|decode|packed|hook flag|flag mismatch|tag|bitmap|collision
- **areas**: vault,dex,bridge,periphery,hook
- **programs**: any field written by one component and read by another through a packed, tagged or truncated encoding (hook flags, type tags, strategy hashes, option bitmaps)
- **mechanism**: M16,M18,M19,M25
- **exploit**: the writer and the reader disagree on a field's position, width or meaning, so a value the writer considers false the reader treats as true; a crafted encoding redirects the action, changes a limit, or collides two keys that must stay distinct
- **test**: write the minimal encoding that flips the field, run the production path on both encodings, and measure the action the reader takes against the one the writer authorised
- **recovery**: the writer and the reader consume one canonical encoding, and a packed field is decoded by the same routine that encodes it
- **corpus** (`serialization mismatch encode decode hook flag`): 10 rows, critical 0, high 1, share 10.0%, untagged 0

### F25 — one state written at one offset and read at another

- **shape**: `(?:\.slot\b|slot\s*=|offset|struct_offset|storage_slot|field_offset|getStorageAt|little_endian)`
- **prose words** (what the write-up says when it is this class): storage slot|offset|slot mismatch|stale slot|wrong slot|reader and writer
- **areas**: vault,dex,lending,staking,proxy
- **programs**: any contract that addresses one logical value through a computed slot, offset or width in two places
- **mechanism**: M02,M04,M14,M26
- **exploit**: a writer stores the value at one slot or offset and the reader fetches another, so the reader acts on stale or zero data and the accounting silently drifts from the state the writer believes it set
- **test**: diff the writer's slot derivation against the reader's, then show the reader consuming a value the writer never wrote with the control that consumes the same value when both derive it identically
- **recovery**: one accessor owns the derivation, and every reader goes through it
- **corpus** (`storage slot offset writer reader mismatch`): 8 rows, critical 1, high 1, share 25.0%, untagged 1

### F26 — one shared key or lock reached by two unrelated actors

- **shape**: `\b(?:_lock|_unlock|locked|unlocked|global_lock|g_lock|reentrancyLock|collision|nonce|deriveKey)\b|\b(?:keyOf|hashOf)\(`
- **prose words** (what the write-up says when it is this class): shared lock|collision|global lock|reentrancy lock|same key|blocked other actor
- **areas**: vault,dex,lending,bridge,periphery
- **programs**: any global lock, nonce, hash or singleton key that two actors can reach at the same time
- **mechanism**: M03,M10,M12,M24
- **exploit**: a hash collision, a shared key derived without the actor, or a lock keyed by a value two actors can share makes one actor's action block, consume or corrupt the other's; the harm is a third party's stalled or mis-directed action, not the actor's own revert
- **test**: a second actor derives or collides into the key the first actor holds, then measures the first actor's action failing or paying to the wrong party with the control that completes under distinct keys
- **recovery**: the key binds the actor, or the lock is per-actor and cannot be entered twice by one actor
- **corpus** (`shared lock collision blocks other actors`): 36 rows, critical 8, high 2, share 27.8%, untagged 2

