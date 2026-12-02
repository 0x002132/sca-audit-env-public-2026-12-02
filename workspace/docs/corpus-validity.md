# Is the corpus valid? What the 32k number actually counts

Measured on 2026-11-11 from `.dsh/audit-data/solodit.db` through
`scripts/audit_brain.py` (read-only). Every number here is a command output, not
an estimate.

## The number

```
findings            73,863
HIGH                10,602
MEDIUM              20,776
CRITICAL             1,043
HIGH+MEDIUM+CRIT     32,421   ← this is the "32k"
LOW                 29,177
GAS                  7,191
UNKNOWN              4,237
INSIGHT                837
untagged            20,455   (27.7% of all rows)
untagged, no CHM     6,565
```

So "32k high/medium/critical" is true, and it is a count of **report rows**, not of
validated vulnerabilities. Three different questions hide behind the word "valid":

| question | answer | how it was measured |
|---|---|---|
| Was it accepted by someone at the time? | Yes, by construction — the corpus is scraped from published contest and audit reports | schema fields `protocol`, `source` (Code4rena, Sherlock...), `report date`, `link` |
| Does it carry enough evidence to be re-checked? | Mostly: 6/6 sampled bodies contain code fragments, 5/6 mention a test or PoC, 0/6 of that sample carried a `file.sol#line` anchor in the extracted text | `audit_brain.py finding --id <id>`, six HIGH/MEDIUM rows |
| Is it a real bug **on our target**? | Unknown for every row until the target code is executed | round9: 14 `has-finding` claims, 0 closed cells, gate exit 1 |

## The row that proves rows are not bugs

Finding `28564` is titled **"[N-24] Non-exploitable reentrancies"** — the report says
in its own title that it is not exploitable. It sits in the corpus with impact LOW
and is returned by an FTS query for "reentrancy". That is the corpus working as
designed: it indexes what auditors wrote, including their own dismissals.

Duplicate concentration in a 200-row top-ranked sample (4 queries × 50, drain-themed):

```
sampled 200 · distinct titles 194 · duplicate rows 6 · dup share 0.03
```

The same Vader redemption finding appears twice (`55875`, `56033`) under different
protocol names because two contest entries were imported. The sample is the
top-ranked slice, so 3% is a floor, not the corpus-wide rate — measuring the true
rate needs a distinct-report key that the schema does not currently expose.

## Consequence for the workflow

`AGENTS.md` rule 5 already says the corpus is a hypothesis, never proof. The
measurement above is why that rule is not pedantry:

- A corpus row can only tell you **where to look** and **what shape the failure takes**.
- It cannot tell you whether the guard in *our* checkout is the one that ran at the
  time of the report, whether the fork differs, or whether the value is reachable.
- The only evidence that survives is a timeline executed against the pinned commit,
  with two actors and a failing assertion.

## What this means for assumptions

An assumption that could have been written without opening the target is a belief,
not an assumption. The test is mechanical: if the sentence is still true when you
replace the target with a different protocol, it is a belief.

Good: "`Aqua.dock()` credits `balanceOf[maker][token]` before the token transfer
returns, so a token that re-enters `pull` sees the credit twice (`src/Aqua.sol:NNN`)."
Bad: "External calls can re-enter."

The checker is `python scripts/assumptions.py check <file>`; it refuses a line that
has no `file:line` inside the target, no named actor, or no falsifier.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause. Deleting that sentence is a defect.
