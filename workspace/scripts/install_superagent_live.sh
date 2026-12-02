#!/usr/bin/env bash
# install_superagent_live — put dsh-superagent into the LIVE DSH profile (~/.dsh/profiles/web),
# the one this chat runs on. Run this in your own terminal: the agent's sandbox can read ~/.dsh
# but cannot write it.
#
# What it does, in order, and nothing else:
#   1. backs up ~/.dsh/profiles/web/cordis.patch.yml (timestamped)
#   2. installs the bundle from the checkout into that profile (`dsh plugin --profile web add`)
#   3. appends the stateDir config the bundle refuses to start without
#   4. disables mcp-serena (it needs a network package fetch and failed to start here)
#   5. copies the 123 skills into ~/.dsh/state/superagent/skills (superagent's own catalogue)
#   6. verifies with `dsh --profile web --dump-config` and prints what must be present
#
# It does NOT add any MCP server, does NOT change the webserver port, and does NOT touch the
# OpenCode tree.
#
# usage: scripts/install_superagent_live.sh [--checkout <dir>] [--dry-run]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DSH_HOME="${DSH_HOME:-$HOME/.dsh}"
STORE="${DSH_SUPERAGENT_STORE:-$DSH_HOME/.pnpm-store}"
PROFILE="${PROFILE:-web}"
CHECKOUT="${CHECKOUT:-$ROOT/.tmp/superagent}"
STATE="$DSH_HOME/state/superagent"
PATCH="$DSH_HOME/profiles/$PROFILE/cordis.patch.yml"
DRY=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --checkout) CHECKOUT="$2"; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

step() { printf '\n== %s\n' "$*"; }
run() { if [[ $DRY -eq 1 ]]; then printf '   [dry-run] %s\n' "$*"; else "$@"; fi; }

[[ -f "$PATCH" ]] || { echo "refused: $PATCH not found" >&2; exit 3; }
[[ -d "$CHECKOUT/lib" ]] || { echo "refused: $CHECKOUT has no lib/ — build it first (pnpm install && pnpm build)" >&2; exit 3; }

step "1/6 backup $PATCH"
run cp -a "$PATCH" "$PATCH.before-superagent.$(date +%s)"

step "2/6 install the bundle into profile '$PROFILE'"
if python3 - "$DSH_HOME/profiles/$PROFILE/package.json" <<'PY2'
import json, sys
d = json.load(open(sys.argv[1]))
raise SystemExit(0 if "dsh-superagent" in (d.get("dsh") or {}).get("profile", {}).get("bundles", []) else 1)
PY2
then
  echo "   already in bundles, skipping the install"
else
  run mkdir -p "$STORE"
  run dsh plugin --profile "$PROFILE" add --store-dir "$STORE" "file:$CHECKOUT"
fi

step "3/6 stateDir + 4/6 disable mcp-serena"
if grep -q 'id: dsh-superagent' "$PATCH"; then
  echo "   already present, patch left unchanged"
else
  BLOCK="
# --- dsh-superagent, added by scripts/install_superagent_live.sh ---
# stateDir is mandatory: the plugin refuses to start without it. No MCP server is added here.
- id: dsh-superagent
  config:
    stateDir: $STATE
# serena fetches a package with uvx on every start and failed to start in this environment.
- id: mcp-serena
  disabled: true
"
  if [[ $DRY -eq 1 ]]; then printf '   [dry-run] append to %s:\n%s\n' "$PATCH" "$BLOCK"
  else printf '%s' "$BLOCK" >> "$PATCH"; fi
fi

step "4b/6 worker preset: skills from superagent's own copy"
OVERRIDE="$ROOT/config/superagent/worker-preset.override.yml"
if [[ ! -f "$OVERRIDE" ]]; then
  echo "   refused: $OVERRIDE missing" >&2; exit 3
fi
if grep -q 'id: dsh-superagent-worker-preset' "$PATCH"; then
  echo "   worker preset already overridden, left unchanged"
else
  if [[ $DRY -eq 1 ]]; then
    echo "   [dry-run] append $(wc -l < "$OVERRIDE") lines from $OVERRIDE with skills dir $STATE/skills"
  else
    sed "s#__SKILLS_DIR__#$STATE/skills#" "$OVERRIDE" >> "$PATCH"
  fi
fi

step "5/6 skills copy -> $STATE/skills"
run mkdir -p "$STATE/skills"
if [[ -d "$ROOT/.dsh/skills" ]]; then
  run cp -aL "$ROOT/.dsh/skills/." "$STATE/skills/"
  echo "   skills in the copy: $(ls "$STATE/skills" | wc -l)"
fi

step "6/6 verify the composed profile"
if [[ $DRY -eq 1 ]]; then
  echo "   [dry-run] dsh --profile $PROFILE --dump-config"
  exit 0
fi
count_entries() { grep -cE '^- id:|^    - id:' "$1" || true; }
BEFORE="$(mktemp)"
DSH_HOME="$DSH_HOME" dsh --profile "$PROFILE" --dump-config > "$BEFORE" 2>/dev/null || true
if ! grep -q 'id: webserver' "$BEFORE"; then
  echo "   refused: the profile does not compose ($(wc -l < "$BEFORE") lines). Its node_modules is"
  echo "   probably missing or its links are stale. Run this from the real profile directory."
  rm -f "$BEFORE"; exit 3
fi
BASE_N="$(count_entries "$BEFORE")"
rm -f "$BEFORE"

AFTER="$(mktemp)"
DSH_HOME="$DSH_HOME" dsh --profile "$PROFILE" --dump-config > "$AFTER" 2>/dev/null || true
NOW_N="$(count_entries "$AFTER")"
fail=0
for id in dsh-superagent dsh-superagent-github dsh-superagent-worker-preset dsh-superagent-router-preset; do
  if grep -q "id: $id$" "$AFTER"; then printf '   ok   %s\n' "$id"; else printf '   MISS %s\n' "$id"; fail=1; fi
done
# The preset override must carry the copy's skill root, or the worker still reads the shared tree.
if grep -A70 'id: dsh-superagent-worker-preset' "$AFTER" | grep -q "$STATE/skills"; then
  printf '   ok   worker preset reads %s/skills\n' "$STATE"
else
  printf '   MISS worker preset skill root\n'; fail=1
fi
printf '   entries before: %s | after: %s\n' "$BASE_N" "$NOW_N"
if [[ "$NOW_N" -lt "$BASE_N" ]]; then
  printf '   FAIL the composed tree shrank — the patch removed entries\n'; fail=1
fi
rm -f "$AFTER"

if [[ $fail -ne 0 ]]; then
  echo
  echo "stop: verification failed. Restore the backup and read the dump:"
  echo "  cp -a $PATCH.before-superagent.* $PATCH"
  exit 1
fi
echo
echo "done. dsh-superagent is in profile '$PROFILE'. It needs its GitHub questions answered"
echo "before it should run: read SETUP.md in $CHECKOUT and answer them, then restart dsh."
