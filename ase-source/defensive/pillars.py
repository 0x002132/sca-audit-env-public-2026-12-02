"""Evaluators for Pillars 1-5, 4-Link Proof Mapping, and Verdict Aggregation."""

from __future__ import annotations

import re
from typing import Any

from defensive.ase_client import (
    NormalizedCallgraph,
    NormalizedRecovery,
    NormalizedSeams,
    NormalizedSlice,
    NormalizedStateflow,
    NormalizedStats,
    NormalizedStorage,
)
from defensive.models import (
    ClaimSpec,
    FourLinkSummary,
    PillarResult,
    SmtResult,
    VerificationReport,
)

TRUSTED_GUARD_TOKENS = (
    "onlyowner",
    "onlyadmin",
    "onlydao",
    "onlyguardian",
    "onlyprotocolconfig",
    "onlybridgeadapter",
    "onlygovernance",
    "onlyrole",
    "role::dao",
    "role_admin",
    "default_admin_role",
    "pauser_role",
    "require_owner",
    "assert_admin",
)

UNPRIVILEGED_ATTACKER_NATURES = frozenset(
    {
        "",
        "any-user",
        "user-unprivileged",
        "unprivileged",
        "permissionless",
        "external-caller",
    }
)


def _item_text(item: Any) -> str:
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        parts = [
            str(item.get(k, ""))
            for k in (
                "fqn",
                "name",
                "symbol",
                "function_fqn",
                "function_name",
                "guard",
                "guard_name",
                "guard_kind",
                "role_or_authority",
                "condition_expr",
                "error_name",
                "modifier",
                "state",
                "state_name",
                "var",
                "var_name",
                "producer_name",
                "consumer_name",
                "shared_key",
                "recovery_kind",
                "id",
                "kind",
                "message",
            )
            if item.get(k) is not None and item.get(k) != ""
        ]
        return " ".join(parts)
    return str(item)


def _item_ref(item: Any) -> str:
    if isinstance(item, dict):
        f = item.get("file") or item.get("rel_path") or item.get("file_path") or item.get("path") or ""
        ln = item.get("line") or item.get("start_line") or ""
        name = (
            item.get("fqn")
            or item.get("symbol")
            or item.get("function_fqn")
            or item.get("name")
            or item.get("guard_name")
            or item.get("guard")
            or item.get("state_name")
            or ""
        )
        if not name and item.get("producer_name") and item.get("consumer_name"):
            name = f"{item['producer_name']} -> {item['consumer_name']}"
        if f and ln:
            return f"{f}:{ln}" + (f" ({name})" if name else "")
        if f:
            return f"{f}" + (f" ({name})" if name else "")
        if name:
            return str(name)
    return str(item)


def _matches_token(token: str, candidates: list[Any]) -> bool:
    t = token.strip().lower()
    if not t:
        return False
    for c in candidates:
        if t in _item_text(c).lower():
            return True
    return False


def _has_trusted_role_guard(guards: list[Any]) -> list[str]:
    matched: list[str] = []
    for g in guards:
        if isinstance(g, dict):
            g_kind = str(g.get("guard_kind", "")).lower()
            # Pause and reentrancy guards check protocol mode/lock, not privileged caller identity.
            # (e.g. `#[pause(except(roles(Role::DAO)))]` still lets unprivileged users call when unpaused.)
            if g_kind in {"pause_check", "reentrancy_lock"}:
                continue
            if g_kind == "capability_check":
                matched.append(_item_text(g))
                continue
            role_auth = str(g.get("role_or_authority") or "")
            if role_auth and re.search(r"\b[A-Z][A-Za-z0-9_]*(?:Cap|Capability)\b", role_auth):
                matched.append(_item_text(g))
                continue
        txt = _item_text(g).lower()
        for tok in TRUSTED_GUARD_TOKENS:
            if tok in txt:
                matched.append(_item_text(g))
                break
    return matched


_MOVE_CAP_TYPE_RE = re.compile(
    r":\s*(?:&\s*(?:mut\s+)?)?(?:[A-Za-z_]\w*::)*([A-Z][A-Za-z0-9_]*(?:Cap|Capability))\b"
)
_AUTH_TOKEN_RE = re.compile(
    r"(^only|^role_|_role$|^role::|admin|owner|guardian|pauser|dao|governance|signer|auth|cap$|capability)",
    re.I,
)


def _extract_move_param_clause(text: str) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"//[^\n]*|/\*[\s\S]*?(?:\*/|$)", " ", text)
    # Locate the opening '(' of the function signature (after optional generics `<...>`).
    angle_depth = 0
    start_paren = -1
    for idx, ch in enumerate(cleaned):
        if ch == "<":
            angle_depth += 1
        elif ch == ">" and angle_depth > 0:
            angle_depth -= 1
        elif ch == "(" and angle_depth == 0:
            start_paren = idx
            break
        elif ch == "{" and angle_depth == 0:
            break
    if start_paren < 0:
        return ""
    depth = 0
    for idx in range(start_paren, len(cleaned)):
        ch = cleaned[idx]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return cleaned[start_paren + 1 : idx]
    return cleaned[start_paren + 1 :]


def _extract_move_cap_guards_from_text(text: str) -> list[str]:
    clause = _extract_move_param_clause(text)
    if not clause:
        return []
    found: list[str] = []
    for m in _MOVE_CAP_TYPE_RE.finditer(clause):
        raw_ty = re.sub(r"\s+", " ", m.group(0).split(":", 1)[1]).strip()
        # Normalize "& mut AdminCap" -> "&mut AdminCap", "& AdminCap" -> "&AdminCap"
        raw_ty = raw_ty.replace("& mut ", "&mut ").replace("& ", "&")
        if raw_ty not in found:
            found.append(raw_ty)
    return found


def _extract_move_capability_guards(target_slice: NormalizedSlice) -> list[str]:
    lang = target_slice.language.strip().lower()
    if lang and lang != "move":
        return []
    found: list[str] = []
    for src_text in (getattr(target_slice, "signature", ""), target_slice.definition):
        if not src_text:
            continue
        if not lang and "fun " not in src_text and "::" not in target_slice.symbol:
            continue
        for cap in _extract_move_cap_guards_from_text(src_text):
            if cap not in found:
                found.append(cap)
    for g in target_slice.guards:
        if isinstance(g, dict):
            g_kind = str(g.get("guard_kind", "")).lower()
            if g_kind == "capability_check":
                lbl = str(g.get("role_or_authority") or g.get("guard_name") or g.get("condition_expr") or "capability")
                if lbl not in found:
                    found.append(lbl)
                continue
        txt = _item_text(g)
        m = re.search(r"(?:&\s*(?:mut\s+)?)?(?:[A-Za-z_]\w*::)*([A-Z][A-Za-z0-9_]*(?:Cap|Capability))\b", txt)
        if m:
            cap = m.group(0).replace("& mut ", "&mut ").replace("& ", "&").strip()
            if cap not in found:
                found.append(cap)
    return found


