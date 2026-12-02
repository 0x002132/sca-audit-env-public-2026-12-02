#!/usr/bin/env python3
"""deepmap.py - exhaustive deep map of a smart-contract repository.

One deterministic pass over the target source produces a machine-readable
document that describes, from source only:

  layers          the architecture of the target (which files belong to which
                  functional layer, per language)
  contracts       every contract, module, package and its members
  functions       every function with its parameters, modifiers and body facts
  invariants      every enforced condition, with the condition text and the
                  function that enforces it
  events          every declared event, every emit site, and the lifecycle
                  state of each event
  mechanisms      the business flows (deposit, withdraw, stake, borrow,
                  liquidate, upgrade, ...) with their entry points, state,
                  events, external calls and the invariants that guard them
  trust boundaries  every call that leaves the contract, graded by how much
                  control the callee has
  access control  who may call what, and which entry points carry no guard
  upgradeability  proxies, initialisers, implementation slots, storage gaps
  oracles         every price or answer feed read
  token flows     every transfer, approval, mint and burn
  call graph      the resolved internal edges with roots, leaves and cycles

Coverage is reported honestly: a language the engine cannot parse deeply is
declared as a gap with its own limitation, never silently ignored.

This engine runs only inside WSL Ubuntu. That is a hard rule, not a warning:
the map is only valid when the paths it records are WSL paths.

Usage:
  python3 scripts/deepmap.py --source <repo-root> --out <file.json>
                             [--include-vendor] [--cgc]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from contract_dsl_parsers import (  # noqa: E402
    DSL_LANGUAGES,
    DSL_LIMITATIONS,
    parse_dsl_file,
)
from lang_parsers import (  # noqa: E402
    GO_LIMITATIONS,
    RUST_LIMITATIONS,
    anchor_account_facts,
    parse_go_file,
    parse_rust_file,
    parse_shallow_file,
)

try:
    from move_parse import LIMITATIONS as MOVE_LIMITATIONS
    from move_parse import build_move_graph, parse_move_file
except ImportError:  # pragma: no cover
    MOVE_LIMITATIONS = []
    build_move_graph = None
    parse_move_file = None

try:
    from repo_scan import (
        DEFAULT_EXCLUDE_DIRS,
        classify_layer,
        git_head,
        is_test_path,
        language_of,
        parse_sol_file,
        refine_language,
    )
except ImportError:  # pragma: no cover
    raise SystemExit("deepmap.py needs repo_scan.py next to it")

SCHEMA = "deep-map/1"

# Languages the engine parses deeply. Every other language is inventoried with
# signatures only and declared as a coverage gap.
DEEP_LANGUAGES = ("solidity", "move", "rust", "go", *DSL_LANGUAGES)
SHALLOW_LANGUAGES = ("vyper", "typescript", "javascript", "python", "shell", "text")


# ---------------------------------------------------------------------------
# WSL guard
# ---------------------------------------------------------------------------

def require_wsl() -> dict:
    """Fail closed unless this runs inside WSL Ubuntu.

    The deep map records absolute paths and invokes WSL-local tooling. A run
    outside WSL would produce a map that cannot be used against the target, so
    the engine refuses instead of emitting a misleading document.
    """
    distro = os.environ.get("WSL_DISTRO_NAME")
    proc_version = ""
    try:
        proc_version = Path("/proc/version").read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        proc_version = ""
    is_wsl = "microsoft" in proc_version.lower() or bool(distro)
    is_ubuntu = "ubuntu" in (distro or "").lower() or "ubuntu" in proc_version.lower()
    if not is_wsl:
        raise SystemExit(
            "FAIL_CLOSED: deepmap.py runs only inside WSL. "
            "Run it from the Ubuntu distro, for example: "
            "wsl -d Ubuntu -- python3 /root/SMART_CONTRACT_AUDIT/scripts/deepmap.py ..."
        )
    if not is_ubuntu:
        raise SystemExit(
            f"FAIL_CLOSED: deepmap.py is bound to Ubuntu WSL, running distro is {distro or 'unknown'}."
        )
    return {"distro": distro, "kernel": proc_version, "wsl": True, "os": "ubuntu"}


# ---------------------------------------------------------------------------
# Solidity deepening
# ---------------------------------------------------------------------------

DELEGATECALL_RE = re.compile(r"\.\s*delegatecall\s*\(")
STATICCALL_RE = re.compile(r"\.\s*staticcall\s*\(")
CALL_RE = re.compile(r"\.\s*call\s*\{")
LOW_CALL_RE = re.compile(r"\.\s*call\s*\(")
TRANSFER_RE = re.compile(r"\.\s*(?:safe)?transfer\s*\(")
TRANSFER_FROM_RE = re.compile(r"\.\s*safeTransferFrom\s*\(|\.\s*transferFrom\s*\(")
SEND_RE = re.compile(r"\.\s*send\s*\(")
SELFDESTRUCT_RE = re.compile(r"\bselfdestruct\s*\(|\bSelfDestruct\s*\(")
CREATE_RE = re.compile(r"\bnew\s+[A-Z][A-Za-z0-9_]*\s*\(")
CREATE2_RE = re.compile(r"\bnew\s+[A-Z][A-Za-z0-9_]*\s*\{\s*salt\s*:")

ROLE_HINTS = (
    ("owner", ("onlyowner", "owner", "admin", "governance", "guardian")),
    ("role-based", ("onlyrole", "hasrole", "accesscontrol", "accessmanager")),
    ("pausable", ("whennotpaused", "nonreentrant", "reentrancyguard")),
)

ORACLE_HINTS = (
    "latestRoundData", "latestAnswer", "getPrice", "getLatestPrice", "priceFeed",
    "oracle", "latestRound", "consult", "getAmountOut", "quote",
    "twap", "cumulativePrice", "getReserves", "observe",
)

TOKEN_HINTS = (
    "transfer", "transferFrom", "safeTransfer", "safeTransferFrom", "approve",
    "mint", "burn", "burnFrom", "transferOwnership", "deposit", "withdraw",
)

UPGRADE_HINTS = (
    "upgradeTo", "upgradeToAndCall", "_authorizeUpgrade", "implementation",
    "initialize", "initializer", "reinitializer", "disableInitializers",
    "setImplementation", "_setImplementation", "delegatecall",
)

PROXY_STORAGE_SLOTS = (
    "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc",  # ERC1967 impl
    "0xb53127684a568b3173ae13b9f8a6016e01962f7f6c0a3d0d1b2b3b4b5b6b7b8b9",  # not used
)

ERC1967_IMPL_SLOT = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"
BEACON_SLOT = "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50"
ROLLBACK_SLOT = "0x49128f9afea8de31c471b0f512e97b9edfe65b5f7c5b4a4b1c2d3e4f5a6b7c8d9"

MOVE_VALUE_TRANSFER_METHODS = {
    "public_transfer", "public_freeze_object", "take", "split", "destroy_zero",
    "withdraw", "join", "mint", "burn", "transfer", "public_transfer_object",
}

MOVE_EXTERNAL_MODULES = {
    "coin", "balance", "object", "event", "table", "bag", "vec_map", "vec_set",
    "transfer", "clock", "tx_context", "random", "sui", "math", "std", "type_name",
}

MECHANISM_KEYWORDS = {
    "deposit": ("deposit", "enter", "join", "provide", "stake", "mint_shares", "add_liquidity", "supply"),
    "withdraw": ("withdraw", "exit", "leave", "unstake", "redeem", "remove_liquidity", "borrow_repay"),
    "borrow": ("borrow", "take_loan", "open_position", "leverage", "mint_position"),
    "repay": ("repay", "close_position", "return_funds", "settle"),
    "liquidate": ("liquidate", "seize", "foreclose", "auction"),
    "swap": ("swap", "exchange", "trade", "convert"),
    "transfer": ("transfer", "send", "rescue", "sweep"),
    "approval": ("approve", "set_operator", "delegate", "permit"),
    "harvest": ("harvest", "compound", "claim_rewards", "collect"),
    "price-update": ("set_price", "update_price", "push_oracle", "set_feed", "update_answer"),
    "governance": ("vote", "propose", "execute_proposal", "queue"),
    "upgrade": ("upgrade", "migrate", "set_implementation", "reinitialize"),
    "pause": ("pause", "unpause", "freeze", "emergency"),
    "ownership": ("transfer_ownership", "renounce_ownership", "set_admin", "grant_role"),
    "reward": ("add_reward", "set_reward", "update_reward", "distribute"),
    "fee": ("set_fee", "update_fee", "collect_fee", "charge_fee"),
    "config": ("set_config", "configure", "update_config", "set_parameters"),
    "oracle": ("set_oracle", "set_feed", "update_oracle"),
    "whitelist": ("whitelist", "blacklist", "set_allowlist", "set_operator"),
    "recovery": ("recover", "rescue", "emergency_withdraw", "sweep"),
}


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _severity_of_guard(cond: str) -> str:
    low = (cond or "").lower()
    if any(k in low for k in ("balance", "amount", "value", "supply", "reserve", "collateral", "debt")):
        return "value-bearing"
    if any(k in low for k in ("msg.sender", "sender", "owner", "role", "authorized")):
        return "access"
    if any(k in low for k in ("now", "block.", "timestamp", "deadline", "expiry")):
        return "time"
    if any(k in low for k in ("status", "paused", "frozen", "active", "initialized")):
        return "state"
    return "generic"


def deepen_solidity(rel: str, text: str, records: list) -> dict:
    """Extract the deep facts from parsed Solidity records."""
    facts = {
        "trust_boundaries": [],
        "oracles": [],
        "token_flows": [],
        "upgrade_markers": [],
        "danger_patterns": [],
        "events_emitted": [],
    }
    source_lines = text.splitlines()
    for rec in records:
        cname = rec["name"]
        body_all = text
        for fn in rec["functions"]:
            qual = f"{cname}.{fn['name']}"
            fname = fn["name"]
            guards = fn.get("guards", [])
            fn["invariant_ids"] = []
            for idx, cond in enumerate(guards):
                inv_id = f"{rel}:{fn.get('line')}:{qual}:g{idx}"
                fn["invariant_ids"].append(inv_id)
                facts.setdefault("invariants", []).append({
                    "id": inv_id,
                    "kind": "guard",
                    "condition": cond,
                    "contract": cname,
                    "function": fname,
                    "file": rel,
                    "line": fn.get("line"),
                    "enforcement": "revert-on-false",
                    "criticality": _severity_of_guard(cond),
                    "language": "solidity",
                })
            for mod in fn.get("modifier_guards", []):
                inv_id = f"{rel}:{fn.get('line')}:{qual}:m{mod['modifier']}"
                fn.setdefault("invariant_ids", []).append(inv_id)
                facts.setdefault("invariants", []).append({
                    "id": inv_id,
                    "kind": "modifier",
                    "condition": mod["condition"],
                    "modifier": mod["modifier"],
                    "contract": cname,
                    "function": fname,
                    "file": rel,
                    "line": fn.get("line"),
                    "enforcement": "revert-on-false",
                    "criticality": _severity_of_guard(mod["condition"]),
                    "language": "solidity",
                })
            for err in fn.get("revert_errors", []):
                facts.setdefault("invariants", []).append({
                    "id": f"{rel}:{fn.get('line')}:{qual}:e{err}",
                    "kind": "custom-error",
                    "condition": f"revert {err}(...)",
                    "contract": cname,
                    "function": fname,
                    "file": rel,
                    "line": fn.get("line"),
                    "enforcement": "revert",
                    "criticality": "generic",
                    "language": "solidity",
                })
            for ev in fn.get("emits", []):
                facts["events_emitted"].append({
                    "event": ev, "contract": cname, "function": fname,
                    "file": rel, "line": fn.get("line"),
                })
            body_slice = _function_body(source_lines, fn)
            for call in fn.get("calls", []):
                recv = call.get("receiver", "")
                meth = call.get("method", "")
                call_line = _line_in_body(source_lines, fn, re.escape(meth) + r"\s*\(") if meth else fn.get("line")
                facts.setdefault("external_calls", []).append({
                    "contract": cname, "function": fname, "file": rel,
                    "line": call_line, "receiver": recv, "method": meth,
                })
            # trust boundaries inside the function body
            for kind, rx in (
                ("delegatecall", DELEGATECALL_RE),
                ("staticcall", STATICCALL_RE),
                ("call-value", CALL_RE),
                ("call", LOW_CALL_RE),
                ("transfer", TRANSFER_RE),
                ("transferFrom", TRANSFER_FROM_RE),
                ("send", SEND_RE),
            ):
                match = rx.search(body_slice)
                if match:
                    facts["trust_boundaries"].append({
                        "contract": cname, "function": fname, "file": rel,
                        "line": _body_match_line(fn, body_slice, match.start()), "kind": kind,
                        "risk": _trust_risk(kind),
                    })
            if SELFDESTRUCT_RE.search(body_slice):
                facts["danger_patterns"].append({
                    "pattern": "selfdestruct", "contract": cname,
                    "function": fname, "file": rel,
                    "line": _line_in_body(source_lines, fn, SELFDESTRUCT_RE),
                    "severity": "critical",
                })
            if re.search(r"\.\s*call\s*\{\s*value\s*:", body_slice):
                facts["danger_patterns"].append({
                    "pattern": "call-value", "contract": cname,
                    "function": fname, "file": rel,
                    "line": _line_in_body(source_lines, fn, re.compile(r"\.\s*call\s*\{\s*value\s*:")),
                    "severity": "high",
                })
            if re.search(r"\bunchecked\s*\{", body_slice):
                facts["danger_patterns"].append({
                    "pattern": "unchecked-block", "contract": cname,
                    "function": fname, "file": rel,
                    "line": _line_in_body(source_lines, fn, re.compile(r"\bunchecked\s*\{")),
                    "severity": "medium",
                })
            if fn.get("assembly"):
                facts["danger_patterns"].append({
                    "pattern": "inline-assembly", "contract": cname,
                    "function": fname, "file": rel, "line": fn.get("line"),
                    "severity": "medium",
                })
            for hint in ORACLE_HINTS:
                if hint in body_slice:
                    facts["oracles"].append({
                        "hint": hint, "contract": cname, "function": fname,
                        "file": rel, "line": fn.get("line"),
                    })
            for hint in TOKEN_HINTS:
                if re.search(r"\.\s*" + hint + r"\s*\(", body_slice):
                    facts["token_flows"].append({
                        "operation": hint, "contract": cname, "function": fname,
                        "file": rel, "line": fn.get("line"),
                    })
            for hint in UPGRADE_HINTS:
                if hint in fname:
                    facts["upgrade_markers"].append({
                        "hint": hint, "contract": cname, "function": fname,
                        "file": rel, "line": fn.get("line"),
                    })
            if fn.get("try_catch"):
                facts["danger_patterns"].append({
                    "pattern": "try-catch", "contract": cname,
                    "function": fname, "file": rel, "line": fn.get("line"),
                    "severity": "low",
                })
        # contract-level facts
        if re.search(r"initializer|reinitializer", text) and cname:
            facts["upgrade_markers"].append({
                "hint": "initializer-modifier", "contract": cname,
                "function": None, "file": rel, "line": rec.get("line"),
            })
        if ERC1967_IMPL_SLOT in body_all or BEACON_SLOT in body_all:
            facts["upgrade_markers"].append({
                "hint": "erc1967-slot", "contract": cname,
                "function": None, "file": rel, "line": rec.get("line"),
            })
        if re.search(r"__gap|__gapx|sload\(.*0x[0-9a-fA-F]{64}", body_all):
            facts["upgrade_markers"].append({
                "hint": "storage-gap", "contract": cname,
                "function": None, "file": rel, "line": rec.get("line"),
            })
        if re.search(r"\bimmutable\b", body_all):
            facts["upgrade_markers"].append({
                "hint": "immutable-state", "contract": cname,
                "function": None, "file": rel, "line": rec.get("line"),
            })
    return facts


def _trust_risk(kind: str) -> str:
    return {
        "delegatecall": "critical",
        "call-value": "high",
        "call": "medium",
        "staticcall": "low",
        "transfer": "medium",
        "transferFrom": "medium",
        "send": "high",
    }.get(kind, "medium")


def _function_body(lines: list, fn: dict) -> str:
    """Body slice of a Solidity function from its line range."""
    start = max((fn.get("line") or 1) - 1, 0)
    end = min(fn.get("end_line") or start, len(lines))
    if end <= start:
        return ""
    return "\n".join(lines[start:end])


def _body_match_line(fn: dict, body: str, offset: int) -> int:
    """Source line of a match inside the body slice, not the function header."""
    return (fn.get("line") or 1) + body[:max(offset, 0)].count("\n")


def _line_in_body(lines: list, fn: dict, pattern) -> int:
    """First source line inside the body that matches pattern."""
    body = _function_body(lines, fn)
    match = pattern.search(body) if hasattr(pattern, "search") else None
    if not match:
        return fn.get("line")
    return _body_match_line(fn, body, match.start())


def _access_roles(rec: dict) -> list:
    roles = []
    text = " ".join(str(m).lower() for m in rec.get("modifiers", []))
    mods = " ".join(
        " ".join(m.get("modifiers", [])).lower()
        for m in rec.get("functions", [])
    )
    blob = text + " " + mods
    for role, hints in ROLE_HINTS:
        if any(h in blob for h in hints):
            roles.append(role)
    return roles


# ---------------------------------------------------------------------------
# Mechanisms
# ---------------------------------------------------------------------------

def build_mechanisms(functions: list, invariants: list, events_emitted: list,
                     external_calls: list, token_flows: list) -> list:
    """Group functions into business mechanisms from their names and facts."""
    buckets = defaultdict(lambda: {
        "entry_points": [], "test_entry_points": [], "contracts": [], "files": [],
        "state_touched": [], "events": [], "external_calls": [],
        "invariants": [], "token_operations": [],
    })
    inv_by_fn = defaultdict(list)
    for inv in invariants:
        key = (inv.get("file"), inv.get("contract"), inv.get("function"))
        inv_by_fn[key].append(inv["id"])
    ev_by_fn = defaultdict(list)
    for ev in events_emitted:
        ev_by_fn[(ev.get("file"), ev.get("contract"), ev.get("function"))].append(ev["event"])
    call_by_fn = defaultdict(list)
    for call in external_calls:
        call_by_fn[(call.get("file"), call.get("contract"), call.get("function"))].append(
            f"{call.get('receiver')}.{call.get('method')}"
        )
    tok_by_fn = defaultdict(list)
    for tok in token_flows:
        tok_by_fn[(tok.get("file"), tok.get("contract"), tok.get("function"))].append(tok["operation"])

    for fn in functions:
        if fn.get("declaration"):
            continue
        name = (fn.get("name") or "").lower()
        mech = None
        for key, needles in MECHANISM_KEYWORDS.items():
            if any(n in name for n in needles):
                mech = key
                break
        if mech is None:
            continue
        bucket = buckets[mech]
        qual = f"{fn.get('contract')}.{fn.get('name')}"
        in_test = (
            fn.get("layer") in {"tests", "test-harness"}
            or is_test_path(str(fn.get("file") or ""))
        )
        entry = {
            "qualified": qual, "contract": fn.get("contract"),
            "function": fn.get("name"), "file": fn.get("file"),
            "line": fn.get("line"), "visibility": fn.get("visibility"),
            "layer": fn.get("layer"),
        }
        # A test helper is not an attack surface. It is recorded apart so the
        # mechanism keeps its real entry points and still shows the tests.
        if in_test:
            bucket["test_entry_points"].append(entry)
        else:
            bucket["entry_points"].append(entry)
        bucket["contracts"].append(fn.get("contract"))
        bucket["files"].append(fn.get("file"))
        bucket["state_touched"].extend(
            [w["name"] for w in fn.get("writes", [])] + [r["name"] for r in fn.get("reads", [])]
        )
        key3 = (fn.get("file"), fn.get("contract"), fn.get("name"))
        bucket["events"].extend(ev_by_fn.get(key3, []))
        bucket["external_calls"].extend(call_by_fn.get(key3, []))
        bucket["invariants"].extend(inv_by_fn.get(key3, []))
        bucket["token_operations"].extend(tok_by_fn.get(key3, []))

    mechanisms = []
    for name, b in sorted(buckets.items()):
        mechanisms.append({
            "id": f"mech:{name}",
            "name": name,
            "entry_points": b["entry_points"],
            "entry_point_count": len(b["entry_points"]),
            "test_entry_points": b["test_entry_points"],
            "test_entry_point_count": len(b["test_entry_points"]),
            "contracts": sorted({c for c in b["contracts"] if c}),
            "files": sorted({f for f in b["files"] if f}),
            "state_touched": sorted(set(b["state_touched"])),
            "events": sorted(set(b["events"])),
            "external_calls": sorted(set(b["external_calls"])),
            "invariants": sorted(set(b["invariants"])),
            "token_operations": sorted(set(b["token_operations"])),
        })
    return mechanisms


# ---------------------------------------------------------------------------
# CodeGraphContext bridge
# ---------------------------------------------------------------------------

def cgc_bin() -> str | None:
    for cand in (
        os.environ.get("CGC_BIN"),
        "/root/.venvs/cgc/bin/cgc",
        shutil_which("cgc"),
    ):
        if not cand:
            continue
        p = Path(cand)
        if p.exists() and os.access(p, os.X_OK):
            return str(p)
    return None


def shutil_which(name: str) -> str | None:
    for d in os.environ.get("PATH", "").split(os.pathsep):
        p = Path(d) / name
        if p.exists() and os.access(p, os.X_OK):
            return str(p)
    return None


def cgc_index(source: Path, bin_path: str, timeout: int = 900) -> dict:
    """Index the target with CodeGraphContext and return the raw result."""
    result = {"indexed": False, "backend": None, "stdout": "", "stderr": "", "ok": False}
    try:
        proc = subprocess.run(
            [bin_path, "index", str(source)],
            capture_output=True, text=True, timeout=timeout, check=False,
            cwd=str(source),
        )
        result["stdout"] = (proc.stdout or "")[-4000:]
        result["stderr"] = (proc.stderr or "")[-4000:]
        result["ok"] = proc.returncode == 0
        result["indexed"] = result["ok"]
        result["returncode"] = proc.returncode
    except subprocess.TimeoutExpired:
        result["stderr"] = f"timeout after {timeout}s"
    except Exception as exc:  # noqa: BLE001
        result["stderr"] = str(exc)
    return result


def cgc_query(bin_path: str, args: list, timeout: int = 180) -> dict:
    try:
        proc = subprocess.run(
            [bin_path] + args,
            capture_output=True, text=True, timeout=timeout, check=False,
        )
        return {
            "args": args, "returncode": proc.returncode,
            "stdout": (proc.stdout or "")[-8000:], "stderr": (proc.stderr or "")[-2000:],
        }
    except Exception as exc:  # noqa: BLE001
        return {"args": args, "error": str(exc)}


# ---------------------------------------------------------------------------
# Main build
# ---------------------------------------------------------------------------

def progress(message: str) -> None:
    """Phase marker on stderr, so a long run is never silent."""
    print(f"[deepmap] {message}", file=sys.stderr, flush=True)


def _collect_vendor_bases(source: Path, names: list[str], limit_files: int = 400) -> tuple[dict, dict]:
    """Resolve base contracts that live in a vendored dependency tree.

    A target that excludes ``lib/``/``vendor/`` still inherits guards such as
    ``onlyOwner`` from those trees. Parsing every vendor file would cost more
    than the target itself, so only files that declare a base named by an
    in-scope contract (or by another resolved vendor base) are parsed.
    """
    wanted = sorted({str(name) for name in names if str(name or "").strip()})
    candidates = defaultdict(list)
    declaration = re.compile(r"\b(?:abstract\s+)?(?:contract|interface|library)\s+([A-Za-z_]\w*)")
    for path in sorted(source.rglob("*.sol")):
        rel = path.relative_to(source).as_posix()
        parts = rel.split("/")
        if parts[0] not in {"lib", "vendor", "node_modules"}:
            continue
        if any(part in DEFAULT_EXCLUDE_DIRS for part in parts[:-1]):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for declared in set(declaration.findall(text)):
            candidates[declared].append(rel)
    for items in candidates.values():
        items.sort(key=lambda rel: (rel.count("/"), rel))

    parsed: dict = {}
    by_name: dict = defaultdict(list)
    pending = set(wanted)
    processed = set()
    truncated = False
    while pending:
        name = pending.pop()
        if name in processed or by_name.get(name):
            continue
        processed.add(name)
        for rel in candidates.get(name, []):
            if rel not in parsed:
                if len(parsed) >= limit_files:
                    truncated = True
                    break
                try:
                    text = (source / rel).read_text(encoding="utf-8", errors="replace")
                    parsed[rel] = parse_sol_file(rel, text)
                except Exception:  # noqa: BLE001 - a malformed vendor file is not fatal
                    parsed[rel] = []
            for rec in parsed[rel]:
                rec.setdefault("language", "solidity")
                for base in rec.get("bases") or []:
                    if base not in by_name and base not in pending and base not in processed:
                        pending.add(base)
                if rec.get("name") == name:
                    by_name[name].append(rec)
            if by_name.get(name):
                break
    stats = {
        "candidate_names": len(wanted),
        "resolved_names": len(by_name),
        "files_parsed": len(parsed),
        "limit_files": limit_files,
        "truncated": truncated,
    }
    return {name: recs for name, recs in sorted(by_name.items())}, stats


def _resolve_inheritance(contracts: dict, edges: list, external_bases: dict | None = None) -> dict:
    """Resolve base modifiers and roles for Solidity contracts.

    The walk is an approximate depth-first linearisation, not full C3. It is
    enough to attribute an inherited ``onlyOwner`` guard to the derived
    function, and every base the walk could not resolve is recorded instead of
    being silently treated as absent. ``external_bases`` carries base records
    parsed from a vendored dependency tree; they are used for resolution but
    are not written back into the target contract map.
    """
    external_bases = external_bases or {}
    by_name = defaultdict(list)
    for key, rec in contracts.items():
        by_name[rec.get("name")].append((key, rec))
    for name, records in external_bases.items():
        for rec in records or []:
            by_name[name].append((f"{name}@{rec.get('file')}", rec))
    resolved: dict = {}
    unresolved: list = []
    cycles: list = []
    visiting: set = set()

    def order(name: str) -> list:
        if name in resolved:
            return resolved[name]
        if name in visiting:
            cycles.append(name)
            return []
        visiting.add(name)
        result: list = []
        for _key, rec in by_name.get(name, []):
            for base in rec.get("bases") or []:
                if base not in by_name:
                    unresolved.append({"contract": name, "base": base, "file": rec.get("file")})
                    continue
                if base not in result:
                    result.append(base)
                for item in order(base):
                    if item not in result:
                        result.append(item)
        visiting.discard(name)
        resolved[name] = result
        return result

    inherited_modifiers = 0
    overrides: list = []
    for _key, rec in contracts.items():
        if rec.get("language") != "solidity":
            continue
        bases = order(rec["name"])
        rec["linearized_bases"] = bases
        base_roles: list = []
        base_modifiers: dict = {}
        base_functions: dict = {}
        for base in bases:
            for _bkey, base_rec in by_name.get(base, []):
                base_roles.extend(base_rec.get("roles") or [])
                for mod in base_rec.get("modifiers") or []:
                    base_modifiers.setdefault(mod["name"], mod)
                for base_fn in base_rec.get("functions") or []:
                    base_functions.setdefault(base_fn["name"], base_fn)
        rec["roles"] = list(dict.fromkeys([*(rec.get("roles") or []), *base_roles]))
        own_modifiers = {mod["name"] for mod in rec.get("modifiers") or []}
        for fn in rec.get("functions") or []:
            for mod_name in fn.get("modifiers") or []:
                if mod_name in own_modifiers:
                    continue
                base_mod = base_modifiers.get(mod_name)
                if not base_mod:
                    continue
                existing = {(item.get("modifier"), item.get("condition")) for item in fn.get("modifier_guards") or []}
                for condition in base_mod.get("guards") or []:
                    if (mod_name, condition) in existing:
                        continue
                    fn.setdefault("modifier_guards", []).append({
                        "modifier": mod_name, "condition": condition,
                        "inherited_from": base_mod.get("file"),
                    })
                    inherited_modifiers += 1
            if fn.get("name") in base_functions:
                overrides.append({
                    "contract": rec["name"], "function": fn["name"],
                    "file": rec.get("file"), "line": fn.get("line"),
                    "base_file": base_functions[fn["name"]].get("file"),
                })
    return {
        "model": "approximate depth-first linearisation; not full C3",
        "linearized": {name: bases for name, bases in sorted(resolved.items())},
        "unresolved_bases": unresolved,
        "cycles": sorted(set(cycles)),
        "inherited_modifier_guards": inherited_modifiers,
        "vendor_bases": sorted(external_bases),
        "vendor_base_files": {
            name: sorted({rec.get("file") for rec in records if rec.get("file")})
            for name, records in sorted(external_bases.items())
        },
        "overrides": overrides,
        "edges": len(edges),
    }


def build_deep_map(source: Path, include_vendor: bool, want_cgc: bool) -> dict:
    files = {}
    layers = defaultdict(lambda: {"files": 0, "bytes": 0, "languages": Counter(), "contracts": 0})
    lang_counts = Counter()
    lang_inscope = Counter()
    lang_parsed = Counter()
    lang_shallow = Counter()
    lang_contracts = Counter()
    lang_limitations = defaultdict(list)
    parse_warnings = []
    total_bytes = 0

    contracts = {}
    functions_index = {}
    invariants = []
    events_declared = defaultdict(list)
    events_emitted = []
    external_calls = []
    trust_boundaries = []
    oracles = []
    token_flows = []
    upgrade_markers = []
    danger_patterns = []
    all_functions = []
    imports = []
    call_edges = []
    inheritance = []

    sol_all_text = {}

    # Anchor account constraints are declared in a different file from the
    # `#[program]` entry point.  Collect them once, so the entry point inherits
    # signer/PDA/owner guards instead of looking unguarded.
    anchor_accounts: dict = {}
    for path in sorted(source.rglob("*.rs")):
        rel = path.relative_to(source).as_posix()
        parts = rel.split("/")
        if any(part in DEFAULT_EXCLUDE_DIRS for part in parts[:-1]):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "#[derive(" in text and "Accounts" in text:
            anchor_accounts.update(anchor_account_facts(text))

    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(source).as_posix()
        parts = rel.split("/")
        if any(part in DEFAULT_EXCLUDE_DIRS for part in parts[:-1]):
            continue
        try:
            raw = path.read_bytes()
        except OSError as exc:
            parse_warnings.append(f"unreadable: {rel}: {exc}")
            continue
        total_bytes += len(raw)
        text = raw.decode("utf-8", errors="replace")
        lang = refine_language(rel, text)
        lang_counts[lang] += 1
        sha = hashlib.sha256(raw).hexdigest()
        entry = {"language": lang, "bytes": len(raw), "sha256": sha}
        is_vendor = parts[0] in {"lib", "vendor"}
        if is_vendor and not include_vendor:
            entry["layer"] = "vendor"
            files[rel] = entry
            layers["vendor"]["files"] += 1
            layers["vendor"]["bytes"] += len(raw)
            layers["vendor"]["languages"][lang] += 1
            continue
        lang_inscope[lang] += 1

        records = []
        try:
            if lang == "solidity":
                records = parse_sol_file(rel, text)
                sol_all_text[rel] = text
                lang_parsed["solidity"] += 1
                facts = deepen_solidity(rel, text, records)
                invariants.extend(facts.get("invariants", []))
                events_emitted.extend(facts.get("events_emitted", []))
                external_calls.extend(facts.get("external_calls", []))
                trust_boundaries.extend(facts.get("trust_boundaries", []))
                oracles.extend(facts.get("oracles", []))
                token_flows.extend(facts.get("token_flows", []))
                upgrade_markers.extend(facts.get("upgrade_markers", []))
                danger_patterns.extend(facts.get("danger_patterns", []))
                for rec in records:
                    for ev in rec.get("events", []):
                        events_declared[ev["name"]].append({
                            "contract": rec["name"], "file": rel, "line": ev.get("line"),
                            "params": ev.get("params", ""),
                        })
                for rec in records:
                    for base in rec.get("bases", []):
                        inheritance.append({
                            "from": rec["name"], "to": base, "file": rel,
                            "line": rec.get("line"),
                        })
            elif lang == "move" and parse_move_file is not None:
                records = parse_move_file(rel, text)
                lang_parsed["move"] += 1
                for rec in records:
                    rec["layer"] = classify_layer(rel, "module", [rec["name"]])
                    for fn in rec.get("functions", []):
                        fn.setdefault("contract", rec["name"])
                        fn["file"] = rel
                        fn["language"] = "move"
                        for idx, cond in enumerate(fn.get("guards", [])):
                            fn.setdefault("invariant_ids", []).append(
                                f"{rel}:{fn.get('line')}:{rec['name']}.{fn['name']}:g{idx}"
                            )
                            invariants.append({
                                "id": f"{rel}:{fn.get('line')}:{rec['name']}.{fn['name']}:g{idx}",
                                "kind": "guard", "condition": cond,
                                "contract": rec["name"], "function": fn["name"],
                                "file": rel, "line": fn.get("line"),
                                "enforcement": "abort-on-false",
                                "criticality": _severity_of_guard(cond),
                                "language": "move",
                            })
                        for ev in fn.get("emits", []):
                            events_emitted.append({
                                "event": ev, "contract": rec["name"],
                                "function": fn["name"], "file": rel, "line": fn.get("line"),
                            })
                        for call in fn.get("calls", []):
                            recv = str(call.get("receiver", ""))
                            meth = str(call.get("method", ""))
                            external_calls.append({
                                "contract": rec["name"], "function": fn["name"],
                                "file": rel, "line": fn.get("line"),
                                "receiver": recv, "method": meth,
                            })
                            if meth in MOVE_VALUE_TRANSFER_METHODS:
                                trust_boundaries.append({
                                    "contract": rec["name"], "function": fn["name"],
                                    "file": rel, "line": fn.get("line"),
                                    "kind": "move-value-transfer", "risk": "medium",
                                })
                            elif recv in MOVE_EXTERNAL_MODULES:
                                trust_boundaries.append({
                                    "contract": rec["name"], "function": fn["name"],
                                    "file": rel, "line": fn.get("line"),
                                    "kind": "move-module-call", "risk": "low",
                                })
                    for ev in rec.get("events", []):
                        events_declared[ev["name"]].append({
                            "contract": rec["name"], "file": rel, "line": ev.get("line"),
                            "params": ev.get("params", ""),
                        })
                    all_functions.extend(rec.get("functions", []))
                    entry["contracts"] = [rec["name"]]
                if build_move_graph is not None:
                    graph = build_move_graph(records)
                    # The Move parser records edges in its own shape; they are
                    # normalised here so the whole graph speaks one language.
                    for edge in graph.get("call_edges", []):
                        resolved = edge.get("resolved") or {}
                        call_edges.append({
                            "from": f"{edge.get('from_contract')}.{edge.get('from_function')}",
                            "from_file": edge.get("from_file") or rel,
                            "from_line": edge.get("from_line"),
                            "to": f"{resolved.get('contract') or edge.get('receiver')}."
                                  f"{resolved.get('method') or edge.get('method')}",
                            "to_file": resolved.get("file"),
                            "kind": resolved.get("kind") or "unresolved",
                        })
            elif lang == "rust":
                records = parse_rust_file(rel, text)
                lang_parsed["rust"] += 1
                lang_limitations["rust"].extend(RUST_LIMITATIONS)
                for rec in records:
                    for fn in rec.get("functions", []):
                        fn.setdefault("contract", rec["name"])
                        fn["file"] = rel
                        for idx, cond in enumerate(fn.get("guards", [])):
                            fn.setdefault("invariant_ids", []).append(
                                f"{rel}:{fn.get('line')}:{rec['name']}.{fn['name']}:g{idx}"
                            )
                            invariants.append({
                                "id": f"{rel}:{fn.get('line')}:{rec['name']}.{fn['name']}:g{idx}",
                                "kind": "guard", "condition": cond,
                                "contract": rec["name"], "function": fn["name"],
                                "file": rel, "line": fn.get("line"),
                                "enforcement": "panic-on-false",
                                "criticality": _severity_of_guard(cond),
                                "language": "rust",
                            })
                        for err in fn.get("revert_errors", []):
                            invariants.append({
                                "id": f"{rel}:{fn.get('line')}:{rec['name']}.{fn['name']}:x{err}",
                                "kind": "panic-site", "condition": err,
                                "contract": rec["name"], "function": fn["name"],
                                "file": rel, "line": fn.get("line"),
                                "enforcement": "panic",
                                "criticality": "generic",
                                "language": "rust",
                            })
                        for call in fn.get("calls", []):
                            if call.get("external"):
                                trust_boundaries.append({
                                    "contract": rec["name"], "function": fn["name"],
                                    "file": rel, "line": fn.get("line"),
                                    "kind": "cross-crate", "risk": "medium",
                                })
                            external_calls.append({
                                "contract": rec["name"], "function": fn["name"],
                                "file": rel, "line": fn.get("line"),
                                "receiver": call.get("receiver"), "method": call.get("method"),
                                "external": bool(call.get("external")),
                            })
                    all_functions.extend(rec.get("functions", []))
            elif lang in DSL_LANGUAGES and (
                is_test_path(rel)
                or len(text) > 500_000
                or any(part.startswith(".") for part in parts[:-1])
            ):
                # Test/script suites and bundled tooling (a multi-megabyte
                # .yarn release, for example) are inventoried, not deep-parsed.
                # Their logic is not protocol surface, and a pathological file
                # must not block the map of the contracts.
                records = parse_shallow_file(rel, text, lang)
                lang_shallow[lang] += 1
                reason = "test/script" if is_test_path(rel) else "large or tooling"
                lang_limitations[lang].append(
                    f"{lang} {reason} files are inventoried with signatures only; their logic is not analysed by the deep map."
                )
                for rec in records:
                    rec["layer"] = classify_layer(rel, None, [rec["name"]])
                    for fn in rec.get("functions", []):
                        fn["file"] = rel
                        fn["language"] = lang
                    if not any(part.startswith(".") for part in parts[:-1]):
                        all_functions.extend(rec.get("functions", []))
            elif lang in DSL_LANGUAGES:
                records = parse_dsl_file(rel, text, lang)
                lang_parsed[lang] += 1
                lang_limitations[lang].extend(DSL_LIMITATIONS.get(lang, []))
                for rec in records:
                    rec["layer"] = classify_layer(rel, None, [rec["name"]])
                    for fn in rec.get("functions", []):
                        fn.setdefault("contract", rec["name"])
                        fn["file"] = rel
                        fn["language"] = lang
                        for idx, cond in enumerate(fn.get("guards", [])):
                            fn.setdefault("invariant_ids", []).append(
                                f"{rel}:{fn.get('line')}:{rec['name']}.{fn['name']}:g{idx}"
                            )
                            invariants.append({
                                "id": f"{rel}:{fn.get('line')}:{rec['name']}.{fn['name']}:g{idx}",
                                "kind": "guard", "condition": cond,
                                "contract": rec["name"], "function": fn["name"],
                                "file": rel, "line": fn.get("line"),
                                "enforcement": "revert-on-false",
                                "criticality": _severity_of_guard(cond),
                                "language": lang,
                            })
                        for ev in fn.get("emits", []):
                            events_emitted.append({
                                "event": ev, "contract": rec["name"],
                                "function": fn["name"], "file": rel, "line": fn.get("line"),
                            })
                        for call in fn.get("calls", []):
                            external_calls.append({
                                "contract": rec["name"], "function": fn["name"],
                                "file": rel, "line": fn.get("line"),
                                "receiver": call.get("receiver"),
                                "method": call.get("method"),
                                "external": bool(call.get("external")),
                            })
                            if call.get("external"):
                                trust_boundaries.append({
                                    "contract": rec["name"], "function": fn["name"],
                                    "file": rel, "line": fn.get("line"),
                                    "kind": "cross-contract", "risk": "medium",
                                })
                    for ev in rec.get("events", []):
                        events_declared[ev["name"]].append({
                            "contract": rec["name"], "file": rel, "line": ev.get("line"),
                            "params": ev.get("params", ""),
                        })
            elif lang == "go":
                records = parse_go_file(rel, text)
                lang_parsed["go"] += 1
                lang_limitations["go"].extend(GO_LIMITATIONS)
                for rec in records:
                    for fn in rec.get("functions", []):
                        fn.setdefault("contract", rec["name"])
                        fn["file"] = rel
                        for idx, cond in enumerate(fn.get("guards", [])):
                            fn.setdefault("invariant_ids", []).append(
                                f"{rel}:{fn.get('line')}:{rec['name']}.{fn['name']}:g{idx}"
                            )
                            invariants.append({
                                "id": f"{rel}:{fn.get('line')}:{rec['name']}.{fn['name']}:g{idx}",
                                "kind": "guard", "condition": cond,
                                "contract": rec["name"], "function": fn["name"],
                                "file": rel, "line": fn.get("line"),
                                "enforcement": "panic-on-error",
                                "criticality": _severity_of_guard(cond),
                                "language": "go",
                            })
                        for call in fn.get("calls", []):
                            if call.get("external"):
                                trust_boundaries.append({
                                    "contract": rec["name"], "function": fn["name"],
                                    "file": rel, "line": fn.get("line"),
                                    "kind": "process-external", "risk": "high",
                                })
                            external_calls.append({
                                "contract": rec["name"], "function": fn["name"],
                                "file": rel, "line": fn.get("line"),
                                "receiver": call.get("receiver"), "method": call.get("method"),
                                "external": bool(call.get("external")),
                            })
                    all_functions.extend(rec.get("functions", []))
            elif lang in SHALLOW_LANGUAGES:
                records = parse_shallow_file(rel, text, lang)
                lang_limitations[lang].append(
                    f"{lang} is inventoried with signatures only; its logic is not analysed by the deep map."
                )
                for rec in records:
                    all_functions.extend(rec.get("functions", []))
            else:
                entry["layer"] = classify_layer(rel, None, [])
                files[rel] = entry
                layers[entry["layer"]]["files"] += 1
                layers[entry["layer"]]["bytes"] += len(raw)
                layers[entry["layer"]]["languages"][lang] += 1
                continue
        except Exception as exc:  # noqa: BLE001
            parse_warnings.append(f"{lang} parse failed: {rel}: {exc}")
            records = []

        lang_contracts[lang] += len(records)
        if lang == "rust" and anchor_accounts:
            for rec in records:
                for fn in rec.get("functions", []):
                    for mod in fn.get("modifiers", []):
                        if not (isinstance(mod, str) and mod.startswith("accounts:")):
                            continue
                        facts = anchor_accounts.get(mod.split(":", 1)[1])
                        if not facts:
                            continue
                        for guard in facts.get("guards", []):
                            if guard not in fn["guards"]:
                                fn["guards"].append(guard)
                        for account in facts.get("accounts", []):
                            read = {"name": account}
                            if read not in fn.setdefault("reads", []):
                                fn["reads"].append(read)

        contract_names = [r["name"] for r in records]
        layer = classify_layer(rel, None, contract_names)
        entry["layer"] = layer
        if contract_names:
            entry["contracts"] = contract_names
        files[rel] = entry
        layers[layer]["files"] += 1
        layers[layer]["bytes"] += len(raw)
        layers[layer]["languages"][lang] += 1
        layers[layer]["contracts"] += len(contract_names)

        for rec in records:
            rec.setdefault("layer", layer)
            rec.setdefault("language", lang)
            rec["roles"] = _access_roles(rec) if lang == "solidity" else []
            contracts[f"{rec['name']}@{rel}"] = rec
            for fn in rec.get("functions", []):
                fn.setdefault("contract", rec["name"])
                fn["file"] = rel
                fn["layer"] = layer
                fn["language"] = lang
                qual = f"{rec['name']}.{fn['name']}"
                functions_index.setdefault(qual, []).append({
                    "contract": rec["name"], "function": fn["name"], "file": rel,
                    "line": fn.get("line"), "visibility": fn.get("visibility"),
                    "layer": layer, "language": lang,
                    "guards": fn.get("guards", []),
                    "modifier_guards": fn.get("modifier_guards", []),
                    "writes": fn.get("writes", []), "reads": fn.get("reads", []),
                    "shallow": bool(fn.get("shallow")),
                    "declaration": bool(fn.get("declaration")),
                })
                all_functions.append(fn)

    known_names = {rec["name"] for rec in contracts.values()}
    unresolved_names = sorted({
        edge["to"] for edge in inheritance
        if edge.get("to") and edge["to"] not in known_names
    })
    vendor_bases, vendor_base_stats = _collect_vendor_bases(source, unresolved_names)
    inheritance_resolution = _resolve_inheritance(contracts, inheritance, vendor_bases)
    inheritance_resolution["vendor_base_stats"] = vendor_base_stats
    inheritance_resolution["unresolved_base_names"] = sorted(
        name for name in unresolved_names if name not in vendor_bases
    )
    for fn in all_functions:
        key = f"{fn.get('contract')}.{fn.get('name')}"
        for entry in functions_index.get(key, []):
            if entry.get("file") == fn.get("file") and entry.get("line") == fn.get("line"):
                entry["modifier_guards"] = fn.get("modifier_guards", [])
                break
    progress(f"inheritance: {len(inheritance_resolution['linearized'])} contracts linearised, "
             f"{inheritance_resolution['inherited_modifier_guards']} inherited modifier guards")

    # ---- resolve internal call edges from the function set -----------------
    progress(f"files scanned: {len(files)}, contracts: {len(contracts)}, functions: {len(all_functions)}")
    local_names = {}
    for fn in all_functions:
        local_names.setdefault(fn.get("name"), []).append(fn)
    for fn in all_functions:
        for call in fn.get("calls", []):
            meth = call.get("method")
            if not meth:
                continue
            targets = local_names.get(meth)
            if targets:
                for t in targets:
                    if t.get("file") == fn.get("file") and t.get("line") == fn.get("line"):
                        continue
                    call_edges.append({
                        "from": f"{fn.get('contract')}.{fn.get('name')}",
                        "from_file": fn.get("file"), "from_line": fn.get("line"),
                        "to": f"{t.get('contract')}.{meth}",
                        "to_file": t.get("file"),
                        "kind": "internal",
                    })
        for bare in fn.get("bare_calls", []):
            targets = local_names.get(bare)
            if not targets:
                continue
            for t in targets:
                if t.get("file") == fn.get("file") and t.get("line") == fn.get("line"):
                    continue
                call_edges.append({
                    "from": f"{fn.get('contract')}.{fn.get('name')}",
                    "from_file": fn.get("file"), "from_line": fn.get("line"),
                    "to": f"{t.get('contract')}.{bare}",
                    "to_file": t.get("file"),
                    "kind": "internal",
                })

    # ---- typed dispatch ------------------------------------------------------
    # A call on a state variable whose declared type is a contract in this repo
    # is statically resolvable. Anything else is counted, not guessed.
    contract_names = {rec["name"] for rec in contracts.values()}
    typed_state_vars = {}
    for rec in contracts.values():
        if rec.get("language") != "solidity":
            continue
        for var in rec.get("state_vars") or []:
            base_type = str(var.get("type") or "").split("[")[0].strip()
            if base_type:
                typed_state_vars[(rec["name"], var["name"])] = base_type
    static_typed = 0
    external_typed = 0
    non_contract_receivers = 0
    unresolved_receivers = 0
    unresolved_sample: list = []
    seen_edges = {(edge.get("from"), edge.get("to"), edge.get("kind")) for edge in call_edges}
    for fn in all_functions:
        if fn.get("language") != "solidity":
            continue
        for call in fn.get("calls") or []:
            receiver = str(call.get("receiver") or "")
            method = str(call.get("method") or "")
            if not method:
                continue
            declared = typed_state_vars.get((fn.get("contract"), receiver))
            if not declared:
                if receiver in {"msg", "tx", "this", "super", "address", "payable"} or "[" in receiver:
                    continue
                unresolved_receivers += 1
                if len(unresolved_sample) < 100:
                    unresolved_sample.append({
                        "contract": fn.get("contract"), "function": fn.get("name"),
                        "file": fn.get("file"), "line": fn.get("line"),
                        "receiver": receiver, "method": method,
                    })
                continue
            if declared in contract_names:
                edge_key = (f"{fn.get('contract')}.{fn.get('name')}", f"{declared}.{method}", "static-typed")
                if edge_key not in seen_edges:
                    seen_edges.add(edge_key)
                    static_typed += 1
                    call_edges.append({
                        "from": edge_key[0], "from_file": fn.get("file"), "from_line": fn.get("line"),
                        "to": edge_key[1], "to_file": next(
                            (rec.get("file") for rec in contracts.values() if rec.get("name") == declared), None
                        ),
                        "kind": "static-typed",
                    })
            elif declared[:1].isupper():
                external_typed += 1
            else:
                non_contract_receivers += 1
    dispatch = {
        "static_typed": static_typed,
        "external_typed": external_typed,
        "non_contract_receivers": non_contract_receivers,
        "unresolved_receivers": unresolved_receivers,
        "unresolved_sample": unresolved_sample,
        "limitation": "Only state-variable receivers with a declared contract type are resolved; local variables and interface casts remain unresolved and are counted.",
    }

    # ---- event lifecycle ----------------------------------------------------
    events = {}
    for name, decls in events_declared.items():
        emits = [e for e in events_emitted if e["event"] == name]
        listeners = []
        for fn in all_functions:
            blob = json.dumps(fn.get("calls", []))
            if name in blob:
                listeners.append({
                    "contract": fn.get("contract"), "function": fn.get("name"),
                    "file": fn.get("file"), "line": fn.get("line"),
                })
        if emits and listeners:
            state = "consumed"
        elif emits:
            state = "emitted"
        elif listeners:
            state = "consumed"
        else:
            state = "declared-only"
        events[name] = {
            "name": name,
            "declared": decls,
            "emitted": emits,
            "listeners": listeners,
            "lifecycle": state,
            "emit_count": len(emits),
        }

    # ---- access control matrix ---------------------------------------------
    access_matrix = []
    unguarded = []
    unguarded_in_tests = []
    for fn in all_functions:
        if fn.get("shallow") or fn.get("declaration"):
            continue
        if fn.get("visibility") not in {"external", "public"}:
            continue
        guards = list(fn.get("guards", []))
        for mod in fn.get("modifier_guards", []):
            guards.append(f"modifier {mod['modifier']}: {mod['condition']}")
        in_test = (
            fn.get("layer") in {"tests", "test-harness"}
            or is_test_path(str(fn.get("file") or ""))
        )
        row = {
            "contract": fn.get("contract"), "function": fn.get("name"),
            "file": fn.get("file"), "line": fn.get("line"),
            "visibility": fn.get("visibility"),
            "guards": guards,
            "guarded": bool(guards),
            "roles": contracts.get(f"{fn.get('contract')}@{fn.get('file')}", {}).get("roles", []),
            "layer": fn.get("layer"),
            "in_test": in_test,
        }
        access_matrix.append(row)
        if not guards and not fn.get("shallow"):
            if in_test:
                unguarded_in_tests.append(row)
            else:
                unguarded.append(row)

    # ---- call graph roots, leaves, cycles ----------------------------------
    outgoing = defaultdict(set)
    incoming = defaultdict(set)
    for edge in call_edges:
        src, dst = edge.get("from"), edge.get("to")
        if not src or not dst:
            continue
        outgoing[src].add(dst)
        incoming[dst].add(src)
    nodes = set(functions_index.keys())
    roots = sorted({f"{r['contract']}.{r['function']}" for r in access_matrix if not r["guarded"]})
    leaves = sorted(n for n in nodes if not incoming.get(n))
    cycles = _find_cycles(outgoing)

    mechanisms = build_mechanisms(
        all_functions, invariants, events_emitted, external_calls, token_flows
    )
    progress(f"mechanisms: {len(mechanisms)}, call edges: {len(call_edges)}, invariants: {len(invariants)}")

    # ---- CodeGraphContext --------------------------------------------------
    cgc = {"enabled": want_cgc, "binary": None, "index": None, "cross_check": None}
    if want_cgc:
        progress("indexing with CodeGraphContext")
        bin_path = cgc_bin()
        cgc["binary"] = bin_path
        if bin_path:
            cgc["index"] = cgc_index(source, bin_path)
            if cgc["index"].get("ok"):
                stats = cgc_query(bin_path, ["stats"])
                cgc["stats"] = stats
                internal_cgc = sum(
                    1 for e in call_edges
                    if e.get("kind") == "internal"
                )
                cgc["cross_check"] = {
                    "deepmap_internal_edges": internal_cgc,
                    "note": "CGC resolves calls with tree-sitter; the deep map resolves them by name. "
                            "A difference is expected where dynamic dispatch is used.",
                }
        else:
            cgc["error"] = "CodeGraphContext binary not found"

    # ---- coverage ----------------------------------------------------------
    coverage = {
        "files_scanned": len(files),
        "total_bytes": total_bytes,
        "by_language": dict(lang_counts),
        "by_language_in_scope": dict(lang_inscope),
        "deep_parsed_by_language": dict(lang_parsed),
        "shallow_parsed_by_language": dict(lang_shallow),
        "deep_languages": list(DEEP_LANGUAGES),
        "shallow_languages": list(SHALLOW_LANGUAGES),
        "parse_warnings": parse_warnings[:200],
        "parse_warning_count": len(parse_warnings),
        "language_limitations": {k: sorted(set(v)) for k, v in lang_limitations.items()},
    }
    gaps = []
    for lang in sorted(lang_inscope):
        if lang in DEEP_LANGUAGES:
            continue
        if lang in ("json", "yaml", "toml", "markdown", "docs", "text", "config", "shell", "other"):
            continue
        gaps.append({
            "language": lang,
            "files": lang_inscope[lang],
            "limitation": "; ".join(sorted(set(lang_limitations.get(lang, [])))) or
                         f"{lang} is inventoried but not parsed.",
        })
    coverage["coverage_gaps"] = gaps
    deep_parse_failures = []
    for lang in DEEP_LANGUAGES:
        if lang_inscope.get(lang, 0) and not lang_contracts.get(lang, 0):
            deep_parse_failures.append({
                "language": lang,
                "files": lang_inscope[lang],
                "records": 0,
            })
    coverage["deep_parse_failures"] = deep_parse_failures
    coverage["deep_parse_failure_count"] = len(deep_parse_failures)
    fatal_parse = any(item["language"] in {"solidity", "move"} for item in deep_parse_failures)
    if fatal_parse:
        coverage["status"] = "failed"
    elif gaps or deep_parse_failures or parse_warnings:
        coverage["status"] = "partial"
    else:
        coverage["status"] = "complete"
    coverage["complete"] = coverage["status"] == "complete"

    limitations = [
        "Solidity parsing is brace-based: code generated by macros or non-standard syntax may be missed, and inline assembly is not analysed.",
        "Inheritance linearisation is not C3-resolved: a base contract member is recorded on the base, and a call to it is not re-attributed to the derived contract.",
        "Internal call edges are name-resolved: dynamic dispatch, interface-typed variables and delegatecall targets stay unresolved and appear as trust boundaries.",
        "Storage slots are approximate: the map records declared variables and upgrade markers, not a solved layout.",
        "Event lifecycle is derived from emit sites and name matches; an event consumed through a different name is not detected.",
        "Mechanism grouping is name-driven: a mechanism implemented under an unexpected name is grouped under the mechanism it resembles, and a mechanism with no name hint is missing from the mechanism list.",
        "CGC cross-checks call resolution only. It does not judge correctness, and it does not replace the source-level facts.",
    ]
    limitations.extend(MOVE_LIMITATIONS)
    limitations.extend(RUST_LIMITATIONS)
    limitations.extend(GO_LIMITATIONS)

    doc = {
        "schema": SCHEMA,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_root": str(source.resolve()),
        "commit": git_head(source),
        "environment": require_wsl(),
        "totals": {
            "files": len(files),
            "bytes": total_bytes,
            "contracts": len(contracts),
            "functions": len(all_functions),
            "function_declarations": sum(1 for fn in all_functions if fn.get("declaration")),
            "invariants": len(invariants),
            "events": len(events),
            "mechanisms": len(mechanisms),
            "trust_boundaries": len(trust_boundaries),
            "external_calls": len(external_calls),
            "call_edges": len(call_edges),
            "oracles": len(oracles),
            "token_flows": len(token_flows),
            "upgrade_markers": len(upgrade_markers),
            "danger_patterns": len(danger_patterns),
            "unguarded_entry_points": len(unguarded),
            "unguarded_entry_points_in_tests": len(unguarded_in_tests),
        },
        "layers": {
            name: {
                "files": data["files"], "bytes": data["bytes"],
                "contracts": data["contracts"],
                "languages": dict(data["languages"]),
            }
            for name, data in sorted(layers.items())
        },
        "contracts": contracts,
        "functions": functions_index,
        "invariants": invariants,
        "events": events,
        "mechanisms": mechanisms,
        "trust_boundaries": trust_boundaries,
        "access_control": {
            "matrix": access_matrix,
            "unguarded": unguarded,
            "unguarded_in_tests": unguarded_in_tests,
        },
        "external_calls": external_calls,
        "call_graph": {
            "edges": call_edges,
            "roots": roots,
            "leaves": leaves,
            "cycles": cycles,
            "dispatch": dispatch,
        },
        "inheritance": inheritance,
        "inheritance_resolution": inheritance_resolution,
        "oracles": oracles,
        "token_flows": token_flows,
        "upgradeability": {"markers": upgrade_markers},
        "danger_patterns": danger_patterns,
        "coverage": coverage,
        "cgc": cgc,
        "limitations": limitations,
        "files": files,
    }
    body = json.dumps(doc, sort_keys=True, separators=(",", ":"), default=str).encode()
    doc["sha256"] = hashlib.sha256(body).hexdigest()
    return doc


def _find_cycles(outgoing, limit: int = 50) -> list:
    """Find cycles in the internal call graph.

    Iterative depth-first search with a colour mark per node. The naive
    enumeration of all simple paths is exponential in the number of edges and
    does not finish on a real repository, so a back edge to a node that is
    still on the stack is what marks a cycle here.
    """
    cycles: list = []
    UNVISITED, ON_STACK, DONE = 0, 1, 2
    colour = {}
    for start in sorted(outgoing.keys()):
        if colour.get(start, UNVISITED) != UNVISITED:
            continue
        stack = [(start, iter(sorted(outgoing.get(start, ()))))]
        path = [start]
        colour[start] = ON_STACK
        while stack:
            node, children = stack[-1]
            advanced = False
            for nxt in children:
                state = colour.get(nxt, UNVISITED)
                if state == UNVISITED:
                    colour[nxt] = ON_STACK
                    path.append(nxt)
                    stack.append((nxt, iter(sorted(outgoing.get(nxt, ())))))
                    advanced = True
                    break
                if state == ON_STACK:
                    if nxt in path:
                        idx = path.index(nxt)
                        cycles.append(path[idx:] + [nxt])
                    else:
                        cycles.append([node, nxt])
            if advanced:
                continue
            colour[node] = DONE
            stack.pop()
            if path and path[-1] == node:
                path.pop()
            if len(cycles) >= limit:
                return cycles[:limit]
    return cycles[:limit]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Deep map of a smart-contract repository")
    ap.add_argument("--source", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--include-vendor", action="store_true")
    ap.add_argument("--cgc", action="store_true", help="also index with CodeGraphContext")
    ap.add_argument("--strict-coverage", action="store_true",
                    help="exit 3 when the map could not deeply parse every in-scope source language")
    ap.add_argument("--allow-non-wsl", action="store_true", help="override the WSL guard (not supported)")
    args = ap.parse_args(argv)

    if args.allow_non_wsl:
        raise SystemExit("FAIL_CLOSED: the WSL guard cannot be disabled. Run inside WSL Ubuntu.")

    source = Path(args.source).resolve()
    if not source.is_dir():
        raise SystemExit(f"source is not a directory: {source}")

    require_wsl()
    doc = build_deep_map(source, args.include_vendor, args.cgc)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=2, sort_keys=True, default=str), encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "out": str(out),
        "sha256": doc["sha256"],
        "totals": doc["totals"],
        "coverage_status": doc["coverage"]["status"],
        "coverage_gaps": [g["language"] for g in doc["coverage"]["coverage_gaps"]],
        "deep_parse_failures": doc["coverage"]["deep_parse_failures"],
    }, indent=2))
    if args.strict_coverage and doc["coverage"]["status"] != "complete":
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
