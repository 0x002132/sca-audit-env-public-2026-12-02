#!/usr/bin/env bash
set -euo pipefail

deposit_cmd() {
  cast send "$VAULT_ADDR" "depositNative(uint256)" 1000
}
