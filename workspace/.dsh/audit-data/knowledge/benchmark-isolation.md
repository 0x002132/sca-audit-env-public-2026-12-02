# Benchmark isolation

A run is only blind if the sandbox contains nothing the audit workspace produced.

## Sandbox source

Build from the commit, never the working tree:

    git -C <target> archive --format=tar HEAD | tar -x -C <sandbox>/target

Tracked test files are the repository's own and are legitimate context. Untracked files
are almost always ours: PoCs, probes, notes from earlier rounds. On v4lend the working
tree held 279 test files against 78 tracked, and every one of the 28 scored mechanisms had
a matching untracked PoC waiting in the sandbox.

Verify before every run:

    git -C <target> ls-files 'test/**/*.sol' | wc -l     # tracked
    find <sandbox>/target/test -name '*.sol' | wc -l      # must be equal

## Arm isolation

One race root per arm (`/tmp/opencode/race-<arm>/`), never a shared parent that an agent can
`ls`. Two arms converging on the same mechanism within minutes is either a real convergence
or a cross-read; timestamps can separate them only if the arms cannot see each other.

## Fair clock

Concurrent `forge build` on 10 cores starves the slower arm for minutes. Kill orphaned
`solc` processes from finished arms before starting the next, record load average, and
report time-to-artifact with the confound named.

## Scoring

Match a claim on its body (`title`, `invariant`, `mechanism_hint`, `harm`, `precondition`),
never the title alone. Two arms reporting the same bug scored 0/28 and 1/28 on wording,
which is a scorer defect, not a difference in discovery.
