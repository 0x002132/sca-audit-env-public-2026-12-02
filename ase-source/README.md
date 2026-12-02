# All-Seeing Eyes & Defensive Verification Suite

**All-Seeing Eyes** (`ase`) is a compiled polyglot code-intelligence engine and PoC-free defensive verification suite designed to give AI auditors holistic, sub-100ms visibility across multi-language, cross-VM repositories (**Solidity, Move, Rust [NEAR / Solana Anchor / general], Cairo, FunC, TypeScript/JS, Python, Go, Vyper, SQL, Shell**) scaling up to **1,000,000+ LOC and 10,000+ files**.

Instead of sequential file reads, desktop/browser UI inspection, `[:8]`-truncated regex maps, or reloading monolithic `index.json`/`deepmap.json` blobs, `ase` builds a persistent **Holographic Semantic Graph & Cross-VM Lens** backed by SQLite WAL + FTS5.

---

## Architecture Summary

`ase` is implemented as a **Go 1.26.5** native ELF binary (`bin/ase`) with **zero external Go module dependencies** (`go.mod` has 0 `require`s) and a minimal CGo shim (`engine/store/sqlite_dl.h`, `engine/store/sqlite_dl.c`) that loads `/usr/lib/x86_64-linux-gnu/libsqlite3.so.0` (`3.46.1`, `ENABLE_FTS5`, `THREADSAFE=1`) at runtime via `dlopen`/`dlsym`—requiring neither `/usr/include/sqlite3.h` headers nor spawning the `sqlite3` CLI.

The architecture consists of five layers (detailed in [`docs/RESEARCH_ARCHITECTURE.md`](docs/RESEARCH_ARCHITECTURE.md)):

1. **Parallel Incremental Polyglot Indexer (`engine/lexer/`, `engine/parsers/`):** Concurrent worker goroutines with SHA-256 `(byte_size, mtime_ns, sha256)` delta tracking and zero `[:8]` or `4,000`-character truncation. Includes compiler-grade `go/parser` + `go/ast` for Go and zero-copy, comment/string-masked structural extractors for Solidity, Move (Sui/Aptos), Rust (NEAR/Anchor), Cairo, FunC, TS/JS, Python, Vyper, SQL, and Shell.
2. **Persistent SQLite WAL + FTS5 + Adjacency Store (`engine/store/`):** `10` core semantic tables (`meta`, `files`, `symbols`, `edges`, `state_flows`, `guards`, `storage_slots`, `recovery_paths`, `seams`, `symbols_fts` FTS5) plus internal incremental working tables (`seam_hints`, and `raw_storage_fields` if used for incremental delta relinking/layout recomputation), with batched single-writer `BEGIN IMMEDIATE ... COMMIT` transactions and covering forward/reverse graph indexes.
3. **Unified Polyglot Semantic IR (`engine/ir/`) & Domain Analyzers (`engine/analyze/`):**
   - Multi-hop call graph & unprivileged-reachability traversal (`callgraph.go`) with explicit `resolution_status` (`resolved`, `interface_dispatched`, `dynamic`, `external_unknown`).
   - State-machine lifecycle transitions, coupled writers, value-flow sources/sinks, RBAC/modifier guards, and corrupted-state independence checks for recovery/escape hatches (`recovery.go`).
   - Exact reversed-base Solidity C3 MRO + 32-byte slot/byte-offset packing (excluding `constant`/`immutable`, checking ERC-7201 namespaces and missing `__gap` collisions) plus Move, Anchor/NEAR Rust, Cairo, FunC, Vyper, Go, Python, and SQL storage schemas (`storage.go`).
