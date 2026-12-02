# AGENTS-PROCEDURE.md — the spine every agent obeys without reading a page

This file is the standing procedure spine beside `AGENTS.md` (loaded automatically into every
session by workspace hooks and prompt sections). It lives at repo root because a rule that must
hold on every step cannot sit only in `docs/`. The `docs/` pages carry the long form, examples,
and receipts; each section below names its page.

## The branch order

```
MANDATE → [1] type+map → [2] eyes → [3] hypothesis → [4] mechanism → [5] execution
        → [6] claim → [7] package → [8] close → [9] next unit
```

Nothing below a branch starts before that branch emits on a full multi-file run. For bounded diff
reviews or small scoped contests (`<= 25` files), fast-track straight from pre-flight (scope,
upstream diff, vendor PDFs, live RPC) + `bin/ase` to direct source inspection and verification.
A refusal is an edge back to the branch it names, never an error. `AGENTS-FLOW.md` is the tree in full.

## The thinking order (P0–P7, one line each)

P0 type: which identity the program maintains. P1 map: `code_map.py` over the in-scope roots, no read
before it. P2 axiom: `axiom_report` names coupled states, windows, unbound recipients. P3 eye:
`slice`/`slice_packet` at the site the axiom named. P4 pair: `compose_pairs` derives the two pieces and
the order obligation. P5 mechanism: the row's own words plus the sibling that does it right. P6
execution: a timeline whose failing assertion is the harm, with the control. P7 claim: the gates, in
order, each refusal naming the missing token. P8 close: `eval_rows`, `claim_ledger_check`, `skip_guard`,
numbers and `gaps:` — never the word complete. `docs/THINKING.md` carries the worked example.

## The unit

One row per cross-component edge site, or per state writer with no edge. A site begins at
`slice`/`slice_packet`/`codebook_find`/`atlas`/`axiom_report`; a glob or grep over `targets/` is
refused by `map-first`, and a run whose rows carry no index artefact is BLIND.

## The level (highest first)

| level | what it is |
|---|---|
| `critical-extreme` | value moves in the WINDOW between two steps, in a FINALITY disagreement, or in a COMPOSITION of two bounded defects |
| `critical-hidden` | theft of principal or a permissionless permanent freeze a single-function read misses |
| `high-hidden` | loss up to 100 % of the affected position, reachable only with a precondition |

A bounded loss with no composition stays `analysed` with `compose_with=`. Medium, low and info are
parked on Critical-only contests, and listed in a separate secondary section only when the program
pays tiered bands or the user requests secondary coverage. `severity_guard` gates `CRITICAL` and
`HIGH` (`level=high-hidden` plus `precondition=`, non-window/finality/composition).
`docs/TARGET-LEVEL.md`, `docs/PAIRS.md`, `docs/PARTICIPANTS.md`.

## The three participants — a claim names all three

`participants=attacker=<nature>;other=<nature>;trust=<nature|none>`:

- **attacker** must be unprivileged (`any-user`, `user-unprivileged`); a privileged attacker is a
  centralization note, not a finding;
- **other** is the ordinary user who is harmed, and may not be the attacker;
- **trust** is the protocol's trusted role (oracle signer, allocator, council, owner) — optional, and
  if the harm needs it to deviate the row is a note.

Every claim also carries `chaos=` (the rule the attacker makes the program break) and
`hidden_from=protocol|user|both` (the state the harmed party cannot see). `config/participants.tsv`,
`docs/PARTICIPANTS.md`.

## The claim contract — fields a converted row carries

```
band=CRITICAL|HIGH                    (HIGH = high-hidden: needs level=high-hidden + precondition=<state that must already hold>)
critical_shape=window|finality|composition|theft|freeze|accounting|insolvency
compose_with=<pair id in <run>/PAIRS.tsv>      (required for window|finality|composition)
participants=…  chaos=CHnn …  hidden_from=protocol|user|both|none   (required)
deployment=live|not-applicable|latent           mechanism=M<n>   control=<why delta is zero>
victim=<who>  victim_nature=protocol-user|protocol-code|protocol-asset  victim_delta=<number>
asset=<what moves>  direction=<P->U|U->U|U->P|U->{U,P}|A->U>  privilege=<nature>
evidence=<integer 0..4>  log=<path to the captured -vvvv output>
novelty=novel|prior-art:<id>|variant:<id>      prior_shape=<none|family:…|fix:…|dup:…>
program_severity=S1..S4  program_likelihood=L1..L3   (banded by the program's own matrix)
settles=<SOURCES id>                            (required when the claim rests on an off-chain fact)
```

