#!/usr/bin/env bash
# Run a Foundry fork suite against mainnet behind the local RPC shield.
#
# Why: the public endpoints the v4lend fork suites fall back to are rate-limited and/or not
# archive nodes, so `vm.createFork(url, 23248232)` fails (publicnode answers historical state with
# 403, merkle answers 429). The shield round-robins over several archive-capable providers,
# retries on 429/403/5xx with backoff, and caches immutable historical answers on disk, so the
# pinned-block suites actually run and repeated runs cost no provider requests.
#
# Usage:
#   scripts/run_fork_tests.sh                       # the repo's fork suites
#   scripts/run_fork_tests.sh -- --match-path "test/vault/V4Vault.t.sol" -vv
#   scripts/run_fork_tests.sh --keep                # leave the shield running afterwards
#
# Env:
#   MAINNET_RPC_URL   if already set, it is used as the FIRST upstream endpoint of the shield
#                     (so a paid archive key, if the crew has one, wins over the public ones)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
TARGET="${V4LEND_TARGET:-$ROOT/targets/v4lend}"
PORT="${RPC_SHIELD_PORT:-8545}"
HOST="127.0.0.1"
KEEP=0
FORGE_ARGS=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --keep) KEEP=1; shift ;;
    --port) PORT="$2"; shift 2 ;;
    --target) TARGET="$2"; shift 2 ;;
    --) shift; FORGE_ARGS=("$@"); break ;;
    *) FORGE_ARGS+=("$1"); shift ;;
  esac
done

ENDPOINTS=()
if [[ -n "${MAINNET_RPC_URL:-}" ]]; then
  ENDPOINTS+=("$MAINNET_RPC_URL")
fi
ENDPOINTS+=(
  "https://gateway.tenderly.co/public/mainnet"
  "https://eth-pokt.nodies.app"
  "https://eth.drpc.org"
  "https://rpc.mevblocker.io"
)
EP_CSV="$(IFS=,; echo "${ENDPOINTS[*]}")"

CACHE="${RPC_SHIELD_CACHE:-$HOME/.cache/rpc-shield}"
LOG="${RPC_SHIELD_LOG:-$CACHE/shield.log}"
mkdir -p "$CACHE"

echo "[run_fork_tests] starting RPC shield on ${HOST}:${PORT}"
python3 "$HERE/rpc_shield.py" --port "$PORT" --endpoints "$EP_CSV" --cache-dir "$CACHE" --logfile "$LOG" &
SHIELD_PID=$!

cleanup() {
  if [[ $KEEP -eq 0 ]]; then
    kill "$SHIELD_PID" 2>/dev/null || true
    wait "$SHIELD_PID" 2>/dev/null || true
  else
    echo "[run_fork_tests] shield left running (pid $SHIELD_PID); stop it with: kill $SHIELD_PID"
  fi
}
trap cleanup EXIT

for _ in $(seq 1 40); do
  if curl -fsS --max-time 2 "http://${HOST}:${PORT}/health" >/dev/null 2>&1; then break; fi
  sleep 0.25
done
if ! curl -fsS --max-time 2 "http://${HOST}:${PORT}/health" >/dev/null 2>&1; then
  echo "[run_fork_tests] shield did not come up; see $LOG" >&2
  exit 1
fi

export MAINNET_RPC_URL="http://${HOST}:${PORT}"
echo "[run_fork_tests] MAINNET_RPC_URL=$MAINNET_RPC_URL"

if [[ ${#FORGE_ARGS[@]} -eq 0 ]]; then
  FORGE_ARGS=(--match-path "{test/automators/Auto*.t.sol,test/oracle/V4OracleTest.t.sol,test/vault/V4Vault.t.sol,test/vault/V4VaultHook.t.sol,test/vault/transformers/V4Utils*Test.sol}")
fi

cd "$TARGET"
forge test "${FORGE_ARGS[@]}"
STATUS=$?

echo "[run_fork_tests] shield stats: $(curl -fsS --max-time 5 "http://${HOST}:${PORT}/health" || true)"
exit $STATUS
