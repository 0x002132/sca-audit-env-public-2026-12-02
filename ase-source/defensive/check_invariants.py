"""CLI & library entrypoint for repo-wide structural & semantic defensive sweeps."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

# Allow running directly as `python3 defensive/check_invariants.py`
if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from defensive.ase_client import (
    AseClient,
    AseClientError,
    DEFAULT_ASE_BIN,
    NormalizedRecovery,
    NormalizedSeams,
    NormalizedStateflow,
    NormalizedStats,
    NormalizedStorage,
)
from defensive.models import InvariantFinding, InvariantReport, VALID_SWEEP_CHECKS
from defensive.safety import SafetyViolationError, validate_safe_output_path

_LOCK_TOKENS = frozenset(
    {
        "pause",
        "paused",
        "pausestatus",
        "pauseflags",
        "freeze",
        "frozen",
        "lock",
        "locked",
        "halted",
        "emergency",
    }
)
_CAMEL_SPLIT_RE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_INIT_FN_RE = re.compile(r"(?:^|::|\.)(?:constructor|init|initialize|load_data|new)$", re.I)


_TEST_SEGMENT_RE = re.compile(
    r"(?:^|/|::|\.)(?:"
    r"[A-Za-z0-9_]*(?:Tests?|Handler|Fixture|Mock|E2E)"
    r"|Mock[A-Za-z0-9_]*"
    r"|Test[A-Z][A-Za-z0-9_]*"
    r"|test_[A-Za-z0-9_]*"
    r")(?:$|/|::|\.)"
)
_READONLY_CLOCK_STATE_RE = re.compile(
    r"^(?:"
    r"clock(?:\..*)?"
    r"|block\.(?:timestamp|number|coinbase|difficulty|gaslimit|basefee|chainid)"
    r"|block_?timestamp(?:_?ms)?"
    r"|timestamp(?:_?ms)?"
    r"|now"
    r"|tx_context::sender"
    r"|msg\.sender"
    r"|get(?:_[a-z0-9_]+|[A-Z][A-Za-z0-9_]*)?"
    r"|is_[a-z0-9_]+"
    r"|has_[a-z0-9_]+"
    r"|view_[a-z0-9_]+"
    r"|read_[a-z0-9_]+"
    r")$"
)


def _is_test_item(path_or_fqn: str) -> bool:
    if not path_or_fqn:
        return False
    low = path_or_fqn.lower()
    if (
        "/test/" in low
        or "/tests/" in low
        or "/mocks/" in low
        or "/fixtures/" in low
        or low.startswith("test/")
        or low.startswith("tests/")
        or "_test." in low
        or "_tests." in low
        or ".t.sol" in low
        or ".s.sol" in low
        or "test::" in low
        or "tests::" in low
        or "::test_" in low
        or "::setup" in low
        or "deployer::" in low
    ):
        return True
    return _TEST_SEGMENT_RE.search(path_or_fqn) is not None


def _is_readonly_or_clock_state(state_name: str) -> bool:
    s = state_name.strip()
    if not s:
        return False
    return _READONLY_CLOCK_STATE_RE.search(s) is not None


def _is_lock_var(name: str) -> bool:
    if not name:
        return False
    # Split on separators and camelCase boundaries so 'clock' or 'block' never matches 'lock'.
    norm = _CAMEL_SPLIT_RE.sub("_", name)
    tokens = [tok.lower() for tok in re.split(r"[^A-Za-z0-9]+", norm) if tok]
    if any(tok in _LOCK_TOKENS for tok in tokens):
        return True
    joined = "".join(tokens)
    return joined in {"pausestatus", "pauseflags", "ispaused", "emergencystop"}


def _as_str_set(items: Any) -> set[str]:
    if not items:
        return set()
    if isinstance(items, str):
        return {items.strip().lower()} if items.strip() else set()
    out: set[str] = set()
    for x in items:
        if isinstance(x, dict):
            val = str(x.get("name") or x.get("guard") or x.get("modifier") or x.get("var") or "")
        else:
            val = str(x)
        if val.strip():
            out.add(val.strip().lower())
    return out


_MUTATING_OPS = frozenset(
    {
        "write",
        "init",
        "increment",
        "decrement",
        "insert",
        "remove",
        "delete",
        "pause",
        "unpause",
        "upgrade",
        "transfer_in",
        "transfer_out",
        "mint",
        "burn",
        "lock",
        "unlock",
        "assign",
        "push",
    }
)


def _repo_of(fqn: str) -> str:
    return fqn.split("::", 1)[0] if "::" in fqn else ""


def _container_of(fqn: str, fallback: str = "") -> str:
    if "::" in fqn:
        parts = [p for p in fqn.split("::") if p]
        if len(parts) >= 3:
            return "::".join(parts[1:-1])
    return fallback


def _is_m1_transition_dict(w: dict[str, Any]) -> bool:
    return (
        "function_fqn" in w
        and "writes" not in w
        and "missing_coupled_writes" not in w
        and "skew_against" not in w
    )


def _partition_coupled_group_by_scope(
    grp: dict[str, Any],
) -> list[tuple[str, str, str, list[str], list[str], list[str]]]:
    st_name = str(grp.get("state_name") or "")
    if not st_name or _is_readonly_or_clock_state(st_name):
        return []
    by_scope_writers: dict[tuple[str, str], list[str]] = defaultdict(list)
    by_scope_guarded: dict[tuple[str, str], list[str]] = defaultdict(list)
    by_scope_unguarded: dict[tuple[str, str], list[str]] = defaultdict(list)

    for w in grp.get("writers") or []:
        w_s = str(w)
        if not _is_test_item(w_s):
            by_scope_writers[(_repo_of(w_s), _container_of(w_s))].append(w_s)
    for w in grp.get("guarded_writers") or []:
        w_s = str(w)
        if not _is_test_item(w_s):
            by_scope_guarded[(_repo_of(w_s), _container_of(w_s))].append(w_s)
    for w in grp.get("unguarded_writers") or []:
        w_s = str(w)
        if not _is_test_item(w_s) and not _INIT_FN_RE.search(w_s):
            by_scope_unguarded[(_repo_of(w_s), _container_of(w_s))].append(w_s)

    buckets: list[tuple[str, str, str, list[str], list[str], list[str]]] = []
    for repo_key, container_key in sorted(by_scope_writers):
        scope_key = (repo_key, container_key)
        buckets.append(
            (
                repo_key,
                container_key,
                st_name,
                by_scope_writers[scope_key],
                by_scope_guarded.get(scope_key, []),
                by_scope_unguarded.get(scope_key, []),
            )
        )
    return buckets


def _sweep_coupled_writers(stateflow: NormalizedStateflow) -> tuple[list[InvariantFinding], int, int]:
    findings: list[InvariantFinding] = []
    passed = 0
    inconclusive = 0

    if not stateflow.writers and not stateflow.coupled_writers and not stateflow.state_vars and not stateflow.transitions:
        inconclusive += 1
        return findings, passed, inconclusive

    # 1. Explicit skew annotations or coupled_with metadata (offline fixtures / custom schemas)
    coupled_groups: dict[str, set[str]] = defaultdict(set)
    for sv in stateflow.state_vars:
        if isinstance(sv, dict):
            name = str(sv.get("name") or sv.get("var") or "")
            peers = sv.get("coupled_with") or sv.get("coupled_peers") or []
            if name and peers and not _is_readonly_or_clock_state(name):
                grp_key = "|".join(sorted([name, *[str(p) for p in peers]]))
                coupled_groups[grp_key].update([name, *[str(p) for p in peers]])

    checked_writers = 0
    for w in stateflow.writers:
        if not isinstance(w, dict):
            continue
        if _is_m1_transition_dict(w):
            continue
        sym = str(w.get("symbol") or w.get("writer") or "unknown")
        file_p = str(w.get("file") or w.get("rel_path") or "")
        if _is_test_item(sym) or _is_test_item(file_p):
            continue
        checked_writers += 1
        line_no = int(w.get("line") or 0)
        writes = {
            st
            for st in _as_str_set(
                w.get("writes") or w.get("state_writes") or ([w.get("state")] if w.get("state") else [])
            )
            if not _is_readonly_or_clock_state(st)
        }
        missing_peers = w.get("missing_coupled_writes") or w.get("skew_against") or []
        if missing_peers:
            findings.append(
                InvariantFinding(
                    check="coupled-writers",
                    severity="HIGH" if not w.get("bounded") else "LOW",
                    status="VIOLATED",
                    symbol=sym,
                    file=file_p,
                    line=line_no,
                    message=f"Writer '{sym}' mutates {sorted(writes)} without updating coupled peer(s) {missing_peers}.",
                    evidence={"writes": sorted(writes), "missing_coupled_writes": missing_peers},
                )
            )
            continue

        skewed = False
        for grp in coupled_groups.values():
            grp_lower = {g.lower() for g in grp}
            hit = writes & grp_lower
            if hit and not (grp_lower <= writes):
                omitted = sorted(grp_lower - writes)
                findings.append(
                    InvariantFinding(
                        check="coupled-writers",
                        severity="MEDIUM",
                        status="VIOLATED",
                        symbol=sym,
                        file=file_p,
                        line=line_no,
                        message=f"Writer '{sym}' updates {sorted(hit)} without coupled variable(s) {omitted}.",
                        evidence={"writes": sorted(writes), "omitted_coupled": omitted},
                    )
                )
                skewed = True
        if not skewed:
            passed += 1

    # 2. Live M1 mode: multi-variable peer skew scoped by (repo, container) rather than duplicating
    # single-variable guard parity already verified by sibling-parity.
    checked_scopes = 0
    if checked_writers == 0 and stateflow.transitions:
        scope_fn_writes: dict[tuple[str, str], dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
        fn_loc: dict[tuple[str, str], tuple[str, int]] = {}
        for tr in stateflow.transitions:
            if not isinstance(tr, dict):
                continue
            fn = str(tr.get("function_fqn") or "")
            rel = str(tr.get("rel_path") or tr.get("file") or "")
            st = str(tr.get("state_name") or "")
            op = str(tr.get("op_kind") or "").lower()
            if not fn or not st or op not in _MUTATING_OPS:
                continue
            if _is_test_item(fn) or _is_test_item(rel) or _INIT_FN_RE.search(fn) or _is_readonly_or_clock_state(st):
                continue
            if st.lower() == op:
                continue
            repo_k = str(tr.get("repo") or _repo_of(fn))
            cont_k = _container_of(fn, str(tr.get("container_name") or ""))
            scope_fn_writes[(repo_k, cont_k)][fn].add(st)
            if (fn, st) not in fn_loc:
                fn_loc[(fn, st)] = (rel, int(tr.get("line") or 0))

        for (repo_k, cont_k), fn_map in sorted(scope_fn_writes.items()):
            checked_scopes += 1
            if len(fn_map) < 2:
                passed += 1
                continue

            var_writers: dict[str, set[str]] = defaultdict(set)
            co_counts: dict[tuple[str, str], int] = defaultdict(int)
            for fn, st_set in fn_map.items():
                for st in st_set:
                    var_writers[st].add(fn)
                st_list = sorted(st_set)
                for idx, a in enumerate(st_list):
                    for b in st_list[idx + 1 :]:
                        co_counts[(a, b)] += 1

            # Discover tightly coupled state pairs (co-written >= 2 times with >= 2/3 co-occurrence)
            coupled_pairs: list[tuple[str, str, int]] = []
            for (a, b), cnt in sorted(co_counts.items()):
                if cnt < 2:
                    continue
                na = len(var_writers[a])
                nb = len(var_writers[b])
                if na > 0 and nb > 0 and min(cnt / na, cnt / nb) >= 0.65:
                    coupled_pairs.append((a, b, cnt))

            if not coupled_pairs:
                passed += 1
                continue

            scope_violated = False
            seen_fn_omission: set[tuple[str, str]] = set()
            for a, b, cnt in coupled_pairs:
                for fn in sorted(var_writers[a] - var_writers[b]):
                    if (fn, b) in seen_fn_omission:
                        continue
                    seen_fn_omission.add((fn, b))
                    scope_violated = True
                    rel, line_no = fn_loc.get((fn, a), ("", 0))
                    findings.append(
                        InvariantFinding(
                            check="coupled-writers",
                            severity="MEDIUM",
                            status="VIOLATED",
                            symbol=fn,
                            file=rel,
                            line=line_no,
                            message=(
                                f"Writer '{fn}' updates '{a}' without coupled peer '{b}' "
                                f"(co-written in {cnt} sibling(s))."
                            ),
                            evidence={
                                "repo": repo_k,
                                "container": cont_k,
                                "writes": sorted(fn_map[fn]),
                                "missing_coupled_writes": [b],
                                "co_written_count": cnt,
                            },
                        )
                    )
                for fn in sorted(var_writers[b] - var_writers[a]):
                    if (fn, a) in seen_fn_omission:
                        continue
                    seen_fn_omission.add((fn, a))
                    scope_violated = True
                    rel, line_no = fn_loc.get((fn, b), ("", 0))
                    findings.append(
                        InvariantFinding(
                            check="coupled-writers",
                            severity="MEDIUM",
                            status="VIOLATED",
                            symbol=fn,
                            file=rel,
                            line=line_no,
                            message=(
                                f"Writer '{fn}' updates '{b}' without coupled peer '{a}' "
                                f"(co-written in {cnt} sibling(s))."
                            ),
                            evidence={
                                "repo": repo_k,
                                "container": cont_k,
                                "writes": sorted(fn_map[fn]),
                                "missing_coupled_writes": [a],
                                "co_written_count": cnt,
                            },
                        )
                    )
            if not scope_violated:
                passed += 1

    if checked_writers == 0 and checked_scopes == 0:
        inconclusive += 1
    return findings, passed, inconclusive


_AUTH_GUARD_RE = re.compile(
    r"(^only|^role_|_role$|^role::|admin|owner|guardian|pauser|dao|governance|signer|auth)",
    re.I,
)


def _split_guards(guards: set[str]) -> tuple[set[str], set[str]]:
    auth = {g for g in guards if _AUTH_GUARD_RE.search(g)}
    safety = guards - auth
    return auth, safety


def _sweep_sibling_parity(stateflow: NormalizedStateflow) -> tuple[list[InvariantFinding], int, int]:
    findings: list[InvariantFinding] = []
    passed = 0
    inconclusive = 0

    # Live M1 mode populates `coupled_writers` (`CoupledWriterGroup[]`) and `transitions`.
    # Check sibling parity strictly across production writers mutating the same state variable within the same (repo, container).
    if stateflow.coupled_writers:
        guarded_states: dict[tuple[str, str, str], list[str]] = {}
        all_buckets: list[tuple[str, str, str, list[str], list[str], set[str]]] = []
        tr_by_fn_state: dict[tuple[str, str], dict[str, Any]] = {}
        for tr in stateflow.transitions:
            if isinstance(tr, dict):
                fn = str(tr.get("function_fqn") or "")
                st = str(tr.get("state_name") or "")
                if fn and st:
                    tr_rel = str(tr.get("rel_path") or tr.get("file") or "")
                    existing = tr_by_fn_state.get((fn, st))
                    if existing is None or (
                        _is_test_item(str(existing.get("rel_path") or existing.get("file") or ""))
                        and not _is_test_item(tr_rel)
                    ):
                        tr_by_fn_state[(fn, st)] = tr

        for grp in stateflow.coupled_writers:
            if not isinstance(grp, dict):
                continue
            op_kinds = {str(op).lower() for op in (grp.get("op_kinds") or [])}
            for repo_key, container_key, st_name, _writers, g_writers, u_writers in _partition_coupled_group_by_scope(grp):
                bucket_key = (repo_key, container_key, st_name)
                all_buckets.append((repo_key, container_key, st_name, g_writers, u_writers, op_kinds))
                if g_writers:
                    guarded_states[bucket_key] = g_writers

        seen_pairs: set[tuple[str, str]] = set()
        violated_buckets: set[tuple[str, str, str]] = set()
        for up in stateflow.unguarded_paths:
            if not isinstance(up, dict):
                continue
            fn = str(up.get("function_fqn") or up.get("symbol") or "")
            rel = str(up.get("rel_path") or up.get("file") or "")
            st_name = str(up.get("state_name") or "")
            op_kind = str(up.get("op_kind") or "").lower()
            up_repo = str(up.get("repo") or _repo_of(fn))
            up_cont = _container_of(fn, str(up.get("container_name") or ""))
            if (
                not fn
                or not st_name
                or _is_test_item(fn)
                or _is_test_item(rel)
                or _INIT_FN_RE.search(fn)
                or _is_readonly_or_clock_state(st_name)
            ):
                continue
            if op_kind not in _MUTATING_OPS:
                continue
            bucket_key = (up_repo, up_cont, st_name)
            g_writers = guarded_states.get(bucket_key, [])
            guarded_peers = [g for g in g_writers if g != fn]
            if g_writers and (fn not in g_writers) and guarded_peers and (fn, st_name) not in seen_pairs:
                seen_pairs.add((fn, st_name))
                violated_buckets.add(bucket_key)
                findings.append(
                    InvariantFinding(
                        check="sibling-parity",
                        severity="MEDIUM",
                        status="VIOLATED",
                        symbol=fn,
                        file=rel,
                        line=int(up.get("line") or 0),
                        message=(
                            f"Sibling writer '{fn}' mutates '{st_name}' ({op_kind}) without guard "
                            f"enforced by peer(s) {guarded_peers[:3]}."
                        ),
                        evidence={
                            "repo": up_repo,
                            "container": up_cont,
                            "state_name": st_name,
                            "op_kind": op_kind,
                            "guarded_peers": guarded_peers,
                        },
                    )
                )

        for repo_key, container_key, st_name, g_writers, u_writers, op_kinds in all_buckets:
            if g_writers and u_writers and (not op_kinds or (op_kinds & _MUTATING_OPS)):
                bucket_key = (repo_key, container_key, st_name)
                for uw in u_writers:
                    if (uw, st_name) in seen_pairs:
                        continue
                    guarded_peers = [g for g in g_writers if g != uw]
                    if uw in g_writers or not guarded_peers:
                        continue
                    tr = tr_by_fn_state.get((uw, st_name), {})
                    file_p = str(tr.get("rel_path") or tr.get("file") or "")
                    if _is_test_item(file_p):
                        continue
                    seen_pairs.add((uw, st_name))
                    violated_buckets.add(bucket_key)
                    findings.append(
                        InvariantFinding(
                            check="sibling-parity",
                            severity="MEDIUM",
                            status="VIOLATED",
                            symbol=uw,
                            file=file_p,
                            line=int(tr.get("line") or 0),
                            message=(
                                f"Sibling writer '{uw}' mutates '{st_name}' without guard "
                                f"enforced by peer(s) {guarded_peers[:3]}."
                            ),
                            evidence={
                                "repo": repo_key,
                                "container": container_key,
                                "state_name": st_name,
                                "guarded_peers": guarded_peers,
                            },
                        )
                    )

        for repo_key, container_key, st_name, _g, _u, _ops in all_buckets:
            if (repo_key, container_key, st_name) not in violated_buckets:
                passed += 1

        if not all_buckets and not findings:
            inconclusive += 1
        return findings, passed, inconclusive

    for up in stateflow.unguarded_paths:
        if isinstance(up, dict):
            up_sym = str(up.get("symbol") or up.get("function_fqn") or "unknown")
            up_file = str(up.get("file") or up.get("rel_path") or "")
            up_st = str(up.get("state_name") or up.get("state") or "")
            if _is_test_item(up_sym) or _is_test_item(up_file) or _is_readonly_or_clock_state(up_st):
                continue
            findings.append(
                InvariantFinding(
                    check="sibling-parity",
                    severity=str(up.get("severity", "HIGH")).upper(),
                    status="VIOLATED",
                    symbol=up_sym,
                    file=up_file,
                    line=int(up.get("line", 0)),
                    message=str(up.get("message", "Unguarded state mutation path detected in stateflow.")),
                    evidence=up,
                )
            )
        else:
            if _is_test_item(str(up)) or _is_readonly_or_clock_state(str(up)):
                continue
            findings.append(
                InvariantFinding(
                    check="sibling-parity",
                    severity="MEDIUM",
                    status="VIOLATED",
                    symbol=str(up),
                    file="",
                    line=0,
                    message=f"Unguarded state path reported: {up}",
                    evidence={"raw": up},
                )
            )

    by_group: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for w in stateflow.writers:
        if not isinstance(w, dict):
            continue
        w_sym = str(w.get("symbol") or w.get("writer") or "")
        w_file = str(w.get("file") or w.get("rel_path") or "")
        if _is_test_item(w_sym) or _is_test_item(w_file):
            continue
        family = str(w.get("sibling_group") or w.get("family") or w.get("state") or "")
        if not family:
            writes = sorted(_as_str_set(w.get("writes") or w.get("state_writes")))
            family = writes[0] if writes else ""
        if family and not _is_readonly_or_clock_state(family):
            by_group[family].append(w)

    if not by_group and not stateflow.unguarded_paths:
        inconclusive += 1
        return findings, passed, inconclusive

    for group_name, writers in by_group.items():
        if len(writers) < 2:
            passed += 1
            continue
        guard_sets = [_as_str_set(w.get("guards") or w.get("modifiers")) for w in writers]
        union_auth = set().union(*(_split_guards(gs)[0] for gs in guard_sets))
        union_safety = set().union(*(_split_guards(gs)[1] for gs in guard_sets))
        if not union_auth and not union_safety:
            passed += len(writers)
            continue
        for w, gset in zip(writers, guard_sets):
            w_auth, w_safety = _split_guards(gset)
            missing_safety = sorted(union_safety - w_safety)
            missing_auth = sorted(union_auth) if (union_auth and not w_auth) else []
            missing = missing_auth + missing_safety
            if missing and not w.get("intentional_forwarded_guard"):
                findings.append(
                    InvariantFinding(
                        check="sibling-parity",
                        severity="MEDIUM",
                        status="VIOLATED",
                        symbol=str(w.get("symbol", "unknown")),
                        file=str(w.get("file", "")),
                        line=int(w.get("line", 0)),
                        message=(
                            f"Sibling writer '{w.get('symbol')}' in group '{group_name}' "
                            f"lacks guard(s) {missing} enforced by peer writers."
                        ),
                        evidence={"group": group_name, "present_guards": sorted(gset), "missing_guards": missing},
                    )
                )
            else:
                passed += 1
    return findings, passed, inconclusive


def _item_repo(item: Any) -> str:
    if isinstance(item, dict):
        explicit = str(item.get("repo") or "").strip()
        if explicit:
            return explicit
        for key in ("function_fqn", "fqn", "symbol", "writer"):
            val = str(item.get(key) or "").strip()
            if "::" in val:
                return _repo_of(val)
    elif isinstance(item, str) and "::" in item:
        return _repo_of(item.strip())
    return ""


def _sweep_recovery_independence(
    stateflow: NormalizedStateflow, recovery: NormalizedRecovery
) -> tuple[list[InvariantFinding], int, int]:
    findings: list[InvariantFinding] = []
    passed = 0
    inconclusive = 0

    repos_by_state: dict[str, set[str]] = defaultdict(set)
    for item in stateflow.transitions + stateflow.writers:
        if not isinstance(item, dict):
            continue
        if _is_test_item(str(item.get("rel_path") or item.get("file") or item.get("function_fqn") or item.get("symbol") or "")):
            continue
        repo = _item_repo(item)
        if not repo:
            continue
        for st_val in (
            [item.get("state_name") or item.get("state")]
            if (item.get("state_name") or item.get("state"))
            else (item.get("writes") or item.get("state_writes") or [])
        ):
            st_key = str(st_val or "").strip().lower()
            if st_key:
                repos_by_state[st_key].add(repo)
    for grp in stateflow.coupled_writers:
        if isinstance(grp, dict):
            st_key = str(grp.get("state_name") or "").strip().lower()
            if st_key:
                for w in grp.get("writers") or []:
                    w_s = str(w)
                    if not _is_test_item(w_s):
                        r = _repo_of(w_s)
                        if r:
                            repos_by_state[st_key].add(r)

    lock_entries: set[tuple[str, str]] = set()
    for p in stateflow.pausers:
        if isinstance(p, dict):
            if _is_test_item(str(p.get("rel_path") or p.get("file") or p.get("function_fqn") or p.get("symbol") or "")):
                continue
            v = str(p.get("state") or p.get("state_name") or p.get("var") or p.get("name") or "")
            if v and _is_lock_var(v):
                lv = (v.split("::")[-1] if "::" in v else v).strip().lower()
                r = _item_repo(p)
                if r:
                    lock_entries.add((r, lv))
                elif repos_by_state.get(lv):
                    for rr in repos_by_state[lv]:
                        lock_entries.add((rr, lv))
                else:
                    lock_entries.add(("", lv))
        elif isinstance(p, str) and p.strip() and _is_lock_var(p.strip()):
            raw_p = p.strip()
            lv = (raw_p.split("::")[-1] if "::" in raw_p else raw_p).lower()
            r = _repo_of(raw_p)
            if r:
                lock_entries.add((r, lv))
            elif repos_by_state.get(lv):
                for rr in repos_by_state[lv]:
                    lock_entries.add((rr, lv))
            else:
                lock_entries.add(("", lv))
    for sv in stateflow.state_vars:
        sv_name = str(sv.get("name") or sv.get("var") or "") if isinstance(sv, dict) else str(sv)
        if sv_name and _is_lock_var(sv_name):
            lv = (sv_name.split("::")[-1] if "::" in sv_name else sv_name).strip().lower()
            r = _item_repo(sv)
            if r:
                lock_entries.add((r, lv))
            elif repos_by_state.get(lv):
                for rr in repos_by_state[lv]:
                    lock_entries.add((rr, lv))
            elif not any(existing_lv == lv for _, existing_lv in lock_entries):
                lock_entries.add(("", lv))

    prod_recovery_paths = [
        rp
        for rp in recovery.recovery_paths
        if not (
            isinstance(rp, dict)
            and _is_test_item(str(rp.get("rel_path") or rp.get("file") or rp.get("fqn") or rp.get("symbol") or ""))
        )
    ]
    prod_indep_paths = [
        rp
        for rp in recovery.independent_paths
        if not (
            isinstance(rp, dict)
            and _is_test_item(str(rp.get("rel_path") or rp.get("file") or rp.get("fqn") or rp.get("symbol") or ""))
        )
    ]

    if not lock_entries and not prod_recovery_paths:
        inconclusive += 1
        return findings, passed, inconclusive

    # Check async / promise recovery gaps explicitly tagged on recovery paths
    for rp in prod_recovery_paths:
        if isinstance(rp, dict) and rp.get("missing_refund_callback"):
            findings.append(
                InvariantFinding(
                    check="recovery-independence",
                    severity=str(rp.get("severity", "MEDIUM")).upper(),
                    status="VIOLATED",
                    symbol=str(rp.get("symbol") or rp.get("fqn") or recovery.symbol or "unknown"),
                    file=str(rp.get("file") or rp.get("rel_path") or ""),
                    line=int(rp.get("line") or 0),
                    message=(
                        f"Async operation '{rp.get('symbol') or rp.get('fqn')}' mutates/burns balance "
                        "before external call without a failure-refund recovery callback."
                    ),
                    evidence=rp,
                )
            )

    recovery_by_repo: dict[str, list[Any]] = defaultdict(list)
    indep_by_repo: dict[str, list[Any]] = defaultdict(list)
    for rp in prod_recovery_paths:
        recovery_by_repo[_item_repo(rp)].append(rp)
    for rp in prod_indep_paths:
        indep_by_repo[_item_repo(rp)].append(rp)

    for repo_key, lv in sorted(lock_entries):
        scoped_recovery = recovery_by_repo.get(repo_key, []) if repo_key else prod_recovery_paths
        scoped_indep = indep_by_repo.get(repo_key, []) if repo_key else prod_indep_paths
        indep = list(scoped_indep)
        for rp in scoped_recovery:
            if isinstance(rp, dict):
                if rp.get("independent") is True or rp.get("independent_of_corrupted_state") is True:
                    indep.append(rp)
                elif "depends_on" in rp or "depends_on_state" in rp or "reads" in rp:
                    deps = _as_str_set(rp.get("depends_on") or rp.get("depends_on_state") or rp.get("reads"))
                    accessible = rp.get("accessible", True) and not bool(rp.get("blocked_when_paused", False))
                    if lv not in deps and accessible:
                        indep.append(rp)
        if indep:
            passed += 1
        else:
            findings.append(
                InvariantFinding(
                    check="recovery-independence",
                    severity="HIGH",
                    status="VIOLATED",
                    symbol=f"{repo_key}::{lv}" if repo_key else lv,
                    file="",
                    line=0,
                    message=f"Lock/pause state '{lv}' has 0 state-independent recovery paths.",
                    evidence={
                        "lock_var": lv,
                        "repo": repo_key,
                        "recovery_paths_checked": len(scoped_recovery),
                    },
                )
            )

    if not lock_entries and prod_recovery_paths and not findings:
        passed += 1
    return findings, passed, inconclusive


def _sweep_storage_collision(storage: NormalizedStorage) -> tuple[list[InvariantFinding], int, int]:
    findings: list[InvariantFinding] = []
    passed = 0
    inconclusive = 0

    for col in storage.collisions:
        if isinstance(col, dict):
            col_contract = str(col.get("contract") or col.get("symbol") or "")
            col_file = str(col.get("file") or col.get("rel_path") or "")
            if _is_test_item(col_contract) or _is_test_item(col_file):
                continue
            col_ev = dict(col)
            findings.append(
                InvariantFinding(
                    check="storage-collision",
                    severity=str(col.get("severity", "CRITICAL")).upper(),
                    status="VIOLATED",
                    symbol=str(col.get("symbol") or col.get("contract") or "storage"),
                    file=col_file,
                    line=int(col.get("line") or col.get("start_line") or 0),
                    message=str(col.get("message", f"Storage slot/offset collision: {col}")),
                    evidence=col_ev,
                )
            )
        else:
            if _is_test_item(str(col)):
                continue
            findings.append(
                InvariantFinding(
                    check="storage-collision",
                    severity="CRITICAL",
                    status="VIOLATED",
                    symbol=str(col),
                    file="",
                    line=0,
                    message=f"Storage collision reported: {col}",
                    evidence={"raw": col},
                )
            )

    if not storage.slots and not storage.collisions:
        inconclusive += 1
        return findings, passed, inconclusive

    by_contract: dict[tuple[str, str, str, str, str], list[tuple[int, int, str, dict[str, Any]]]] = defaultdict(list)
    for slot_entry in storage.slots:
        if not isinstance(slot_entry, dict):
            continue
        contract = str(slot_entry.get("contract", "default"))
        file_p = str(slot_entry.get("file") or slot_entry.get("rel_path") or "")
        if _is_test_item(contract) or _is_test_item(file_p):
            continue
        if "slot" not in slot_entry and "slot_index" not in slot_entry:
            passed += 1
            continue
        lang = str(slot_entry.get("language", ""))
        vm_family = str(slot_entry.get("vm_family", "")).lower()
        ns = str(slot_entry.get("storage_namespace", ""))
        raw_slot = slot_entry.get("slot", slot_entry.get("slot_index", -1))
        slot = int(raw_slot) if raw_slot is not None else -1
        # 32-byte EVM slot*32+offset arithmetic applies only to EVM slot-packed storage,
        # not ordinal cell/account fields (e.g., TON FunC globals/c4 or Anchor/Move fields).
        if slot < 0 or (vm_family and vm_family != "evm") or ns.startswith("func_"):
            passed += 1
            continue
        offset = int(slot_entry.get("offset", slot_entry.get("byte_offset", 0)))
        size = int(slot_entry.get("size", slot_entry.get("byte_size", slot_entry.get("bytes", 32))))
        start = slot * 32 + offset
        end = start + max(1, size)
        var_name = str(slot_entry.get("name") or slot_entry.get("var_name") or slot_entry.get("var") or "var")
        c_sym_id = slot_entry.get("contract_symbol_id")
        layout_id = str(c_sym_id) if (c_sym_id is not None and c_sym_id != "") else contract
        repo_k = str(slot_entry.get("repo") or "")
        key = (layout_id, repo_k, file_p, lang, ns)
        for prev_start, prev_end, prev_name, _ in by_contract[key]:
            if start < prev_end and prev_start < end:
                ev: dict[str, Any] = {
                    "contract": contract,
                    "language": lang,
                    "var1": prev_name,
                    "var2": var_name,
                }
                if c_sym_id is not None and c_sym_id != "":
                    ev["contract_symbol_id"] = c_sym_id
                findings.append(
                    InvariantFinding(
                        check="storage-collision",
                        severity="CRITICAL",
                        status="VIOLATED",
                        symbol=f"{contract}.{var_name}",
                        file=file_p,
                        line=int(slot_entry.get("line") or slot_entry.get("start_line") or 0),
                        message=(
                            f"Storage byte overlap in '{contract}' between '{prev_name}' "
                            f"[{prev_start}..{prev_end}) and '{var_name}' [{start}..{end})."
                        ),
                        evidence=ev,
                    )
                )
        by_contract[key].append((start, end, var_name, slot_entry))

    if by_contract and not findings:
        passed += sum(len(v) for v in by_contract.values())
    return findings, passed, inconclusive


def _sweep_cross_vm_seams(seams: NormalizedSeams) -> tuple[list[InvariantFinding], int, int]:
    findings: list[InvariantFinding] = []
    passed = 0
    inconclusive = 0

    for mm in seams.mismatches:
        if isinstance(mm, dict):
            findings.append(
                InvariantFinding(
                    check="cross-vm-seams",
                    severity=str(mm.get("severity", "HIGH")).upper(),
                    status="VIOLATED",
                    symbol=str(mm.get("symbol") or mm.get("seam") or "seam"),
                    file=str(mm.get("file", "")),
                    line=int(mm.get("line", 0)),
                    message=str(mm.get("message", "Cross-VM seam mismatch detected.")),
                    evidence=mm,
                )
            )
        else:
            findings.append(
                InvariantFinding(
                    check="cross-vm-seams",
                    severity="HIGH",
                    status="VIOLATED",
                    symbol=str(mm),
                    file="",
                    line=0,
                    message=f"Cross-VM seam mismatch: {mm}",
                    evidence={"raw": mm},
                )
            )

    if not seams.seams and not seams.mismatches:
        inconclusive += 1
        return findings, passed, inconclusive

    for seam in seams.seams:
        if not isinstance(seam, dict):
            passed += 1
            continue
        issues: list[str] = []
        p_params = seam.get("producer_params")
        c_params = seam.get("consumer_params")
        if isinstance(p_params, list) and isinstance(c_params, list):
            if len(p_params) != len(c_params):
                issues.append(f"param count mismatch ({len(p_params)} != {len(c_params)})")
            else:
                for idx, (pp, cp) in enumerate(zip(p_params, c_params)):
                    if str(pp).lower() != str(cp).lower():
                        issues.append(f"param[{idx}] type mismatch ({pp} vs {cp})")
        for flag in (
            "endianness_mismatch",
            "decimal_mismatch",
            "missing_replay_guard",
            "missing_refund_callback",
        ):
            if seam.get(flag):
                issues.append(flag)

        if issues:
            findings.append(
                InvariantFinding(
                    check="cross-vm-seams",
                    severity=str(seam.get("severity", "HIGH")).upper(),
                    status="VIOLATED",
                    symbol=str(seam.get("producer") or seam.get("name") or "seam"),
                    file=str(seam.get("file", "")),
                    line=int(seam.get("line", 0)),
                    message=f"Cross-VM seam '{seam.get('producer')} -> {seam.get('consumer')}' issues: {', '.join(issues)}.",
                    evidence={"seam": seam, "issues": issues},
                )
            )
        else:
            passed += 1

    return findings, passed, inconclusive


def run_invariant_checks(
    *,
    db_path: str | Path | None = None,
    fixture_path: str | Path | None = None,
    ase_bin: str | Path = DEFAULT_ASE_BIN,
    repo: str = "",
    checks: list[str] | None = None,
) -> InvariantReport:
    chosen = list(checks) if checks else list(VALID_SWEEP_CHECKS)
    for c in chosen:
        if c not in VALID_SWEEP_CHECKS:
            raise ValueError(f"Unknown invariant check '{c}'; expected one of {VALID_SWEEP_CHECKS}")

    client = AseClient(db_path=db_path, fixture_path=fixture_path, ase_bin=ase_bin)
    stats: NormalizedStats = client.stats()
    stateflow = client.query_stateflow(repo=repo)
    storage = client.query_storage(repo=repo)
    seams = client.query_seams(repo=repo)
    recovery = client.query_recovery(repo=repo)

    all_findings: list[InvariantFinding] = []
    total_passed = 0
    total_inconclusive = 0

    for c in chosen:
        if c == "coupled-writers":
            f, p, inc = _sweep_coupled_writers(stateflow)
        elif c == "sibling-parity":
            f, p, inc = _sweep_sibling_parity(stateflow)
        elif c == "recovery-independence":
            f, p, inc = _sweep_recovery_independence(stateflow, recovery)
        elif c == "storage-collision":
            f, p, inc = _sweep_storage_collision(storage)
        else:
            f, p, inc = _sweep_cross_vm_seams(seams)
        all_findings.extend(f)
        total_passed += p
        total_inconclusive += inc

    violated = sum(1 for x in all_findings if x.status == "VIOLATED")
    total_checked = total_passed + violated + total_inconclusive

    limitations = [
        "Static-only structural invariant sweep (sca-eyes-and-gates/SKILL.md:65): runtime storage & dynamic dispatch are not executed."
    ]
    missing_all = sorted(
        set(
            stats.missing_fields
            + stateflow.missing_fields
            + storage.missing_fields
            + seams.missing_fields
            + recovery.missing_fields
        )
    )
    if missing_all:
        limitations.append(f"Absent upstream fields handled gracefully: {', '.join(missing_all)}.")

    return InvariantReport(
        mode=client.mode,
        corpus_stats={
            "files_indexed": stats.files_indexed,
            "total_lines": stats.total_lines,
            "languages": stats.languages,
            "symbols": stats.symbols,
            "edges": stats.edges,
            "seams": stats.seams,
        },
        checks_run=chosen,
        summary={
            "total_checked": total_checked,
            "passed": total_passed,
            "violated": violated,
            "inconclusive": total_inconclusive,
        },
        findings=all_findings,
        limitations=limitations,
    )


def render_markdown(report: InvariantReport) -> str:
    s = report.summary
    lines = [
        "# Defensive Structural & Semantic Invariant Sweep",
        "",
        f"- **Mode**: `{report.mode}`",
        f"- **Checks Run**: `{', '.join(report.checks_run)}`",
        f"- **Summary**: checked=`{s['total_checked']}` | passed=`{s['passed']}` | violated=`{s['violated']}` | inconclusive=`{s['inconclusive']}`",
        "",
    ]
    if report.findings:
        lines.extend(
            [
                "## Findings",
                "| Check | Severity | Status | Symbol | Location | Message |",
                "|---|---|---|---|---|---|",
            ]
        )
        for f in report.findings:
            loc = f"{f.file}:{f.line}" if f.file and f.line else (f.file or "-")
            lines.append(
                f"| `{f.check}` | `{f.severity}` | `{f.status}` | `{f.symbol}` | `{loc}` | {f.message} |"
            )
    else:
        lines.append("## Findings\n- Zero invariant violations detected across completed sweeps.")

    lines.extend(["", "## Limitations"])
    for lim in report.limitations:
        lines.append(f"- {lim}")
    return "\n".join(lines) + "\n"


def _write_outputs(report: InvariantReport, fmt: str, out_arg: str | None) -> None:
    json_text = json.dumps(report.to_dict(), indent=2) + "\n"
    md_text = render_markdown(report)
    if out_arg is None:
        if fmt == "json":
            sys.stdout.write(json_text)
        elif fmt == "markdown":
            sys.stdout.write(md_text)
        else:
            sys.stdout.write(json_text)
            sys.stdout.write("\n---\n\n")
            sys.stdout.write(md_text)
        return

    out_path = validate_safe_output_path(out_arg)
    if out_path.is_dir() or str(out_arg).endswith("/"):
        out_path.mkdir(parents=True, exist_ok=True)
        if fmt in {"json", "both"}:
            (out_path / "invariants_report.json").write_text(json_text, encoding="utf-8")
        if fmt in {"markdown", "both"}:
            (out_path / "invariants_report.md").write_text(md_text, encoding="utf-8")
    else:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if fmt == "json":
            out_path.write_text(json_text, encoding="utf-8")
        elif fmt == "markdown":
            out_path.write_text(md_text, encoding="utf-8")
        else:
            out_path.with_suffix(".json").write_text(json_text, encoding="utf-8")
            out_path.with_suffix(".md").write_text(md_text, encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run 5 PoC-free structural/semantic defensive sweeps over indexed targets."
    )
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--db", help="Path to indexed ASE SQLite DB")
    src.add_argument("--fixture", help="Path to offline JSON fixture file or directory")
    parser.add_argument("--ase-bin", default=DEFAULT_ASE_BIN)
    parser.add_argument("--repo", default="")
    parser.add_argument(
        "--checks",
        default=",".join(VALID_SWEEP_CHECKS),
        help="Comma-separated list of sweeps to execute",
    )
    parser.add_argument("--format", choices=("json", "markdown", "both"), default="json")
    parser.add_argument("--json", action="store_true", help="Alias for --format json")
    parser.add_argument("--out", help="Output file or directory path")
    parser.add_argument("--fail-on-violations", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 1 if exc.code != 0 else 0

    try:
        checks = [c.strip() for c in args.checks.split(",") if c.strip()]
        report = run_invariant_checks(
            db_path=args.db,
            fixture_path=args.fixture,
            ase_bin=args.ase_bin,
            repo=args.repo,
            checks=checks,
        )
        out_fmt = "json" if args.json else args.format
        _write_outputs(report, out_fmt, args.out)
    except (SafetyViolationError, ValueError, AseClientError, OSError) as exc:
        sys.stderr.write(f"Error: {exc}\n")
        return 1

    if args.fail_on_violations and report.summary.get("violated", 0) > 0:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
