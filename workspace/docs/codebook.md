# Codebook — the book a model consults instead of recalling

An agent that answers "what does this function do" from memory says *maybe*. A book says
`file:line`, an area, the invariants that must hold, and the mechanism ids whose failure modes
apply. The book is data on disk; the model queries it. That is the whole design.

## What exists

| book | root | output | contents |
|---|---|---|---|
| harness | `.` with `--only scripts,plugins,bin` | `codebook/harness/` | every definition in the workspace's own code (bash, javascript, python, typescript) |
| targets | `targets/` | `codebook/targets/` | every definition in all 16 target checkouts (solidity, move, typescript, javascript, rust, python, bash, func) |

Built state (measured 2026-11-21):

```
codebook/targets  files 6491 | definitions 174103 | labelled 41176 (23.7%) | unsupported 116
                  solidity 128195 | typescript 21483 | javascript 14216 | move 8390
                  rust 1011 | python 546 | bash 158 | func 104
                  checkable coverage 27267 of 174103 (15.7%) carry an area label with invariants
codebook/harness   files 163 | definitions 2658 | labelled 486 (18.3%) | unsupported 0
                  checkable coverage 433 of 2658 (16.3%)
```

Files written per book: `index.json` (full data, what `find`/`explain` read), `BOOK.md` (readable,
detail capped at 8000 definitions), `index.html` (searchable, at most 25000 definitions embedded
with an "embedded N of M" note), `LABELS.tsv` (file, line, language, kind, name, label, area,
basis), `GAPS.tsv` (every unlabelled definition), `reference/` (ingested URLs, if any).

## The label contract

`config/codebook-labels.tsv` — one row per checkable construct, 9 columns:

| column | meaning |
|---|---|
| `id` | stable label id (`V01`, `L04`, `M03`, …) |
| `languages` | comma list, or `any` |
| `area` | vault, staking, dex, lending, oracle, bridge, governance, access-control, accounting, token, math, authority, logic, general, harness |
| `pattern` | the regex that decides what kind of code this is |
| `match` | the regex matched against the definition's **name and signature** |
| `purpose` | one line: what this code does |
| `invariants` | what must hold — this is what the auditor checks |
| `weaknesses` | mechanism ids from `config/defi-mechanisms.tsv` (M01-M27) or `config/triage-lessons.tsv` (T01/T02) |
| `source` | where the row comes from (a standard, a corpus family, a triage lesson) |

Families currently in the catalogue: V01-V07 vault, S01-S05 staking, D01-D04 dex, L01-L06 lending,
O01-O03 oracle, B01-B04 bridge, G01-G04 governance, A01-A05 access-control/token, C01-C05
accounting, M01-M05 math/auth/logic, R01-R03 rust, MV01-MV03 move, CA01 cairo, T01-T02 TACT/Func,
K01-K03 general. `config/codebook-labels-harness.tsv` adds H01-H08 for the workspace's own code and
is applied only to the harness book, so it never labels a target's typescript.

### Two precision rules, each paid for by a measured mistake

1. **Doc strings are excluded by default.** The ERC-4626 interface says "MUST NOT reflect
   slippage"; matching doc text put the slippage label `D04` on `convertToShares`. A book that
   labels by negation is worse than no book. `--include-doc` opts back in.
2. **File paths are not matched.** `^(sendMessage|send|relay|dispatch|…)` matched the directory
   `relay-depository/`, which put the bridge-send label `B01` on 112368 definitions (names included
   `log`, `expect`, `it`, `if`, `m0`). A label must fire on the code, not on a folder name.

Each label records its `basis` (`name` or `signature`), so a reader can see where it came from.

### Coverage is reported twice, on purpose

`index-only` labels (K01/K02/K03) name the construct — a function, an event, an import — and
describe no check. Counting them as coverage inflates the number. `codebook stats` therefore prints
`label coverage` and `checkable coverage` separately; the second is the honest one, and every
unlabelled definition is listed in `GAPS.tsv`.

**Rule: an unlabelled definition is a GAP, never a pass.** The book answers "no label" with the gap
file, not with silence.

## Commands