4. **Cross-File / Cross-Repo / Cross-VM Seam Linker (`engine/analyze/seams.go`):** Links producer/consumer contracts, schemas, opcodes, and off-chain callers across 8 seam families (`evm_abi_ts`/`evm_event_ts`, `anchor_idl_ts`, `near_ext_contract`/`near_ft_callback`, `ton_opcode_ts`/`ton_getter_ts`, `move_bcs_bridge`/`cairo_bridge`, `bridge_domain_sep`, `sql_orm_backend`, `shell_cast_abi`).
5. **Budgeted Holographic Context Lens (`ase query slice`):** Projects a bounded (`--budget-lines N`) multi-hop causal neighborhood directly from SQLite with explicit truncation accounting (`budget_lines`, `omitted_items`).

---

## Directory Layout

```text
/root/.gemini/antigravity/scratch/all-seeing-eyes/
├── README.md
├── bin/
│   └── ase                              # Compiled Go 1.26.5 ELF binary (built by engine/Makefile)
├── engine/                              # M1: Core Polyglot All-Seeing Eyes engine
│   ├── Makefile                         # Builds bin/ase and runs Go + Python CLI contract tests
│   ├── go.mod                           # module ase; go 1.26 (zero external requires)
│   ├── cmd/ase/
│   │   └── main.go                      # Unified CLI entrypoint for all 8 subcommands
│   ├── ir/
│   │   └── types.go                     # Normalized UPSIR structs (FileIR, SymbolIR, EdgeIR, ...)
│   ├── indexer/
│   │   └── runner.go                    # Parallel worker pipeline & incremental SHA-256 delta engine
│   ├── store/
│   │   ├── sqlite_dl.h                  # Minimal sqlite3 C ABI + dlopen("libsqlite3.so.0") declarations
│   │   ├── sqlite_dl.c                  # dlsym loader for runtime libsqlite3.so.0
│   │   ├── db.go                        # WAL/FTS5 schema init, batch writer, SHA-256 delta engine
│   │   └── query.go                     # SQL + FTS5 + BFS/DFS query engine
│   ├── lexer/
│   │   └── scanner.go                   # Zero-copy polyglot scanner (comments, strings, CRC32, scopes)
│   ├── parsers/                         # Language router, shared helpers + 11 polyglot extractors
│   │   ├── common.go
│   │   ├── dispatch.go
│   │   ├── solidity.go
│   │   ├── move.go
│   │   ├── rust.go
│   │   ├── cairo.go
│   │   ├── func_ton.go
│   │   ├── typescript.go
│   │   ├── python.go
│   │   ├── golang.go
│   │   ├── vyper.go
│   │   ├── sql_ddl.go
│   │   ├── shell.go
│   │   └── parsers_test.go
│   ├── analyze/                         # Global multi-hop, storage, recovery & seam analyzers
│   │   ├── callgraph.go
│   │   ├── storage.go
│   │   ├── storage_test.go
│   │   ├── recovery.go
│   │   └── seams.go
│   └── py/
│       └── ase_client.py                # Thin Python 3.14 read-only wrapper over bin/ase & SQLite
├── defensive/                           # M2: PoC-free defensive claim verification scripts & specs
│   ├── verify_claim.py
│   ├── check_invariants.py
│   └── claims/
├── benchmarks/                          # M4: 1M LOC / 10K files synthetic polyglot scale & accuracy suite
├── tests/                               # M1/M2/M4 unit, integration, and E2E polyglot test suites
│   └── engine/
│       ├── engine_test.go
│       ├── test_cli_contracts.py
│       └── fixtures/
└── docs/
    ├── RESEARCH_ARCHITECTURE.md         # F1: Research report & 5-layer breakthrough specification
    ├── DEFENSIVE_VERIFICATION.md        # F7: PoC-free defensive verification methodology
    ├── RULE_HOOK_DIAGNOSIS.md           # F9: Line-exact web vs smart-contract diagnosis
    ├── LEARN_PROPOSAL.md                # F10: Non-intrusive /learn proposal
    └── LIVE_TEST_AND_BENCHMARK.md       # F11-F13 (M4): Live 22-repo + Go/Vyper + 1M LOC benchmark report
```

---

## Build & Test Instructions

