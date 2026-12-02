# Anti-"maybe" — a relation answer with an exit code

Written 2026-11-21 for the operator's core complaint: "dalam mode kerja langsungai itu sering bilang
*maybe ini terhubung ke sini* — itu kelemahannya". This file records the failure, the reason it
happens, and the mechanism that refuses it.

## 1. The failure, stated exactly

An audit sentence of the form "A kemungkinan memanggil B" (or "B memanggil A") is not analysis. It is
a **recall attempt**: the model tries to hold a call graph in working memory, fails, and reports the
failure as a probability. Two directions are possible and the sentence names neither, so the reader
cannot tell which arrow the code proves.

## 2. Why it happens (the human comparison the operator asked for)

Humans forget too — that is why they build **external memory**: a notebook, a checklist, a compiler.
The difference is not intelligence, it is that a human does not answer a graph question from memory
when the graph is written down. An agent does, because:

- the call graph never enters the context window (a 121-function repo needs ~500 edges; nobody
  pastes that into a prompt),
- a rule that lives only in prose (`AGENTS.md`) is loaded, then pushed out by tool results — the same
  decay a human has, without the habit of checking the notebook,
- and there is no body: no compiler error, no failing test, nothing that physically hurts when the
  claim is wrong.

So the fix is not "try harder to remember". It is **an artifact plus a command**.

## 3. The three-layer rule this workspace now follows

| layer | holds | decays? | who reads it |
|---|---|---|---|
| intent | `AGENTS.md`, `docs/*.md` | yes (context pressure) | the model, once per turn |
| data | artifacts on disk: `callflow.json`, `COVERAGE.tsv`, maps | no | tools |
| enforcement | a script with an exit code, wrapped by a tool | no | the model, at the moment of the claim |

The rule: **a rule that must not be violated lives in layer 3**, because a model can forget a
sentence but cannot skip a command whose failure is returned to it. Layer 1 explains why; layer 2 is
what layer 3 reads.

## 4. The mechanism: `relation`

One implementation of the answer, `scripts/relation.py`; one thin registration, the `relation` tool
in `.dsh/plugins/harness-relation/`. The script reads the call-flow index that
`scripts/repo_flow.py` writes (`callflow.json`, schema `repo-flow/1`).

```
python3 scripts/relation.py --index maps/aqua/callflow.json --a quoteExactIn --b _getInAndOut
XYCSwap.quoteExactIn -> XYCSwap._getInAndOut: FOUND (1 hop)
  examples/apps/XYCSwap.sol:48 quoteExactIn --_getInAndOut--> XYCSwap@examples/apps/XYCSwap.sol._getInAndOut@176
```

Four answers, no fifth:

| answer | meaning | exit |
|---|---|---|
| `FOUND (n hops)` | directed path exists, every hop printed with `file:line` and the method name | 0 |
| `NO PATH within depth d` + `reverse: FOUND — the direction you assumed is backwards` | the relation exists, the claim had the arrow backwards | 0 |
| `NO PATH within depth d`, reverse also empty, with the start's callee count | bounded negative: the absence is scoped, not absolute | 0 |
| `UNRESOLVED … reason=<r>` | the source has a call site the resolver could not type; the tool prints the `file:line` that settles it | 0 |
| `REFUSED` (ambiguous symbol / unknown symbol / missing index) | the question was malformed; the tool lists the candidates or the build command | 2 / 3 |

The tool returns `exit=<code>` plus the script's stdout verbatim. It never summarises, because a
summary is where the hedge comes back.

## 5. Measured on this workspace (2026-11-21)

`maps/aqua/callflow.json`: 121 functions, 483 edges — 41 internal, 167 external, **275 unresolved**
with a reason for each (`non_contract_receiver` 184, `no_target_method` 67, `unknown_type` 16,
`no_internal_target` 3, `unknown_receiver` 3, `non_contract_type` 2). The unresolved bucket is the
honest boundary of the tool: on those sites the answer is `unknown: <file:line> + reason`, never
"maybe". Reducing 275 to a handful is the map's job (`scripts/code_map.py`, typed receivers), not the
answerer's.

Verified live in this environment: the model called `relation`, got `exit=0` and the one-hop
edge above. Verified refusals: `--a mint` (2 candidates) → exit 2 with both `file:line`;
unknown symbol → exit 2; missing index → exit 3 with the `repo_flow.py` command.

## 6. How a new target gets this

```
python3 scripts/repo_flow.py --source targets/<repo> --out maps/<name>/callflow.json
python3 scripts/relation.py --index maps/<name>/callflow.json --a <fn> --b <fn>
```

With exactly one index under `maps/*/`, the tool resolves it without `index=`. With several, it
refuses and lists them — picking one silently is how a claim ends up about the wrong repo.

## 7. Which rules are words and which are commands (measured 2026-11-21)

`scripts/rule_enforcement.py` crosses every numbered rule in `AGENTS.md` against the surface that
enforces it — a script the rule names, a tool that refuses the violation, or a runtime hook:

```
rules: 37 | enforced: 18 | prose-only: 19
```

The 19 prose-only rules were the operator's complaint in machine form: `hard-rules:6` ("do not edit
target source") was a sentence with nothing behind it. Three were one-line checks on the permission
path, so they are now `harness-guards`:

| rule | refusal | live receipt |
|---|---|---|
| `hard-rules:6` | `edit`/`write`/`patch` under `targets/` denied unless `HARNESS_ALLOW_TARGET_EDIT=1` | a session asked to write a probe file under `targets/` reported `permission.rejected` and the directory stayed absent |
| `hard-rules:3` | a shell command invoking `sqlite3` denied | `sqlite3 --version` returned `permission.rejected` in the same session |
| `hard-rules:7` | `git push`, `gh pr|issue create`, `npm publish`, a POST to a non-local host | armed; not yet exercised by a live run |

`guard_status` reports the counters, so "the rule is enforced" is a number, not a claim. The gate is
`python3 scripts/rule_enforcement.py --must hard-rules:6,hard-rules:3,hard-rules:7` → exit 0.

What is still prose-only and hard to hook: `hard-rules:5` (evidence proves a bug) and
`the-audit:21/22/23` are judgement rules — they are enforced indirectly by `severity_guard`,
`hedge_lint` and `eval.py`, but nothing refuses the sentence itself at the moment it is written.
Converting those needs the claim to pass through a tool first, which is what `severity_guard`
already does for band 4-5; the rest is open.
