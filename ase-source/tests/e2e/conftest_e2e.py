#!/usr/bin/env python3
"""Shared test configuration, session fixture DB cache, and E2ETestCase base class."""

from __future__ import annotations

import json
import os
import unittest
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional, Sequence

from e2e_lib import (
    DEFAULT_ASE_BIN,
    DEFAULT_DEFENSIVE_DIR,
    DEFAULT_REPO_ROOT,
    FIXTURES_DIR,
    MANIFESTS_DIR,
    AseRunner,
    CommandResult,
    DefensiveRunner,
    assert_index_summary_schema,
    load_ground_truth,
    make_temp_dir,
    safe_rmtree,
)


@dataclass
class E2EConfig:
    ase_bin: Path = field(
        default_factory=lambda: Path(os.environ.get("ASE_BIN", str(DEFAULT_ASE_BIN)))
    )
    defensive_dir: Path = field(
        default_factory=lambda: Path(
            os.environ.get("ASE_DEFENSIVE_DIR", str(DEFAULT_DEFENSIVE_DIR))
        )
    )
    repo_root: Path = DEFAULT_REPO_ROOT
    fixtures_dir: Path = FIXTURES_DIR
    manifests_dir: Path = MANIFESTS_DIR
    mode: str = field(default_factory=lambda: os.environ.get("ASE_E2E_MODE", "live"))
    output_json: Optional[Path] = None
    _session_tmp: Optional[Path] = field(default=None, init=False, repr=False)
    _db_cache: dict[str, tuple[Path, CommandResult]] = field(
        default_factory=dict, init=False, repr=False
    )
    tier4_metrics: list[dict[str, Any]] = field(default_factory=list, init=False)
    followup_metrics: dict[str, Any] = field(default_factory=dict, init=False)

    def ensure_session_tmp(self) -> Path:
        if self._session_tmp is None or not self._session_tmp.exists():
            self._session_tmp = make_temp_dir("ase_e2e_session_")
        return self._session_tmp

    def get_indexed_db(
        self,
        cache_key: str,
        roots: Sequence[Path | str],
        workers: Optional[int] = None,
    ) -> tuple[Path, CommandResult]:
        if cache_key in self._db_cache:
            db_path, res = self._db_cache[cache_key]
            if db_path.exists():
                return db_path, res
        tmp_dir = self.ensure_session_tmp()
        db_path = tmp_dir / f"{cache_key}.sqlite"
        runner = AseRunner(self.ase_bin)
        res = runner.index(roots=roots, db_path=db_path, workers=workers)
        assert_index_summary_schema(res.data)
        self._db_cache[cache_key] = (db_path, res)
        return db_path, res

    def cleanup(self) -> None:
        self._db_cache.clear()
        if self._session_tmp is not None:
            safe_rmtree(self._session_tmp)
            self._session_tmp = None


_ACTIVE_CONFIG: Optional[E2EConfig] = None


def get_config() -> E2EConfig:
    global _ACTIVE_CONFIG
    if _ACTIVE_CONFIG is None:
        _ACTIVE_CONFIG = E2EConfig()
    return _ACTIVE_CONFIG


def set_config(cfg: E2EConfig) -> None:
    global _ACTIVE_CONFIG
    _ACTIVE_CONFIG = cfg


class E2ETestCase(unittest.TestCase):
    """Base TestCase providing isolated temp dirs, runners, and ground-truth oracle."""

    cfg: E2EConfig
    ase: AseRunner
    defensive: DefensiveRunner
    gt: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.cfg = get_config()
        cls.ase = AseRunner(cls.cfg.ase_bin)
        cls.defensive = DefensiveRunner(cls.cfg.defensive_dir)
        cls.gt = load_ground_truth()

    def make_isolated_dir(self, prefix: str = "ase_case_") -> Path:
        d = make_temp_dir(prefix)
        self.addCleanup(safe_rmtree, d)
        return d

    def write_claim_spec(self, claim_obj: dict[str, Any], name: str = "claim.json") -> Path:
        d = self.make_isolated_dir("ase_claim_")
        p = d / name
        p.write_text(json.dumps(claim_obj, indent=2), encoding="utf-8")
        return p

    def fixture_path(self, rel: str) -> Path:
        return self.cfg.fixtures_dir / rel
