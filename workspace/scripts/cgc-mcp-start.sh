#!/bin/bash
set -u

CGC_BIN="/root/.venvs/cgc/bin/cgc"
PYTHON="/root/.venvs/cgc/bin/python3"
DB_DIR="/root/.codegraphcontext/global/db"
DB_PATH="${DB_DIR}/falkordb"
SOCKET="${DB_DIR}/falkordb.sock"
PORT="${FALKORDB_PORT:-28901}"
LOG="/root/.codegraphcontext/falkor-worker.log"
SETTINGS="${DB_DIR}/falkordb.settings"
LOCK="${DB_DIR}/falkordb-start.lock"

export CGC_RUNTIME_DB_TYPE="${CGC_RUNTIME_DB_TYPE:-falkordb}"
export CGC_OUTPUT_FORMAT="${CGC_OUTPUT_FORMAT:-json}"
export FALKORDB_PATH="$DB_PATH"
export FALKORDB_SOCKET_PATH="$SOCKET"
export FALKORDB_PORT="$PORT"

healthy() {
  "$PYTHON" - "$SOCKET" <<'PY' >/dev/null 2>&1
import sys
from falkordb import FalkorDB
client = FalkorDB(unix_socket_path=sys.argv[1])
client.select_graph("__cgc_health_check").query("RETURN 1")
PY
}

port_pids() {
  lsof -ti "tcp:${PORT}" 2>/dev/null || true
}

stop_stale_worker() {
  local pids pid args
  pids="$(port_pids)"
  [ -z "$pids" ] && return 0
  for pid in $pids; do
    args="$(ps -p "$pid" -o args= 2>/dev/null || true)"
    case "$args" in
      *"/root/.venvs/cgc/"*|*redislite*redis-server*)
        echo "cgc-mcp-start: stopping stale worker pid $pid" >&2
        kill "$pid" 2>/dev/null || true
        ;;
      *)
        echo "cgc-mcp-start: port $PORT is held by an unrelated process: $pid $args" >&2
        return 1
        ;;
    esac
  done
  for _ in $(seq 1 20); do
    pids="$(port_pids)"
    [ -z "$pids" ] && return 0
    sleep 0.5
  done
  return 1
}

start_worker() {
  mkdir -p "$DB_DIR"
  rm -f "$SETTINGS" "$SOCKET"
  setsid env FALKORDB_PATH="$DB_PATH" FALKORDB_SOCKET_PATH="$SOCKET" FALKORDB_PORT="$PORT" \
    "$PYTHON" -m codegraphcontext.core.falkor_worker \
    >>"$LOG" 2>&1 </dev/null 9>&- &
  echo "cgc-mcp-start: started FalkorDB worker pid $!" >&2
}

mkdir -p "$DB_DIR"
exec 9>"$LOCK"
flock 9

if ! healthy; then
  if ! stop_stale_worker; then
    echo "cgc-mcp-start: cannot free port $PORT; see $LOG" >&2
    exit 1
  fi
  start_worker
  for _ in $(seq 1 40); do
    healthy && break
    sleep 0.5
  done
fi

if ! healthy; then
  echo "cgc-mcp-start: FalkorDB worker did not become ready; see $LOG" >&2
  tail -20 "$LOG" >&2 || true
  exit 1
fi

flock -u 9
exec 9>&-
exec "$CGC_BIN" mcp start
