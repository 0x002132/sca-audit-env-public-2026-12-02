# Chaos — what the attacker makes the program do, and who cannot see it

The three participants say *who* takes part (`docs/PARTICIPANTS.md`). This page says *what the
attacker does*: the fifteen chaos classes, the identity each one breaks, and which party cannot see
the state it creates. The table is data: `config/chaos.tsv`.

A claim names one of them in `chaos=CHnn` plus a sentence saying what it makes the program do;
`severity_guard` refuses an unknown id, a `problem_class` that disagrees with the row, and a
`hidden_from` that contradicts the row's `visible_to`.

## The fifteen classes

| id | class | identity broken | visible to | problem_class |
|---|---|---|---|---|
| CH01 | window-take | which step owns the value between two steps of another flow | neither | ordering |
| CH02 | finality-race | a component settles only after its dependency | protocol | wrong-outcome |
| CH03 | composition | two bounded defects compose into an unbounded loss | neither | accounting-state-corruption \| insolvency |
| CH04 | identity-break | `sum(balances) == balanceOf(pool)` | neither | accounting-state-corruption |
| CH05 | direct-theft | value belongs to the address that paid for it | neither | accounting-state-corruption |
| CH06 | permanent-freeze | every path that sets a state has a remover | user | unreachable-state |
| CH07 | claim-after-backing | claims are backed by value that has not left | both | insolvency |
| CH08 | authority-bypass | authority is enforced on every entry | both | authority |
| CH09 | config-delta | deployed parameters bound the reach | both | config |
| CH10 | signature-replay | a signed payload is valid once, on one chain, one target | both | authority |
| CH11 | revert-as-leak | a failed call reveals nothing the caller did not hold | protocol | ordering |
| CH12 | parallel-settlement | multi-component settlement is atomic | protocol | wrong-outcome |
| CH13 | library-divergence | one rule is evaluated the same way off-chain and on-chain | protocol | wrong-outcome |
| CH14 | event-versus-state | an indexer's record equals the on-chain state | both | accounting-state-corruption |
| CH15 | trust-role-deviation | the trusted role behaves as documented | both | authority (note-only) |

`visible_to` is the party that CAN see the state, so the mapping the gate enforces is
`user → hidden_from=protocol`, `protocol → user`, `neither → both`, `both → none`.

## The hidden classes and their research

CH11–CH13 are the "problems unknown to the protocol and to the user" the operator asked about, and
they are recorded as fetched sources (`<run>/SOURCES/`), not as opinion:

- **CH11 revert-as-leak** — a failed transaction still publishes its calldata, so a value that only
  exists to be rejected becomes public. Source: `web25-revert-leak`
  (`audits/relay-critical-20261125/SOURCES/`, 10,953 bytes, sha256 `06f3503b4aa7…`, quote
  "The blockchain remembers every failed transaction, and attackers read them too.").
- **CH12 parallel-settlement** — two components are submitted in parallel while the protocol assumes
  both land. Source: `web25-parallel-assumption` (same page, quote
  "Never assume parallel cross-chain calls will both succeed.").
- **CH13 library-divergence** — the off-chain verifier and the on-chain verifier implement one rule
  differently (`v = 0/1` and high-s accepted by go-ethereum, refused by OpenZeppelin), so a payload
  the backend accepts reverts on chain — which is CH11 again, by a different door. Source:
  `web25-offchain-blind-spot` (same page, quote "These are web2.5 vulnerabilities: bugs that exist not
  in the smart contract or the backend alone, but in the way of their interaction.").

The class exists because the gap between two correct components is nobody's code: the contract is
right alone, the backend is right alone, and the pair is wrong. That is also why the run-level
identity is stated before the hunt (`TARGET-TYPE.md`), and why an `unknown:` about a role, a deployed
parameter or a signature area is settled with `external_fact` before it is argued.

## How it is enforced

1. `chaos=CHnn <one sentence>` is required by `judge()`; `eval_rows` refuses a converted row whose
   `chaos=` carries no `CHnn`.
2. The row's `problem_class` must match the chaos class, so a freeze cannot be filed as accounting.
3. `hidden_from` must equal the row's visibility mapping, so "the user cannot see it" and "the
   protocol cannot see it" cannot be used interchangeably.
4. `participants=` must still name an unprivileged attacker, a different other user, and the trust
   set (or `none`) — CH15 is the one class where the trust set may be the actor, and its
   `problem_class` is note-only.

## Measured controls (`.state/probe/chaos-test.mjs`)

| case | verdict |
|---|---|
| `CH05 direct-theft`, `problem_class=accounting-state-corruption`, `hidden_from=both` | `ALLOW` |
| `CH11 revert-as-leak`, `problem_class=ordering`, `hidden_from=user` | `ALLOW` |
| `chaos=CH99` | `REFUSE — chaos=CH99 is not a row of config/chaos.tsv` |
| `chaos=` without an id | `REFUSE — names no class: every claim starts from a chaos_id` |
| `CH06 permanent-freeze` with `problem_class=accounting-state-corruption` | `REFUSE — breaks unreachable-state, not …` |
| `CH05` with `hidden_from=user` | `REFUSE — hidden_from=user contradicts chaos=CH05` |

## Use

Read the rows in the order the classes sit in the table: a row that takes value in transit (CH01,
CH03) is a timeline problem, a row that breaks a sum (CH04) is a sibling-writer problem, and a row
that hides in the seam between two components (CH11–CH13) is a research problem — the `unknown:`
that must be settled with a fetched source before the claim is written.