### Prerequisites
- Go `1.26.5` at `/usr/local/go/bin/go` (`CGO_ENABLED=1`)
- `gcc` & `make`
- Runtime `/usr/lib/x86_64-linux-gnu/libsqlite3.so.0` (no `libsqlite3-dev` headers required)
- Python `3.14` (for CLI contract tests and `engine/py/ase_client.py`)

### Build `bin/ase`

```bash
PATH="/usr/local/go/bin:$PATH" make -C /root/.gemini/antigravity/scratch/all-seeing-eyes/engine build
```

This compiles `/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase` with `CGO_ENABLED=1`.

### Run Tests

Run the full engine build + Go unit tests + CLI contract integration suite:

```bash
PATH="/usr/local/go/bin:$PATH" make -C /root/.gemini/antigravity/scratch/all-seeing-eyes/engine test
```

Or run individual test suites directly:

```bash
# Go parser, C3 MRO, EVM slot-packing, seam & recovery unit tests
PATH="/usr/local/go/bin:$PATH" go test -C /root/.gemini/antigravity/scratch/all-seeing-eyes/engine -v ./...
PATH="/usr/local/go/bin:$PATH" go test -C /root/.gemini/antigravity/scratch/all-seeing-eyes/tests/engine -v ./...

# Python CLI & --json contract integration tests (all 8 subcommands + incremental delta)
python3 /root/.gemini/antigravity/scratch/all-seeing-eyes/tests/engine/test_cli_contracts.py
```

---

## CLI Usage Guide (`bin/ase`)

All 8 subcommands accept `--json` for structured machine-readable JSON output on stdout (human-readable summaries if omitted; errors on stderr with non-zero exit code).

### 1. `ase index` — Build or Incrementally Update the Semantic Graph DB

```bash
/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase index \
  [<root_or_repo>...] \
  --db <db_path> \
  [--roots-file <manifest.txt>] \
  [--workers N] \
  [--incremental] \
  [--include-deps] \
  [--json]
```

- **Roots:** Supply one or more repository paths positionally and/or via `--roots-file <manifest.txt>` (one path per line; `#` comments and blank lines ignored). Using `--roots-file` keeps target directory paths cleanly out of shell command lines.
- **Exclusions:** Automatically skips `.git`, `node_modules`, `target`, `dist`, `out`, `out-*`, `cache`, `cache_*`, `artifacts`, `build`, `.venv`, `venv`, `__pycache__`, and `typechain-types`. Also skips `lib` and `_deps` unless `--include-deps` is specified.
- **Incremental mode (`--incremental`):** Fast-paths unchanged files via `(byte_size, mtime_ns)` and `sha256`, deletes stale rows for modified/deleted files, and re-runs global linkers on the updated graph.
- **JSON output fields:** `db_path`, `files_indexed`, `files_skipped_unchanged`, `files_deleted`, `total_lines`, `languages`, `symbols`, `edges`, `state_flows`, `guards`, `storage_slots`, `recovery_paths`, `seams`, `elapsed_ms`, `peak_rss_kb` (`VmHWM` from `/proc/self/status`).

### 2. `ase query callgraph` — Multi-Hop Callers, Callees & Unprivileged Reachability

```bash
/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase query callgraph \
  --db <db_path> \
  --symbol <name_or_id> \
  [--direction callers|callees|both] \
  [--depth N] \
  [--repo <name>] \
  [--json]
```

- Resolves numeric `symbol_id`, exact `fqn`, or short `name` (with FTS5 fallback).
- Returns `root_symbols`, `callers`, `callees`, `entrypoints`, `unprivileged_reachable`, and `unresolved_edges` across multi-hop paths without `[:8]` truncation.

### 3. `ase query slice` — Budgeted Holographic Causal Context Slice

```bash
/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase query slice \
  --db <db_path> \
  --symbol <name_or_id> \
  [--depth N] \
  [--budget-lines N] \
  [--repo <name>] \
  [--json]
```

- Projects a bounded causal neighborhood (default `--budget-lines 250`) containing `definition`, `source_excerpt`, `callers`, `callees`, `state_flows`, `guards`, `recovery_paths`, `seams`, and `storage_context`, plus explicit `budget_lines` / `omitted_items` metadata when capped.

