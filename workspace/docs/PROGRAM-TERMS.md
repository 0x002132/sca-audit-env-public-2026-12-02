# Program terms — the payout framework as data, and a claim banded by it

A program publishes a severity × likelihood matrix, modifiers, a rounding step, a floor and a cap,
and a handful of resolution rules ("theft outranks freeze", "a capped loss is banded by the cap",
"an admin-only bug is the lowest tier unless an external path reaches the role"). Those rules demote
claims that a class name would have carried, so they are data here, not prose.

`program_terms` (`plugins/dsh-program-terms/index.js`) is the reader and the bander.
`claim_judge` step 4b refuses a claim whose own program has no terms file, or whose payout is not
positive.

## Actions

| action | what it does | refusal |
|---|---|---|
| `scan` | reads a framework page (`text`, `file` or `url`) into `config/program-terms/<slug>.json` — severity tiers, likelihood tiers, the matrix, modifiers, rounding (step/ties/floor/cap), and the classification rules | refuses when a tier row, a matrix cell, the rounding step, the floor or the cap is missing |
| `band` | applies the framework to `severity`, `likelihood`, `modifiers`, `theft`, `freeze`, `admin_only`, `external_path_to_role`, and prints the payout with every step | refuses an unknown slug or an unreadable tier file |
| `check` | validates a recorded file (`complete — 4 severity x 3 likelihood, floor=$500 cap=$100000 step=$500`) | refuses an incomplete file |
| `list` | the programs whose framework is recorded | — |

## Recorded today

`config/program-terms/relay.json` — scanned from the program's own page:

```
matrix            S4 100000 50000 20000 / S3 30000 15000 7500 / S2 10000 5000 2000 / S1 2000 1000 500
rounding          nearest=500 ties=up floor=500 cap=100000
freeze drop       likelihood -1, floored at L1 (unless the freeze is a step toward theft)
modifiers         0.5 .. 1.5, fixed list
rules             theft outranks freeze; instant outranks slow; a capped loss is banded by the cap;
                  admin-only is S1 and payable only with an external path to the role
```

`program_terms action=check slug=relay` → `complete — 4 severity x 3 likelihood, floor=$500 cap=$100000 step=$500`.
The scan is reproduced: the recorded matrix equals the page's matrix (`matrix_equal=true`), which is
the check that the column order was read from the matrix header and not from a sorted key list.

## Banded examples (executed)

| severity | likelihood | flags | payout | why |
|---|---|---|---|---|
| S3 | L3 | theft | `$7,500` | base cell |
| S4 | L3 | freeze | `$50,000` | the freeze drops likelihood to L2 first |
| S4 | L3 | admin_only, no external path | `$2,000` | admin-only is S1 regardless of the damage |
| S3 | L2 | modifier `0.5` | `$7,500` | 15000 × 0.5 |

## What a claim must carry (step 4b)

```
program_severity=S1..S4      program_likelihood=L1..L3      (read from the program's own page)
modifiers=<comma-separated keys or factors>                theft= / freeze=
admin_only= / external_path_to_role=                        (the two rules that move a tier)
```

The claim is refused when the run has no `PROGRAM.txt`, when the recorded framework has no terms for
its slug, or when the framework bands the harm at `$0`. A band is not a payout: `S4` at `L1` pays
`$20,000` while `S3` at `L3` pays `$30,000`, so the likelihood argument is part of the claim.

## Adding a program

The framework page is fetched, never remembered: `program_terms action=scan url=<page> slug=<program>`
writes the file, `action=check` proves it is complete, and the page itself is the receipt (URL, fetch
time, bytes, sha256 are written into the JSON header). A second copy of one framework is a
duplication: one file per program, rewritten by a re-scan.