def _has_auth_guard_record(guards: list[Any]) -> bool:
    if _has_trusted_role_guard(guards):
        return True
    for g in guards:
        if isinstance(g, dict):
            g_kind = str(g.get("guard_kind", "")).lower()
            if g_kind in {"access_control", "capability_check"}:
                return True
            if g_kind == "signer_check":
                g_name = str(g.get("guard_name") or "").lower()
                cond = str(g.get("condition_expr") or "").lower()
                if g_name in {"tx_context::sender", "signer::address_of"} and not any(
                    tok in cond for tok in ("==", "!=", "assert", "admin", "owner", "role", "authority")
                ):
                    continue
                return True
    return False


def _is_move_bare_sender_read(guards: list[Any]) -> bool:
    if not guards or _has_trusted_role_guard(guards):
        return False
    saw_sender_read = False
    for g in guards:
        if not isinstance(g, dict):
            continue
        g_kind = str(g.get("guard_kind", "")).lower()
        g_name = str(g.get("guard_name") or "").lower()
        cond = str(g.get("condition_expr") or "").lower()
        role_auth = str(g.get("role_or_authority") or "").lower()
        if g_kind == "signer_check":
            if g_name in {"tx_context::sender", "signer::address_of"} and not any(
                tok in cond for tok in ("==", "!=", "assert", "admin", "owner", "role", "authority", "cap")
            ):
                saw_sender_read = True
                continue
            return False
        if g_kind in {"access_control", "capability_check"}:
            return False
        if role_auth and role_auth not in {"tx_context::sender", "signer::address_of"}:
            return False
    return saw_sender_read


def _is_auth_closed_target(target_slice: NormalizedSlice, callgraph: NormalizedCallgraph) -> bool:
    """Return True if M1 PropagateAuthGuards or direct capability/auth guards mark the target closed."""
    if _has_trusted_role_guard(target_slice.guards) or _extract_move_capability_guards(target_slice):
        return True
    lang = target_slice.language.strip().lower()
    is_target_entry = bool(target_slice.is_entrypoint) or any(
        isinstance(rs, dict) and rs.get("is_entrypoint") is True for rs in callgraph.root_symbols
    )
    target_unpriv = target_slice.is_unprivileged_callable
    root_unpriv_vals = [
        rs.get("is_unprivileged_callable")
        for rs in callgraph.root_symbols
        if isinstance(rs, dict) and rs.get("is_unprivileged_callable") is not None
    ]
    if is_target_entry and (target_unpriv is False or False in root_unpriv_vals):
        if lang == "move" and _is_move_bare_sender_read(target_slice.guards):
            return False
        return True
    if any(
        isinstance(c, dict) and c.get("is_unprivileged_callable") is False and not c.get("is_in_try_catch")
        for c in callgraph.callees
    ) and (target_unpriv is False or callgraph.unprivileged_reachable is False):
        if lang == "move" and _is_move_bare_sender_read(target_slice.guards):
            return False
        if lang == "func" and not _has_auth_guard_record(target_slice.guards):
            return False
        return True
    return False


def _is_test_path_or_symbol(item: Any) -> bool:
    if isinstance(item, dict):
        rel = str(item.get("rel_path") or item.get("file") or "").lower()
        fqn = str(item.get("fqn") or item.get("symbol") or "").lower()
        return (
            "/test/" in rel
            or "/tests/" in rel
            or rel.startswith("test/")
            or rel.startswith("tests/")
            or "_tests." in rel
            or "_test." in rel
            or ".t.sol" in rel
            or "tests::" in fqn
            or "_tests::" in fqn
            or "test::" in fqn
        )
    return False


def _norm_sym(s: str) -> str:
    return s.strip().lower().replace(".", "::")


def _strict_symbol_matches(a: str, b: str) -> bool:
    a_n = _norm_sym(a)
    b_n = _norm_sym(b)
    if not a_n or not b_n:
        return False
    if a_n == b_n or a_n.endswith("::" + b_n) or b_n.endswith("::" + a_n):
        return True
    a_parts = [p for p in a_n.split("::") if p]
    b_parts = [p for p in b_n.split("::") if p]
    if a_parts and b_parts and a_parts[-1] == b_parts[-1]:
        # Require same container if both specify a container/module name.
        if len(a_parts) >= 2 and len(b_parts) >= 2:
            return a_parts[-2] == b_parts[-2]
        return len(a_parts) == 1 or len(b_parts) == 1
    return False


def _symbol_matches(a: str, b: str) -> bool:
    a_l = a.strip().lower()
    b_l = b.strip().lower()
    if not a_l or not b_l:
        return False
    return (
        a_l == b_l
        or a_l.endswith("." + b_l)
        or b_l.endswith("." + a_l)
        or a_l.endswith("::" + b_l)
        or b_l.endswith("::" + a_l)
        or (b_l in a_l)
    )


def _var_matches(a: str, b: str) -> bool:
    a_n = _norm_sym(a)
    b_n = _norm_sym(b)
    if not a_n or not b_n:
        return False
    if a_n == b_n or a_n.endswith("::" + b_n) or b_n.endswith("::" + a_n):
        return True
    return a_n.split("::")[-1] == b_n.split("::")[-1]


def _target_repo_key(claim: ClaimSpec, target_slice: NormalizedSlice) -> str:
    raw = (claim.target.repo or claim.target_repo or target_slice.repo or "").strip().lower()
    return "" if raw == "unknown" else raw


def _filter_relevant_seams(
    claim: ClaimSpec,
    target_slice: NormalizedSlice,
    seams: NormalizedSeams,
) -> tuple[list[Any], list[Any]]:
    target_repo = _target_repo_key(claim, target_slice)
    sym_anchors = [
        s
        for s in (
            claim.target.symbol,
            target_slice.symbol,
            claim.control.sibling_symbol,
            *claim.links.downstream_consumers,
        )
        if s and s.strip()
    ]
    contract_anchors = [
        c.strip().lower()
        for c in (claim.target.contract, target_slice.parent_name)
        if c and c.strip()
    ]
    file_anchors = [
        f.strip().lower()
        for f in (claim.target.file_hint, target_slice.file)
        if f and f.strip()
    ]
    slice_seam_pairs = {
        (
            str(s.get("producer_name") or s.get("producer") or "").strip().lower(),
            str(s.get("consumer_name") or s.get("consumer") or "").strip().lower(),
        )
        for s in target_slice.seams
        if isinstance(s, dict)
    }

    def _matches(item: Any) -> bool:
        if isinstance(item, dict):
            if target_repo:
                p_repo = str(item.get("producer_repo") or "").strip().lower()
                c_repo = str(item.get("consumer_repo") or "").strip().lower()
                s_repo = str(item.get("repo") or "").strip().lower()
                if (p_repo or c_repo) and target_repo not in {p_repo, c_repo}:
                    return False
                if s_repo and s_repo != target_repo:
                    return False
            p_name = str(item.get("producer_name") or item.get("producer") or "").strip()
            c_name = str(item.get("consumer_name") or item.get("consumer") or "").strip()
            if (p_name or c_name) and (p_name.lower(), c_name.lower()) in slice_seam_pairs:
                return True
            cand_names = [
                p_name,
                c_name,
                str(item.get("symbol") or "").strip(),
                str(item.get("name") or "").strip(),
            ]
            for cand in cand_names:
                if cand and any(_strict_symbol_matches(cand, anc) for anc in sym_anchors):
                    return True
            if claim.claim_type == "cross_vm_mismatch":
                s_file = str(item.get("file") or item.get("rel_path") or "").strip().lower()
                if s_file and any(fa in s_file or s_file in fa for fa in file_anchors):
                    return True
                for cand in cand_names:
                    cand_n = _norm_sym(cand)
                    if cand_n and any(
                        ca == cand_n or (ca + "::") in cand_n or cand_n.endswith("::" + ca)
                        for ca in contract_anchors
                    ):
                        return True
            return False
        txt = str(item).strip()
        return bool(txt and any(_strict_symbol_matches(txt, anc) for anc in sym_anchors))

    rel_seams = [s for s in seams.seams if _matches(s)]
    rel_mismatches = [m for m in seams.mismatches if _matches(m)]
    return rel_seams, rel_mismatches


