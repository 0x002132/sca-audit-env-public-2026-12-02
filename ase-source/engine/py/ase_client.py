#!/usr/bin/env python3
"""Thin Python 3.14 read-only client for the All-Seeing Eyes (ase) binary and SQLite store."""

from __future__ import annotations

import json
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

DEFAULT_ASE_BIN = "/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase"


class ASEClient:
    """Thin wrapper invoking compiled `bin/ase --json` or querying SQLite in read-only URI mode."""

    def __init__(self, db_path: str | Path, ase_bin: str | Path = DEFAULT_ASE_BIN) -> None:
        self.db_path = str(db_path)
        self.ase_bin = str(ase_bin)

    def _run_cli(self, args: list[str]) -> dict[str, Any]:
        cmd = [self.ase_bin, *args, "--db", self.db_path, "--json"]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"ase failed ({proc.returncode}): {proc.stderr.strip()}")
        return json.loads(proc.stdout)

    def index(
        self,
        roots: list[str] | None = None,
        roots_file: str | None = None,
        workers: int = 0,
        incremental: bool = False,
        include_deps: bool = False,
    ) -> dict[str, Any]:
        args = ["index"]
        if roots:
            args.extend(roots)
        if roots_file:
            args.extend(["--roots-file", roots_file])
        if workers > 0:
            args.extend(["--workers", str(workers)])
        if incremental:
            args.append("--incremental")
        if include_deps:
            args.append("--include-deps")
        return self._run_cli(args)

    def callgraph(
        self, symbol: str, direction: str = "both", depth: int = 5, repo: str = ""
    ) -> dict[str, Any]:
        args = ["query", "callgraph", "--symbol", symbol, "--direction", direction, "--depth", str(depth)]
        if repo:
            args.extend(["--repo", repo])
        return self._run_cli(args)

    def slice(
        self, symbol: str, depth: int = 4, budget_lines: int = 250, repo: str = ""
    ) -> dict[str, Any]:
        args = ["query", "slice", "--symbol", symbol, "--depth", str(depth), "--budget-lines", str(budget_lines)]
        if repo:
            args.extend(["--repo", repo])
        return self._run_cli(args)

    def stateflow(
        self, state: str = "", repo: str = "", unguarded_only: bool = False
    ) -> dict[str, Any]:
        args = ["query", "stateflow"]
        if state:
            args.extend(["--state", state])
        if repo:
            args.extend(["--repo", repo])
        if unguarded_only:
            args.append("--unguarded-only")
        return self._run_cli(args)

    def storage(self, contract: str = "", repo: str = "") -> dict[str, Any]:
        args = ["query", "storage"]
        if contract:
            args.extend(["--contract", contract])
        if repo:
            args.extend(["--repo", repo])
        return self._run_cli(args)

    def seams(self, kind: str = "", repo: str = "", symbol: str = "") -> dict[str, Any]:
        args = ["query", "seams"]
        if kind:
            args.extend(["--kind", kind])
        if repo:
            args.extend(["--repo", repo])
        if symbol:
            args.extend(["--symbol", symbol])
        return self._run_cli(args)

    def recovery(self, symbol: str = "", repo: str = "") -> dict[str, Any]:
        args = ["query", "recovery"]
        if symbol:
            args.extend(["--symbol", symbol])
        if repo:
            args.extend(["--repo", repo])
        return self._run_cli(args)

    def stats(self) -> dict[str, Any]:
        return self._run_cli(["stats"])

    def query_sql_readonly(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        """Direct read-only SQLite query using Python stdlib sqlite3 (never spawns sqlite3 CLI)."""
        uri = f"{Path(self.db_path).resolve().as_uri()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
        conn.row_factory = sqlite3.Row
        try:
            cur = conn.execute(sql, params)
            return [dict(row) for row in cur.fetchall()]
        finally:
            conn.close()
