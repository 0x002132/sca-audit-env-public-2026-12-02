# Critical only — the shapes that pay, and the method that makes them reachable

## The band (program-aligned priority without severity inflation)

Prioritize **CRITICAL** and **HIGH** first (`critical-extreme`, `critical-hidden`, `high-hidden`), and park Medium, Low, and Info in `CLAIMS.parked.tsv` on Critical-only contests while listing unconditional zero-precondition Medium/Low findings separately when the program pays tiered bands or the operator requests secondary coverage. A venue's own severity matrix and real-world impact govern the reported band: never inflate a bounded, edge-case, or lower-band defect into Critical just to bypass parking, and apply symmetric skepticism against false escalation as well as premature dismissal. Every candidate must maintain consistency across source logic, live runtime parameters, permissionless production lifecycle, realistic market/economic state, and cross-user impact under normal user protections.

Three shapes pay:

1. **CRITICAL — extreme-hidden.** Value or authority that moves in the WINDOW between two steps of
   another actor's flow (across transactions), in the DISAGREEMENT between two components about when
   one state becomes final, or in a COMPOSITION of two individually bounded defects. Per-bounds probes
   cannot see it: each half passes its own check.
2. **CRITICAL — primary.** Direct theft of user principal, or a permissionless permanent freeze of user
   principal.
3. **CRITICAL — accounting corruption (operator 2026-11-24).** The program's own arithmetic stops
   describing the system: a rate, percentage, index, cap, budget, reward-per-unit or credit/debit pair
   no longer matches the state it prices, so claims and assets diverge and the loss lands on whoever
   settles next. The victim is the pool, its depositors or the next user; the measured object is the
   identity that breaks (assets vs claims, sum(balances) vs custody, declared cap vs consumed, rate ×
   time vs refill), not the attacker's gain. Insolvency and bad debt are this shape: the venue matrix
   already prices `S4 (total fund theft / protocol insolvency)` as critical and "bad debt" inside high.
   A wrong percentage is a value delta in the victim's asset, and it is measured exactly like theft:
   victim balance before/after in the victim's own token, plus a control timeline with the defect
   removed.

A claim names which shape it is: `critical_shape=window|finality|composition|theft|freeze|accounting|insolvency`.
The guard refuses a claim that names none, and refuses a bounded loss that has not been composed.

Measured 2026-11-24 (operator correction): across the three relay first-visit folders (periphery 14
rows, rate-limiters 24, funding pools 42) the arms converted 0 of 80 because every candidate was
framed as "who steals what"; the accounting deltas they had already measured — 400e18 of a sponsor's
budget consumed by a refund, 100e18 unattributed and unremovable, 200e18 drawn against a documented
100e18 whole-order ceiling, 50e18 of rebase divergence — were parked as `analysed` pieces. Those are
the accounting shape: they are bandable when the broken identity can drive insolvency or a wrong
rate on a live path, and the row must state the identity, the victim and the measured divergence
instead of waiting for a thief.

## The hunt is not a thief hunt (operator 2026-11-24)

A value capture is the default shape and the easiest one to find: an address ends with more than it
started, which every routine audit already looks for. The band here is the opposite — a problem the
routine audit never writes because nobody is skimming. The same executed timeline can carry both
readings, and the claim states the problem reading, not the skimmer's gain:

| problem_class | what is wrong | victim |
|---|---|---|
| accounting-state-corruption | a stored identity no longer describes the assets it prices (credit without debit, cap without consumption, index without accrual) | the pool and its depositors |
| unreachable-state | value or authority enters a state no function can move again (orphaned residue, unclaimable credit, dead config) | the depositor whose value is in it |
| wrong-outcome | a legitimate user's flow completes with a different result than the code's own arithmetic says (over-refund, under-credit, wrong leg, wrong decimals) | that user |
| insolvency | spend and credit diverge so a later honest exit cannot be paid | later depositors |
| ordering | the same two inputs produce a different state depending on which lands first, and one order is unrecoverable | whoever lands second |
| config | a deployment or setup parameter makes a path dead or a rate wrong | users of that path |
| authority | a key that should not be able to move value can, with no time gate | principal owners |
| value-capture | someone ends with value another party paid | the payer |

