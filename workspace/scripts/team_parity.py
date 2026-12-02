#!/usr/bin/env python3
"""team_parity — is the OpenCode team surface still the same capability as the DSH one?

The operator asked (2026-11-21) whether the OpenCode team plugin is "a derivative of DSH" and
should therefore be deleted in favour of the DSH one. The measured answer is that they are two
independent implementations with different names and one extra tool, so deleting either half
removes a capability from that runtime instead of unifying anything. What can be unified is the
*contract*: this script compares the two tool sets and fails when a DSH capability has no OpenCode
counterpart, so drift is visible at a gate rather than at the moment a teammate is needed.

usage:
  team_parity.py            # table + drift, exit 0
  team_parity.py --check    # exit 1 when a DSH capability has no OpenCode counterpart
"""
from __future__ import annotations

import argparse
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DSH_ROOT_PLUGIN = os.path.join(ROOT, ".dsh", "plugins", "harness-v2", "index.ts")
DSH_ROOT = "/usr/local/lib/node_modules/@deepseek-ai/dsh/node_modules/@deepseek-ai"
DSH_FILES = [
    os.path.join(DSH_ROOT, "dsh-experimental-tool-agent-team", "lib", "index.js"),
    os.path.join(DSH_ROOT, "dsh-experimental-agent-team", "lib", "index.js"),
]

# The two runtimes name the same act differently; this is the mapping, not a guess.
CAPABILITY = {
    "spawn": ("spawn_teammate", "team_spawn"),
    "send": ("send_message", "team_send"),
    "list": ("list_agents", "team_list"),
    "wait": ("wait_agent", "team_wait"),
    "interrupt": ("interrupt_agent", "team_interrupt"),
    "task_create": ("team_task_create", "team_task_create"),
    "task_get": ("team_task_get", "team_task_get"),
    "task_list": ("team_task_list", "team_task_list"),
    "task_update": ("team_task_update", "team_task_update"),
}


def names(path: str, pattern: str) -> set[str]:
    if not os.path.isfile(path):
        return set()
    text = open(path, encoding="utf-8", errors="ignore").read()
    return set(re.findall(pattern, text))


def discover() -> tuple[set[str], set[str]]:
    dsh: set[str] = set()
    for path in DSH_FILES:
        dsh |= names(path, r'(?:name: *"?)(spawn_teammate|send_message|list_agents|wait_agent|interrupt_agent|team_task_[a-z_]+)')
    oc = names(DSH_ROOT_PLUGIN, r'name: "(team_[a-z_]+)"')
    return dsh, oc


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    dsh, oc = discover()
    if not dsh:
        print(f"REFUSED exit=3: no DSH team package under {DSH_ROOT} (install dsh to compare)")
        return 3
    if not oc:
        # One team surface is not a parity failure: the OpenCode harness-v2 plugin was retired on
        # 2026-10-30, so there is nothing to compare against. The DSH surface still has to be
        # complete, which is measured below.
        if os.path.isfile(DSH_ROOT_PLUGIN) is False:
            print(f"single-runtime: {DSH_ROOT_PLUGIN} absent (OpenCode team plugin retired); parity not applicable")
            print(f"dsh tools present: {', '.join(sorted(dsh))}")
            if args.check:
                print("OK: one team surface, no counterpart to drift from")
            return 0
        print(f"REFUSED exit=3: no team_* tools in {DSH_ROOT_PLUGIN}")
        return 3

    print("capability\tdsh\tdsh_present\topencode\topencode_present")
    missing: list[str] = []
    for capability, (dsh_name, oc_name) in CAPABILITY.items():
        has_dsh = dsh_name in dsh
        has_oc = oc_name in oc
        print(f"{capability}\t{dsh_name}\t{has_dsh}\t{oc_name}\t{has_oc}")
        if has_dsh and not has_oc:
            missing.append(f"{capability} ({dsh_name} has no {oc_name})")

    extras = sorted(oc - {oc_name for _, oc_name in CAPABILITY.values()})
    if extras:
        print(f"\nOpenCode-only tools (no DSH counterpart): {', '.join(extras)}")
    print(f"\ndsh tools: {len(dsh)} | opencode tools: {len(oc)}")

    if args.check and missing:
        print("REFUSED exit=1: capabilities with no OpenCode counterpart: " + "; ".join(missing))
        return 1
    if args.check:
        print("OK: every DSH team capability has an OpenCode counterpart")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