def _filter_relevant_readers(
    claim: ClaimSpec,
    target_slice: NormalizedSlice,
    stateflow: NormalizedStateflow,
) -> list[Any]:
    target_repo = _target_repo_key(claim, target_slice)
    if claim.target.state_vars:
        tracked_vars = [v.strip().lower() for v in claim.target.state_vars if v.strip()]
    else:
        tracked_vars = []
        for w in target_slice.state_writes:
            if isinstance(w, dict):
                sv = str(w.get("state_name") or w.get("state") or w.get("var") or w.get("var_name") or "").strip()
            else:
                sv = str(w).strip()
            if sv:
                tracked_vars.append(sv.lower())

    out: list[Any] = []
    for r in stateflow.readers:
        if _is_test_path_or_symbol(r):
            continue
        if isinstance(r, dict):
            if target_repo and r.get("repo") and str(r.get("repo")).strip().lower() != target_repo:
                continue
            r_fn = str(r.get("function_fqn") or r.get("symbol") or r.get("fqn") or "").strip()
            if r_fn and (
                _strict_symbol_matches(r_fn, claim.target.symbol)
                or (target_slice.symbol and _strict_symbol_matches(r_fn, target_slice.symbol))
            ):
                continue
            r_state = str(
                r.get("state_name") or r.get("state") or r.get("var") or r.get("var_name") or ""
            ).strip().lower()
            if claim.target.state_vars:
                if r_state:
                    if not any(_var_matches(r_state, tv) for tv in tracked_vars):
                        continue
                elif r_fn and claim.links.downstream_consumers:
                    if not any(_strict_symbol_matches(r_fn, c) for c in claim.links.downstream_consumers):
                        continue
            else:
                if not tracked_vars or not r_state or not any(_var_matches(r_state, tv) for tv in tracked_vars):
                    continue
            out.append(r)
        else:
            txt = str(r).strip()
            if tracked_vars and any(_var_matches(txt, tv) for tv in tracked_vars):
                out.append(r)
    return out


def _filter_relevant_unguarded_paths(claim: ClaimSpec, stateflow: NormalizedStateflow) -> list[Any]:
    matching: list[Any] = []
    for p in stateflow.unguarded_paths:
        if _is_test_path_or_symbol(p):
            continue
        if isinstance(p, dict):
            fn = str(p.get("function_fqn") or p.get("symbol") or p.get("fqn") or "").strip()
            if fn and _strict_symbol_matches(fn, claim.target.symbol):
                matching.append(p)
        elif _strict_symbol_matches(str(p), claim.target.symbol):
            matching.append(p)
    return matching


def evaluate_semantic_slice(
    claim: ClaimSpec,
    target_slice: NormalizedSlice,
    callgraph: NormalizedCallgraph,
    stateflow: NormalizedStateflow,
    seams: NormalizedSeams,
    stats: NormalizedStats,
) -> PillarResult:
    refs: list[str] = []
    if target_slice.file:
        loc = f"{target_slice.file}:{target_slice.line}" if target_slice.line else target_slice.file
        refs.append(loc)
    for item in target_slice.guards[:4] + target_slice.state_writes[:4] + target_slice.seams[:4]:
        ref = _item_ref(item)
        if ref and ref not in refs:
            refs.append(ref)

    resolved = bool(
        target_slice.file
        or target_slice.definition
        or target_slice.state_writes
        or target_slice.callees
        or target_slice.callers
        or target_slice.seams
        or callgraph.nodes
        or callgraph.callers
        or callgraph.callees
    )
    if not resolved or (stats.files_indexed == 0 and not target_slice.definition and not target_slice.file):
        return PillarResult(
            status="INCONCLUSIVE",
            summary=f"Target symbol '{claim.target.symbol}' could not be resolved in index/slice.",
            evidence_refs=refs,
            details={"resolved": False, "files_indexed": stats.files_indexed},
        )

    if target_slice.unresolved_edges > 0 and not (
        target_slice.state_writes or target_slice.seams or target_slice.guards
    ):
        return PillarResult(
            status="INCONCLUSIVE",
            summary="Causal slice cut by unresolved dynamic/interface edges before reaching sink.",
            evidence_refs=refs,
            details={"unresolved_edges": target_slice.unresolved_edges},
        )

    relevant_seams, relevant_mismatches = _filter_relevant_seams(claim, target_slice, seams)
    if claim.claim_type == "cross_vm_mismatch" and not (
        target_slice.seams or relevant_seams or relevant_mismatches or target_slice.callees
    ):
        return PillarResult(
            status="INCONCLUSIVE",
            summary="Cross-VM seam claim has no resolved seam links in slice or seams index.",
            evidence_refs=refs,
            details={"seams_found": 0},
        )

    if (
        claim.target.state_vars
        and claim.claim_type in {"coupled_writer_skew"}
        and not target_slice.truncated
        and not target_slice.state_writes
        and not target_slice.callees
        and not stateflow.writers
    ):
        return PillarResult(
            status="FALSIFIED",
            summary="Complete non-truncated slice shows claimed state variables are never mutated on path.",
            evidence_refs=refs,
            details={"state_vars": claim.target.state_vars},
        )

    return PillarResult(
        status="PASS",
        summary=(
            f"Resolved causal slice for '{target_slice.symbol}' "
            f"(callers={len(target_slice.callers) or len(callgraph.callers)}, "
            f"callees={len(target_slice.callees) or len(callgraph.callees)}, "
            f"guards={len(target_slice.guards)}, writes={len(target_slice.state_writes)})."
        ),
        evidence_refs=refs,
        details={
            "file": target_slice.file,
            "line": target_slice.line,
            "guards": [_item_text(g) for g in target_slice.guards],
            "state_writes": [_item_text(w) for w in target_slice.state_writes],
            "unresolved_edges": target_slice.unresolved_edges,
            "omitted_items": target_slice.omitted_items,
            "truncated": target_slice.truncated,
        },
    )


