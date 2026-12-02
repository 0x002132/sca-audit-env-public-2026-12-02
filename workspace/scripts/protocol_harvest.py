#!/usr/bin/env python3
"""Harvest public protocol data from the internet into bounded evidence documents.

The harvester is the data side of the environment contract: it fetches only
public, read-only APIs, normalizes each payload into a small document with
provenance, and writes resumable shards with hashes. It never loads the corpus
into a model context, never trains anything, and never audits a target.

Document layout (one JSON object per line)::

    doc_id       stable, derived from the source record (source:class:key)
    source       defillama | sourcify | github-audits
    source_class protocol | protocol_chain | pool | pool_series | pool_history
                 incident | chain | stablecoin | fee_protocol | contract_source
                 audit_report
    source_url   exact public URL the record came from
    trust        public-api | public-dataset | public-repo
    provenance   endpoint, fetched_at, payload sha256, http status, parent id
    title        short human label
    text         bounded document text (truncation is declared, never silent)
    sha256       sha256 of text
    tokens       ceil(len(text) / 4), an estimate, not a tokenizer count
    meta         source-specific structured fields

Resumability
------------
Each stage writes ``<state>/shards/<source>/<stage>/shard-NNNNNN.jsonl`` in
batches. On start the stage reads every existing shard and skips documents whose
``doc_id`` is already present, so an interrupted run continues without
duplicating records. ``--check`` rehashes the shards and refuses a manifest that
does not describe them.

    python3 scripts/protocol_harvest.py --source defillama --stage core
    python3 scripts/protocol_harvest.py --source defillama --stage series --limit 500
    python3 scripts/protocol_harvest.py --check
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
STATE = PROJECT / ".state" / "protocol-corpus"
SHARDS = STATE / "shards"
CACHE = STATE / "raw"
ERROR_LOG = STATE / "errors.jsonl"
MANIFEST_OUT = STATE / "manifest.json"
COMMITTED = PROJECT / "bench" / "protocol-corpus"

SCHEMA_DOC = "env-protocol-doc/1"
SCHEMA_MANIFEST = "env-protocol-corpus/1"
USER_AGENT = (
    "smart-contract-audit-environment/1.0 "
    "(+https://github.com/; public read-only protocol research; env-first audit environment)"
)
BATCH = 500
MAX_CHARS = 4000


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def canonical_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def write_json_atomic(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def slugify(value: str, limit: int = 80) -> str:
    text = re.sub(r"[^a-zA-Z0-9._-]+", "-", str(value or "").strip()).strip("-").lower()
    return (text or "unknown")[:limit]


def money(value) -> str:
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return "unknown"
    if not math.isfinite(amount):
        return "unknown"
    if abs(amount) >= 1e9:
        return f"${amount / 1e9:,.2f}B"
    if abs(amount) >= 1e6:
        return f"${amount / 1e6:,.2f}M"
    if abs(amount) >= 1e3:
        return f"${amount / 1e3:,.1f}K"
    return f"${amount:,.2f}"


def percent_change(now, before) -> str:
    try:
        now_value, before_value = float(now), float(before)
    except (TypeError, ValueError):
        return "unknown"
    if before_value == 0:
        return "unknown"
    return f"{(now_value - before_value) / before_value * 100:+.1f}%"


def iso_date(timestamp) -> str:
    try:
        return datetime.fromtimestamp(int(timestamp), tz=timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OSError):
        return "unknown"


def normalize_text(text: str) -> str:
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def est_tokens(text: str) -> int:
    return max(1, math.ceil(len(text) / 4))


# --------------------------------------------------------------------------- #
# fetch layer
# --------------------------------------------------------------------------- #


class Fetcher:
    """Public read-only HTTP client with a content cache and bounded retries."""

    def __init__(self, cache_dir: Path = CACHE, timeout: int = 90, retries: int = 3,
                 backoff: float = 1.5, use_cache: bool = True):
        self.cache_dir = cache_dir
        self.timeout = timeout
        self.retries = retries
        self.backoff = backoff
        self.use_cache = use_cache
        self.requests = 0
        self.cache_hits = 0
        self.errors: list[dict] = []

    def _cache_path(self, url: str) -> Path:
        return self.cache_dir / f"{sha256_bytes(url.encode('utf-8'))[:32]}.json.gz"

    def get(self, url: str) -> tuple[bytes, dict]:
        cache_path = self._cache_path(url)
        if self.use_cache and cache_path.exists():
            with gzip.open(cache_path, "rt", encoding="utf-8") as handle:
                record = json.load(handle)
            if record.get("url") == url:
                self.cache_hits += 1
                return record["body"].encode("utf-8"), {
                    "url": url,
                    "http_status": record.get("http_status", 200),
                    "payload_sha256": record["payload_sha256"],
                    "fetched_at": record.get("fetched_at"),
                    "cached": True,
                }
        last_error = None
        for attempt in range(self.retries + 1):
            try:
                self.requests += 1
                request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    body = response.read()
                    status = response.status
                payload_sha = sha256_bytes(body)
                fetched_at = utc_now()
                if self.use_cache:
                    cache_path.parent.mkdir(parents=True, exist_ok=True)
                    temp = cache_path.with_suffix(".tmp")
                    with gzip.open(temp, "wt", encoding="utf-8") as handle:
                        json.dump({"url": url, "body": body.decode("utf-8", "replace"),
                                   "payload_sha256": payload_sha, "http_status": status,
                                   "fetched_at": fetched_at}, handle)
                    os.replace(temp, cache_path)
                return body, {"url": url, "http_status": status, "payload_sha256": payload_sha,
                              "fetched_at": fetched_at, "cached": False}
            except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
                last_error = exc
                status = getattr(exc, "code", None)
                if status in (400, 401, 402, 403, 404, 405):
                    break
                delay = self.backoff ** attempt
                retry_after = getattr(exc, "headers", None)
                if retry_after is not None:
                    try:
                        delay = max(delay, float(retry_after.get("Retry-After") or 0))
                    except (TypeError, ValueError):
                        pass
                time.sleep(min(delay, 60))
        error = {"url": url, "error": f"{type(last_error).__name__}: {last_error}", "at": utc_now()}
        self.errors.append(error)
        try:
            ERROR_LOG.parent.mkdir(parents=True, exist_ok=True)
            with ERROR_LOG.open("a", encoding="utf-8") as handle:
                handle.write(canonical_json(error) + "\n")
        except OSError:
            pass
        raise RuntimeError(f"fetch failed for {url}: {last_error}")

    def get_json(self, url: str):
        body, meta = self.get(url)
        return json.loads(body), meta


# --------------------------------------------------------------------------- #
# documents
# --------------------------------------------------------------------------- #


def build_doc(doc_id: str, source: str, source_class: str, source_url: str, trust: str,
              title: str, text: str, meta: dict, provenance: dict,
              max_chars: int = MAX_CHARS) -> dict:
    cleaned = normalize_text(text)
    truncated = len(cleaned) > max_chars
    if truncated:
        cleaned = cleaned[:max_chars].rstrip()
    document = {
        "schema": SCHEMA_DOC,
        "doc_id": doc_id,
        "source": source,
        "source_class": source_class,
        "source_url": source_url,
        "trust": trust,
        "title": normalize_text(title)[:240],
        "text": cleaned,
        "sha256": sha256_bytes(cleaned.encode("utf-8")),
        "tokens": est_tokens(cleaned),
        "truncated": truncated,
        "provenance": provenance,
        "meta": meta,
    }
    return document


def protocol_doc(record: dict, provenance: dict, max_chars: int) -> dict:
    slug = record.get("slug") or slugify(record.get("name"))
    chains = record.get("chains") or []
    chain_tvls = record.get("chainTvls") or {}
    ordered = sorted(((name, value) for name, value in chain_tvls.items()),
                     key=lambda item: (-float(item[1] or 0), item[0]))
    lines = [
        f"Protocol: {record.get('name')} ({slug})",
        f"Category: {record.get('category') or 'unknown'} | Chains: {len(chains)} | "
        f"Listed: {iso_date(record.get('listedAt'))}",
        f"TVL: {money(record.get('tvl'))} | Market cap: {money(record.get('mcap'))} | "
        f"Audits recorded: {record.get('audits')}",
        f"Website: {record.get('url') or 'unknown'} | Twitter: {record.get('twitter') or 'unknown'} | "
        f"Address: {record.get('address') or 'none'}",
        f"Description: {record.get('description') or 'none'}",
        f"Methodology: {record.get('methodology') or 'none'}",
        "TVL by chain: " + (", ".join(f"{name} {money(value)}" for name, value in ordered) or "none"),
    ]
    return build_doc(
        doc_id=f"defillama:protocol:{slug}",
        source="defillama",
        source_class="protocol",
        source_url=f"https://api.llama.fi/protocols#{slug}",
        trust="public-api",
        title=f"{record.get('name')} ({record.get('category') or 'protocol'})",
        text="\n".join(lines),
        meta={
            "slug": slug,
            "category": record.get("category"),
            "chains": chains,
            "tvl": record.get("tvl"),
            "audits": record.get("audits"),
            "listed_at": record.get("listedAt"),
        },
        provenance=provenance,
        max_chars=max_chars,
    )


def protocol_chain_doc(record: dict, chain: str, value, provenance: dict, max_chars: int) -> dict:
    slug = record.get("slug") or slugify(record.get("name"))
    total = record.get("tvl") or 0
    try:
        share = float(value) / float(total) * 100 if float(total) else 0.0
    except (TypeError, ValueError, ZeroDivisionError):
        share = 0.0
    text = "\n".join([
        f"Protocol {record.get('name')} ({slug}) on chain {chain}",
        f"Chain TVL: {money(value)} ({share:.1f}% of protocol TVL {money(total)})",
        f"Category: {record.get('category') or 'unknown'} | Protocol chains: {len(record.get('chains') or [])}",
        f"Description: {record.get('description') or 'none'}",
    ])
    return build_doc(
        doc_id=f"defillama:protocol_chain:{slug}:{slugify(chain)}",
        source="defillama",
        source_class="protocol_chain",
        source_url=f"https://api.llama.fi/protocols#{slug}:{slugify(chain)}",
        trust="public-api",
        title=f"{record.get('name')} on {chain}",
        text=text,
        meta={"slug": slug, "chain": chain, "chain_tvl": value, "protocol_tvl": total},
        provenance=provenance,
        max_chars=max_chars,
    )


def pool_doc(pool: dict, provenance: dict, max_chars: int) -> dict:
    pool_id = pool.get("pool") or slugify(f"{pool.get('project')}-{pool.get('symbol')}-{pool.get('chain')}")
    text = "\n".join([
        f"Yield pool {pool.get('symbol')} on {pool.get('chain')} ({pool.get('project')})",
        f"Pool id: {pool_id} | Pool meta: {pool.get('poolMeta') or 'none'}",
        f"TVL: {money(pool.get('tvlUsd'))} | APY: {pool.get('apy')}% "
        f"(base {pool.get('apyBase')}%, reward {pool.get('apyReward')}%)",
        f"Stablecoin: {pool.get('stablecoin')} | IL risk: {pool.get('ilRisk')} | "
        f"Exposure: {pool.get('exposure')} | APY base 7d: {pool.get('apyBase7d')}",
        f"Underlying tokens: {', '.join(pool.get('underlyingTokens') or []) or 'none'}",
        f"Reward tokens: {', '.join(pool.get('rewardTokens') or []) or 'none'}",
        f"Predictions: {json.dumps(pool.get('predictions') or {}, ensure_ascii=False)}",
    ])
    return build_doc(
        doc_id=f"defillama:pool:{slugify(pool_id, 96)}",
        source="defillama",
        source_class="pool",
        source_url=f"https://yields.llama.fi/pools#{pool_id}",
        trust="public-api",
        title=f"{pool.get('project')} {pool.get('symbol')} pool on {pool.get('chain')}",
        text=text,
        meta={
            "pool": pool_id,
            "project": pool.get("project"),
            "chain": pool.get("chain"),
            "symbol": pool.get("symbol"),
            "tvl_usd": pool.get("tvlUsd"),
            "apy": pool.get("apy"),
            "stablecoin": pool.get("stablecoin"),
        },
        provenance=provenance,
        max_chars=max_chars,
    )


def pool_series_doc(pool: dict, series: list, provenance: dict, max_chars: int) -> dict:
    pool_id = pool.get("pool") or slugify(f"{pool.get('project')}-{pool.get('symbol')}-{pool.get('chain')}")
    points = [point for point in series if isinstance(point, dict)]
    tvls = [float(point["tvlUsd"]) for point in points if point.get("tvlUsd") is not None]
    apys = [float(point["apy"]) for point in points if point.get("apy") is not None]
    first = points[0].get("timestamp") if points else None
    last = points[-1].get("timestamp") if points else None
    peak = max(tvls) if tvls else None
    trough = min(tvls) if tvls else None
    latest = tvls[-1] if tvls else None
    drawdown = (latest - peak) / peak * 100 if latest and peak else None
    text = "\n".join([
        f"Pool history: {pool.get('project')} {pool.get('symbol')} on {pool.get('chain')}",
        f"Pool id: {pool_id} | Points: {len(points)} | From {first or 'unknown'} to {last or 'unknown'}",
        f"TVL min {money(trough)}, max {money(peak)}, latest {money(latest)} | "
        f"Drawdown from peak: {f'{drawdown:.1f}%' if drawdown is not None else 'unknown'}",
        f"APY latest {f'{apys[-1]:.2f}%' if apys else 'unknown'}, min "
        f"{f'{min(apys):.2f}%' if apys else 'unknown'}, max {f'{max(apys):.2f}%' if apys else 'unknown'}",
        f"Structural flags: stablecoin={pool.get('stablecoin')} ilRisk={pool.get('ilRisk')} "
        f"exposure={pool.get('exposure')}",
    ])
    return build_doc(
        doc_id=f"defillama:pool_series:{slugify(pool_id, 96)}",
        source="defillama",
        source_class="pool_series",
        source_url=f"https://yields.llama.fi/chart/{pool_id}",
        trust="public-api",
        title=f"{pool.get('project')} {pool.get('symbol')} pool TVL history on {pool.get('chain')}",
        text=text,
        meta={"pool": pool_id, "points": len(points), "tvl_latest": latest, "tvl_peak": peak,
              "tvl_trough": trough, "first": first, "last": last},
        provenance=provenance,
        max_chars=max_chars,
    )


def incident_doc(record: dict, index: int, provenance: dict, max_chars: int) -> dict:
    date = record.get("date") or "unknown"
    name = record.get("name") or "unknown"
    text = "\n".join([
        f"Incident {iso_date(date)}: {name}",
        f"Classification: {record.get('classification') or 'unknown'} | "
        f"Technique: {record.get('technique') or 'unknown'}",
        f"Amount lost: {money(record.get('amount'))} | Chain: {', '.join(record.get('chain') or [])} | "
        f"Target type: {record.get('targetType') or 'unknown'} | Bridge hack: {record.get('bridgeHack')}",
        f"Returned funds: {money(record.get('returnedFunds')) if record.get('returnedFunds') else 'unknown'}",
        f"Source: {record.get('source') or record.get('link') or 'unknown'}",
        f"Description: {record.get('description') or 'none'}",
    ])
    return build_doc(
        doc_id=f"defillama:incident:{iso_date(date)}:{slugify(name)}:{index}",
        source="defillama",
        source_class="incident",
        source_url=record.get("source") or record.get("link") or "https://api.llama.fi/hacks",
        trust="public-api",
        title=f"{iso_date(date)} {name}",
        text=text,
        meta={"date": date, "name": name, "amount": record.get("amount"),
              "classification": record.get("classification"), "technique": record.get("technique"),
              "chains": record.get("chain"), "index": index},
        provenance=provenance,
        max_chars=max_chars,
    )


def chain_doc(record: dict, provenance: dict, max_chars: int) -> dict:
    name = record.get("name") or "unknown"
    text = "\n".join([
        f"Chain: {name}",
        f"Chain id: {record.get('chainId')} | Native token: {record.get('tokenSymbol')} | "
        f"TVL: {money(record.get('tvl'))}",
        f"Gecko id: {record.get('gecko_id') or 'unknown'} | CMC id: {record.get('cmcId') or 'unknown'}",
    ])
    return build_doc(
        doc_id=f"defillama:chain:{slugify(name)}",
        source="defillama",
        source_class="chain",
        source_url="https://api.llama.fi/v2/chains",
        trust="public-api",
        title=f"Chain {name}",
        text=text,
        meta={"name": name, "chain_id": record.get("chainId"), "tvl": record.get("tvl")},
        provenance=provenance,
        max_chars=max_chars,
    )


def chain_series_doc(chain: str, series: list, provenance: dict, max_chars: int) -> dict:
    points = [point for point in series if isinstance(point, dict)]
    values = [float(point["totalLiquidityUSD"]) for point in points
              if point.get("totalLiquidityUSD") is not None]
    latest = values[-1] if values else None
    peak = max(values) if values else None
    text = "\n".join([
        f"Chain TVL history: {chain}",
        f"Points: {len(points)} | First {iso_date(points[0].get('date')) if points else 'unknown'} "
        f"| Last {iso_date(points[-1].get('date')) if points else 'unknown'}",
        f"TVL latest {money(latest)} | max {money(peak)} | drawdown "
        f"{percent_change(latest, peak) if latest and peak else 'unknown'}",
    ])
    return build_doc(
        doc_id=f"defillama:chain_series:{slugify(chain)}",
        source="defillama",
        source_class="chain_series",
        source_url=f"https://api.llama.fi/charts/{chain}",
        trust="public-api",
        title=f"Chain TVL history {chain}",
        text=text,
        meta={"chain": chain, "points": len(points), "tvl_latest": latest},
        provenance=provenance,
        max_chars=max_chars,
    )


def stablecoin_doc(record: dict, provenance: dict, max_chars: int) -> dict:
    name = record.get("name") or "unknown"
    text = "\n".join([
        f"Stablecoin: {name} ({record.get('symbol') or 'unknown'})",
        f"Peg type: {record.get('pegType')} | Peg mechanism: {record.get('pegMechanism') or 'unknown'}",
        f"Price: {record.get('price')} | Circulating: {money(record.get('circulating'))}",
        f"Chains: {', '.join(record.get('chains') or []) or 'unknown'}",
        f"Description: {record.get('description') or 'none'}",
    ])
    return build_doc(
        doc_id=f"defillama:stablecoin:{slugify(record.get('id') or name)}",
        source="defillama",
        source_class="stablecoin",
        source_url="https://stablecoins.llama.fi/stablecoins",
        trust="public-api",
        title=f"Stablecoin {name}",
        text=text,
        meta={"id": record.get("id"), "symbol": record.get("symbol"),
              "peg_type": record.get("pegType"), "circulating": record.get("circulating")},
        provenance=provenance,
        max_chars=max_chars,
    )


def fee_protocol_doc(record: dict, kind: str, provenance: dict, max_chars: int) -> dict:
    name = record.get("name") or record.get("displayName") or "unknown"
    text = "\n".join([
        f"{kind.capitalize()} protocol: {name} ({record.get('category') or 'unknown'})",
        f"24h {money(record.get('total24h'))} | 7d {money(record.get('total7d'))} | "
        f"30d {money(record.get('total30d'))} | all time {money(record.get('totalAllTime'))}",
        f"Chains: {', '.join(record.get('chains') or []) or 'unknown'}",
        f"Change 1d {record.get('change_1d')} | 7d {record.get('change_7d')} | 30d {record.get('change_1m')}",
    ])
    return build_doc(
        doc_id=f"defillama:{kind}_protocol:{slugify(record.get('defillamaId') or name)}",
        source="defillama",
        source_class=f"{kind}_protocol",
        source_url=f"https://api.llama.fi/overview/{kind}",
        trust="public-api",
        title=f"{name} {kind}",
        text=text,
        meta={"name": name, "category": record.get("category"), "total24h": record.get("total24h"),
              "total7d": record.get("total7d"), "totalAllTime": record.get("totalAllTime")},
        provenance=provenance,
        max_chars=max_chars,
    )


# --------------------------------------------------------------------------- #
# shard writer
# --------------------------------------------------------------------------- #


class ShardWriter:
    def __init__(self, source: str, stage: str, batch: int = BATCH):
        self.directory = SHARDS / source / stage
        self.directory.mkdir(parents=True, exist_ok=True)
        self.batch = batch
        self.buffer: list[dict] = []
        self.done: set[str] = set()
        self.existing_shards = sorted(self.directory.glob("shard-*.jsonl"))
        for path in self.existing_shards:
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    self.done.add(json.loads(line)["doc_id"])
                except (json.JSONDecodeError, KeyError):
                    raise RuntimeError(f"corrupt shard line in {path}")
        self.index = len(self.existing_shards)
        self.written = 0
        self.skipped = 0

    def add(self, document: dict) -> bool:
        if document["doc_id"] in self.done:
            self.skipped += 1
            return False
        self.done.add(document["doc_id"])
        self.buffer.append(document)
        self.written += 1
        if len(self.buffer) >= self.batch:
            self.flush()
        return True

    def flush(self) -> None:
        if not self.buffer:
            return
        path = self.directory / f"shard-{self.index:06d}.jsonl"
        while path.exists():
            self.index += 1
            path = self.directory / f"shard-{self.index:06d}.jsonl"
        payload = "\n".join(canonical_json(document) for document in self.buffer) + "\n"
        temp = path.with_suffix(".tmp")
        temp.write_text(payload, encoding="utf-8")
        os.replace(temp, path)
        self.index += 1
        self.buffer = []

    def shards(self) -> list[dict]:
        rows = []
        for path in sorted(self.directory.glob("shard-*.jsonl")):
            rows.append({"name": path.name, "sha256": sha256_file(path),
                         "bytes": path.stat().st_size,
                         "rows": sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())})
        return rows


# --------------------------------------------------------------------------- #
# stages
# --------------------------------------------------------------------------- #


def emit_many(writer: ShardWriter, documents, limit: int | None) -> int:
    emitted = 0
    for document in documents:
        if limit is not None and emitted >= limit:
            break
        if writer.add(document):
            emitted += 1
    return emitted


def stage_core(fetcher: Fetcher, writer: ShardWriter, limit: int | None, max_chars: int,
               log) -> int:
    emitted = 0

    def remaining() -> int | None:
        if limit is None:
            return None
        return max(0, limit - emitted)

    protocols, meta = fetcher.get_json("https://api.llama.fi/protocols")
    protocols = sorted(protocols, key=lambda record: str(record.get("slug") or record.get("name")))
    log(f"protocols: {len(protocols)} records from {meta['url']} ({meta['payload_sha256'][:12]})")
    provenance = {"endpoint": meta["url"], "fetched_at": meta["fetched_at"],
                  "payload_sha256": meta["payload_sha256"], "http_status": meta["http_status"],
                  "parent": None}
    emitted += emit_many(writer, (protocol_doc(record, provenance, max_chars) for record in protocols), limit)

    chain_pairs = []
    for record in protocols:
        slug = record.get("slug") or slugify(record.get("name"))
        for chain, value in sorted((record.get("chainTvls") or {}).items()):
            chain_pairs.append((slug, chain))
    log(f"protocol_chain: {len(chain_pairs)} rows")
    documents = []
    for record in protocols:
        slug = record.get("slug") or slugify(record.get("name"))
        for chain, value in sorted((record.get("chainTvls") or {}).items()):
            documents.append(protocol_chain_doc(record, chain, value, provenance, max_chars))
    emitted += emit_many(writer, documents, remaining())

    pools_payload, pools_meta = fetcher.get_json("https://yields.llama.fi/pools")
    pools = sorted(pools_payload.get("data") or [], key=lambda pool: str(pool.get("pool")))
    log(f"pools: {len(pools)} records")
    pools_provenance = {"endpoint": pools_meta["url"], "fetched_at": pools_meta["fetched_at"],
                        "payload_sha256": pools_meta["payload_sha256"],
                        "http_status": pools_meta["http_status"], "parent": None}
    emitted += emit_many(writer, (pool_doc(pool, pools_provenance, max_chars) for pool in pools), remaining())

    hacks, hacks_meta = fetcher.get_json("https://api.llama.fi/hacks")
    hacks = sorted(hacks, key=lambda record: (record.get("date") or 0, str(record.get("name")),
                                             float(record.get("amount") or 0)))
    log(f"hacks: {len(hacks)} records")
    hacks_provenance = {"endpoint": hacks_meta["url"], "fetched_at": hacks_meta["fetched_at"],
                        "payload_sha256": hacks_meta["payload_sha256"],
                        "http_status": hacks_meta["http_status"], "parent": None}
    emitted += emit_many(writer, (incident_doc(record, index, hacks_provenance, max_chars)
                                  for index, record in enumerate(hacks)), remaining())

    chains, chains_meta = fetcher.get_json("https://api.llama.fi/v2/chains")
    chains = sorted(chains, key=lambda record: str(record.get("name")))
    log(f"chains: {len(chains)} records")
    chains_provenance = {"endpoint": chains_meta["url"], "fetched_at": chains_meta["fetched_at"],
                         "payload_sha256": chains_meta["payload_sha256"],
                         "http_status": chains_meta["http_status"], "parent": None}
    emitted += emit_many(writer, (chain_doc(record, chains_provenance, max_chars) for record in chains), remaining())

    stable_payload, stable_meta = fetcher.get_json(
        "https://stablecoins.llama.fi/stablecoins?includePrices=false")
    stablecoins = sorted(stable_payload.get("peggedAssets") or [],
                         key=lambda record: str(record.get("id") or record.get("name")))
    log(f"stablecoins: {len(stablecoins)} records")
    stable_provenance = {"endpoint": stable_meta["url"], "fetched_at": stable_meta["fetched_at"],
                         "payload_sha256": stable_meta["payload_sha256"],
                         "http_status": stable_meta["http_status"], "parent": None}
    emitted += emit_many(writer, (stablecoin_doc(record, stable_provenance, max_chars)
                                  for record in stablecoins), remaining())

    for kind in ("fees", "dexs"):
        payload, payload_meta = fetcher.get_json(
            f"https://api.llama.fi/overview/{kind}"
            "?excludeTotalDataChart=true&excludeTotalDataChartBreakdown=true")
        records = sorted(payload.get("protocols") or [],
                         key=lambda record: str(record.get("defillamaId") or record.get("name")))
        log(f"{kind}: {len(records)} records")
        provenance = {"endpoint": payload_meta["url"], "fetched_at": payload_meta["fetched_at"],
                      "payload_sha256": payload_meta["payload_sha256"],
                      "http_status": payload_meta["http_status"], "parent": None}
        emitted += emit_many(writer, (fee_protocol_doc(record, kind[:-1], provenance, max_chars)
                                      for record in records), remaining())
    return emitted


def stage_series(fetcher: Fetcher, writer: ShardWriter, limit: int | None, max_chars: int,
                 workers: int, log) -> int:
    emitted = 0
    chains, chains_meta = fetcher.get_json("https://api.llama.fi/v2/chains")
    chains = sorted(chains, key=lambda record: str(record.get("name")))
    log(f"chain_series: {len(chains)} chains")
    def fetch_chain(record):
        name = record.get("name")
        payload, meta = fetcher.get_json(
            f"https://api.llama.fi/charts/{urllib.parse.quote(str(name), safe='')}")
        return name, payload, meta

    chain_slice = chains if limit is None else chains[:limit]
    with ThreadPoolExecutor(max_workers=workers) as chain_executor:
        futures = {chain_executor.submit(fetch_chain, record): record for record in chain_slice}
        for future, record in futures.items():
            try:
                name, payload, meta = future.result()
            except (RuntimeError, ValueError, OSError) as exc:
                log(f"chain_series skip {record.get('name')}: {exc}")
                continue
            if limit is not None and emitted >= limit:
                break
            provenance = {"endpoint": meta["url"], "fetched_at": meta["fetched_at"],
                          "payload_sha256": meta["payload_sha256"],
                          "http_status": meta["http_status"], "parent": name}
            if writer.add(chain_series_doc(name, payload, provenance, max_chars)):
                emitted += 1

    pools_payload, pools_meta = fetcher.get_json("https://yields.llama.fi/pools")
    pools = sorted(pools_payload.get("data") or [], key=lambda pool: str(pool.get("pool")))
    if limit is not None:
        pools = pools[:max(0, limit - emitted)]
    log(f"pool_series: {len(pools)} pools to fetch")

    def fetch_pool(pool):
        pool_id = pool.get("pool")
        try:
            payload, meta = fetcher.get_json(f"https://yields.llama.fi/chart/{pool_id}")
            return pool, payload, meta
        except (RuntimeError, ValueError, OSError) as exc:
            log(f"pool_series skip {pool_id}: {exc}")
            return pool, None, None

    with ThreadPoolExecutor(max_workers=workers) as pool_executor:
        for pool, payload, meta in pool_executor.map(fetch_pool, pools):
            if payload is None:
                continue
            provenance = {"endpoint": meta["url"], "fetched_at": meta["fetched_at"],
                          "payload_sha256": meta["payload_sha256"],
                          "http_status": meta["http_status"], "parent": pool.get("pool")}
            document = pool_series_doc(pool, payload.get("data") or [], provenance, max_chars)
            if writer.add(document):
                emitted += 1
    return emitted


def stage_detail(fetcher: Fetcher, writer: ShardWriter, limit: int | None, max_chars: int,
                 log, max_protocols: int = 200) -> int:
    protocols, _ = fetcher.get_json("https://api.llama.fi/protocols")
    protocols = sorted(protocols, key=lambda record: -float(record.get("tvl") or 0))[:max_protocols]
    emitted = 0
    for index, record in enumerate(protocols, 1):
        slug = record.get("slug") or slugify(record.get("name"))
        try:
            payload, meta = fetcher.get_json(f"https://api.llama.fi/protocol/{slug}")
        except RuntimeError as exc:
            log(f"detail skip {slug}: {exc}")
            continue
        provenance = {"endpoint": meta["url"], "fetched_at": meta["fetched_at"],
                      "payload_sha256": meta["payload_sha256"],
                      "http_status": meta["http_status"], "parent": slug}
        tvl = payload.get("tvl") or []
        values = [float(point["totalLiquidityUSD"]) for point in tvl
                  if isinstance(point, dict) and point.get("totalLiquidityUSD") is not None]
        text = "\n".join([
            f"Protocol detail: {payload.get('name')} ({slug})",
            f"Category: {payload.get('category') or 'unknown'} | Audits recorded: {payload.get('audits')}",
            f"TVL points: {len(values)} | latest {money(values[-1]) if values else 'unknown'} "
            f"| peak {money(max(values)) if values else 'unknown'}",
            f"Chains in detail: {len(payload.get('chainTvls') or {})} | "
            f"Raises: {len(payload.get('raises') or [])} | Hacks: {len(payload.get('hacks') or [])}",
            f"Description: {payload.get('description') or 'none'}",
            f"Methodology: {payload.get('methodology') or 'none'}",
        ])
        document = build_doc(
            doc_id=f"defillama:protocol_detail:{slug}",
            source="defillama", source_class="protocol_detail",
            source_url=f"https://api.llama.fi/protocol/{slug}", trust="public-api",
            title=f"Detail {payload.get('name')} ({slug})", text=text,
            meta={"slug": slug, "tvl_points": len(values), "audits": payload.get("audits"),
                  "raises": len(payload.get("raises") or []), "hacks": len(payload.get("hacks") or [])},
            provenance=provenance, max_chars=max_chars)
        if writer.add(document):
            emitted += 1
            if limit is not None and emitted >= limit:
                break
        if index % 50 == 0:
            log(f"detail {index}/{len(protocols)}")
    return emitted


def stage_sourcify(fetcher: Fetcher, writer: ShardWriter, limit: int | None, max_chars: int,
                   log, dataset_dir: Path | None) -> int:
    """Read verified contract sources from Sourcify's sanctioned Parquet export.

    Sourcify's API documentation forbids crawling ``/v2/contracts`` for bulk data
    and points to the daily Parquet export instead. This adapter therefore reads
    a local copy of that export and refuses to fall back to API crawling.
    """
    if dataset_dir is None or not dataset_dir.exists():
        raise RuntimeError(
            "sourcify: bulk API crawling is prohibited by the provider; download the "
            "sanctioned Parquet export (https://export.sourcify.dev/?prefix=v2/) and pass "
            "--dataset-dir. No documents were fetched."
        )
    try:
        import pyarrow.parquet as parquet  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "sourcify: pyarrow is not installed, so the sanctioned Parquet export cannot be read"
        ) from exc
    raise RuntimeError("sourcify: dataset adapter is not implemented in this stage")


def stage_github(fetcher: Fetcher, writer: ShardWriter, limit: int | None, max_chars: int,
                 log, repos: list[str]) -> int:
    """Clone public audit repositories shallowly and index their Markdown reports."""
    import subprocess

    if not repos:
        return 0
    workdir = STATE / "repos"
    workdir.mkdir(parents=True, exist_ok=True)
    emitted = 0
    for url in repos:
        name = slugify(url.rstrip("/").split("/")[-1])
        target = workdir / name
        if not target.exists():
            result = subprocess.run(["git", "clone", "--depth", "1", url, str(target)],
                                    capture_output=True, text=True, timeout=600)
            if result.returncode != 0:
                log(f"github skip {url}: {result.stderr.strip()[:200]}")
                continue
        for path in sorted(target.rglob("*.md")):
            relative = path.relative_to(target).as_posix()
            body = path.read_text(encoding="utf-8", errors="replace")
            if len(body.strip()) < 400:
                continue
            document = build_doc(
                doc_id=f"github-audit:report:{name}:{slugify(relative, 120)}",
                source="github-audits", source_class="audit_report",
                source_url=f"{url}/blob/HEAD/{relative}", trust="public-repo",
                title=relative, text=body,
                meta={"repo": url, "path": relative, "bytes": len(body.encode("utf-8"))},
                provenance={"endpoint": url, "fetched_at": utc_now(),
                            "payload_sha256": sha256_bytes(body.encode("utf-8")),
                            "http_status": 200, "parent": name},
                max_chars=max_chars)
            if writer.add(document):
                emitted += 1
            if limit is not None and emitted >= limit:
                return emitted
    return emitted


# --------------------------------------------------------------------------- #
# manifest
# --------------------------------------------------------------------------- #


def read_stage_docs(source: str, stage: str) -> list[dict]:
    directory = SHARDS / source / stage
    if not directory.exists():
        return []
    rows = []
    for path in sorted(directory.glob("shard-*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    return rows


def percentile(values, fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return float(ordered[int(position)])
    return float(ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower))


def stage_metrics(source: str, stage: str, fetcher: Fetcher, elapsed: float) -> dict:
    docs = read_stage_docs(source, stage)
    hashes = {}
    duplicates = 0
    truncated = 0
    tokens = []
    classes: dict[str, int] = {}
    for document in docs:
        classes[document["source_class"]] = classes.get(document["source_class"], 0) + 1
        if document["sha256"] in hashes:
            duplicates += 1
        hashes[document["sha256"]] = document["doc_id"]
        truncated += 1 if document.get("truncated") else 0
        tokens.append(int(document.get("tokens") or 0))
    writer_metrics = shard_summary(source, stage)
    return {
        "documents": len(docs),
        "unique_doc_ids": len({document["doc_id"] for document in docs}),
        "duplicate_texts": duplicates,
        "duplicate_rate": round(duplicates / len(docs), 4) if docs else 0.0,
        "truncated": truncated,
        "bytes_text": sum(len(document["text"].encode("utf-8")) for document in docs),
        "tokens": {"p50": round(percentile(tokens, 0.5), 1),
                   "p90": round(percentile(tokens, 0.9), 1),
                   "p99": round(percentile(tokens, 0.99), 1),
                   "max": max(tokens) if tokens else 0},
        "source_classes": dict(sorted(classes.items())),
        "requests": fetcher.requests,
        "cache_hits": fetcher.cache_hits,
        "errors": len(fetcher.errors),
        "error_records": fetcher.errors[-10:],
        "elapsed_seconds": round(elapsed, 1),
        "shards": writer_metrics,
    }


def shard_summary(source: str, stage: str) -> list[dict]:
    rows = []
    directory = SHARDS / source / stage
    if not directory.exists():
        return rows
    for path in sorted(directory.glob("shard-*.jsonl")):
        rows.append({"name": path.name, "sha256": sha256_file(path),
                     "bytes": path.stat().st_size,
                     "rows": sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())})
    return rows


def recorded_errors(limit: int = 200) -> tuple[int, list[dict]]:
    if not ERROR_LOG.exists():
        return 0, []
    records = []
    total = 0
    for line in ERROR_LOG.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        total += 1
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return total, records[-limit:]


def aggregate_manifest(config: dict, stage_records: dict, started_at: str,
                       limits: dict, errors: list[dict]) -> dict:
    all_docs = {}
    for (source, stage) in stage_records:
        for document in read_stage_docs(source, stage):
            all_docs[document["doc_id"]] = document
    digest = hashlib.sha256()
    for doc_id in sorted(all_docs):
        digest.update(f"{doc_id}\t{all_docs[doc_id]['sha256']}\n".encode("utf-8"))
    classes: dict[str, int] = {}
    sources: dict[str, int] = {}
    for document in all_docs.values():
        classes[document["source_class"]] = classes.get(document["source_class"], 0) + 1
        sources[document["source"]] = sources.get(document["source"], 0) + 1
    return {
        "schema": SCHEMA_MANIFEST,
        "generated_at": utc_now(),
        "started_at": started_at,
        "config": config,
        "limits": limits,
        "stages": {
            f"{source}:{stage}": {
                "documents": metrics["documents"],
                "shards": metrics["shards"],
                "errors": metrics["errors"],
                "truncated": metrics["truncated"],
                "duplicate_rate": metrics["duplicate_rate"],
            }
            for (source, stage), metrics in stage_records.items()
        },
        "totals": {
            "documents": len(all_docs),
            "unique_doc_ids": len(all_docs),
            "aggregate_sha256": digest.hexdigest(),
            "source_classes": dict(sorted(classes.items())),
            "sources": dict(sorted(sources.items())),
        },
        "errors": errors,
        "errors_observed": recorded_errors()[0],
        "error_samples": recorded_errors()[1],
        "interpretation": [
            "Documents are public protocol data, not verified bugs and not audit findings.",
            "One document is one bounded evidence record; the corpus is never loaded whole into a context.",
            "Shard hashes pin the measured snapshot; a refetch that changes data requires a new manifest.",
        ],
    }


class NullFetcher:
    requests = 0
    cache_hits = 0
    errors: list = []


def rebuild_manifest() -> dict:
    """Rebuild the manifest from shards after an interrupted run."""
    stage_records = {}
    for directory in sorted(SHARDS.glob("*/*")):
        if not directory.is_dir():
            continue
        source, stage = directory.parent.name, directory.name
        if not read_stage_docs(source, stage):
            continue
        metrics = stage_metrics(source, stage, NullFetcher, 0.0)
        stage_records[(source, stage)] = metrics
    manifest = aggregate_manifest({
        "max_chars": MAX_CHARS,
        "batch": BATCH,
        "rebuilt_from_shards": True,
    }, stage_records, manifest_started_at(), {}, [])
    manifest["stage_metrics"] = {
        f"{source}:{stage}": metrics for (source, stage), metrics in stage_records.items()
    }
    write_json_atomic(MANIFEST_OUT, manifest)
    COMMITTED.mkdir(parents=True, exist_ok=True)
    write_json_atomic(COMMITTED / "manifest.json", manifest)
    return manifest


def manifest_started_at() -> str:
    timestamps = []
    for path in SHARDS.glob("*/*/shard-*.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines()[:1]:
            if line.strip():
                try:
                    timestamps.append(json.loads(line)["provenance"]["fetched_at"])
                except (json.JSONDecodeError, KeyError):
                    pass
    return min(timestamps) if timestamps else utc_now()


def verify_manifest(manifest_path: Path | None = None) -> dict:
    manifest_path = manifest_path or MANIFEST_OUT
    if not manifest_path.exists():
        return {"ok": False, "error": f"manifest not found: {manifest_path}"}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    errors = []
    for key, stage in manifest.get("stages", {}).items():
        source, _, name = key.partition(":")
        for shard in stage.get("shards") or []:
            path = SHARDS / source / name / shard["name"]
            if not path.exists():
                errors.append(f"{key}: missing shard {shard['name']}")
                continue
            if sha256_file(path) != shard["sha256"]:
                errors.append(f"{key}: shard hash mismatch {shard['name']}")
        docs = read_stage_docs(source, name)
        if len(docs) != stage["documents"]:
            errors.append(f"{key}: shard rows {len(docs)} != manifest {stage['documents']}")
    all_docs = {}
    for key in manifest.get("stages", {}):
        source, _, name = key.partition(":")
        for document in read_stage_docs(source, name):
            all_docs[document["doc_id"]] = document
    digest = hashlib.sha256()
    for doc_id in sorted(all_docs):
        digest.update(f"{doc_id}\t{all_docs[doc_id]['sha256']}\n".encode("utf-8"))
    if digest.hexdigest() != manifest.get("totals", {}).get("aggregate_sha256"):
        errors.append("aggregate document hash does not match the manifest")
    return {"ok": not errors, "errors": errors, "documents": len(all_docs),
            "aggregate_sha256": digest.hexdigest()}


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #


def run(sources: list[str], stages: list[str], limit: int | None, workers: int,
        max_chars: int, max_protocols: int, dataset_dir: Path | None, repos: list[str],
        log=print, progress: bool = True) -> dict:
    started_at = utc_now()
    stage_records = {}
    limits = {}
    for source in sources:
        selected = stages
        if source == "defillama":
            selected = [stage for stage in stages if stage in ("core", "series", "detail")]
        elif source == "sourcify":
            selected = [stage for stage in stages if stage == "sourcify"]
        elif source == "github-audits":
            selected = [stage for stage in stages if stage == "reports"]
        else:
            raise ValueError(f"unknown source: {source}")
        for stage in selected:
            fetcher = Fetcher()
            writer = ShardWriter(source, stage)
            stage_limit = limit
            limits[f"{source}:{stage}"] = {"limit": stage_limit, "workers": workers}
            start = time.time()
            log(f"[{source}:{stage}] start (resume from {len(writer.done)} documents)")
            try:
                if source == "defillama" and stage == "core":
                    count = stage_core(fetcher, writer, stage_limit, max_chars, log)
                elif source == "defillama" and stage == "series":
                    count = stage_series(fetcher, writer, stage_limit, max_chars, workers, log)
                elif source == "defillama" and stage == "detail":
                    count = stage_detail(fetcher, writer, stage_limit, max_chars, log,
                                         max_protocols=max_protocols)
                elif source == "sourcify":
                    count = stage_sourcify(fetcher, writer, stage_limit, max_chars, log, dataset_dir)
                elif source == "github-audits":
                    count = stage_github(fetcher, writer, stage_limit, max_chars, log, repos)
                else:
                    raise ValueError(f"unknown stage: {source}:{stage}")
            finally:
                writer.flush()
            elapsed = time.time() - start
            metrics = stage_metrics(source, stage, fetcher, elapsed)
            metrics["new_documents"] = count
            stage_records[(source, stage)] = metrics
            log(f"[{source}:{stage}] new {count}, total {metrics['documents']}, "
                f"errors {metrics['errors']}, {elapsed:.1f}s")
    manifest = aggregate_manifest({
        "max_chars": max_chars,
        "batch": BATCH,
        "user_agent": USER_AGENT,
        "sources": sources,
        "stages": stages,
        "dataset_dir": str(dataset_dir) if dataset_dir else None,
        "repos": repos,
    }, stage_records, started_at, limits, [])
    manifest["stage_metrics"] = {
        f"{source}:{stage}": metrics for (source, stage), metrics in stage_records.items()
    }
    write_json_atomic(MANIFEST_OUT, manifest)
    COMMITTED.mkdir(parents=True, exist_ok=True)
    write_json_atomic(COMMITTED / "manifest.json", manifest)
    if progress:
        print(json.dumps(manifest["totals"], indent=2))
    return manifest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Harvest public protocol data into evidence documents")
    parser.add_argument("--source", default="defillama",
                        choices=["defillama", "sourcify", "github-audits", "all"])
    parser.add_argument("--stage", action="append", default=None,
                        help="core|series|detail|sourcify|reports (repeatable)")
    parser.add_argument("--limit", type=int, default=None, help="Maximum new documents per stage")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--max-chars", type=int, default=MAX_CHARS)
    parser.add_argument("--max-protocols", type=int, default=200)
    parser.add_argument("--dataset-dir", default=None)
    parser.add_argument("--repo", action="append", default=None)
    parser.add_argument("--check", action="store_true", help="Verify the stored manifest and shards")
    parser.add_argument("--rebuild-manifest", action="store_true",
                        help="Rebuild the manifest from existing shards")
    args = parser.parse_args(argv)

    if args.check:
        result = verify_manifest()
        print(json.dumps(result, indent=2))
        return 0 if result.get("ok") else 1

    if args.rebuild_manifest:
        manifest = rebuild_manifest()
        print(json.dumps(manifest["totals"], indent=2))
        return 0

    sources = ["defillama", "sourcify", "github-audits"] if args.source == "all" else [args.source]
    stages = args.stage or ["core"]
    if "all" in stages:
        stages = ["core", "series", "detail"]
    result = run(sources, stages, args.limit, args.workers, args.max_chars,
                 args.max_protocols, Path(args.dataset_dir) if args.dataset_dir else None,
                 args.repo or [])
    return 0 if result["totals"]["documents"] else 1


if __name__ == "__main__":
    sys.exit(main())
