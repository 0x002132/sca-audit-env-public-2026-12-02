# Prompt research — how an audit arm is asked to find the hidden critical

This page is the research track the Lead maintains across rounds. It is plugin/markdown only: the
prompt that an arm receives is content, and every claim about a prompt tier must be backed by a
measured round, not by an opinion about prompting.

## The research question

Which prompt makes a blind arm find the defect that the other arms did not find — the non-family,
extreme-novel CRITICAL — without making it fabricate one? The measured failures say the bottleneck
is not effort:

- 1inch r9: two arms, 75 rows, executed 9/9 and 7/7 tests, 0 converted, because every in-lane
  mismatch row sits on `SUBMITTED-MARKS.tsv` prior art (`audits/1inch-r9-20261124/ROUND-CLOSE.md`).
- v4lend calibration: 10 arms, 113 rows, 0 converted against 15 confirmed rows; the rows measured
  the attacker's delta while the confirmed rows measured the victim's standing
  (`docs/TARGET-LEVEL.md`, the victim-delta rule).
- Generation yield: 42 of the 46 recorded conversions sit on a ledger today's row gate refuses
  (`docs/GENERATION-YIELD.md`, "Gate validity").
- Corpus: 11,645 critical/high rows, PoC code in 49.8%, captured output in 2.6%
  (`config/corpus-reuse.json`) — most published criticals are shapes with prose, not executed proof.

So the prompt has to change what the arm *measures*, not how hard it looks.

## The ladder

Each tier is a block added to the arm prompt, in this order. A tier is kept only when the next
round's measured number moves (converted rows, or executed-evidence rows at fixed row count). The
current live tier is recorded at the bottom.

### P0 — baseline (method, unit, mode)

The brief already carries: unit = mismatch row or state writer, not a file; mode = one of
execution/differential/invariant/window/capability; map before hypothesis; row contract with
`pre`/`attempt` as token sets; no judge artefacts; run `eval.py --rows` on your own ledger before
reporting. This tier produces rows but, measured on 1inch r9 and v4lend, not claims.

### P1 — victim standing (added after v4lend)

> For every candidate, name the party who pays after your step and who did not sign it. Measure
> that party's balance before and after in the same timeline, in the asset they hold, and run the
> same timeline with your step removed as the control. The attacker's gain may be zero: a claim
> stands on the victim's next move — what their flow does next, whether the state they consume
> re-arms, and what it costs them to make themselves whole. If the only loser is a party who signed
> the parameter that broke them, record analysed with the measured number, not converted.

### P2 — state machine and window (added after 1inch r9)

> Before reading any function as a unit, draw the two-step timeline for the state the candidate
> touches: writer A at line X, reader B at line Y, and the call or keeper step between them. Ask
> which component treats the value as final first. Hunt only the windows where the two steps are in
> different transactions, different actors, or different components; a window where both sides are
> the same signer is self-harm. Execute the ordering, do not argue it: the 1inch getter window was
> refuted by `StateChangeDuringStaticCall`, not by prose.

### P3 — composition (added when a single defect reaches only MEDIUM)

> A bounded loss is a piece, not a result. Name the second defect the piece must land with so the
> pair moves value or authority: a fee leak plus a stale index, a queue entry plus a price refresh,
> a removal plus a re-admission. Write `compose_with=<row or site>` and measure the pair in one
> timeline. If the pair cannot be executed, the row is analysed.

### P4 — adversarial self-rebuttal (added before any conversion)

> Write the strongest refutation of your own claim before filing it: the guard that would stop it,
> the actor who would have to co-sign, the state that cannot be reached, the exit that recovers the
> loss. Then test that refutation, not the claim. A claim that dies to its own strongest refutation
> is analysed with the refutation's file:line; a claim whose refutation fails is the candidate.

## Anti-patterns (measured, not stylistic)

- **Checklist priming.** Handing an arm F01–F26 as a list makes it fit a class to a site. The brief
  lists the classes as questions to derive from code, and the row must name the class after the
  mechanism, never before.
- **Attacker-delta rows.** A row whose only number is the attacker's gain dies at band. v4lend: 9 of
  11 rows.
- **Prose in `pre`/`attempt`.** Coverage becomes 0.00 and the row is refused; 50 rows in 1inch r9
  died this way before both arms were told to run the gate themselves.