def evaluate_negative_control(
    claim: ClaimSpec,
    target_slice: NormalizedSlice,
    sibling_slice: NormalizedSlice | None,
    callgraph: NormalizedCallgraph,
    stateflow: NormalizedStateflow,
    storage: NormalizedStorage,
    seams: NormalizedSeams,
    smt_result: SmtResult,
) -> PillarResult:
    refs: list[str] = []
    if target_slice.file:
        refs.append(f"{target_slice.file}:{target_slice.line}" if target_slice.line else target_slice.file)
    if sibling_slice and sibling_slice.file:
        refs.append(
            f"{sibling_slice.file}:{sibling_slice.line}" if sibling_slice.line else sibling_slice.file
        )

    callee_guards: list[Any] = []
    for c in callgraph.callees:
        if isinstance(c, dict):
            callee_guards.extend(c.get("guards", []))
            if c.get("kind") == "guard" or c.get("is_guard"):
                callee_guards.append(c)

    move_cap_guards = _extract_move_capability_guards(target_slice)
    effective_target_guards = (
        list(target_slice.guards)
        + list(getattr(target_slice, "decorators", []))
        + callee_guards
        + move_cap_guards
    )
    expected_guards = claim.control.expected_guards
    missing_guards = [g for g in expected_guards if not _matches_token(g, effective_target_guards)]

    if claim.claim_type == "missing_guard" and expected_guards and not missing_guards:
        return PillarResult(
            status="FALSIFIED",
            summary=(
                "Target or downstream callee already enforces all expected guards "
                f"({', '.join(expected_guards)})."
            ),
            evidence_refs=refs,
            details={
                "expected_guards": expected_guards,
                "target_guards": [_item_text(g) for g in effective_target_guards],
                "missing_guards": [],
            },
        )

    unpriv_claimer = claim.participants.trust_role.strip().lower() in {"", "none", "unprivileged"}
    if claim.claim_type == "missing_guard" and unpriv_claimer:
        expects_auth = any(_AUTH_TOKEN_RE.search(g) for g in expected_guards)
        if move_cap_guards and (not expected_guards or expects_auth):
            return PillarResult(
                status="FALSIFIED",
                summary=(
                    f"Target enforces Move capability guard(s) {move_cap_guards}; "
                    "expected auth control is enforced."
                ),
                evidence_refs=refs,
                details={
                    "expected_guards": expected_guards,
                    "move_capability_guards": move_cap_guards,
                },
            )
        if expects_auth and _is_auth_closed_target(target_slice, callgraph):
            return PillarResult(
                status="FALSIFIED",
                summary=(
                    "Target or propagated callee enforces auth guard "
                    "(is_unprivileged_callable=False); expected auth control is satisfied."
                ),
                evidence_refs=refs,
                details={
                    "expected_guards": expected_guards,
                    "is_unprivileged_callable": target_slice.is_unprivileged_callable,
                    "unprivileged_reachable": callgraph.unprivileged_reachable,
                },
            )

    if smt_result.available and smt_result.target_sat != "SKIPPED":
        if smt_result.target_sat == "UNSAT":
            return PillarResult(
                status="FALSIFIED",
                summary="Bounded Z3 SMT proves invariant violation is UNSAT on target transition.",
                evidence_refs=refs,
                details={
                    "smt_target_sat": smt_result.target_sat,
                    "smt_control_sat": smt_result.control_sat,
                    "missing_guards": missing_guards,
                },
            )
        if smt_result.target_sat == "SAT" and smt_result.control_sat == "SAT":
            return PillarResult(
                status="FALSIFIED",
                summary=(
                    "Control transition produces identical invariant violation (SAT); "
                    "zero capability delta vs. honest control."
                ),
                evidence_refs=refs,
                details={
                    "smt_target_sat": smt_result.target_sat,
                    "smt_control_sat": smt_result.control_sat,
                },
            )
        if smt_result.target_sat == "UNKNOWN" or smt_result.control_sat == "UNKNOWN":
            return PillarResult(
                status="INCONCLUSIVE",
                summary=f"Bounded Z3 SMT returned UNKNOWN ({smt_result.details}).",
                evidence_refs=refs,
                details={"smt_details": smt_result.details},
            )
        if smt_result.target_sat == "SAT" and smt_result.control_sat in {"UNSAT", "SKIPPED"}:
            return PillarResult(
                status="PASS",
                summary=(
                    f"Capability delta confirmed: target transition violates invariant (SAT) "
                    f"while control transition is {smt_result.control_sat}."
                ),
                evidence_refs=refs,
                details={
                    "smt_target_sat": smt_result.target_sat,
                    "smt_control_sat": smt_result.control_sat,
                    "missing_guards": missing_guards,
                    "abstract_witness": smt_result.abstract_witness,
                },
            )

    # Structural fallback when no SMT abstract_model is provided
    if claim.claim_type == "missing_guard":
        if missing_guards:
            return PillarResult(
                status="PASS",
                summary=f"Target lacks expected sibling guard(s): {', '.join(missing_guards)}.",
                evidence_refs=refs,
                details={
                    "missing_guards": missing_guards,
                    "sibling_guards": [_item_text(g) for g in (sibling_slice.guards if sibling_slice else [])],
                },
            )
        if sibling_slice and sibling_slice.guards:
            t_set = {_item_text(g).lower() for g in effective_target_guards}
            s_set = {_item_text(g).lower() for g in sibling_slice.guards}
            diff = sorted(s_set - t_set)
            if diff:
                return PillarResult(
                    status="PASS",
                    summary=f"Sibling '{sibling_slice.symbol}' enforces guard(s) absent on target: {', '.join(diff)}.",
                    evidence_refs=refs,
                    details={"guard_diff": diff},
                )
            return PillarResult(
                status="FALSIFIED",
                summary="Target enforces identical guard set as sibling control.",
                evidence_refs=refs,
                details={"guards": sorted(t_set)},
            )
        return PillarResult(
            status="INCONCLUSIVE",
            summary="No expected_guards, sibling_slice diff, or SMT model available for negative control.",
            evidence_refs=refs,
        )

    if claim.claim_type == "coupled_writer_skew":
        skew_found = _detect_target_writer_skew(claim, stateflow)
        if skew_found:
            return PillarResult(
                status="PASS",
                summary=f"Coupled-writer divergence detected against sibling: {skew_found[0]}.",
                evidence_refs=refs,
                details={"skew": skew_found},
            )
        if stateflow.writers:
            return PillarResult(
                status="FALSIFIED",
                summary="All coupled writers in stateflow update peer accounting symmetrically.",
                evidence_refs=refs,
            )
        return PillarResult(
            status="INCONCLUSIVE",
            summary="Insufficient stateflow writer data and no SMT model for coupled-writer control.",
            evidence_refs=refs,
        )

    if claim.claim_type == "cross_vm_mismatch":
        relevant_seams, relevant_mismatches = _filter_relevant_seams(claim, target_slice, seams)
        if relevant_mismatches or missing_guards:
            return PillarResult(
                status="PASS",
                summary=(
                    f"Cross-VM/sibling asymmetry confirmed "
                    f"(mismatches={len(relevant_mismatches)}, missing_guards={len(missing_guards)})."
                ),
                evidence_refs=refs,
                details={"mismatches": relevant_mismatches, "missing_guards": missing_guards},
            )
        if relevant_seams:
            return PillarResult(
                status="FALSIFIED",
                summary="Cross-VM seams and sibling guards match without divergence.",
                evidence_refs=refs,
            )
        return PillarResult(
            status="INCONCLUSIVE",
            summary="No seam records available to evaluate cross-VM negative control.",
            evidence_refs=refs,
        )

    if claim.claim_type == "storage_collision":
        if storage.collisions:
            return PillarResult(
                status="PASS",
                summary=f"Storage collision detected ({len(storage.collisions)} conflict(s)).",
                evidence_refs=refs,
                details={"collisions": storage.collisions},
            )
        if storage.slots:
            return PillarResult(
                status="FALSIFIED",
                summary="Storage layout analysis shows zero slot/offset collisions.",
                evidence_refs=refs,
            )
        return PillarResult(status="INCONCLUSIVE", summary="No storage layout entries available.", evidence_refs=refs)

    if claim.claim_type == "permanent_freeze":
        return PillarResult(
            status="PASS",
            summary="Proceeding to Pillar 4 recovery-path enumeration for freeze control.",
            evidence_refs=refs,
        )

    matching_unguarded = _filter_relevant_unguarded_paths(claim, stateflow)
    if matching_unguarded:
        return PillarResult(
            status="PASS",
            summary=f"Stateflow reports {len(matching_unguarded)} unguarded path(s) on target.",
            evidence_refs=refs,
        )
    return PillarResult(
        status="INCONCLUSIVE",
        summary="No SMT model or structural divergence data available for Pillar 2.",
        evidence_refs=refs,
    )


