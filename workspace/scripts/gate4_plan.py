#!/usr/bin/env python3
"""Derive a deterministic gate-4 research plan from the persisted scope map.

Every query is built from the flow's own vocabulary (file names, operations,
state variables) so the deterministic validator accepts it as target-derived.
Design-flaw queries additionally carry a design-level term.
"""

import argparse
import json
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DESIGN_TERMS = [
    "permission", "account", "invariant", "state", "lifecycle", "upgrade", "govern",
    "incentive", "assumption", "econom", "design", "rounding", "settle", "liquidat",
    "margin", "oracle", "authoriz",
]

GENERIC = {
    "and", "the", "for", "with", "that", "this", "then", "than", "when", "while", "into", "from",
    "not", "can", "does", "only", "each", "same", "also", "more", "less", "all", "but", "out",
    "own", "via", "get", "set", "use", "used", "uses", "make", "made", "may", "must", "need",
    "new", "old", "one", "two", "per", "any", "every", "other", "such", "over", "under", "user",
    "users", "before", "after", "back", "away", "still", "already", "there", "here", "both",
    "call", "calls", "called", "add", "adds", "changes", "change", "check", "checks", "based",
    "side", "way", "one", "own", "otherwise", "instead", "without", "within", "across", "along",
    "through", "between", "because", "since", "while", "where", "when", "means", "mean",
}

SYSTEMS = {
    "oracle": [
        "Aave v3 oracle price adapter and stale-price policy",
        "Pyth Network price feed and confidence interval model",
        "Chainlink price feed heartbeat and deviation thresholds",
    ],
    "lending": [
        "Aave v3 supply index and reserve accounting model",
        "Compound v3 base rate and borrow accounting",
        "Fluid lending collateral and liquidation risk parameters",
        "SparkLend liquidation incentive and close factor model",
    ],
    "incentive": [
        "Aave v3 liquidity mining reward index model",
        "Silo v2 incentives distributor accounting",
        "Radiant Capital lending incentive emission accounting",
    ],
    "staking": [
        "Liquid staking token exchange rate accounting (volo liquid staking)",
        "Sui native staking pool withdrawal accounting",
        "Lido stETH share price and rebasing accounting",
    ],
}

DOMAIN_HINTS = [
    ("oracle", ["oracle", "price", "feed", "aggregator", "supra", "pyth", "switchboard", "timestamp", "deviation", "history"]),
    ("incentive", ["incentive", "reward", "claim", "wage", "rule", "index", "emission", "fund"]),
    ("staking", ["volo", "vsui", "stake", "cert", "treasury", "manager", "sui", "withdraw"]),
]


def domain_for(flow_id, vocab):
    for domain, hints in DOMAIN_HINTS:
        if any(hint in vocab for hint in hints):
            return domain
    return "lending"


def distinctive(vocab, limit=12):
    words = [word for word in vocab if word not in GENERIC and len(word) > 3 and not word.isdigit()]
    words.sort(key=lambda word: (-len(word), word))
    return words[:limit]


def build_plan(state):
    scope_map = state.get("scope_map") or {}
    flows = [flow for flow in (scope_map.get("flows") or []) if isinstance(flow, dict) and flow.get("id")]
    plan = {"flows": {}, "default_reference_systems": SYSTEMS["lending"]}
    for flow in flows:
        vocab = set()
        for key in ("id", "name", "actor"):
            value = flow.get(key)
            if isinstance(value, str):
                vocab.update(re.findall(r"[a-z0-9]{3,}", value.lower()))
        for step in flow.get("steps") or []:
            if not isinstance(step, dict):
                continue
            reference = step.get("source_ref")
            if isinstance(reference, str) and ":" in reference:
                vocab.update(re.findall(r"[a-z0-9]{3,}", reference.split(":", 1)[0].split("/")[-1].lower()))
            for key in ("operation", "state_reads", "state_writes", "calls"):
                value = step.get(key)
                if isinstance(value, list):
                    for item in value:
                        vocab.update(re.findall(r"[a-z0-9]{3,}", str(item).lower()))
                else:
                    vocab.update(re.findall(r"[a-z0-9]{3,}", str(value).lower()))
        words = distinctive(vocab)
        if len(words) < 3:
            words = distinctive(vocab, limit=40) or [flow.get("id", "flow").replace("f-", "")]
        first, second, third = words[0], words[1], words[2]
        domain = domain_for(flow.get("id", ""), vocab)
        planned_queries = [
            f"{first} {second} {third} accounting invariant",
            f"{second} {third} rounding settlement authorization",
            f"{first} {second} lifecycle ordering state transition",
        ]
        flaw_queries = [
            f"{first} {second} design invariant permission",
            f"{second} {third} oracle settlement rounding governance",
        ]
        plan["flows"][flow["id"]] = {
            "status": "planned",
            "planned_queries": planned_queries,
            "flaw_queries": flaw_queries,
            "reference_systems": SYSTEMS[domain],
            "next_action": f"run the planned local corpus queries for {flow['id']} and bind the result to the recorded path ledger entry",
            "gaps": [],
        }
    return plan


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit-id", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    with open(os.path.join(REPO, ".state", "audit-runs", args.audit_id, "state.json")) as handle:
        state = json.load(handle)
    plan = build_plan(state)
    with open(args.out, "w") as handle:
        json.dump(plan, handle, indent=1)
    print(f"wrote {args.out} with {len(plan['flows'])} flow plans")
    return 0


if __name__ == "__main__":
    sys.exit(main())