`value-capture` pays zero novelty in this program: it is the family every auditor already hunts. A
converted claim carries `problem_class=` (one of the eight) and the row's harm is written in that
class's terms; a claim whose harm is only "attacker gains X" is `analysed`, not converted. The
witnesses are still required (executed trace, control, victim delta in the victim's asset) — the class
changes what the row calls the harm, not what it measures.

Measured 2026-11-24 13:20: of the twenty-two claims this program converted across five folders, the
last two (relay call-resolvers W02, T08) were the only ones framed as a capturer's gain; the operator
rejected that frame and both were re-filed as `accounting-state-corruption` / `insolvency` with the
pool as victim and "no recoverer" as the harm. The four folders before them converted 0 and parked
their accounting deltas as pieces — that is the opposite failure, and the table above is what turns
those pieces into claims.

### The second axis: impact direction (operator 2026-11-24, m02470/m02471)

`problem_class` says what is wrong; `direction` says who acts and who loses. Five directions, and every
folder dispositions all five (`docs/IMPACT-DIRECTIONS.md`):

| id | direction | the protocol's own books see the harm? |
|---|---|---|
| D1 | `P->U` protocol to any user | yes — found by reading the computation |
| D2 | `U->U` any user to any user | **no** — both records stay locally valid |
| D3 | `U->P` any user to the protocol | after the fact |
| D4 | `U->{U,P}` any user to user and protocol | **no** — each side is blind to the other's loss |
| D5 | `A->U{impact U,P}` code/function or authority to a user, impact on user and protocol | yes in principle, hidden because every monitor shows an authorised call |

The hunt is the direction the protocol cannot observe from its own state: D2 and D4. A converted claim
carries `direction=` (refused by the guard without it), a row that only demonstrates a capturer's gain is
D2 and pays zero novelty, and a folder with zero rows in a direction writes the unit that would create
one into `CATEGORY-GAPS.tsv` instead of leaving the direction silent.

## How an impossible critical becomes easy

The impossible shape is not found by looking harder at one function. It is built, in five steps, each
one a tool call rather than an intuition.

1. **Inventory the bounded defects first.** Every row that closed as "bounded", "dust", "fee-sized",
   "admin-gated", "self-service", "fail-closed" is a PIECE, and the ledger already holds them.
   `axiom_report` §2 (coupling), §4 (interleaving windows), §7 (unbound recipient), §8 (persistence
   destination) and `line_attention` name the states with more than one writer — those are the joints
   where two pieces meet.
2. **Enumerate windows, not functions.** A window is a pair: a step that writes state and a step that
   reads it as final, with an external call, a queue, an epoch, a cache TTL, a settlement mark or a
   second transaction between them. `slice_packet` prints the execution path and the state the path
   writes or reads outside the function; `docs/hunt-interaction-timing` (skill
   `hunt-interaction-timing`) carries the shapes. Ask of every pair: who can insert a step here, and
   whose value reads the stale half.
3. **Ask which side is final.** When two components disagree, one of them is authoritative and the
   other's writes are provisional. The critical is the moment a third party's value is priced off the
   provisional side after the authoritative side moved. `RelayOracleV2.markExecuted` marking before the
   action loop, `attestation-cache` resolving a waiter with the value it just inserted, `active_id`
   settling before the swap: each is a finality edge, and the question is identical at every one.
4. **Compose two bounded pieces into one unbounded delta.** State the pair, the shared state, the
   ordering, and the delta that only exists when both land. If each is worth `x` and `y` and the
   composition is worth `x - y` or `x + y` on a party who signed nothing, the composition is the claim;
   the pieces stay as evidence rows.
5. **Prove it with principal, not yield.** The fixture moves user principal (deposit, shares, redeemed
   collateral) and shows a party who signed nothing short by the amount. A fixture that moves fee yield
   is a piece. The band follows the deployed system: `deployment=live|not-applicable` for a claim,
   `latent` ceils at MEDIUM (`audits/ember-20261123/LEAD-RULING-atomic-liquidity-band.md`).

The closing sentence of every `analysed` row is a construction order, not a shrug:
`compose_with=<row|state>: <the step a second actor inserts, and the value that reads the stale half>`.
A row whose composer is not named is unfinished work.

## A problem, not a gap (operator 2026-11-24)

The object is a PROBLEM the program has, not a hole the code visibly leaves open. A gap is shaped like
the code: a missing check, an unchecked return, an unlocked setter — visible by reading one function,
and the venue's own history shows those pay nothing on review. A problem is a behaviour the program has
while every check passes: two parts that disagree about a state, a value bound at one moment and settled
at another, an accounting identity that holds per call and fails per flow. The distinction is mechanical
at the row: a gap row quotes a line and says what is missing there; a problem row names two sites (or one
site and one step), the shared state, and the order that makes the program's own arithmetic wrong.
`docs/FLOW.md` calls the two token kinds observation and verdict; a problem row carries both, and its
`compose_with=` names the other half.

## The contract half and the web half (operator 2026-11-24)

Half the effort is the smart contract and half is the web — the off-chain service, keeper, signer, script
and deployment configuration that sets what the contract then treats as final. The split is per round and
it is a roster fact, not an intention: `team_status` prints each arm's lane and instrument, and a run
whose arms all sit on one half is a one-sided round. Measured 2026-11-23: every cetus arm sat on the Move
half (60 rows, 0 claims) and the one ember candidate that reached a measurement needed the deployment
records to be capped — the off-chain half is where the parameter that decides a band lives.

A web-half arm has the same obligations as a contract arm: `file:line` evidence, an executed or measured
pair, a victim who is not the actor, `deployment=` on a claim, and a named mechanism. It cannot claim a
row on a contract file and it cannot borrow the contract half's measurement as its own.

## Prominence is not a unit (operator 2026-11-23)

A site is never chosen because it is large, central, most-called, core/main/engine, first in a map, or
because it looks strong: that is the default direction this workspace refuses. A unit starts from a
mismatch row of `TARGET-TYPE.md`, from a state writer whose reader disagrees about when that state
becomes final, or from a composition pair the ledger already holds; the row names the layer it tests
(L1 function, L2 usage, L3 cross-component window, L4 input/output). A structural ranker is a candidate
pool only after the mismatch list is exhausted, and `site_order_audit` refuses a ledger whose head
concentrates in the most-connected file. Measured 2026-11-23: the nado run's first five rows were all
`Clearinghouse.sol` (in-degree 17, the most-named file in scope) with 0/5 rows naming a mismatch or
layer, because the brief told the arm to run `thinking.py hard` first.

## Threat model (operator 2026-11-18, after two venue Informative closures)

The adversary is an UNTRUSTED actor — any address with no role, no stake in the trust set. Trusted
parties (admin, sequencer, operator, verifier, resolver-as-onboarded-operations) are HONEST by
assumption: their deviation is a centralization note (VR-18 / "sequencer-trust scope"), never a
finding. A PoC that calls an engine directly (prank, direct state writes) instead of walking the
production path with untrusted actors only is a CONSTRUCTED ORDERING — the venue closes those
Informative regardless of the code observation being true. Before banding anything, ask: can an
untrusted address arrange this in the production flow without any trusted party deviating? If no, the
row is a defense-in-depth note, not a band. Two receipts: the tick-window report and NADOSC-747 (both
Informative, both with the code observation confirmed by the vendor).

### Consent is the signature, not the call path (measured 2026-11-24)

A route the victim signed is consented code, however deep the next call goes. The refusal test is
mechanical: list every target in the user-signed call list, then show the attacker's address in none
of them AND in no signed target's constructor or stored state. If the attacker deployed a contract the
user signed — even one hop up, e.g. `new Aggregator(attackerPool)` as `calls[i]` — the attacker is
caller-chosen and the row is a hardening gap, not a third-party claim. Measured cost of getting this
wrong in relay r9: two lanes filed CRITICAL conversions (a deeper-hop sweep and a second-entrypoint
re-entry) that both rested on an attacker-deployed signed target; both were refused with the fixture
line as the receipt. A third-party claim needs a callee the user neither signed nor submitted — a
token, pool or hook one hop below an honest signed target.

## A severity refusal is a routing event

A `severity_guard` REFUSAL naming a precondition, a self-side step, a missing deployment, an unrealistic parameter regime, or a revert routes the claim either to its genuine compositional form (if an unprivileged actor can actually bypass each link under live runtime rules) or to honest downgrade/parking under the program's severity matrix — never to severity inflation. Check the program's own in-scope list before concluding "not a finding".

## No such thing as "enough"

A close is a coverage record — numbers, gate exits, named gaps — never the end of the hunt. The words
"cukup", "sudah cukup", "selesai", "enough", "done" as a stop are defects in any workspace-owned file
(`directive_lint.py` refuses them); the hunt resumes from the gap list, the flow maps' unresolved
edges, the composition pairs in the ledger, and the unit queue. Coverage is a ratio; the hunt is a
direction.

## Privilege is a closure, not a guard (2026-11-21)

A claim is refused because of the ACTOR, not because of the modifier. The venue's own rule (Code4rena
severity classifications, fetched 2026-11-21): trusted roles are assumed honest, direct misuse is QA,
and **"Privilege escalation issues are judged by likelihood and impact"**, while "any execution
scenario involving privileged functions ... may be classified up to a medium severity level". So the
question is never "does this function have a guard" but "can an untrusted address obtain the
capability that guard demands".

`privilege_closure` (`scripts/privilege_closure.py`) answers it per value exit and reports what
follows: `unprivileged` (no capability), `capability-open` (a permissionless path grants, transfers or
initializes the capability — the escalation path is the evidence), `capability-init-window` (first
caller of a public initializer; a deployment read settles it), `capability-closed` (trusted role; a
centralization note, never a converted row), `guard-weak` (`tx.origin`), `unknown` (settle with
`scripts/reach.py`). It follows forwarding (a setter that calls a guarded callee is closed) and
recursion to depth 3 (OperatorCap ← add_operator ← AdminCap ← init).

Measured 2026-11-21: ember 49 value exits → 22 unprivileged / 15 closed / 12 unknown / 0 open (the
`bridgeMint` chain closes through `onlyAdmin(caller)`); cetus Move 101 exits → 5 init-window / 4
closed / 42 unknown; positive control → `capability-open` at the unguarded `setBridge` line. Details,
six limits and the ladder: `docs/privilege-closure.md`.