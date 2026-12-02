# Impact directions — the five ways a target can be wrong

Operator rule (2026-11-24, m02470/m02471): a finding is only half described by its class and its band.
The other half is the direction: who acts, who loses, and whether the protocol itself is in the impact.
The hunt is for the problem that is impossible for the protocol to find — which means the direction whose
harm does not appear in the protocol's own books. Every audited folder dispositions all five directions;
a direction with zero rows creates a unit, it does not stay silent.

| id | direction | actor | who bears the harm | the protocol's own state sees it? |
|---|---|---|---|---|
| D1 | `P->U` | the protocol's own code path, no outsider step needed | any user | yes: the protocol's record changes with the harm |
| D2 | `U->U` | one unprivileged user | another unprivileged user | **no**: both sides' records are individually consistent, the protocol's books net to zero |
| D3 | `U->P` | one unprivileged user | the protocol (insolvency, budget, pool, reserve) | partly: the damage is in the protocol's own numbers, but only after the fact |
| D4 | `U->{U,P}` | one unprivileged user | another user and the protocol | **no**: the user's loss is invisible to the protocol and the protocol's loss is invisible to the user |
| D5 | `A->U{impact U,P}` | protocol code/function or a protocol authority (role, config, upgrade, oracle answer) | any user and the protocol | yes in principle, and that is why it hides: every monitoring surface shows an authorised call |

## What each direction asks

**D1 — protocol to any user.** The protocol's own accounting charges, freezes or mispays a user with no
outsider step. Ask: which user-visible number does the protocol compute from its own state, and when does
that computation stop describing the position? The protocol can see this one, so it is found by reading
the computation, not by hunting an attacker.

**D2 — any user to any user.** One unprivileged user's action changes the value or authority of another
unprivileged user, while every per-user record stays locally consistent. Ask: what does user B's next
step read that user A can write first — a share price, a queue position, a snapshot, a nonce, a slot, a
token balance the contract holds for B? The protocol's own state cannot tell the two apart, so a protocol
that monitors only its books reports "healthy" while B is being paid out of B's own value.

**D3 — any user to protocol.** The user's action costs the protocol itself: an unbacked credit, an
exhausted cap or budget, a reserve that cannot cover the next honest exit. Ask: which protocol-owned
asset (reserve, budget, cap, unallocated pool, future fees) can an unprivileged call consume without a
matching debit? The protocol sees this after the fact; the finding is the direction plus the missing
debit.

**D4 — any user to any user and protocol.** The composition: the same user action hurts both sides at
once, usually because one side's value is used to pay the other. Ask: when the harm lands, which two
books disagree, and whose figure settles the case? This is the highest-value direction because each
side alone looks fine.

**D5 — protocol code/function or authority to any user, impact on user and protocol.** A legitimate-
looking authorised path — a role-gated setter, an upgrade, an oracle answer, a documented admin rescue —
carries the harm to a user and to the protocol at once. Ask: what does the authority control that a user's
exit depends on, and what happens when it is exercised within its documented bounds? This is not
"centralisation risk": the claim is the concrete state where the authority's permitted action breaks a
user's ability to exit or be paid.

## Mapping to the problem classes

`problem_class=` says what is wrong (`accounting-state-corruption`, `unreachable-state`, `wrong-outcome`,
`insolvency`, `ordering`, `config`, `authority`, `value-capture`); `direction=` says who is on each end.
A `value-capture` claim is D2 by construction, which is why it pays zero novelty here. The directions that
need the most evidence are D2 and D4: the victim's own balance is the only witness, because the protocol's
records do not move.

## Folder discipline

1. At folder open, write the five rows into `TARGET-TYPE.md`'s `impact_directions:` field with the value
   exit each direction would need.
2. At folder close, the close note carries a per-direction count of rows and the reason for any zero
   (`direction_zero: D4 — no value exit in this folder where one user's action pays another plus the
   protocol; ticket=<what would produce one>`). A zero without a reason is a gap, not a pass.
