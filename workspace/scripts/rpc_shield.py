#!/usr/bin/env python3
"""RPC shield: a local JSON-RPC proxy that keeps fork suites alive under provider rate limits.

Why this exists
---------------
The public endpoints the v4lend fork suites fall back to are unusable for pinned-block forks:

* ``https://ethereum-rpc.publicnode.com`` (the repo default) answers historical state with
  **403 Forbidden** - it is not an archive node, so ``vm.createFork(url, 23248232)`` fails.
* ``https://eth.merkle.io`` answers **429 Too Many Requests** on every request from this host.
* ``https://eth.drpc.org`` and ``https://rpc.mevblocker.io`` answer **403** on bursts.

Measured on this host (25 concurrent ``eth_getStorageAt`` at block 23248232):

    gateway.tenderly.co/public/mainnet   25/25 ok   40.6 rps   archive
    eth-pokt.nodies.app                   25/25 ok   37.5 rps   archive
    eth.drpc.org                          0/25      403 (burst anti-abuse, single calls fine)
    rpc.mevblocker.io                     0/25      403 (burst anti-abuse)
    eth.merkle.io                         0/25      429 (hard rate limit)

What this proxy does
--------------------
1. **Round-robin** over a prioritised endpoint list, skipping endpoints that just failed.
2. **Retry** on 429/403/5xx/network errors with exponential backoff and jitter, and rotate to the
   next endpoint instead of failing the run.
3. **Cache** immutable answers - state queries pinned at a historical block number. A fork pins one
   block, so every historical answer is immutable and can be served from disk on the next run; the
   repeated fork runs of an audit then cost zero provider requests.
4. **Pass through** everything else (``eth_blockNumber``, ``eth_call``, logs, receipts, ...).

Usage
-----
    python3 scripts/rpc_shield.py --port 8545            # foreground
    python3 scripts/rpc_shield.py --port 8545 --daemon   # background, writes a pidfile

Then point the suites at it:

    MAINNET_RPC_URL=http://127.0.0.1:8545 forge test --match-path "..."
"""

import argparse
import hashlib
import json
import os
import random
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DEFAULT_ENDPOINTS = [
    "https://gateway.tenderly.co/public/mainnet",
    "https://eth-pokt.nodies.app",
    "https://eth.drpc.org",
    "https://rpc.mevblocker.io",
    "https://eth.merkle.io",
]

# Methods whose answer is immutable when a concrete block number is supplied.
IMMUTABLE_AT_BLOCK = {
    "eth_getBalance",
    "eth_getStorageAt",
    "eth_getCode",
    "eth_getTransactionCount",
    "eth_getBlockByNumber",
    "eth_getTransactionByBlockHashAndIndex",
    "eth_getTransactionByBlockNumberAndIndex",
    "eth_getBlockReceipts",
    "eth_getUncleCountByBlockHash",
}

HISTORIC_TAGS = {"latest", "pending", "safe", "finalized"}


def is_cacheable(method, params):
    """True when the answer can never change for the given params."""
    if method == "eth_call":
        # eth_call is only immutable when the caller pins the block itself
        if len(params) < 3:
            return False
        tag = params[2]
        return isinstance(tag, str) and tag not in HISTORIC_TAGS and tag.startswith("0x")
    if method not in IMMUTABLE_AT_BLOCK:
        return False
    if method == "eth_getBlockByNumber":
        tag = params[0] if params else None
        return isinstance(tag, str) and tag not in HISTORIC_TAGS and tag.startswith("0x")
    if len(params) < 2:
        return False
    tag = params[1]
    return isinstance(tag, str) and tag not in HISTORIC_TAGS and tag.startswith("0x")


class Cache:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.mem = {}
        os.makedirs(os.path.dirname(path), exist_ok=True)

    def key(self, method, params):
        blob = json.dumps([method, params], sort_keys=True).encode()
        return hashlib.sha256(blob).hexdigest()

    def get(self, key):
        with self.lock:
            if key in self.mem:
                return self.mem[key]
        fn = os.path.join(self.path, key[:2], key + ".json")
        try:
            with open(fn) as fh:
                val = json.load(fh)
            with self.lock:
                self.mem[key] = val
            return val
        except Exception:
            return None

    def put(self, key, value):
        with self.lock:
            self.mem[key] = value
        fn = os.path.join(self.path, key[:2], key + ".json")
        try:
            os.makedirs(os.path.dirname(fn), exist_ok=True)
            tmp = fn + ".tmp"
            with open(tmp, "w") as fh:
                json.dump(value, fh)
            os.replace(tmp, fn)
        except Exception:
            pass


