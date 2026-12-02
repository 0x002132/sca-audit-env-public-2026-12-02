# Sources — research first, then manage it, then insert it

Operator 2026-11-25: *"riset semua datanya ke internet baru di kelola dan di nilai dan dimasukkan"* —
every datum that the code cannot state is fetched from the internet first, then scored, and only then
inserted into the run. An `unknown:` settled by an opinion is not settled.

Two tools carry it: `external_fact` (`plugins/dsh-program-terms/index.js`) fetches and records;
`blind_guard` check 3j and `claim_judge` step 5c refuse a run or a claim that skipped the record.

## The record

`external_fact run=<run> id=<slug> url=<page> question=<what is unknown> quote=<the sentence that settles it> verdict=settled`

writes `<run>/SOURCES/<id>.md` with `id`, `run`, `question`, `verdict`, `url`, `fetched_at`, `bytes`,
`sha256` and the quote. The quote is **verified against the fetched text**: a quote that does not
appear on the page is refused (`REFUSED — the quote is not in the fetched page`), which is what makes
the record evidence rather than a citation. `action=list` prints the run's records.

Fetch path: direct, then `https://r.jina.ai/<url>` when the site refuses the local resolver (measured:
`docs.relay.link` does not resolve here, `https://r.jina.ai/https://docs.relay.link/…` returns the page).

## What it is for

The questions a code read cannot answer, and that a blind audit silently assumes:

- **who holds which role** — owner, oracle signer, allocator, council, operator (the program's own
  trust model, not the repository's README);
- **what a deployed parameter is** — a fee, a cap, a threshold, a cooldown (a claim measured against a
  repository constant is measured against nothing);
- **which signer is authorised**, and what bounds a compromise;
- **what the program says is intended** — a documented design decision, a published audit scope, a
  venue rule that prices a class;
- **the type of program and the assets it holds** when `TARGET-TYPE.md` is being derived.

## The gates

- `blind_guard` check 3j: every `unknown:` line in `HYPOTHESES.md`/`COVERAGE.tsv` needs a settled
  record in `<run>/SOURCES/`, or a `research: waived=<n> reason=<…>` line in `MAP-NOTES.md`,
  `HYPOTHESES.md`, `CLOSE.md` or `ROUND-CLOSE.md`. Without it the run is BLIND and names
  `external_fact run=<run>`.
- `claim_judge` step 5c: a claim with `off_chain=true` or `settles=<id>` must resolve to a record whose
  `verdict: settled`; a missing record or an unsettled one refuses the claim.

## Records written so far (relay-critical run)

| id | question | quote (verified) | bytes / sha256 |
|---|---|---|---|
| `eip712-verifying-contract` | which address the EIP-712 domain binds | "address verifyingContract the address of the contract that will verify the signature" | 49,711 / `0951c36c432c…` |
| `relay-trust-model` | which component is the main trust-bearing one | "The Oracle is the main trust-bearing component." | 6,349 / `a3b433d9485a…` |
| `relay-depository-authorization` | who may authorise a depository withdrawal | "Only the registered Allocator can authorize withdrawals" | 6,349 / `a3b433d9485a…` |

A fabricate-only control was refused in the same test: quoting "the attestor signs the announced
amount while the vault measures the delta" against the EIP-712 page returns
`REFUSED — the quote is not in the fetched page`.

## The habit

A hypothesis that needs a fact the code does not hold is not a hypothesis yet: it is a
`research:` line naming the question, the page, and the sentence that would settle it. Fetch it, record
it, then argue. A run whose `SOURCES/` is empty and whose notes carry no `research: waived=` is a run
that decided by assumption.