- **Confirmation from prior art.** A shape on `SUBMITTED-MARKS.tsv` pays zero however exact the
  arithmetic; the prompt must require the marker before the write-up, not after.
- **Hedging.** "might", "possibly", "likely" in a row is a refusal by `hedge_lint.py`; the arm has to
  write `unknown: <what settles it>` plus the command instead.
- **Depth mistaken for consent.** An arm that moves the attacker one hop below the signed call list
  and asserts "the attacker is absent from the signed array" has usually only moved the address, not
  the trust. Measured in relay r9: two lanes filed CRITICAL conversions (a deeper-hop pool, and a
  callee that re-enters a second proxy entrypoint) where the test itself deployed the attacker's
  contract as a signed `calls[i]` (`new Aggregator(attackerPool)`), so the victim's signature still
  covered attacker code. The self-check is mechanical: list every signed target, then show the
  attacker is in none of them and in no signed target's constructor or state. A conversion whose
  fixture cannot show that is `analysed` with the executed trace kept.

## Escalation trigger and capture

When an arm returns a converted row (or a HIGH/CRITICAL candidate that clears claim_judge):

1. record the exact prompt block set it ran, its target type, and its row/claim count in this page;
2. add the successful shape as a worked example to the next round's brief (a positive exemplar,
   never the answer);
3. keep the tier only if the next round holds or raises executed-evidence rows at the same row
   count.

## Per-program-type questions that pay

From `docs/GENERATION-YIELD.md` (lending/vault first passes 12% and 9%, perps 5.3%, dex 2.9%/0.3%):

- **vault / lending**: who is the last writer of the share price between deposit and withdrawal; who
  absorbs bad debt; does a removal path leave the sum describing a state the code cannot reach.
- **perps / order matching**: which side of a partial fill is re-read after the external call; does
  a settlement accept a fill the signed bound no longer covers.
- **dex / amm**: invariant re-check after the state update; fee deducted then booked as received.
- **bridge / escrow**: which component declares finality, and what the other side does when the
  declaration is wrong.

## Measurement ledger

| tier | round | target | rows | valid | executed | converted | kept |
|---|---|---|---|---|---|---|---|
| P0 | 1inch-20261124 | 1inch | 307 | 307 | 64 | 0 | baseline |
| P0+gate-selfcheck | 1inch-r9-20261124 | 1inch | 75 | 75 | 23 | 0 | yes (rows now honest) |
| P1 | v4lend calibration (research only) | lending | 113 | - | - | 0 | yes (research material) |
| P2 | nado-r9-20261124 (win arm) | nado | 14 | 14 | 4 | 0 | yes (marker discipline held) |
| P2 | nado-r9-20261124 (mech + triage arms) | nado | running | | | | pending |

Live tier: P2 is on all three nado arms (win = audit, mech = mechanism, triage = claim gates). The
win arm's 14 rows are 14/14 valid with 4 executed Foundry tests and 0 converted because the lane's
only value window is prior art (SUBMITTED-MARKS `prior-art:operator-OS-13-in-review`, NADOSC-188 out
of scope, receipt in `audits/nado-r9-20261124/arms/win/NOTES.md`), not because the shape was missed.
The measured victim cell is the withdraw-pool liquidity: fast withdrawal of 100.000000 USDC at idx 11
leaves `pool_deficit_raw = 99900000` and `fee_kept_raw = 100000`, while the control that settles at
the marked idx restores the pool to `1_000_100_000`. P3/P4 are written but not measured, so they are
not claimed as improvements.

Next folder (one folder at a time, operator m00637): the relay-periphery folder is live with its own
triad; the perp/spot PnL settlement boundary (`EndpointTx SettlePnl -> Clearinghouse._settlePnl ->
PerpEngine.settlePnl -> spot updateBalance`) is closed with nado and is not reopened.

## The web2.5 seam — external research that changes the question