### 4. `ase query stateflow` — State Machines, Coupled Writers & Value Flows

```bash
/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase query stateflow \
  --db <db_path> \
  [--state <var_or_symbol>] \
  [--repo <name>] \
  [--unguarded-only] \
  [--json]
```

- Returns `states`, `transitions` (lifecycle reads/writes/adds/removes/pauses/upgrades), `coupled_writers`, `value_flows` (source -> sink expressions), and `unguarded_writers`.

### 5. `ase query storage` — Polyglot Storage Layouts, C3 MRO & Slot Packing

```bash
/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase query storage \
  --db <db_path> \
  [--contract <name>] \
  [--repo <name>] \
  [--json]
```

- Returns `layouts` with `contract`, `language`, `vm_family`, `c3_mro` (true reversed-base Solidity C3 linearization), `slots` (`slot_index`, `byte_offset`, `byte_size`, `is_packed`, `storage_namespace`), and `collisions` (missing `__gap`, slot overlaps).

### 6. `ase query seams` — Cross-File / Cross-Repo / Cross-VM Seam Links

```bash
/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase query seams \
  --db <db_path> \
  [--kind <seam_kind>] \
  [--repo <name>] \
  [--symbol <name>] \
  [--json]
```

- Returns `seams`, `by_kind`, and `total` linking producer and consumer endpoints across `evm_abi_ts`, `evm_event_ts`, `anchor_idl_ts`, `near_ext_contract`, `near_ft_callback`, `ton_opcode_ts`, `ton_getter_ts`, `move_bcs_bridge`, `cairo_bridge`, `bridge_domain_sep`, `sql_orm_backend`, and `shell_cast_abi`.

### 7. `ase query recovery` — Escape Hatches & Corrupted-State Independence

```bash
/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase query recovery \
  --db <db_path> \
  [--symbol <name_or_id>] \
  [--repo <name>] \
  [--json]
```

- Returns `recovery_paths`, `independent_count`, `state_dependent_count`, and `paused_blocked_count`, flagging whether each escape hatch (`withdraw`, `cancel`, `refund`, `emergency`, `pause`, `upgrade`, etc.) depends on mutable accounting/oracle/paused state.

### 8. `ase stats` — Corpus, Language & Index Metrics

```bash
/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase stats \
  --db <db_path> \
  [--json]
```

- Returns corpus file/LOC totals, per-language and per-repository breakdowns, table row counts, and WAL/index size metrics.

---

## Python Client Wrapper (`engine/py/ase_client.py`)

`engine/py/ase_client.py` provides a lightweight Python 3.14 read-only wrapper for downstream defensive verification (`defensive/`) and benchmark (`benchmarks/`) scripts:
- Invokes `/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase ... --json` cleanly via `subprocess.run` (never spawning bare `sqlite3` CLI, respecting `dsh-audit-guard` `hard-rules:3`).
- Provides optional read-only SQLite WAL connection helpers (`file:<db>?mode=ro` via Python stdlib `sqlite3`) for batch invariant checks over `symbols`, `edges`, `state_flows`, `guards`, `storage_slots`, `recovery_paths`, and `seams`.

---

## Target Safety & Guard Compatibility

- **Target repositories are strictly read-only:** Never place `.ase` SQLite DBs, logs, or temporary files inside `/root/.gemini/antigravity/scratch/aurora-audit/` or `/root/SMART_CONTRACT_AUDIT/targets/`. Store databases under `/root/.gemini/antigravity/scratch/all-seeing-eyes/` or dedicated scratch paths via `--db`.
- **`dsh-audit-guard` compliance:** Invoke the compiled native binary `bin/ase` with `--roots-file <manifest.txt>` when indexing `/root/SMART_CONTRACT_AUDIT/targets/` so commands remain clean under `PreToolUse` `read-mediation` and `hard-rules:3`.