class Shield:
    def __init__(self, endpoints, cache, verbose=False, timeout=25, retries=4):
        self.endpoints = list(endpoints)
        self.cache = cache
        self.verbose = verbose
        self.timeout = timeout
        self.retries = retries
        self.idx = 0
        self.lock = threading.Lock()
        self.cooldown = {}  # endpoint -> monotonic time it becomes eligible again
        self.stats = {"cache": 0, "upstream": 0, "fail": 0, "retry": 0}
        self.stats_lock = threading.Lock()

    def _bump(self, key, n=1):
        with self.stats_lock:
            self.stats[key] = self.stats.get(key, 0) + n

    def _pick(self):
        now = time.monotonic()
        with self.lock:
            n = len(self.endpoints)
            for _ in range(n):
                ep = self.endpoints[self.idx % n]
                self.idx += 1
                if self.cooldown.get(ep, 0) <= now:
                    return ep
            # everything is cooling down: take the one that frees first
            return min(self.endpoints, key=lambda e: self.cooldown.get(e, 0))

    def _cool(self, endpoint, seconds):
        with self.lock:
            self.cooldown[endpoint] = time.monotonic() + seconds

    def _post(self, endpoint, payload):
        body = json.dumps(payload).encode()
        req = urllib.request.Request(
            endpoint,
            data=body,
            headers={"content-type": "application/json", "user-agent": "rpc-shield/1.0"},
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            raw = resp.read()
        return json.loads(raw)

    def forward(self, payload):
        method = payload.get("method", "")
        params = payload.get("params", []) or []
        key = self.cache.key(method, params)
        cacheable = is_cacheable(method, params)
        if cacheable:
            hit = self.cache.get(key)
            if hit is not None:
                self._bump("cache")
                out = dict(hit)
                out["id"] = payload.get("id")
                if self.verbose:
                    sys.stderr.write("[shield] cache %s\n" % method)
                return out

        last_err = None
        for attempt in range(self.retries + 1):
            endpoint = self._pick()
            try:
                data = self._post(endpoint, payload)
                self._bump("upstream")
                if "error" in data and data["error"]:
                    # a provider-side error that is not a transport failure
                    last_err = data["error"]
                    self._cool(endpoint, 2 + attempt * 2)
                    self._bump("retry")
                    continue
                if cacheable:
                    self.cache.put(key, data)
                return data
            except urllib.error.HTTPError as exc:
                last_err = "HTTP %d" % exc.code
                # 429/403 = throttled or not-archive for this endpoint: back off hard and rotate
                self._cool(endpoint, 5 + attempt * 5)
                self._bump("retry")
            except Exception as exc:  # network, timeout, malformed json
                last_err = "%s: %s" % (type(exc).__name__, exc)
                self._cool(endpoint, 2 + attempt * 2)
                self._bump("retry")
            time.sleep(min(2 ** attempt * 0.25, 4) * (0.5 + random.random()))
        self._bump("fail")
        return {
            "jsonrpc": "2.0",
            "id": payload.get("id"),
            "error": {"code": -32000, "message": "rpc-shield: all endpoints failed: %s" % last_err},
        }


class Handler(BaseHTTPRequestHandler):
    shield = None
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # keep the console clean
        pass

    def do_POST(self):
        length = int(self.headers.get("content-length", 0))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw)
        except Exception:
            self._reply({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}})
            return
        batch = isinstance(payload, list)
        items = payload if batch else [payload]
        replies = [self.shield.forward(p) for p in items]
        self._reply(replies if batch else replies[0])

    def do_GET(self):
        # handy health probe
        if self.path.rstrip("/") in ("/health", "/healthz"):
            self._reply({"status": "ok", "endpoints": self.shield.endpoints, "stats": self.shield.stats})
            return
        self._reply({"jsonrpc": "2.0", "id": None, "error": {"code": -32601, "message": "POST only"}})

    def _reply(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8545)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--endpoints", default=",".join(DEFAULT_ENDPOINTS))
    ap.add_argument("--cache-dir", default=os.path.expanduser("~/.cache/rpc-shield"))
    ap.add_argument("--timeout", type=int, default=25)
    ap.add_argument("--retries", type=int, default=4)
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--daemon", action="store_true")
    ap.add_argument("--pidfile", default="")
    ap.add_argument("--logfile", default="")
    args = ap.parse_args()

    endpoints = [e.strip() for e in args.endpoints.split(",") if e.strip()]
    shield = Shield(endpoints, Cache(args.cache_dir), verbose=args.verbose,
                    timeout=args.timeout, retries=args.retries)
    Handler.shield = shield
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    httpd.daemon_threads = True

    if args.daemon:
        log_path = args.logfile or os.path.expanduser("~/.cache/rpc-shield/shield.log")
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        pid = os.fork()
        if pid > 0:
            print("%d" % pid)
            return
        os.setsid()
        # keep the streams usable (the handler writes to stderr) but detach them from the terminal
        devnull = os.open(os.devnull, os.O_RDWR)
        os.dup2(devnull, 0)
        log = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        os.dup2(log, 1)
        os.dup2(log, 2)
        if args.pidfile:
            with open(args.pidfile, "w") as fh:
                fh.write("%d\n" % os.getpid())

    sys.stderr.write(
        "[rpc-shield] listening on http://%s:%d  endpoints=%s  cache=%s\n"
        % (args.host, args.port, ",".join(endpoints), args.cache_dir)
    )
    sys.stderr.flush()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