Source: Decurity, "A Web2.5 Vulnerability Story: Between Backend and Onchain" (2026-01-15,
https://www.decurity.io/research/a-web2-5-vulnerability-story). External data, not our corpus, and not
a claim about any target. The case: a cross-chain stablecoin swap where the backend validates a session
signature with Go's crypto library and the contract validates it with OpenZeppelin ECDSA. Both are
correct in isolation, and the mismatch is the bug — `v = 0/1` and a high-`s` signature pass off-chain
and revert on-chain; the reverted transaction is public, so its calldata leaks the plaintext secret;
with the secret public the attacker claims the destination leg and refunds the source leg after the
timeout. A second path needed no leak: the backend submits both legs in parallel, so one leg can settle
before the backend learns the other failed.

The question this adds to every protocol with a backend, relayer, sequencer or keeper:

1. **Same value, two rule sets.** Which value does the off-chain component read from the chain (event,
   calldata, receipt) and which does the contract read, and do they apply the same rules (library,
   `v` convention, low-`s`, decimals, address derivation, chain id)? A seam exists where the two rules
   disagree on inputs one side accepts.
2. **A revert is still a leak.** What does the off-chain component do when its own transaction would
   revert: does it broadcast anyway, and does the calldata carry a secret, a signature, a recipient or
   an amount that becomes the attacker's input? Simulation before broadcast is not a defence if the
   two sides are sent in parallel.
3. **Two sides in flight.** Are two legs (two chains, lock and claim, deposit and credit, submit and
   execute) submitted in parallel or before the first is final? Then ask which side the protocol treats
   as final first, and what the other side does with the state the first one left.
4. **Event before value.** Does the off-chain credit derive from an event the contract emits before the
   value has actually moved or settled (declared amount vs measured delta, emit before transfer, event
   on a path that later reverts)?

Relay is exactly this shape (hub credit derived off-chain from a deposit event, relayer submission,
sequencer-signed batches), so the seam questions are first-class for its folders — alongside TARGET-TYPE
mismatch rows M3 (emitted amount vs received) and M4 (`id` vs token unbound).

## The question the critical corpus actually asks (measured 2026-11-24)

Read all 1,043 CRITICAL rows' metadata and 32 full bodies; the detail is in
`docs/CRITICAL-CORPUS-READ.md`. Two numbers change the prompt:

- Only 10.4% of critical rows describe a theft; 24.9% are accounting, 2.2% insolvency/bad debt, 10.4%
  freeze/DoS, and 38.3% governance/consensus/validation-bypass with no fund-move word at all. A prompt
  that asks "who steals what" addresses one tenth of the corpus.
- Among 282 near-duplicate-title pairs (Jaccard >= 0.6 over title vocabulary), the automated class tags
  disagree in 271 of them (96%). The same words describe different roots: `Voter.poke` is three
  different criticals (missing epoch modifier, no access control, wrong boost recalculation), and
  `VestedZeroNFT.split` is three more (mint a stealing NFT, direct transfer, wrong ownership check).

So the ladder's P1 (victim standing) gains one antecedent, and every tier asks it before "who gains":

**Which identity does the program maintain on one path, and which sibling path changes one side of it
without the other?** State the identity (`sum(claims)==supply`, `reward_per_unit*balance==accrued`,
`totalVoting==sum(votes)`, `cap==consumed`, `custody==balances`), name the two writers, say who settles
next, and measure that party's own-token delta with a control. The corpus is a phrasebook for the
identity, not an answer key for the defect.

## P5 — problem-first (operator 2026-11-24, m02251)

The operator re-cut the frame after the relay call-resolvers folder: "bukan hunting area untuk maling
duit ... tapi nyari masalah masalah yang mustahil di temukan". Measured trigger: of the twenty-two
claims this program converted, the two most recent (W02, T08) were framed as a capturer's gain; the
three relay folders before them converted 0 of 80 and parked their accounting deltas as pieces. Both
readings miss the target.

The tier: a converted claim carries `problem_class=` (accounting-state-corruption | unreachable-state |
wrong-outcome | insolvency | ordering | config | authority | value-capture). `value-capture` is the
default shape and pays zero novelty; the claim states the state that is wrong, the record nothing can
be concluded from, the legitimate flow that completes wrong, or the value nothing can move. Witnesses
are unchanged (executed trace, control, victim delta in the victim's asset) — the class changes what
the row calls the harm.

Receipt: relay-resolvers-r9-20261124 W02 -> `accounting-state-corruption` (pool credit without a
matching debit, `no_recoverer=`), T08 -> `insolvency` (external value spent without a credited token,
second size 20/45 as variant T09); folder gates all green after the reframe. The rule is mechanical in
`plugins/dsh-audit-guard/index.js` judge() (problem_class required, value-capture refused) and always-on
in the `audits-discipline-habit` prompt section; the contract table is `docs/TARGET-LEVEL.md` "The hunt
is not a thief hunt".

## P6 — custody in transit: value held by A for B across a boundary

The operator described the shape from reading the 700+ criticals: "dana dari B ke tahan di A selama bla
belum atau sudah di mulai" — B's value sits in an intermediate contract A for a window, and whether it is
before or after the operation started decides who owns it. Researched (web_fetch works; `web_search` is
unconfigured): Decurity's LSD paper
(https://www.decurity.io/research/typical-vulnerabilities-in-lsd-protocols) carries the class in three
concrete bugs — staker ETH accumulates in `frxETHMinter` until 32 ETH, a node operator front-runs
`DepositContract.deposit()` with their own withdrawal credentials so the in-transit 33 ETH belongs to them;
slashing means the ETH held is lower than the derivatives issued (custody < claims across the boundary);
and a price update can be sandwiched between deposit and burn. The corpus agrees: row 1418 (claims paid
from what the vault held at the start of the period), row 3449 (a new era triggered while value is still
held in the previous one), row 2053 (unreachable state LIQUIDATION_IN_PROGRESS), rows 46/80 (epoch
transition versus reward claiming).

The tier (questions, in this order):
1. Who is the intermediary A, which party B owns the value while A holds it, and what starts/ends the
   window (deposit confirmed, epoch, settlement, finalize, activation)?
2. Which side of the boundary reads the balance: the entitlement at start, the balance at end, or a
   snapshot taken once? Name the state that records ownership and the moment it is written.
3. Can the window be entered or left by someone other than B (front-run the deposit, donate to move a
   share price, trigger the era/settlement early), and what does A's balance mean then?
4. When the window closes without the operation completing, what moves the value — is there a remover
   (`removers=`), and does the accounting still count it as B's?
5. Does the record describe the value at every instant (in transit = custody for B) or only at the ends?
   If only at the ends, the in-between state is the finding: `problem_class=unreachable-state` or
   `accounting-state-corruption`, victim = B, harm = the value that A's books cannot return to anyone.

Skill: `.dsh/skills/transit-custody-boundary/`. Not a new problem class — it is the ordering/identity
question applied at a custody boundary, so P5's class list is unchanged; the tier supplies the four
questions that find it.

## P7 — impact direction and multi-source research (operator 2026-11-24, m02470/m02471)

The operator's second axis: the protocol must find problems it cannot see from its own state, and the
impact direction decides whether that is true. Five directions, every folder dispositions all five
(`docs/IMPACT-DIRECTIONS.md`): `P->U` protocol to any user; `U->U` any user to any user; `U->P` any user
to the protocol; `U->{U,P}` any user to user and protocol; `A->U{impact U,P}` protocol code/function or
authority to a user with impact on user and protocol. D2 and D4 are the hunt: both sides' records stay
valid, the protocol's books net to zero, and only the victim's own balance can witness the loss.

Tier: every converted claim carries `direction=` (guard refuses a claim without one, or with a name
outside the five); every folder close carries a per-direction count and the reason for a zero; a
direction with no reachable surface writes the unit into `CATEGORY-GAPS.tsv` instead of disappearing.
The row's `problem_class` answers "what is wrong", `direction` answers "who acts and who loses", and the
two must agree (a pure value capture is D2; a credit without a debit on the pool is D4).

Research protocol (m02471: "data dari internet bukan cuma 1 web"): cross-check a shape across at least
three independent sources before it becomes a question — a vendor write-up, a public audit checklist, and
the local corpus — and record the sources with the tier. Measured this round: Decurity's LSD paper (the
front-run withdrawal-credentials bug, slashing solvency, price sandwich), Decurity's public LSD checklist
(`github.com/Decurity/audit-checklists/lsd.md`: the same front-run question as checklist item 1), and the
corpus (rows 1418, 3449, 2053, 46/80). The three agree on the mechanism, which is why
`transit-custody-boundary` was written; the OpenZeppelin research index was fetched only as a locator and
no claim rests on it. `web_search` is unconfigured in this session, so all of this is direct fetch; the
next round adds Code4rena/Sherlock/ConsenSys write-ups by URL when the arms report a candidate.
