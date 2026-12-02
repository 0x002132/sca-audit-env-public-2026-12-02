#!/usr/bin/env bash
# harness_doctor — what this host can actually run, per language.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export CARGO_HOME="$ROOT/tools/cargo" RUSTUP_HOME="$ROOT/tools/rustup"
export PATH="$ROOT/tools/cargo/bin:$ROOT/tools/go/bin:$PATH"
have() { command -v "$1" >/dev/null 2>&1; }

row() { printf "%-26s %-6s %s\n" "$1" "$2" "$3"; }
printf "%-26s %-6s %s\n" "capability" "state" "version / note"
printf "%-26s %-6s %s\n" "--------------------------" "------" "-------------"

row "forge (fuzz+invariant)" "$(have forge && echo HAVE || echo MISS)" "$(forge --version 2>/dev/null | head -1)"
row "solc" "$(have solc && echo HAVE || echo MISS)" "$(solc --version 2>/dev/null | tail -1)"
row "echidna" "$([ -x "$ROOT/tools/bin/echidna" ] && echo HAVE || echo MISS)" "$("$ROOT/tools/bin/echidna" --version 2>/dev/null | head -1)"
row "medusa" "$([ -x "$ROOT/tools/bin/medusa" ] && echo HAVE || echo MISS)" "$("$ROOT/tools/bin/medusa" --version 2>/dev/null | head -1)"
row "sui move test" "$(have sui && echo HAVE || echo MISS)" "$(sui --version 2>/dev/null | head -1)"
row "move prover" "$(have move && echo HAVE || echo MISS)" "not installed: needs a Boogie/Z3 stack"
row "cargo (rust)" "$([ -x "$ROOT/tools/cargo/bin/cargo" ] && echo HAVE || echo MISS)" "$("$ROOT/tools/cargo/bin/cargo" --version 2>/dev/null | head -1)"
row "go test" "$([ -x "$ROOT/tools/go/bin/go" ] && echo HAVE || echo MISS)" "$("$ROOT/tools/go/bin/go" version 2>/dev/null | head -1)"
row "node" "$(have node && echo HAVE || echo MISS)" "$(node --version 2>/dev/null)"
row "python3" "$(have python3 && echo HAVE || echo MISS)" "$(python3 --version 2>/dev/null)"

echo
echo "templates: harnesses/templates/{foundry,move,rust,go}"
echo "proof:     harnesses/proof/{move_grid,go_grid,rust_grid} (move 3/3, go ok, rust proptest 2048 cases)"
echo "smoke:     harnesses/smoke/EchidnaSmoke.sol (property false on purpose)"
