---
name: code-scan
description: "Scan a target repository in any supported language (Solidity, Vyper, Move, Rust, Go, TypeScript, Python) into a purpose map, function table, view list and parameter ledger, then gate it before hypothesising. Use at the start of an audit on an unfamiliar repo, when the target is mixed-language, or when a previous run audited the wrong file set."
status: active
language: solidity
---

# Code scan

The scanner is `scripts/code_map.py`; the language parsers are `scripts/langmap.py`;
the gate is `scripts/map_gate.py`. It is a regex map, not a compiler — it tells you
where to read, never what is safe.

## When this fires

- First contact with a target checkout, before any hypothesis.
- A target has more than one language (Move modules plus a Rust relayer, Solidity
  plus a Go keeper).
- A prior run's PATHS.tsv is missing functions you can see in the source.

## Procedure

1. Name the target type first (`docs/target-type-and-maps.md`), then scan:

   ```bash
   python3 scripts/code_map.py --root targets/<name> --out maps/<name>
   python3 scripts/code_map.py --root targets/<name> --out maps/<name> --all   # adds ts/js/py
   python3 scripts/code_map.py --root targets/<name> --out maps/<name> --langs move,rust
   ```

2. Read `LANGUAGES.tsv` (which parser fired), then `VIEWS.tsv` (what a stranger can
   call), then `PATHS.tsv` rows whose `writes` is non-empty.
3. Write `maps/<name>/PURPOSE.tsv` (`file<TAB>purpose`) for every file the scan
   labelled "purpose not stated". The override wins over the filename heuristic.
4. Write `maps/<name>/TARGET-TYPE.md` with `type/pays/mechanism/default_blind/
   mismatch_rows`.
5. Gate:

   ```bash
   python3 scripts/code_map.py --root targets/<name> --out maps/<name> --check
   python3 scripts/map_gate.py --root targets/<name> --maps maps/<name>
   ```

   Exit 0 on both is the only "the map is complete" claim available. It means
   every file has a MAP row and every parsed function has a PATHS row.

## Measured scale (2026-11-13)

| target | language | files | functions | views |
|---|---|---|---|---|
| ember | Solidity | 29 | 460 | 171 |
| swap-vm | Solidity | 41 | 198 | 153 |
| current-finance | Move | 435 | 2,609 | 0 |
| 1inch | Rust | 28 | 112 | 5 |
| go fixture | Go | 1 | 2 | 0 |

Move scan of 435 files took 1.5 s. A zero in `views` is a parser fact, not a claim
that the code has no entrypoints: Move `entry fun` and Rust `pub fn` are counted,
private helpers are not.

## What it does not prove

- It does not resolve macros, generics or dynamic dispatch; a call through a trait
  object appears as a name, not an edge.
- It does not read build files, so a generated or vendored directory is scanned as
  if it were source; exclude it in `PURPOSE.tsv` instead of deleting rows.
- It cannot tell whether a guard is correct, only that a line in the body matched
  the guard regex (`if`, `require`, `assert`, `ensure`).
- A file missing from MAP is a gate failure, not a finding.

## Refusals

- Do not start a hypothesis before `map_gate.py` exits 0.
- Do not edit target source to make the parser see a function.
- Do not report "scanned everything" from a file count; quote the gate output.

## Sources

- `scripts/code_map.py` and `scripts/langmap.py` in this repo (measured runs above).
- `docs/target-type-and-maps.md` and `prompts/STOP-DEFAULT-AUDIT.md` (map contract
  and the output a scan must produce before a claim).

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause. Deleting that sentence is a defect.