def _detect_target_writer_skew(claim: ClaimSpec, stateflow: NormalizedStateflow) -> list[str]:
    notes: list[str] = []
    vars_set = {v.lower() for v in claim.target.state_vars}
    if len(vars_set) < 2 and not stateflow.writers:
        return notes

    written_by_target: set[str] = set()
    for w in stateflow.writers:
        if not isinstance(w, dict):
            continue
        sym = str(w.get("symbol") or w.get("writer") or w.get("function_fqn") or w.get("function_name") or "")
        if not _symbol_matches(sym, claim.target.symbol):
            continue
        writes = (
            w.get("writes")
            or w.get("state_writes")
            or ([w.get("state")] if w.get("state") else [])
            or ([w.get("state_name")] if w.get("state_name") else [])
        )
        missing_peers = w.get("missing_coupled_writes") or w.get("skew_against") or []
        if missing_peers:
            notes.append(f"{sym} writes {writes} without updating coupled {missing_peers}")
        else:
            for item in writes:
                written_by_target.add(str(item).lower())

    if not notes and len(vars_set) >= 2 and written_by_target:
        if (written_by_target & vars_set) and not (vars_set <= written_by_target):
            omitted = sorted(vars_set - written_by_target)
            notes.append(
                f"{claim.target.symbol} updates {sorted(written_by_target & vars_set)} but omits {omitted}"
            )
    return notes


_INTERNAL_AUTH_HELPER_RE = re.compile(
    r"(?:^|_)(?:assert|only|check|ensure|require)_(?:owner|admin|governance|guardian|pauser|dao|authority|role|signer|operator|controller)\b"
    r"|^(?:onlyOwner|onlyAdmin|checkOwner|assertOwner|ensureOwner|requireOwner|checkAdmin|assertAdmin|ensureAdmin|requireAdmin)$",
    re.I,
)


def _fqn_repo_and_container(fqn: str, fallback_container: str = "") -> tuple[str, str]:
    parts = [p for p in fqn.split("::") if p]
    if len(parts) >= 3:
        return parts[0].strip().lower(), "::".join(parts[1:-1]).strip().lower()
    if len(parts) == 2:
        return "", parts[0].strip().lower()
    return "", fallback_container.strip().lower()


def _has_same_container_internal_auth_callee(
    target_slice: NormalizedSlice, callgraph: NormalizedCallgraph
) -> bool:
    t_repo, t_cont = _fqn_repo_and_container(target_slice.symbol, target_slice.parent_name)
    if target_slice.repo:
        t_repo = target_slice.repo.strip().lower()
    if target_slice.parent_name:
        t_cont = target_slice.parent_name.strip().lower()

    for c in list(target_slice.callees) + list(callgraph.callees):
        if isinstance(c, dict):
            if c.get("is_in_try_catch"):
                continue
            c_fqn = str(c.get("fqn") or c.get("symbol") or "").strip()
            c_name = str(c.get("name") or (c_fqn.split("::")[-1] if "::" in c_fqn else c_fqn)).strip()
            c_repo, c_cont = _fqn_repo_and_container(c_fqn, str(c.get("parent_name") or ""))
            if c.get("repo"):
                c_repo = str(c.get("repo")).strip().lower()
            if c.get("parent_name"):
                c_cont = str(c.get("parent_name")).strip().lower()
            if "." in c_name and "::" not in c_name:
                c_name = c_name.split(".")[-1]
            same_repo = (not t_repo) or (not c_repo) or (c_repo == t_repo)
            if not same_repo:
                continue
            same_cont = bool(t_cont and c_cont and c_cont == t_cont)
            is_unqualified_self = (not c_cont) and (not c_repo)
            if not (same_cont or is_unqualified_self):
                continue
            if c.get("is_unprivileged_callable") is False or _INTERNAL_AUTH_HELPER_RE.search(c_name):
                return True
        elif isinstance(c, str):
            c_fqn = c.strip()
            c_repo, c_cont = _fqn_repo_and_container(c_fqn)
            c_name = c_fqn.split("::")[-1].split(".")[-1]
            same_repo = (not t_repo) or (not c_repo) or (c_repo == t_repo)
            same_cont = bool(t_cont and c_cont and c_cont == t_cont)
            is_unqualified_self = (not c_cont) and (not c_repo)
            if same_repo and (same_cont or is_unqualified_self) and _INTERNAL_AUTH_HELPER_RE.search(c_name):
                return True
    return False


