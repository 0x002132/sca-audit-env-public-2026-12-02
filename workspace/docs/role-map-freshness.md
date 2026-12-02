# Role-map freshness — the map a run cites must be the map today's source produces

`scripts/role_map_classify.mjs` is the single classifier. The `role_map` tool imports it,
and so does `scripts/role_map_build.mjs`; there is no second copy to drift.

## What was measured (2026-11-22)

A long-lived host keeps the module it loaded at startup. The `role_map` tool therefore
answered with the parser from before the 2026-11-21 visibility fix on a target that host
had never mapped:

| reading | rows | visibility column | classification |
|---|---|---|---|
| tool on disk's code (fresh build) | 518 (48 in-scope files) | `external` / `internal` | privileged 83, unprivileged 51, unknown 384 |
| tool in the loaded host (stale) | 3942 (whole repo, no `files=` scope) | `function` on 3650 rows | test-only 798, unknown 3137, unprivileged 7 |

`node scripts/role_map_build.mjs --auto --check` prints `STALE` and exits 1 when a run's
`ROLE-MAP.tsv` is not what today's source produces. The stale copy above is kept as
`audits/nado-20261122/ROLE-MAP.stale-host.tsv` and is refused by the same command:

```
role_map_build: STALE ... rows_disk=3942 rows_today=518 missing=2 extra=3426 changed=516 visibility_reads_function=3650
```

The 3426 extra rows include phantom `BaseEngine.sol:returns:*` entries — the bare-keyword
misparse the 2026-11-21 fix removed — each of which `close_guard` can attribute a row to
and a real function can then be reported as abandoned.

## A Solidity role is a modifier, and the classifier reads it as one

A function whose only capability is a modifier is not `unprivileged`: the modifier region is
where a Solidity access role lives, while a parameter-list capability is the Move shape
(`&AdminCap`). The classifier reads both — the modifier region records `role:<modifier>` in
`caps_required` and the row classifies `privileged`. The measured consequence of reading only
parameters: on a 518-row map, 29 of the 60 `unprivileged` rows carried a trusted-role modifier
(18 `onlyOwner`, 9 `onlyEndpoint`, 2 `onlyImplDeployer`) and the census overstated the
permissionless surface by half.
Self-gates stay out by design: `onlyInitializing`, `onlyProxy`, `onlyDelegateCall`,
`nonReentrant`, `onlyNotRegistered` restrict the call path, not the caller's identity.

Result on the same 518 rows: privileged 0 -> 83, unprivileged 60 -> 51, and no self-gate
leaked into `caps_required`.

## Why it is not in `config/gate-health.tsv`

Like `ledger_currency.py`, this check is red by design for any run whose map predates the
classifier, and a gate that is red for three recorded runs is a gate agents learn to
ignore. The freshness question belongs to the run being worked, so the command is a
per-round door named in `AGENTS.md`; a run cites its map only after
`role_map_build --check` exits 0.

## Limits

- The rebuild costs a full scan; `--auto` reads the newest run's `ROLE-MAP.tsv`, so a run
  that is not worked on is not gated.
- A `ROLE-MAP.tsv` that predates the current classifier is stale: rebuild before citing an
  actor census from it, and let `role_map_build --check` decide (it exits 1 on a stale map).
- Reachability of an `unknown` row (an `internal`/`private` body) is a separate question,
  answered by `scripts/reach.py`, not by this classifier.
