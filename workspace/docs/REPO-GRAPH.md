# Repo graph — the target as repositories, clusters, and file groups

A target is rarely one repository. `repo_graph` (`plugins/dsh-repo-graph/index.js`) discovers every
repository under a root (a `.git`, or any of 45+ manifest markers), counts its files per language
(~90 extensions; an extension it does not know is reported in `other_exts` instead of disappearing),
extracts the cross-repository edges with `file:line` evidence, clusters the repositories, and splits
each cluster into file groups. It writes `REPO-GRAPH.{json,tsv}`, `GROUPS.tsv`, `REPO-GROUPS.md`.

## Edges, and the three that were false

| kind | what it means | evidence |
|---|---|---|
| `manifest` | a dependency declared in a manifest (npm, Cargo, go.mod, Move.toml, composer, gem, maven, gradle, package.swift, pubspec, mix, clj/edn, cabal, foundry, Anchor) | `path:line` of the declaration |
| `path-dep` | a local path/workspace dependency | `path:line` |
| `import` | a source import in one of 15 ecosystem shapes, the language tagged in the evidence string | `path:line` |

Three false-positive rounds are why the graph is trusted only after measurement:

1. **vendored name tie** — `targets/1inch` vendors a package named `@openzeppelin/contracts` and ember
   depends on that name, so ember/nado/relay merged into the 1inch cluster. Fixed by the ownership
   rule below.
2. **bare directory alias** — a repo directory named `contracts` matched a package name `contracts`.
   Fixed: an alias key is the exact package name or its unscoped name only; a directory name resolves
   only a `path-dep`.
3. **surface mismatch** — group surfaces are repo-relative while ledger rows are written
   `targets/<repo>/…`, so the first `group_status` reported `covered=0`. Fixed by comparing up to three
   path suffixes (`tails()` + `coveredBy()`).

Ownership rule: a nested manifest is a package of a repository only when it is the repository's root
manifest, carries `"private": true`, or shares a non-stopword token with the repository name.

## Clusters and groups

Measured on the relay-critical surface
(`repo_graph source=targets out=audits/relay-critical-20261125 repos=relay-settlement,relay-periphery,relay-protocol-oracle,relay-kit,relay-depository,relay-protocol-sdk,relay-docs`):

```
repositories=7  edges=2  clusters=5  groups=91
C1  @relay-settlement/hub-monorepo + relay-protocol-oracle
C2  @reservoir0x/relay-protocol-sdk + relay-depository
C3  relay-docs   C4  relay-periphery   C5  relay-sdk-demo
```

Whole workspace: 15 repositories, 6 cross-repository edges, 10 clusters, 403 file groups.
`GROUPS.tsv` columns: `group_id, kind, cluster, repo, surface, files, languages, order, instruments`.

A surface segment in `test|tests|spec|mock|fixture|example|script|docs|deploy|bench|samples` is
`kind=context`, so `group_next` prefers a `file-group` over a test tree.

## The loop

```
group_status run=<run>            groups=91 covered=15 uncovered=76
group_next   run=<run>            the first uncovered non-context group in cluster order,
                                  with the exact team_register line and the eyes to call
arm per group                     team_register … mode=<differential|window|invariant|…>
merge                             scripts/merge_coverage.py into <run>/COVERAGE.tsv (Lead only)
seams                             when every group is covered, the next unit is a cross-repo
                                  edge from REPO-GRAPH.tsv, not a file
```

Measured `group_next` after the graph was written: `G4 cluster=C1 repo=@relay-settlement/hub-monorepo
surface=relay-settlement/packages/networks files=69 instruments=differential,quote,window`, with the
register line `team_register run=relay-critical-20261125 agent=<arm> mode=differential
files=relay-settlement/packages/networks`.

The graph is a selector, never a finding: a group is a unit of work, and a cluster is a claim about
which repositories share a trust boundary.