def evaluate_caller_consumer(
    claim: ClaimSpec,
    target_slice: NormalizedSlice,
    callgraph: NormalizedCallgraph,
    stateflow: NormalizedStateflow,
    seams: NormalizedSeams,
) -> PillarResult:
    refs: list[str] = []
    for c in (callgraph.entrypoints[:3] + callgraph.callers[:3]):
        ref = _item_ref(c)
        if ref and ref not in refs:
            refs.append(ref)

    # Anti-inflation & Epistemic Discipline #3: trust split & self-harm
    trust_role = claim.participants.trust_role.strip().lower()
    if trust_role not in {"", "none", "unprivileged"}:
        return PillarResult(
            status="FALSIFIED",
            summary=(
                f"Requires trusted role '{claim.participants.trust_role}' deviation; "
                "excluded under Epistemic Discipline #3."
            ),
            evidence_refs=refs,
            details={"trust_role": claim.participants.trust_role},
        )

    attacker_nature = claim.participants.attacker_nature.strip().lower()
    if attacker_nature not in UNPRIVILEGED_ATTACKER_NATURES:
        return PillarResult(
            status="FALSIFIED",
            summary=f"Attacker nature '{claim.participants.attacker_nature}' is not unprivileged.",
            evidence_refs=refs,
            details={"attacker_nature": claim.participants.attacker_nature},
        )

    if not claim.links.victim_ne_mover:
        return PillarResult(
            status="FALSIFIED",
            summary="Self-harm excluded (victim == mover; links.victim_ne_mover is false).",
            evidence_refs=refs,
        )

    if not claim.links.upstream_guard_preserved:
        return PillarResult(
            status="FALSIFIED",
            summary="Upstream signature/hash/attestation guard rejects mutated input (Link 1 fails).",
            evidence_refs=refs,
        )

    # Visibility & trusted-role privilege closure on target + callers.
    # Note: Rust `#[near_bindgen] impl Trait for Contract` methods omit `pub` in syntax yet expose
    # external NEAR endpoints marked with `#[payable]`/`#[pause]` or cross-contract seams.
    rust_near_trait_entrypoint = (
        target_slice.language.strip().lower() == "rust"
        and (
            any(
                k in dec.lower()
                for dec in getattr(target_slice, "decorators", [])
                for k in ("payable", "pause", "init", "handle_result", "near")
            )
            or bool(target_slice.seams)
        )
    )
    if (
        target_slice.visibility.strip().lower() in {"private", "internal"}
        and not callgraph.entrypoints
        and not rust_near_trait_entrypoint
    ):
        return PillarResult(
            status="FALSIFIED",
            summary=(
                f"Target '{target_slice.symbol}' is {target_slice.visibility} with 0 public entrypoints "
                "(capability-closed)."
            ),
            evidence_refs=refs,
        )

    target_trusted_guards = _has_trusted_role_guard(target_slice.guards)
    if target_trusted_guards:
        return PillarResult(
            status="FALSIFIED",
            summary=(
                f"Target enforces trusted-role guard(s) {target_trusted_guards}; "
                "unprivileged callers are blocked (capability-closed)."
            ),
            evidence_refs=refs,
            details={"trusted_guards": target_trusted_guards},
        )

    move_cap_guards = _extract_move_capability_guards(target_slice)
    if move_cap_guards:
        return PillarResult(
            status="FALSIFIED",
            summary=(
                f"Target enforces Move capability guard(s) {move_cap_guards}; "
                "unprivileged callers are blocked (capability-closed)."
            ),
            evidence_refs=refs,
            details={"move_capability_guards": move_cap_guards},
        )

    target_resolved = bool(
        target_slice.file
        or target_slice.definition
        or callgraph.nodes
        or callgraph.entrypoints
    )
    if not target_resolved:
        return PillarResult(
            status="INCONCLUSIVE",
            summary=f"Target '{claim.target.symbol}' could not be resolved in callgraph/slice.",
            evidence_refs=refs,
        )

    lang = target_slice.language.strip().lower()
    root_unpriv_vals = [
        rs.get("is_unprivileged_callable")
        for rs in callgraph.root_symbols
        if isinstance(rs, dict) and rs.get("is_unprivileged_callable") is not None
    ]
    is_target_entry = bool(target_slice.is_entrypoint) or any(
        isinstance(rs, dict) and rs.get("is_entrypoint") is True for rs in callgraph.root_symbols
    )
    if is_target_entry and (target_slice.is_unprivileged_callable is False or False in root_unpriv_vals):
        if not (lang == "move" and _is_move_bare_sender_read(target_slice.guards)):
            return PillarResult(
                status="FALSIFIED",
                summary="Target/propagated auth guard blocks unprivileged callers (capability-closed).",
                evidence_refs=refs,
                details={
                    "is_unprivileged_callable": target_slice.is_unprivileged_callable,
                    "root_unprivileged_callable": root_unpriv_vals,
                },
            )

    unprivileged_entries: list[str] = []
    closed_entries: list[str] = []
    if callgraph.entrypoints:
        for ep in callgraph.entrypoints:
            if _is_test_path_or_symbol(ep):
                continue
            ep_guards = list(ep.get("guards", [])) if isinstance(ep, dict) else []
            if isinstance(ep, dict) and ep.get("decorators"):
                ep_guards.extend(ep.get("decorators") or [])
            ep_vis = str(ep.get("visibility", "")).lower() if isinstance(ep, dict) else ""
            ep_sig = str(ep.get("signature", "")) if isinstance(ep, dict) else ""
            ep_name = str(ep.get("name", "")).lower() if isinstance(ep, dict) else ""
            ep_unpriv = ep.get("is_unprivileged_callable") if isinstance(ep, dict) else None

            ep_cap_closed = bool(_extract_move_cap_guards_from_text(ep_sig)) if lang == "move" else False
            ep_propagated_closed = False
            if ep_unpriv is False:
                is_func_dispatcher = (
                    lang == "func"
                    and ep_name == "recv_internal"
                    and not _has_auth_guard_record(target_slice.guards)
                )
                is_move_sender_only = lang == "move" and _is_move_bare_sender_read(ep_guards)
                if not is_func_dispatcher and not is_move_sender_only:
                    ep_propagated_closed = True

            if ep_vis in {"private", "internal"} or _has_trusted_role_guard(ep_guards) or ep_cap_closed or ep_propagated_closed:
                closed_entries.append(_item_text(ep))
            else:
                unprivileged_entries.append(_item_text(ep))
        if closed_entries and not unprivileged_entries:
            return PillarResult(
                status="FALSIFIED",
                summary=(
                    "Target/propagated auth guard blocks unprivileged callers "
                    f"({', '.join(closed_entries[:3])}; capability-closed)."
                ),
                evidence_refs=refs,
                details={"closed_entries": closed_entries},
            )

    # Enforce M1 PropagateAuthGuards / callgraph.unprivileged_reachable & root_symbols.is_unprivileged_callable
    # while preserving verified non-auth gaps (Rust NEAR trait impls without entrypoints or internal auth callees,
    # FunC recv_internal, and Move entrypoints whose only M1 signer_check is a bare tx_context::sender read).
    has_internal_auth_callee = _has_same_container_internal_auth_callee(target_slice, callgraph)
    rust_near_gap_only = (
        rust_near_trait_entrypoint
        and not target_slice.is_entrypoint
        and not callgraph.entrypoints
        and not _has_auth_guard_record(target_slice.guards)
        and not has_internal_auth_callee
    )
    if (
        (
            callgraph.unprivileged_reachable is False
            or target_slice.is_unprivileged_callable is False
            or False in root_unpriv_vals
            or (rust_near_trait_entrypoint and has_internal_auth_callee)
        )
        and not unprivileged_entries
        and not rust_near_gap_only
    ):
        return PillarResult(
            status="FALSIFIED",
            summary="Target/propagated auth guard blocks unprivileged callers (capability-closed).",
            evidence_refs=refs,
            details={
                "is_unprivileged_callable": target_slice.is_unprivileged_callable,
                "unprivileged_reachable": callgraph.unprivileged_reachable,
                "root_unprivileged_callable": root_unpriv_vals,
            },
        )

    if not unprivileged_entries:
        if (
            callgraph.unresolved_edges > 0
            and not target_slice.callers
            and not callgraph.callers
            and not rust_near_trait_entrypoint
        ):
            return PillarResult(
                status="INCONCLUSIVE",
                summary="Caller graph has unresolved edges and zero resolved entrypoints.",
                evidence_refs=refs,
            )
        if (
            not target_slice.is_entrypoint
            and not rust_near_trait_entrypoint
            and target_slice.visibility.strip().lower() not in {"public", "external"}
        ):
            return PillarResult(
                status="INCONCLUSIVE",
                summary=(
                    "Caller graph has zero resolved public entrypoints and target is not a "
                    "public/external entrypoint."
                ),
                evidence_refs=refs,
            )

    # Link 3: concrete in-scope downstream consumer or seam
    relevant_seams, _ = _filter_relevant_seams(claim, target_slice, seams)
    relevant_readers = _filter_relevant_readers(claim, target_slice, stateflow)
    consumers = list(claim.links.downstream_consumers)
    seam_consumers = [_item_ref(s) for s in relevant_seams]
    reader_consumers = [_item_ref(r) for r in relevant_readers]
    total_consumers = len(consumers) + len(seam_consumers) + len(reader_consumers)
    if total_consumers == 0:
        return PillarResult(
            status="FALSIFIED",
            summary="Zero downstream consumers or seams convert the defect into third-party harm (Link 3 fails).",
            evidence_refs=refs,
        )

    return PillarResult(
        status="PASS",
        summary=(
            f"Unprivileged reachability preserved (entrypoints={len(unprivileged_entries) or (1 if (target_slice.is_entrypoint or rust_near_trait_entrypoint or target_slice.visibility.strip().lower() in {'public', 'external'}) else 0)}, "
            f"consumers={total_consumers}, trust_role=none)."
        ),
        evidence_refs=refs,
        details={
            "entrypoints": unprivileged_entries or ([target_slice.symbol] if (target_slice.is_entrypoint or rust_near_trait_entrypoint or target_slice.visibility.strip().lower() in {"public", "external"}) else []),
            "consumers": consumers or seam_consumers or reader_consumers,
        },
    )


