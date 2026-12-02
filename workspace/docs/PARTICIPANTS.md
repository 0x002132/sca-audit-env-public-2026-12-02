# Participants — who must be in the room before a claim is a claim

A claim is a statement about three parties. The operator's model (2026-11-25): the attacker is a
user with no role who wants to stop something or make something; the other users are doing what the
flow documents; the protocol's trusted roles are honest. The attack is the chaos the attacker makes
the program admit *inside its own rules*, and the value that lands on a party who signed nothing and
misbehaved in no way.

`config/participants.tsv` is the table; `config/role-natures.tsv` is the taxonomy it is judged
against. Neither is prose: `judge()` (`plugins/dsh-audit-guard/index.js`) refuses a claim whose
participants are missing, unnamed, or of the wrong nature, and `actor_census`
(`plugins/dsh-blind-guard/index.js`) refuses a census that names no attacker, no ordinary user, or no
trusted-role set.

## The three, and what each may be

| participant | required | nature (from `config/role-natures.tsv`) | may not be | what it controls | the harm test |
|---|---|---|---|---|---|
| `U1` attacker | yes | `any-user`, `user-unprivileged` | any role nature (`owner-privilege`, `admin-trust-role`, `off-chain-signer`, `named-caller`, `self-only`, `internal`) | the transactions it sends and the funds it owns | the delta lands on a party that did not send the attacker's transaction |
| `U2` other user | yes | `any-user`, `user-unprivileged` | the same role natures | the documented flow it is using (deposit, fill, refund, withdraw) and its own funds | `U2` loses value or authority while behaving exactly as documented |
| `P` trusted roles | no (`trust=none`) | `owner-privilege`, `admin-trust-role`, `off-chain-signer`, `named-caller` | the unprivileged natures | the signed, attested or sequenced state it is trusted for | `P` behaves as documented and the harm still lands; if `P` must deviate the row is a centralization note |

A claim that needs `U1` to hold a role, `U2` to misbehave, or `P` to deviate is a configuration
requirement. It is `analysed` with `band_ceiling=`, never `converted`.

## The claim fields

```
participants=attacker=any-user;other=user-unprivileged;trust=admin-trust-role
chaos=<the rule the attacker makes the program break, in one sentence>
hidden_from=protocol|user|both
```

Both paid bands are legal: `band=CRITICAL` (critical-extreme: window|finality|composition, or
critical-hidden: theft|freeze|accounting|insolvency) and `band=HIGH`, which is **high-hidden only** —
it carries `level=high-hidden` and `precondition=<the state or step that must already hold>`, and its
`critical_shape` may not be window/finality/composition (those are critical-extreme by definition).
MEDIUM and below are refused and park; that is `severity_guard`'s band rule, measured on eight
controls in `.state/probe/band-test.mjs`.

- `chaos` is the program's own rule made to hold falsely — the arithmetic, the authorization, the
  ordering — not "the attacker profits". `value-capture` is refused as a `problem_class` for the same
  reason.
- `hidden_from` names who cannot see the problem from the protocol's own state: the protocol, the
  user, or both. The direction the protocol cannot observe from its own state is the hunt.
- A claim that rests on what the code cannot state (who holds a role, which signer is authorised, a
  deployed parameter) carries `settles=<SOURCES id>` and `off_chain=true`; `claim_judge` step 5c
  resolves the record. See `docs/SOURCES.md`.

## Worked example — relay `R-082`

`audits/relay-blind-20261123/COVERAGE.tsv:85`, package
`.dsh/findings/relay/an-order-s-caller-chosen-resolver-is-funded-with-another-order-s-unspent-input-o/`.

```
band=HIGH                                    level=high-hidden
precondition=an order is already funded and escrowed in the executor
                                             critical_shape=theft
participants=attacker=any-user;other=user-unprivileged;trust=none
chaos=the executor forwards its whole live balance to a resolver address the order never bound, so one
      order's funding pays a resolver name that arrived after signing
hidden_from=both                              (the order looks executed to the protocol; the residue
                                               is another order's unspent input the protocol counts as
                                               live)
victim=<the next user whose funded order the executor already holds>
victim_nature=protocol-user                   victim_delta=1.0 of the asset
```

Why `trust=none`: the harm lands with `RelayExecutor.sol:276-278` forwarding to a caller-chosen
address and `callResolver` absent from the EIP-712 digest at `:364-386`. No trusted role has to
deviate; the trusted role's *honest* signature is what leaves the address unbound. The trusted roles
in the room for this program — oracle signer, allocator MPC, security council — are recorded by the
program itself (`audits/relay-critical-20261125/SOURCES/relay-trust-model.md`).

## Refusals this produces, measured

`severity_guard` on a claim shaped like `R-082` with one field removed each time
(`.state/probe/participants-test.mjs`):

| mutation | refusal |
|---|---|
| no `participants` | `no participants: name the three who must be in the room …` |
| `attacker=owner-privilege` | `participants.attacker=owner-privilege is privileged: an attacker holds no role …` |
| `other=any-user` (same as attacker) | `participants.other equals participants.attacker …` |
| `trust=any-user` | `participants.trust=any-user is unprivileged …` |
| no `chaos` | `no chaos: name the rule the attacker makes the program break …` |
| no `hidden_from` | `no hidden_from: name who cannot see the problem …` |
| all three, `trust=admin-trust-role` | `ALLOW` |

Row level: `eval_rows` refuses a `converted` row whose `claim=` carries no `participants=`, no
`chaos=`, or no `hidden_from=` — the same contract at the ledger layer, so a claim cannot be written
in a report without them.
