#!/usr/bin/env bash
# patch_archaeology_selftest.sh — the two controls, built from scratch and asserted.
#
# A patch-archaeology filter that never reports a sibling is silent, not precise. These two
# fixtures separate the two failures:
#
#   positive-control   the fix guards depositA, depositB writes the same state unguarded
#                      -> the tool MUST print sibling-open with the depositB line
#   negative-control   the fix guards BOTH writers -> the tool MUST NOT print a sibling
#
# Exit 0 both controls pass; exit 1 a control failed (and the diff between expected and actual
# verdicts is printed). Runs offline, in a temp dir, and writes nothing into the repo.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TOOL="$ROOT/scripts/patch_archaeology.py"
TMP="$(mktemp -d -t pa-selftest-XXXXXX)"
trap 'rm -rf "$TMP"' EXIT

build() { # $1 dir, $2 mode = open|guarded
  mkdir -p "$1/src"
  git -C "$1" init -q .
  git -C "$1" config user.email selftest@local
  git -C "$1" config user.name selftest
  cat > "$1/src/Vault.sol" <<'SOL'
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;

contract Vault {
    address public owner;
    uint256 public total;

    constructor() {
        owner = msg.sender;
    }

    function depositA(uint256 amount) external {
        total += amount;
    }

    function depositB(uint256 amount) external {
        total += amount;
    }
}
SOL
  git -C "$1" add -A && git -C "$1" commit -qm "init vault"
  python3 - "$1/src/Vault.sol" "$2" <<'PY'
import sys
path, mode = sys.argv[1], sys.argv[2]
text = open(path).read()
guarded = '        require(msg.sender == owner, "not owner");\n'
a = text.replace("    function depositA(uint256 amount) external {\n", "    function depositA(uint256 amount) external {\n" + guarded)
if mode == "guarded":
    a = a.replace("    function depositB(uint256 amount) external {\n", "    function depositB(uint256 amount) external {\n" + guarded)
open(path, "w").write(a)
PY
  git -C "$1" add -A
  git -C "$1" commit -qm "fix: only the owner may increase total on depositA"
}

fail=0
echo "patch-archaeology selftest"

# positive control: a sibling writer that did NOT receive the patch must be found
build "$TMP/open" open
out_pos="$(python3 "$TOOL" --repo "$TMP/open" --max 5 2>&1)"; rc_pos=$?
if [ "$rc_pos" -ne 0 ]; then
  echo "FAIL positive-control: exit=$rc_pos"; echo "$out_pos"; fail=1
elif ! printf '%s' "$out_pos" | grep -q "sibling-open"; then
  echo "FAIL positive-control: expected verdict sibling-open, got:"; echo "$out_pos"; fail=1
elif ! printf '%s' "$out_pos" | grep -qE "total@src/Vault\.sol:1[0-9]"; then
  echo "FAIL positive-control: sibling line not reported"; echo "$out_pos"; fail=1
else
  echo "ok   positive-control: sibling-open + $(printf '%s' "$out_pos" | grep -oE 'total@src/Vault\.sol:[0-9]+')"
fi

# negative control: no unpatched writer left, so no sibling may be reported
build "$TMP/guarded" guarded
out_neg="$(python3 "$TOOL" --repo "$TMP/guarded" --max 5 2>&1)"; rc_neg=$?
if [ "$rc_neg" -ne 0 ]; then
  echo "FAIL negative-control: exit=$rc_neg"; echo "$out_neg"; fail=1
elif printf '%s' "$out_neg" | grep -q "sibling-open"; then
  echo "FAIL negative-control: reported a sibling when both writers are guarded:"; echo "$out_neg"; fail=1
elif ! printf '%s' "$out_neg" | grep -q "patch-local"; then
  echo "FAIL negative-control: expected patch-local, got:"; echo "$out_neg"; fail=1
else
  echo "ok   negative-control: patch-local, no sibling"
fi

# refusals: a directory that is not a git checkout must be refused with exit 2, not an empty pass
mkdir -p "$TMP/nogit"
python3 "$TOOL" --repo "$TMP/nogit" --max 5 >/dev/null 2>&1
rc_git=$?
if [ "$rc_git" -eq 2 ]; then echo "ok   refusal: no git checkout -> exit=2"
else echo "FAIL refusal: expected exit=2 for a non-git directory, got exit=$rc_git"; fail=1; fi

python3 "$TOOL" --repo "$TMP/does-not-exist" --max 5 >/dev/null 2>&1
rc_path=$?
if [ "$rc_path" -eq 3 ]; then echo "ok   refusal: bad path -> exit=3"
else echo "FAIL refusal: expected exit=3 for a missing path, got exit=$rc_path"; fail=1; fi

if [ "$fail" -eq 0 ]; then echo "selftest ok: 2 controls + 2 refusals"; else echo "selftest FAILED"; fi
exit "$fail"