A claim without executed verification is a reading: standalone `poc.sol|rs|ts` (never editing target
original source), verbatim `output.txt`, `log=` with the passing line, an assertion demonstrating
the harm, and a negative control. When protocol docs or configs publish a live RPC endpoint, query
live read-only state (`eth_getCode`, getters, recent logs) and run local fork or RPC-backed
verification tests (`forge test --fork-url <RPC>`, local `*.test.ts` pinned to `prod.json` /
`ENVIRONMENT="mainnets.prod"` or fetched live state) using the repo's own lockfile runner without
broadcasting state-mutating mainnet transactions.

## Pre-flight, consistency & delivery gate

Before packaging or escalating any candidate:
1. **Freshness, cross-session root-cause & artifact consistency:** on any continuation session (`Session N > 1`), run `node bin/prior-art-check.mjs --target <prefix> --register` before reading source to lock out prior root causes, track prior refuted/by-design boundaries (re-openable only on code or assumption changes), and focus on the uncovered frontier. Pin every coupled repository in a chain to its latest public upstream release/commit, extract full text from in-repo vendor audit PDFs (`docs/audits/*.pdf`), run `node bin/prior-art-check.mjs --target <prefix> --query "<symbol|field>"`, apply the **Patch-Collapse Test** (if one minimal patch to an earlier defect eliminates the candidate regardless of entrypoint, parameter, or symptom, drop/merge it; re-enter a prior root site only as `FIX-RESIDUAL` citing a newer commit/patch diff or an independent defect needing a distinct patch), record `root_cause_fingerprint` in `report.json`/`novelty.md`, and verify every quoted snippet byte-for-byte against its cited source range.
2. **Runtime, lifecycle, client-flow & proof-chain consistency:** match all three live layers together (live bytecode, live instance reserves/parameters, and live network runtime config — never rely on legacy/default test presets like `*_LEGACY` without verifying live gas price, fee/storage schedules, resource limits, and trace `Δfee/Δgas` parity); confirm genuine permissionlessness of instance lifecycles and verify actual gas/fee/optional-field values attached by official SDKs/frontends and recent live mainnet transactions (passing a contract minimum guard alone does not prove production user reachability); execute both upstream producer and downstream consumer with schema-valid inputs (never synthetic mocked responses or half-executed proofs), and confirm recommended fixes preserve valid production flows.
3. **Realism, recovery & severity consistency:** quantify `caller_cost` vs `damage_caused` on live scale (reject toy parameters or one-sided capital costs far exceeding damage), execute every user exit AND existing in-contract admin parameter-retune/rebalance recovery inside the PoC before claiming a freeze requires a code upgrade or timelock, require cross-user or protocol solvency harm under normal user slippage/safety bounds not already arising under honest baseline inputs or fixture boundaries (reject pre-broadcast-filtered reverts and user-disabled slippage losses), and align severity honestly to program terms without stacking sub-client edge cases onto bounded/high-cost DoS to inflate bands.
4. **Canonical delivery gate:** generate `.dsh/findings/<program>/<slug>/report.md` exclusively via `python3 scripts/report_generator.py` from `report.json` and clear `python3 scripts/unit_gate.py --package <dir>` (`novelty.md`, `design.md`, verbatim `output.txt`, synced test command, title `<= 128` chars, zero internal band/likelihood tags). Internal ledger columns retain `attacker`/`victim` keys, while submitted `report.md` prose avoids actor-framing words (`attacker`, `victim`, `exploit`, `adversary`) in favor of `caller`, `solver`, `depositor`.
`docs/PROGRAM-TERMS.md`, `docs/POC-EVIDENCE.md`, `docs/FINDING-PACKAGE.md`.

## Research before insert

A fact the code does not hold is fetched, quoted and recorded before it is argued: `external_fact`
writes `<run>/SOURCES/<id>.md` with `verdict: settled` and the quote verified against the fetched text.
`blind_guard` check 3j refuses a run whose `unknown:` lines have no settled record; `claim_judge`
step 5c refuses a claim whose `settles=` does not resolve. `docs/SOURCES.md`.

## The eleven stage names over the audit gates

`map` · `eye` · `think` · `ax` · `run` · `claim` · `close` · `next` · `env` · `web` · `learn` —
invoked via native DSH stage tools or `node /root/SMART_CONTRACT_AUDIT/bin/sca-stage.mjs <stage> <action>`
(`docs/STAGE-FACADE.md`, `docs/DSH-RUNTIME.md`).

## What a gate refusal means

A refusal names the branch to return to and the missing token. `eval_rows` judges rows;
`claim_judge` judges a claim's evidence chain; `blind_guard` judges whether the run had eyes and
sources; `run_origin_guard` judges whether the run derived its own artefacts. Passing a gate is not a
proof of the bug — it is the floor an artefact must clear before it is a finding.