```bash
# build (a target tree, or the harness with --only)
python3 scripts/codebook.py build --root targets --out codebook/targets --title "audit targets"
python3 scripts/codebook.py build --root . --out codebook/harness --only scripts,plugins,bin \
        --labels config/codebook-labels.tsv,config/codebook-labels-harness.tsv

# re-label an existing book without re-parsing (20 s vs 60 s)
python3 scripts/codebook.py classify --out codebook/targets

# query
python3 scripts/codebook.py find --out codebook/harness --query "relation"
python3 scripts/codebook.py find --out codebook/targets --label V01 --language solidity --limit 20
python3 scripts/codebook.py explain --out codebook/targets --symbol convertToShares --file IERC4626.sol
python3 scripts/codebook.py stats --out codebook/targets
python3 scripts/codebook.py areas --out codebook/targets            # per-target, per-area matrix
python3 scripts/codebook.py areas --out codebook/targets --target ember

# internet reference, one page at a time, with provenance (URL, time, bytes, sha256)
python3 scripts/codebook.py ingest --out codebook/targets \
        --url https://eips.ethereum.org/EIPS/eip-4626 --label V01 --slug eip-4626
```

`find` and `explain` refuse with exit 2 on an ambiguous or unknown symbol (it lists the candidates),
and exit 3 when the index is missing. An empty result is a bounded negative *inside the book*, never
proof of absence in the code.

Exit codes: `0` answered, `2` refused (bad/missing index, ambiguous or unknown symbol), `3` bad input.

## Online book

```bash
python3 -m http.server 8099 -d codebook/targets     # http://127.0.0.1:8099/
python3 -m http.server 8098 -d codebook/harness
```

`index.html` is self-contained (no external assets) and searchable by name, file, language, kind and
label. Each row shows `file:line`, signature, doc, and its labels with invariants and weaknesses.

## DSH plugin: `plugins/dsh-codebook`

Five tools, each a thin wrapper that returns `exit=<code>` plus the script's raw output — the plugin
can never disagree with the script it wraps.

| tool | wraps | answers |
|---|---|---|
| `codebook_build` | `build` | index a tree into a book |
| `codebook_label` | `classify` | attach the catalogue; leftovers become GAPS.tsv |
| `codebook_find` | `find` | where is the vault/staking/lending logic, by name, language, kind, label |
| `codebook_explain` | `explain` | one definition: signature, calls, callers, label, invariants, weaknesses |
| `codebook_stats` | `stats` | coverage per language, checkable vs index-only, languages with gaps |
| `codebook_areas` | `areas` | per-target, per-area matrix: which areas each checkout's book actually covers |
| `codebook_ingest` | `ingest` | one reference URL into `reference/` with provenance |

Register it in the live profile (the profile directory is read-only to the agent, so the operator
runs this):

```bash
dsh plugin --profile web add file:/root/SMART_CONTRACT_AUDIT/plugins/dsh-codebook
```

Gates: `node plugins/selftest.mjs` exercises all six tools (36 tools total, 0 failures), and
`node --check plugins/dsh-codebook/index.js` is clean. `plugins/selftest.mjs` carries the minimum
arguments for each tool, so a tool that stops answering fails the gate.

## How the book enters an audit (the operator's logic, m01534)

1. **Open the area, not the file.** `codebook find --out codebook/targets --label V01 --language solidity`
   or `--query stake --label S01`. The result is the set of sites in the area.
2. **Read the label, not only the code.** `codebook explain` prints the invariants that must hold and
   the mechanism ids whose failure modes apply. That is the checklist the site is judged against.
3. **The target is checked against the book, not against the model's memory.** A site whose label
   says "rounds in the vault's favour in both directions" (V01, weaknesses M03/M04/M05) is a
   question about rounding direction, first-depositor inflation and share price vs custody — before
   any hypothesis is invented.
4. **A site with no label is a gap in the catalogue.** Write the row, rebuild, and only then claim
   the area is covered. The gap file is the direction, not a stop.

## Maintenance

- A new failure mode in the corpus → a row in `config/defi-mechanisms.tsv` → referenced from a
  label's `weaknesses` column.
- A new language → a spec in `LANGUAGES` (`scripts/codebook.py`), then rebuild; `stats` names the
  languages with unlabelled definitions so the gap stays visible.
- A reference page (EIP, vendor doc, standard) → `codebook ingest` with `--label`; the label's
  `source` column cites it. A reference page is context, not evidence: a finding still needs a
  target path and an executed test.