3. A claim row carries `direction=` and `problem_class=`; the guard refuses a claim missing either.
4. When a folder genuinely has no surface for a direction, the unit that would create it is written to
   `CATEGORY-GAPS.tsv`, not omitted.

## The "impossible for the protocol to find" test

Ask, for each row: if the protocol ran its own monitoring on its own state, would this harm appear?
- if yes (D1, D3, D5), the finding is in the computation or the authority bounds, and it is findable by
  reading;
- if no (D2, D4), the harm is a transfer of standing between two parties whose records both stay valid;
  the only witness is the victim's balance in the victim's asset before/after, plus a control where the
  actor's step is removed. Those rows are the target.

## The five parts of an impact (operator 2026-11-25, m02176)

A direction is not an impact. "user -> protocol", "user to bla bla", "the pool is drained" name a
direction and nothing else; the sentence a claim carries has five parts, and `impact_chain` refuses the
claim until all five are present and located:

| part | field | what it must name | refused when |
|---|---|---|---|
| 1 problem | `problem=` | which identity the program maintains is broken (`sum(balances)==balanceOf`, `cap==consumed`, `rate*time==refill`, `reward_per_unit*balance==accrued`) | a symptom ("funds at risk") instead of the identity |
| 2 first actor + chain | `first_actor=`, `actor=`, `chain=` | the actor's nature from `config/role-natures.tsv`, and at least three hops **through the function**: user -> function -> state -> payout -> victim | fewer than three hops, or a chain that never names the function it turns on |
| 3 mechanism | `mechanism=`, `fn=`, `function_site=`, `rule=`, `logic=` | the mechanism id, the function, its `file:line` (checked to exist and to be inside the file), the rule that function must enforce, and the logic that breaks it (two sites, or one site plus the step) | unknown mechanism id, fabricated or past-EOF citation, "rule" that restates the symptom |
| 4 asset | `asset=` | the asset or authority that moves, denominated in the token or capability the victim held | "funds", "value", "the protocol" |
| 5 both books | `impact_user=`, `impact_protocol=` | the user's delta **and** the protocol's delta, each with a number, or `none because <reason>` when that side loses nothing, or `unmeasured: <the step that settles it> (ticket=...)` when the value exists but no harness can measure it yet | one side only, the same sentence on both sides, no number and no reason on either side |

`impact_chain` is the mechanical gate (plugins/dsh-claim-gates): `REFUSED exit=2` lists the missing part
by field name, `ALLOW exit=0` returns the five parts assembled. It runs before `severity_guard`, because
severity cannot be banded before the two deltas are named. Two worked examples from the 1inch round: the
paid HIGH is the erase-before-notify order (problem `sum(hook balances)` no longer describing the erased
account, chain through `removeAllHooks` -> `_removeAllHooks` erase -> `_updateBalances`, two different
losses on the two books); and the parked native-fusion freeze (chain through `process_create`'s
`transfer_checked` to the `process_cancel`/`process_fill` stubs, user delta `unmeasured: <localnet run>`,
protocol delta `none because` the escrow authority is the maker plus a PDA and the program owns nothing).

## Sources (multi-source research, m02471)

- Decurity, Typical vulnerabilities in LSD protocols — in-transit mint, slashing solvency, price sandwich.
- Decurity audit checklist for LSD (`github.com/Decurity/audit-checklists/lsd.md`) — the front-run
  withdrawal-credentials question, the 100%-collateral question, the reentrancy-in-withdrawal question.
- Corpus: 1,043 criticals, 775 finding-shaped, accounting 30% vs theft 13%; row 1418 (period-start
  entitlement), 3449 (era change with value still held), 2053 (unreachable state).
- OpenZeppelin research/news index — used only as a source locator; no claim rests on a marketing page.
- The workspace's own relay runs: periphery 14 rows / 0 converted, settlement 24 / 0, funding 42 / 0,
  resolvers 41 / 2 — the converted two were D2/D4 and had to be reframed as accounting/insolvency, which
  is the receipt for this matrix.