def evaluate_recovery_paths(
    claim: ClaimSpec,
    recovery: NormalizedRecovery,
) -> PillarResult:
    refs = [_item_ref(p) for p in recovery.recovery_paths[:5] if _item_ref(p)]
    is_freeze = claim.recovery_claim.claims_permanent_freeze or claim.claim_type == "permanent_freeze"
    if not is_freeze:
        return PillarResult(
            status="NOT_APPLICABLE",
            summary=(
                f"Non-freeze claim; logged {len(recovery.recovery_paths)} recovery path(s) "
                f"({len(recovery.independent_paths)} state-independent)."
            ),
            evidence_refs=refs,
            details={
                "recovery_paths_count": len(recovery.recovery_paths),
                "independent_paths": [_item_text(p) for p in recovery.independent_paths],
            },
        )

    corrupted = {v.lower() for v in (claim.recovery_claim.corrupted_state_vars or claim.target.state_vars)}
    independent_found: list[str] = [
        _item_ref(p) or _item_text(p)
        for p in recovery.independent_paths
        if not _is_test_path_or_symbol(p)
    ]
    for path in recovery.recovery_paths:
        if isinstance(path, dict):
            if _is_test_path_or_symbol(path):
                continue
            if path.get("independent") is True or path.get("independent_of_corrupted_state") is True:
                label = _item_ref(path) or _item_text(path)
                if label not in independent_found:
                    independent_found.append(label)
            elif "depends_on" in path or "depends_on_state" in path or "reads" in path:
                deps = {
                    str(d).lower()
                    for d in (path.get("depends_on") or path.get("depends_on_state") or path.get("reads") or [])
                }
                accessible = path.get("accessible", True) and not bool(path.get("blocked_when_paused", False))
                if accessible and not (deps & corrupted):
                    label = _item_ref(path) or _item_text(path)
                    if label not in independent_found:
                        independent_found.append(label)

    if independent_found:
        file_prefix = claim.target.file_hint.split("/", 1)[0].lower() if "/" in claim.target.file_hint else ""
        contract_tok = claim.target.contract.lower()
        sibling_tok = claim.control.sibling_symbol.lower()

        def _rec_rank(label: str) -> tuple[int, int]:
            low = label.lower()
            if sibling_tok and sibling_tok in low:
                return (0, 0)
            if claim.target.file_hint and claim.target.file_hint.lower() in low:
                return (1, 0)
            if file_prefix and (low.startswith(file_prefix + "/") or f"/{file_prefix}/" in low):
                return (2, 0)
            if contract_tok and contract_tok in low:
                return (3, 0)
            return (4, 0)

        independent_found.sort(key=lambda lbl: _rec_rank(lbl))
        return PillarResult(
            status="FALSIFIED",
            summary=(
                "Freeze claim falsified: state-independent recovery path(s) exist "
                f"({', '.join(independent_found[:4])})."
            ),
            evidence_refs=independent_found[:5],
            details={"independent_paths": independent_found, "corrupted_vars": sorted(corrupted)},
        )

    if "recovery.recovery_paths" in recovery.missing_fields and not recovery.recovery_paths:
        return PillarResult(
            status="INCONCLUSIVE",
            summary="Permanent-freeze claim cannot be resolved: recovery_paths missing from index/fixture.",
            evidence_refs=refs,
        )

    return PillarResult(
        status="PASS",
        summary=(
            f"Zero state-independent recovery paths exist across {len(recovery.recovery_paths)} "
            "enumerated path(s) for corrupted state."
        ),
        evidence_refs=refs,
        details={"corrupted_vars": sorted(corrupted), "blocked_paths": len(recovery.recovery_paths)},
    )


