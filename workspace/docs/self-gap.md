# Self-gap: what this environment lacks vs the corpus

Measured, not asserted. `read %` = how much of a tag's corpus was actually read
to derive the requirement. Low coverage is the environment's own shortfall.

Counts are **tag-links** (one finding can carry several tags), not unique
findings: 90,310 tag-links over 53,408 tagged findings (73,863 rows total).

| tag | tag-links | read | in evidence | read % |
|---|---|---|---|---|
| Access Control | 6218 | 1000 | 30 | 16.1% |
| Centralization | 1315 | 1000 | 30 | 76.0% |
| Cross Chain | 5898 | 1000 | 30 | 17.0% |
| Denial of Service | 6104 | 1000 | 30 | 16.4% |
| Event / Logging | 2555 | 1000 | 30 | 39.1% |
| Fee Manipulation | 1386 | 1000 | 30 | 72.2% |
| First Depositor | 682 | 682 | 30 | 100.0% |
| Flash Loan | 797 | 797 | 30 | 100.0% |
| Front-Running | 3034 | 1000 | 30 | 33.0% |
| Governance | 9214 | 1000 | 30 | 10.9% |
| Hardcoded Address | 1186 | 1000 | 30 | 84.3% |
| Initialization | 4615 | 1000 | 30 | 21.7% |
| Integer Overflow | 3461 | 1000 | 30 | 28.9% |
| Liquidation | 3904 | 1000 | 30 | 25.6% |
| Missing Check | 1186 | 1000 | 30 | 84.3% |
| Oracle Manipulation | 4931 | 1000 | 30 | 20.3% |
| Precision Loss | 4959 | 1000 | 30 | 20.2% |
| Proxy / Upgrade | 13544 | 1000 | 30 | 7.4% |
| Race Condition | 647 | 647 | 30 | 100.0% |
| Reentrancy | 1913 | 1000 | 30 | 52.3% |
| Replay Attack | 446 | 446 | 30 | 100.0% |
| Selfdestruct | 212 | 212 | 30 | 100.0% |
| Signature Verification | 3884 | 1000 | 30 | 25.7% |
| Slippage | 4973 | 1000 | 30 | 20.1% |
| Storage Collision | 285 | 285 | 30 | 100.0% |
| Type Casting | 414 | 414 | 30 | 100.0% |
| Unchecked Return Value | 258 | 258 | 30 | 100.0% |
| Weird ERC20 | 1817 | 1000 | 30 | 55.0% |
| Wrong Math | 472 | 472 | 30 | 100.0% |

**Coverage: 24213 of 90310 tag-links read (26.81%).**

## Gaps

- Every tag has exactly one derived requirement; the corpus supports many more.
- Requirement wording comes from one highest-impact finding per tag; it is a seed, not a taxonomy.
- `knowledge/corpus/` holds only the cited excerpts; the full bodies were not read.
- The imported `knowledge/` and `checklist/` trees are quarantined, not used.

## Next

- Raise `FORGE_READ_PER_TAG` / `FORGE_BODY_PER_TAG` and re-run to shrink the gap.
- Split each tag into mechanism sub-requirements from the read bodies.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause. Deleting that sentence is a defect.
