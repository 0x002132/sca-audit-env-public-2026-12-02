"""Adaptive client for `bin/ase --json` subprocess calls and offline JSON fixtures."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from defensive.safety import validate_ase_command, validate_no_target_read_path

DEFAULT_ASE_BIN = "/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase"


class AseClientError(RuntimeError):
    """Raised when bin/ase execution or fixture loading fails."""


def _unwrap_payload(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {}
    for wrapper_key in ("data", "result", "payload"):
        inner = raw.get(wrapper_key)
        if isinstance(inner, dict) and len(raw) <= 3:
            return inner
    return raw


def _pick(data: dict[str, Any], keys: tuple[str, ...], default: Any, missing: list[str], label: str) -> Any:
    for key in keys:
        if key in data and data[key] is not None:
            return data[key]
    missing.append(label)
    return default


def _as_list(val: Any) -> list[Any]:
    if val is None:
        return []
    if isinstance(val, list):
        return val
    return [val]


def _as_int(val: Any, default: int = 0) -> int:
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def _as_bool(val: Any, default: bool = False) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val)
    if isinstance(val, str):
        return val.strip().lower() in {"1", "true", "yes"}
    return default


@dataclass
class NormalizedSlice:
    symbol: str
    file: str = ""
    line: int = 0
    end_line: int = 0
    language: str = ""
    visibility: str = ""
    definition: str = ""
    signature: str = ""
    decorators: list[str] = field(default_factory=list)
    is_entrypoint: bool = False
    is_unprivileged_callable: bool | None = None
    parent_name: str = ""
    repo: str = ""
    callers: list[Any] = field(default_factory=list)
    callees: list[Any] = field(default_factory=list)
    state_reads: list[Any] = field(default_factory=list)
    state_writes: list[Any] = field(default_factory=list)
    guards: list[Any] = field(default_factory=list)
    value_flows: list[Any] = field(default_factory=list)
    recovery_paths: list[Any] = field(default_factory=list)
    seams: list[Any] = field(default_factory=list)
    storage_context: list[Any] = field(default_factory=list)
    unresolved_edges: int = 0
    lines_used: int = 0
    omitted_items: int = 0
    truncated: bool = False
    missing_fields: list[str] = field(default_factory=list)

    @classmethod
    def from_raw(cls, raw: dict[str, Any], default_symbol: str = "") -> NormalizedSlice:
        d = _unwrap_payload(raw)
        missing: list[str] = []

        # M1 `bin/ase query slice --json` returns `definition` as a SymbolRecord dict (or None)
        # and `source_excerpt` as the source code string; offline fixtures return flat fields.
        raw_def = d.get("definition")
        if isinstance(raw_def, dict):
            sym = str(raw_def.get("fqn") or raw_def.get("name") or default_symbol)
            file_path = str(raw_def.get("rel_path") or raw_def.get("abs_path") or "")
            line = _as_int(raw_def.get("start_line"), 0)
            end_line = _as_int(raw_def.get("end_line"), line)
            language = str(raw_def.get("language", ""))
            visibility = str(raw_def.get("visibility", ""))
            decorators = [str(x) for x in _as_list(raw_def.get("decorators")) if x is not None]
            is_entrypoint = _as_bool(raw_def.get("is_entrypoint"), False)
            raw_unpriv = raw_def.get("is_unprivileged_callable")
            is_unprivileged_callable = _as_bool(raw_unpriv) if raw_unpriv is not None else None
            parent_name = str(raw_def.get("parent_name", ""))
            repo = str(raw_def.get("repo", ""))
            signature = str(raw_def.get("signature", ""))
            definition = str(d.get("source_excerpt") or raw_def.get("signature") or "")
        elif "definition" in d and raw_def is None:
            # Symbol not found in M1 index
            sym = default_symbol
            file_path = ""
            line = 0
            end_line = 0
            language = ""
            visibility = ""
            decorators = []
            is_entrypoint = False
            is_unprivileged_callable = None
            parent_name = ""
            repo = ""
            signature = ""
            definition = str(d.get("source_excerpt") or "")
        else:
            sym = str(_pick(d, ("symbol", "name", "id"), default_symbol, missing, "slice.symbol"))
            file_path = str(_pick(d, ("file", "file_path", "path", "rel_path"), "", missing, "slice.file"))
            line = _as_int(_pick(d, ("line", "start_line", "line_start"), 0, missing, "slice.line"))
            end_line = _as_int(d.get("end_line", d.get("line_end", line)), line)
            language = str(d.get("language", d.get("lang", "")))
            visibility = str(d.get("visibility", d.get("vis", "")))
            decorators = [str(x) for x in _as_list(d.get("decorators")) if x is not None]
            is_entrypoint = _as_bool(d.get("is_entrypoint"), visibility in {"public", "external"})
            raw_unpriv = d.get("is_unprivileged_callable")
            is_unprivileged_callable = _as_bool(raw_unpriv) if raw_unpriv is not None else None
            parent_name = str(d.get("parent_name", ""))
            repo = str(d.get("repo", ""))
            signature = str(d.get("signature", ""))
            definition = str(
                _pick(d, ("definition", "source_excerpt", "snippet", "code", "source"), "", missing, "slice.definition")
            )

        callers = _as_list(_pick(d, ("callers", "in_edges", "incoming"), [], missing, "slice.callers"))
        callees = _as_list(_pick(d, ("callees", "out_edges", "outgoing"), [], missing, "slice.callees"))

        if "state_flows" in d:
            sf_list = _as_list(d.get("state_flows"))
            state_reads = [
                sf for sf in sf_list if isinstance(sf, dict) and str(sf.get("op_kind", "")).lower() == "read"
            ]
            state_writes = [
                sf for sf in sf_list if isinstance(sf, dict) and str(sf.get("op_kind", "")).lower() != "read"
            ]
            value_flows = [
                sf
                for sf in sf_list
                if isinstance(sf, dict)
                and (
                    sf.get("value_source")
                    or sf.get("value_sink")
                    or str(sf.get("op_kind", "")).lower().startswith("transfer_")
                    or str(sf.get("op_kind", "")).lower() in {"mint", "burn", "lock", "unlock"}
                )
            ]
        else:
            state_reads = _as_list(
                _pick(d, ("state_reads", "reads", "read_vars"), [], missing, "slice.state_reads")
            )
            state_writes = _as_list(
                _pick(d, ("state_writes", "writes", "written_vars"), [], missing, "slice.state_writes")
            )
            value_flows = _as_list(d.get("value_flows", d.get("flows", [])))

        guards = _as_list(
            _pick(d, ("guards", "modifiers", "checks", "requires"), [], missing, "slice.guards")
        )
        recovery_paths = _as_list(d.get("recovery_paths", d.get("recovery", [])))
        seams = _as_list(d.get("seams", d.get("cross_vm_seams", [])))
        storage_context = _as_list(d.get("storage_context", []))
        unresolved_raw = d.get("unresolved_edges", d.get("unresolved", 0))
        unresolved_edges = len(unresolved_raw) if isinstance(unresolved_raw, list) else _as_int(unresolved_raw)
        lines_used = _as_int(d.get("lines_used", d.get("budget_used", 0)))
        omitted_items = _as_int(d.get("omitted_items", 0))
        truncated = _as_bool(d.get("truncated", False)) or omitted_items > 0
        return cls(
            symbol=sym,
            file=file_path,
            line=line,
            end_line=end_line,
            language=language,
            visibility=visibility,
            definition=definition,
            signature=signature,
            decorators=decorators,
            is_entrypoint=is_entrypoint,
            is_unprivileged_callable=is_unprivileged_callable,
            parent_name=parent_name,
            repo=repo,
            callers=callers,
            callees=callees,
            state_reads=state_reads,
            state_writes=state_writes,
            guards=guards,
            value_flows=value_flows,
            recovery_paths=recovery_paths,
            seams=seams,
            storage_context=storage_context,
            unresolved_edges=unresolved_edges,
            lines_used=lines_used,
            omitted_items=omitted_items,
            truncated=truncated,
            missing_fields=missing,
        )


@dataclass
class NormalizedCallgraph:
    symbol: str
    root_symbols: list[Any] = field(default_factory=list)
    entrypoints: list[Any] = field(default_factory=list)
    callers: list[Any] = field(default_factory=list)
    callees: list[Any] = field(default_factory=list)
    nodes: list[Any] = field(default_factory=list)
    edges: list[Any] = field(default_factory=list)
    unprivileged_reachable: bool | None = None
    unresolved_edges: int = 0
    missing_fields: list[str] = field(default_factory=list)

    @classmethod
    def from_raw(cls, raw: dict[str, Any], default_symbol: str = "") -> NormalizedCallgraph:
        d = _unwrap_payload(raw)
        missing: list[str] = []
        root_symbols = _as_list(d.get("root_symbols", []))
        if "root_symbols" in d:
            if root_symbols and isinstance(root_symbols[0], dict):
                sym = str(root_symbols[0].get("fqn") or root_symbols[0].get("name") or default_symbol)
            else:
                sym = default_symbol
        else:
            sym = str(_pick(d, ("symbol", "root", "name"), default_symbol, missing, "callgraph.symbol"))
        entrypoints = _as_list(
            _pick(d, ("entrypoints", "public_entrypoints", "roots"), [], missing, "callgraph.entrypoints")
        )
        callers = _as_list(_pick(d, ("callers", "reverse_callers", "in_nodes"), [], missing, "callgraph.callers"))
        callees = _as_list(_pick(d, ("callees", "forward_callees", "out_nodes"), [], missing, "callgraph.callees"))
        nodes = _as_list(d.get("nodes", []))
        if not nodes and (root_symbols or callers or callees):
            nodes = root_symbols + callers + callees
        edges = _as_list(d.get("edges", []))
        unpriv = d.get("unprivileged_reachable")
        unprivileged_reachable = bool(unpriv) if isinstance(unpriv, bool) else None
        unresolved_raw = d.get("unresolved_edges", d.get("unresolved", 0))
        unresolved_edges = len(unresolved_raw) if isinstance(unresolved_raw, list) else _as_int(unresolved_raw)
        return cls(
            symbol=sym,
            root_symbols=root_symbols,
            entrypoints=entrypoints,
            callers=callers,
            callees=callees,
            nodes=nodes,
            edges=edges,
            unprivileged_reachable=unprivileged_reachable,
            unresolved_edges=unresolved_edges,
            missing_fields=missing,
        )


@dataclass
class NormalizedStateflow:
    state_vars: list[Any] = field(default_factory=list)
    writers: list[Any] = field(default_factory=list)
    coupled_writers: list[Any] = field(default_factory=list)
    removers: list[Any] = field(default_factory=list)
    pausers: list[Any] = field(default_factory=list)
    upgraders: list[Any] = field(default_factory=list)
    transitions: list[Any] = field(default_factory=list)
    value_flows: list[Any] = field(default_factory=list)
    unguarded_paths: list[Any] = field(default_factory=list)
    readers: list[Any] = field(default_factory=list)
    missing_fields: list[str] = field(default_factory=list)

    @classmethod
    def from_raw(cls, raw: dict[str, Any]) -> NormalizedStateflow:
        d = _unwrap_payload(raw)
        missing: list[str] = []
        state_vars = _as_list(
            _pick(d, ("state_vars", "variables", "states"), [], missing, "stateflow.state_vars")
        )
        coupled_writers = _as_list(d.get("coupled_writers", []))
        transitions = _as_list(
            _pick(d, ("transitions", "state_transitions", "edges"), [], missing, "stateflow.transitions")
        )
        value_flows = _as_list(d.get("value_flows", d.get("flows", [])))

        if "writers" in d or "mutators" in d or "adders" in d:
            writers = _as_list(_pick(d, ("writers", "mutators", "adders"), [], missing, "stateflow.writers"))
        elif "coupled_writers" in d or "transitions" in d:
            writers = [tr for tr in transitions if isinstance(tr, dict) and str(tr.get("op_kind", "")).lower() != "read"]
        else:
            writers = _as_list(_pick(d, ("writers", "mutators", "adders"), [], missing, "stateflow.writers"))

        if "unguarded_paths" in d or "unguarded" in d or "unguarded_writers" in d:
            unguarded_paths = _as_list(
                _pick(d, ("unguarded_paths", "unguarded", "unguarded_writers"), [], missing, "stateflow.unguarded_paths")
            )
        else:
            unguarded_paths = _as_list(
                _pick(d, ("unguarded_paths", "unguarded"), [], missing, "stateflow.unguarded_paths")
            )

        removers = _as_list(d.get("removers", d.get("clearers", [])))
        pausers = _as_list(d.get("pausers", d.get("locks", [])))
        if not pausers and transitions:
            pausers = [
                tr
                for tr in transitions
                if isinstance(tr, dict) and str(tr.get("op_kind", "")).lower() in {"pause", "unpause"}
            ]
        upgraders = _as_list(d.get("upgraders", []))
        if not upgraders and transitions:
            upgraders = [
                tr
                for tr in transitions
                if isinstance(tr, dict) and str(tr.get("op_kind", "")).lower() == "upgrade"
            ]
        readers = _as_list(d.get("readers", d.get("consumers", [])))
        if not readers and transitions:
            readers = [
                tr
                for tr in transitions
                if isinstance(tr, dict) and str(tr.get("op_kind", "")).lower() == "read"
            ]
        return cls(
            state_vars=state_vars,
            writers=writers,
            coupled_writers=coupled_writers,
            removers=removers,
            pausers=pausers,
            upgraders=upgraders,
            transitions=transitions,
            value_flows=value_flows,
            unguarded_paths=unguarded_paths,
            readers=readers,
            missing_fields=missing,
        )


@dataclass
class NormalizedStorage:
    contracts: list[Any] = field(default_factory=list)
    slots: list[Any] = field(default_factory=list)
    collisions: list[Any] = field(default_factory=list)
    missing_fields: list[str] = field(default_factory=list)

    @classmethod
    def from_raw(cls, raw: dict[str, Any]) -> NormalizedStorage:
        d = _unwrap_payload(raw)
        missing: list[str] = []
        contracts = _as_list(d.get("contracts", d.get("layouts", [])))
        if "layouts" in d and "slots" not in d:
            slots: list[Any] = []
            collisions: list[Any] = []
            for grp in _as_list(d.get("layouts")):
                if not isinstance(grp, dict):
                    continue
                c_name = str(grp.get("contract") or grp.get("contract_name") or "default")
                c_sym_id = grp.get("contract_symbol_id")
                repo_hint = str(grp.get("repo") or "")
                lang = str(grp.get("language", ""))
                vm = str(grp.get("vm_family", ""))
                rel_hint = str(grp.get("rel_path") or "")
                file_only = str(grp.get("file") or "")
                file_hint = file_only or rel_hint
                for col in _as_list(grp.get("collisions")):
                    if isinstance(col, dict):
                        col_copy = dict(col)
                        col_copy.setdefault("contract", c_name)
                        if c_sym_id is not None and c_sym_id != "":
                            col_copy.setdefault("contract_symbol_id", c_sym_id)
                        if repo_hint:
                            col_copy.setdefault("repo", repo_hint)
                        if lang:
                            col_copy.setdefault("language", lang)
                        if file_hint and not (col_copy.get("file") or col_copy.get("rel_path")):
                            col_copy["file"] = file_only or file_hint
                            col_copy["rel_path"] = rel_hint or file_hint
                        collisions.append(col_copy)
                    elif col:
                        col_entry: dict[str, Any] = {"contract": c_name, "language": lang, "message": str(col)}
                        if c_sym_id is not None and c_sym_id != "":
                            col_entry["contract_symbol_id"] = c_sym_id
                        if repo_hint:
                            col_entry["repo"] = repo_hint
                        if file_hint:
                            col_entry["file"] = file_only or file_hint
                            col_entry["rel_path"] = rel_hint or file_hint
                        collisions.append(col_entry)
                for s in _as_list(grp.get("slots")):
                    if isinstance(s, dict):
                        enriched = dict(s)
                        enriched.setdefault("contract", c_name)
                        if c_sym_id is not None and c_sym_id != "":
                            enriched.setdefault("contract_symbol_id", c_sym_id)
                        if repo_hint:
                            enriched.setdefault("repo", repo_hint)
                        enriched.setdefault("language", lang)
                        enriched.setdefault("vm_family", vm)
                        if file_hint:
                            enriched.setdefault("rel_path", rel_hint or file_hint)
                            enriched.setdefault("file", file_only or file_hint)
                        slots.append(enriched)
        else:
            slots = _as_list(_pick(d, ("slots", "fields", "variables", "schemas"), [], missing, "storage.slots"))
            collisions = _as_list(
                _pick(d, ("collisions", "overlaps", "conflicts"), [], missing, "storage.collisions")
            )
        return cls(
            contracts=contracts,
            slots=slots,
            collisions=collisions,
            missing_fields=missing,
        )


@dataclass
class NormalizedSeams:
    seams: list[Any] = field(default_factory=list)
    mismatches: list[Any] = field(default_factory=list)
    missing_fields: list[str] = field(default_factory=list)

    @classmethod
    def from_raw(cls, raw: dict[str, Any]) -> NormalizedSeams:
        d = _unwrap_payload(raw)
        missing: list[str] = []
        seams = _as_list(_pick(d, ("seams", "links", "cross_vm_seams"), [], missing, "seams.seams"))
        mismatches = _as_list(d.get("mismatches", d.get("divergences", d.get("warnings", []))))
        return cls(seams=seams, mismatches=mismatches, missing_fields=missing)


@dataclass
class NormalizedRecovery:
    symbol: str = ""
    recovery_paths: list[Any] = field(default_factory=list)
    dependencies: list[Any] = field(default_factory=list)
    independent_paths: list[Any] = field(default_factory=list)
    missing_fields: list[str] = field(default_factory=list)

    @classmethod
    def from_raw(cls, raw: dict[str, Any], default_symbol: str = "") -> NormalizedRecovery:
        d = _unwrap_payload(raw)
        missing: list[str] = []
        sym = str(d.get("symbol", default_symbol))
        recovery_paths = _as_list(
            _pick(d, ("recovery_paths", "paths", "escape_hatches"), [], missing, "recovery.recovery_paths")
        )
        dependencies = _as_list(d.get("dependencies", d.get("depends_on", [])))
        independent_paths = _as_list(d.get("independent_paths", d.get("independent", [])))
        if not independent_paths and recovery_paths:
            for entry in recovery_paths:
                if isinstance(entry, dict) and (
                    entry.get("independent") is True or entry.get("independent_of_corrupted_state") is True
                ):
                    independent_paths.append(entry)
        return cls(
            symbol=sym,
            recovery_paths=recovery_paths,
            dependencies=dependencies,
            independent_paths=independent_paths,
            missing_fields=missing,
        )


@dataclass
class NormalizedStats:
    files_indexed: int = 0
    total_lines: int = 0
    languages: dict[str, Any] = field(default_factory=dict)
    symbols: int = 0
    edges: int = 0
    seams: int = 0
    missing_fields: list[str] = field(default_factory=list)

    @classmethod
    def from_raw(cls, raw: dict[str, Any]) -> NormalizedStats:
        d = _unwrap_payload(raw)
        missing: list[str] = []
        files_indexed = _as_int(
            _pick(d, ("files_indexed", "files_count", "files", "file_count"), 0, missing, "stats.files_indexed")
        )
        total_lines = _as_int(d.get("total_lines", d.get("total_loc", d.get("lines", 0))))
        langs = d.get("languages", {})
        if not isinstance(langs, dict):
            langs = {}
        symbols = _as_int(d.get("symbols", d.get("symbols_count", d.get("symbol_count", 0))))
        edges = _as_int(d.get("edges", d.get("edges_count", d.get("edge_count", 0))))
        seams = _as_int(d.get("seams", d.get("seams_count", d.get("seam_count", 0))))
        return cls(
            files_indexed=files_indexed,
            total_lines=total_lines,
            languages=langs,
            symbols=symbols,
            edges=edges,
            seams=seams,
            missing_fields=missing,
        )


class AseClient:
    """Client abstracting live `bin/ase --json` subprocess calls and offline fixtures."""

    def __init__(
        self,
        *,
        db_path: str | Path | None = None,
        fixture_path: str | Path | None = None,
        ase_bin: str | Path = DEFAULT_ASE_BIN,
        timeout_s: int = 30,
    ) -> None:
        if bool(db_path) == bool(fixture_path):
            raise AseClientError("Exactly one of db_path or fixture_path must be provided")
        self.timeout_s = timeout_s
        if fixture_path is not None:
            resolved = validate_no_target_read_path(fixture_path)
            if not resolved.exists():
                raise AseClientError(f"Fixture path does not exist: {resolved}")
            self.mode = "offline_fixture"
            self.fixture_path = resolved
            self.db_path = None
            self.ase_bin = None
            self._fixture_data = self._load_fixture(resolved)
        else:
            assert db_path is not None
            resolved_db = validate_no_target_read_path(db_path)
            if not resolved_db.exists():
                raise AseClientError(f"ASE SQLite DB does not exist: {resolved_db}")
            validate_ase_command([str(ase_bin)])
            resolved_bin = Path(ase_bin).expanduser().resolve()
            validate_ase_command([str(resolved_bin)])
            if not resolved_bin.exists():
                raise AseClientError(f"bin/ase executable does not exist: {resolved_bin}")
            self.mode = "live_db"
            self.db_path = resolved_db
            self.ase_bin = resolved_bin
            self.fixture_path = None
            self._fixture_data = {}

    @staticmethod
    def _load_fixture(path: Path) -> dict[str, Any]:
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise AseClientError(f"Invalid JSON in fixture {path}: {exc}") from exc
            if not isinstance(data, dict):
                raise AseClientError(f"Fixture {path} must be a JSON object")
            return data
        if path.is_dir():
            bundle: dict[str, Any] = {}
            for name in ("stats", "slice", "callgraph", "stateflow", "storage", "seams", "recovery"):
                sub_file = path / f"{name}.json"
                if sub_file.exists():
                    try:
                        bundle[name] = json.loads(sub_file.read_text(encoding="utf-8"))
                    except json.JSONDecodeError as exc:
                        raise AseClientError(f"Invalid JSON in {sub_file}: {exc}") from exc
            return bundle
        raise AseClientError(f"Unsupported fixture path type: {path}")

    def _run_ase(self, args: list[str]) -> dict[str, Any]:
        assert self.ase_bin is not None and self.db_path is not None
        cmd = validate_ase_command([str(self.ase_bin), *args])
        try:
            proc = subprocess.run(
                cmd,
                shell=False,
                check=False,
                capture_output=True,
                text=True,
                timeout=self.timeout_s,
            )
        except OSError as exc:
            raise AseClientError(f"Failed executing {self.ase_bin}: {exc}") from exc
        except subprocess.TimeoutExpired as exc:
            raise AseClientError(f"Timed out running {' '.join(cmd)}") from exc
        if proc.returncode != 0:
            stderr = (proc.stderr or "").strip()
            raise AseClientError(
                f"bin/ase exited with code {proc.returncode}: {stderr or proc.stdout.strip()}"
            )
        try:
            parsed = json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            raise AseClientError(f"bin/ase returned non-JSON output for {' '.join(args)}: {exc}") from exc
        if not isinstance(parsed, dict):
            return {"data": parsed}
        return parsed

    @staticmethod
    def _fixture_key_candidates(item_key: str) -> list[str]:
        candidates = [item_key]
        if "::" in item_key:
            parts = item_key.split("::")
            # Strip leading `<repo>::` when fixture keys omit repo prefix
            if len(parts) >= 3:
                no_repo = "::".join(parts[1:])
                candidates.append(no_repo)
                candidates.append(".".join(parts[1:]))
            elif len(parts) == 2:
                candidates.append(parts[1])
                candidates.append(".".join(parts))
            candidates.append(parts[-1])
        return candidates

    def _lookup_fixture(self, primary_key: str, map_keys: tuple[str, ...], item_key: str = "") -> dict[str, Any]:
        if item_key:
            cands = self._fixture_key_candidates(item_key)
            for mk in map_keys:
                mapped = self._fixture_data.get(mk)
                if isinstance(mapped, dict):
                    for cand in cands:
                        if cand in mapped and isinstance(mapped[cand], dict):
                            return mapped[cand]
        raw = self._fixture_data.get(primary_key, {})
        if isinstance(raw, dict):
            return raw
        return {}

    def stats(self) -> NormalizedStats:
        if self.mode == "offline_fixture":
            return NormalizedStats.from_raw(self._lookup_fixture("stats", ()))
        return NormalizedStats.from_raw(self._run_ase(["stats", "--db", str(self.db_path), "--json"]))

    def query_slice(
        self, symbol: str, *, depth: int = 5, budget_lines: int = 120, repo: str = ""
    ) -> NormalizedSlice:
        if self.mode == "offline_fixture":
            raw = self._lookup_fixture("slice", ("slices", "slice_by_symbol"), symbol)
            return NormalizedSlice.from_raw(raw, default_symbol=symbol)
        cmd = [
            "query",
            "slice",
            "--db",
            str(self.db_path),
            "--symbol",
            symbol,
            "--depth",
            str(depth),
            "--budget-lines",
            str(budget_lines),
        ]
        if repo:
            cmd.extend(["--repo", repo])
        cmd.append("--json")
        return NormalizedSlice.from_raw(self._run_ase(cmd), default_symbol=symbol)

    def query_callgraph(
        self, symbol: str, *, direction: str = "both", depth: int = 5, repo: str = ""
    ) -> NormalizedCallgraph:
        if self.mode == "offline_fixture":
            raw = self._lookup_fixture("callgraph", ("callgraphs", "callgraph_by_symbol"), symbol)
            return NormalizedCallgraph.from_raw(raw, default_symbol=symbol)
        cmd = [
            "query",
            "callgraph",
            "--db",
            str(self.db_path),
            "--symbol",
            symbol,
            "--direction",
            direction,
            "--depth",
            str(depth),
        ]
        if repo:
            cmd.extend(["--repo", repo])
        cmd.append("--json")
        return NormalizedCallgraph.from_raw(self._run_ase(cmd), default_symbol=symbol)

    def query_stateflow(self, *, state: str = "", repo: str = "") -> NormalizedStateflow:
        if self.mode == "offline_fixture":
            raw = self._lookup_fixture("stateflow", ("stateflows", "stateflow_by_state"), state)
            return NormalizedStateflow.from_raw(raw)
        cmd = ["query", "stateflow", "--db", str(self.db_path)]
        if state:
            cmd.extend(["--state", state])
        if repo:
            cmd.extend(["--repo", repo])
        cmd.append("--json")
        return NormalizedStateflow.from_raw(self._run_ase(cmd))

    def query_storage(self, *, contract: str = "", repo: str = "") -> NormalizedStorage:
        if self.mode == "offline_fixture":
            raw = self._lookup_fixture("storage", ("storages", "storage_by_contract"), contract)
            return NormalizedStorage.from_raw(raw)
        cmd = ["query", "storage", "--db", str(self.db_path)]
        if contract:
            cmd.extend(["--contract", contract])
        if repo:
            cmd.extend(["--repo", repo])
        cmd.append("--json")
        return NormalizedStorage.from_raw(self._run_ase(cmd))

    def query_seams(self, *, kind: str = "", repo: str = "", symbol: str = "") -> NormalizedSeams:
        if self.mode == "offline_fixture":
            return NormalizedSeams.from_raw(self._lookup_fixture("seams", ()))
        cmd = ["query", "seams", "--db", str(self.db_path)]
        if kind:
            cmd.extend(["--kind", kind])
        if repo:
            cmd.extend(["--repo", repo])
        if symbol:
            cmd.extend(["--symbol", symbol])
        cmd.append("--json")
        return NormalizedSeams.from_raw(self._run_ase(cmd))

    def query_recovery(self, *, symbol: str = "", repo: str = "") -> NormalizedRecovery:
        if self.mode == "offline_fixture":
            raw = self._lookup_fixture("recovery", ("recoveries", "recovery_by_symbol"), symbol)
            return NormalizedRecovery.from_raw(raw, default_symbol=symbol)
        cmd = ["query", "recovery", "--db", str(self.db_path)]
        if symbol:
            cmd.extend(["--symbol", symbol])
        if repo:
            cmd.extend(["--repo", repo])
        cmd.append("--json")
        return NormalizedRecovery.from_raw(self._run_ase(cmd), default_symbol=symbol)