def evaluate_defensive_invariants(
    claim: ClaimSpec,
    stateflow: NormalizedStateflow,
    storage: NormalizedStorage,
    seams: NormalizedSeams,
    smt_result: SmtResult,
    target_slice: NormalizedSlice | None = None,
) -> PillarResult:
    refs: list[str] = []

    if smt_result.available and smt_result.target_sat != "SKIPPED":
        if smt_result.target_sat == "UNSAT":
            return PillarResult(
                status="FALSIFIED",
                summary="Bounded Z3 invariant check is UNSAT (invariant holds across target transition).",
                evidence_refs=refs,
                details={"smt_target_sat": "UNSAT", "smt_control_sat": smt_result.control_sat},
            )
        if smt_result.target_sat == "UNKNOWN" or smt_result.control_sat == "UNKNOWN":
            return PillarResult(
                status="INCONCLUSIVE",
                summary=f"Bounded Z3 invariant check returned UNKNOWN ({smt_result.details}).",
                evidence_refs=refs,
            )
        if smt_result.target_sat == "SAT" and smt_result.control_sat == "SAT":
            return PillarResult(
                status="FALSIFIED",
                summary="Both target and control transitions are SAT for !invariant (no capability delta).",
                evidence_refs=refs,
            )
        if smt_result.target_sat == "SAT":
            return PillarResult(
                status="PASS",
                summary="Bounded Z3 produced symbolic witness violating invariant on target transition.",
                evidence_refs=refs,
                details={"abstract_witness": smt_result.abstract_witness},
            )

    if claim.claim_type == "coupled_writer_skew":
        skews = _detect_target_writer_skew(claim, stateflow)
        if skews:
            return PillarResult(
                status="PASS",
                summary=f"Structural coupled-writer skew confirmed: {skews[0]}.",
                evidence_refs=[_item_ref(w) for w in stateflow.writers[:4]],
                details={"skews": skews},
            )
        if stateflow.writers:
            return PillarResult(
                status="FALSIFIED",
                summary="Structural stateflow shows coupled writers maintain parity.",
                evidence_refs=refs,
            )
        return PillarResult(status="INCONCLUSIVE", summary="No stateflow writers available.", evidence_refs=refs)

    if claim.claim_type == "storage_collision":
        if storage.collisions:
            return PillarResult(
                status="PASS",
                summary=f"Detected {len(storage.collisions)} storage layout collision(s).",
                evidence_refs=[_item_ref(c) for c in storage.collisions[:4]],
                details={"collisions": storage.collisions},
            )
        if storage.slots:
            return PillarResult(
                status="FALSIFIED",
                summary="Storage slots verified collision-free.",
                evidence_refs=refs,
            )
        return PillarResult(status="INCONCLUSIVE", summary="No storage layout data available.", evidence_refs=refs)

    slice_ctx = target_slice or NormalizedSlice(symbol=claim.target.symbol)
    relevant_seams, relevant_mismatches = _filter_relevant_seams(claim, slice_ctx, seams)
    if claim.claim_type == "cross_vm_mismatch":
        if relevant_mismatches:
            return PillarResult(
                status="PASS",
                summary=f"Cross-VM seam invariant flagged {len(relevant_mismatches)} mismatch(es).",
                evidence_refs=[_item_ref(m) for m in relevant_mismatches[:4]],
                details={"mismatches": relevant_mismatches},
            )
        if relevant_seams:
            return PillarResult(
                status="FALSIFIED",
                summary="All cross-VM seams satisfy schema/guard parity.",
                evidence_refs=refs,
            )
        return PillarResult(status="INCONCLUSIVE", summary="No cross-VM seam data available.", evidence_refs=refs)

    matching = _filter_relevant_unguarded_paths(claim, stateflow)
    if matching:
        return PillarResult(
            status="PASS",
            summary=f"Stateflow confirmed {len(matching)} unguarded state mutation path(s).",
            evidence_refs=[_item_ref(p) for p in matching[:4]],
            details={"unguarded_paths": matching},
        )

    if claim.claim_type == "permanent_freeze":
        return PillarResult(
            status="PASS",
            summary="Deferred freeze permanence check to Pillar 4 recovery-path enumeration.",
            evidence_refs=refs,
        )

    slice_resolved = (
        True
        if target_slice is None
        else bool(
            target_slice.file
            or target_slice.definition
            or target_slice.guards
            or target_slice.state_writes
        )
    )
    if slice_resolved and (
        (target_slice is not None and bool(target_slice.guards))
        or stateflow.state_vars
        or stateflow.writers
    ):
        return PillarResult(
            status="FALSIFIED",
            summary="Stateflow invariant sweep found zero unguarded paths or structural violations on target.",
            evidence_refs=refs,
        )
    return PillarResult(
        status="INCONCLUSIVE",
        summary="No SMT model or resolved target stateflow invariant records available.",
        evidence_refs=refs,
    )


def build_verification_report(
    *,
    claim: ClaimSpec,
    mode: str,
    target_slice: NormalizedSlice,
    sibling_slice: NormalizedSlice | None,
    callgraph: NormalizedCallgraph,
    stateflow: NormalizedStateflow,
    storage: NormalizedStorage,
    seams: NormalizedSeams,
    recovery: NormalizedRecovery,
    stats: NormalizedStats,
    smt_result: SmtResult,
) -> VerificationReport:
    p1 = evaluate_semantic_slice(claim, target_slice, callgraph, stateflow, seams, stats)
    p2 = evaluate_negative_control(
        claim, target_slice, sibling_slice, callgraph, stateflow, storage, seams, smt_result
    )
    p3 = evaluate_caller_consumer(claim, target_slice, callgraph, stateflow, seams)
    p4 = evaluate_recovery_paths(claim, recovery)
    p5 = evaluate_defensive_invariants(
        claim, stateflow, storage, seams, smt_result, target_slice=target_slice
    )

    pillars = {
        "semantic_slice": p1,
        "negative_control": p2,
        "caller_consumer": p3,
        "recovery_paths": p4,
        "defensive_invariants": p5,
    }

    falsification_reasons: list[str] = []
    inconclusive_reasons: list[str] = []
    for pname, pres in pillars.items():
        if pres.status == "FALSIFIED":
            falsification_reasons.append(f"[{pname}] {pres.summary}")
        elif pres.status == "INCONCLUSIVE":
            inconclusive_reasons.append(f"[{pname}] {pres.summary}")

    if falsification_reasons:
        verdict = "FALSIFIED"
    elif inconclusive_reasons:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "PASS"

    four_link = FourLinkSummary(
        link1_upstream_entry=(p1.status == "PASS" and claim.links.upstream_guard_preserved),
        link2_unprivileged=(
            p3.status == "PASS"
            and claim.participants.trust_role.strip().lower() in {"", "none", "unprivileged"}
        ),
        link3_consumer=(p3.status == "PASS"),
        link4_delta_vs_control=(p2.status == "PASS"),
    )

    limitations: list[str] = [
        "Static-only defensive verification (sca-eyes-and-gates/SKILL.md:65): live on-chain storage, RPC state, and runtime oracle signatures are not executed."
    ]
    missing_all = sorted(
        set(
            target_slice.missing_fields
            + callgraph.missing_fields
            + stateflow.missing_fields
            + storage.missing_fields
            + seams.missing_fields
            + recovery.missing_fields
            + stats.missing_fields
        )
    )
    if missing_all:
        limitations.append(
            f"Adaptive normalizer noted absent upstream fields: {', '.join(missing_all)}."
        )
    if target_slice.unresolved_edges > 0 or callgraph.unresolved_edges > 0:
        limitations.append(
            f"Unresolved dynamic dispatch edges reported (slice={target_slice.unresolved_edges}, callgraph={callgraph.unresolved_edges})."
        )
    if target_slice.truncated:
        if target_slice.omitted_items > 0:
            limitations.append(
                f"Semantic slice hit budget cap ({target_slice.omitted_items} omitted item(s))."
            )
        else:
            limitations.append("Semantic slice hit line budget and was truncated.")
    if (
        not smt_result.available
        or smt_result.target_sat in {"SKIPPED", "UNKNOWN"}
        or smt_result.control_sat == "UNKNOWN"
    ):
        limitations.append(f"SMT note: {smt_result.details}")

    if verdict == "INCONCLUSIVE":
        confidence = "low"
    elif (
        inconclusive_reasons
        or missing_all
        or (not smt_result.available and claim.abstract_model is not None)
    ):
        confidence = "medium"
    else:
        confidence = "high"

    return VerificationReport(
        claim_id=claim.claim_id,
        title=claim.title,
        claim_type=claim.claim_type,
        mode=mode,
        verdict=verdict,
        confidence=confidence,
        pillars=pillars,
        smt_result=smt_result,
        four_link_summary=four_link,
        falsification_reasons=falsification_reasons,
        limitations=limitations,
    )
