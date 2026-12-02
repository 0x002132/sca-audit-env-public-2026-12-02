# Seam catalogue — the small gaps the four submitted reports caught and the runs missed

Built 2026-11-17 from the four HackenProof submissions the operator attached (ember queue
freeze, swap-vm opcode divergence, 1inch ERC-721 proxy, nado slow-mode fees). Every seam here
was found by a submission while this session's runs on the SAME targets missed it. The
catalogue exists so the misses stop being repeatable.

## The four seams (V15-V18 in the mismatch vocabulary)

| id | seam | the report | what the runs missed | probe |
|---|---|---|---|---|
| V15 | one engine, two instruction tables: the same byte string executes different instructions on two routers whose opcode tables disagree above slot 16 | swap-vm AquaOpcodes 35 entries vs Opcodes 46 | the runs audited fees, ordering and rate; nobody diffed the two tables | diff every opcode table pair slot by slot; feed one program to both routers and compare the instruction trace |
| V16 | a deliberately-ignored argument that is safe for exactly one value: ERC721Proxy ignores makingAmount, which is only safe while it equals 1 | 1inch 4.3.4 ERC721Proxy | the runs covered LOP fills and farming; the proxy extensions' ignored argument was never probed at values other than the documented one | for every argument the code ignores, run it at every value the type allows; the documented assumption is the test case |
| V17 | a write-only accumulator: fees or amounts credited to a contract that has no withdrawal path | nado Endpoint slowModeFees | the runs covered the pool, the settlement and the health check; the fee accumulator was never asked where it exits | grep every `+=` on a state variable and follow it to its reads; a variable read by nobody is a lock |
| V18 | an unbounded per-owner collection scan: settling one entry costs O(n) over an array nobody bounds | ember WithdrawalQueueLib | the runs audited conversion math and admin surface; the queue's settle cost was never measured | measure the settle path at array sizes 1, 100, 1000; a linear scan with no skip path is a freeze waiting for the gas limit |

## What made the four true positives (the accuracy recipe)

1. **Storage-proven facts, not reasoning**: nado's lock is `balanceOf(Endpoint) == slowModeFees` to the last digit; certainty 100%.
2. **Permanence measured over time**: a 31-point storage timeline over 10 months, monotonic, zero withdrawals.
3. **The deployed code named**: the limit-order protocol address and the release that ships the proxies.
4. **The duplicate check before submitting**: the 4.3.4 release review's known-issues list read line by line; the claim states which files it names.
5. **A control that removes the harm**: the same flow reverts as `PartialFillNotAllowed` when the maker disables partial fills; the V1 path still works, which is exactly why the nado claim is Medium and not Critical.
6. **The band follows the loss owner**: user principal freeze = Critical class; protocol-owned lock = Medium; feature denial with cost = Medium. The reports say which class and why, in one sentence each.

## Why the runs missed them (the blind side, named)

The runs tested the mechanism registry's 27 items — rates, fees, nonces, rounding. The four seams
are not mechanism failures; they are **structural small gaps**: a second table, an ignored
argument, a variable with no reader, an array with no bound. The registry asks "does the
mechanism hold"; nobody asked "does the structure admit a state nobody planned for". The
probe list above is the missing question, and it is now in `config/triage-lessons.tsv` as
target-independent rules (rule 24), so every later target gets asked.

## The realization (2026-11-17, operator challenge)

All four attached HackenProof reports were closed by the venue (Duplicate / Informative /
Not-applicable) with the same grounds that refused 14 workspace candidates: maker-side, only
the actor harmed, fee-as-designed. The findings that survived the same night share one
property: the harm lands on a third party who signs nothing. A finding lives or dies by WHO
the harm lands on and WHO triggers it, not by which mechanism it touches. The second lesson
is about the auditor: every self-inflicted error this session (deleting without research,
half-deleting verification, fabricated output, a test sold as a PoC) became a gate after the
operator caught it - impact_check, venue_gate, the format lint, the focused-PoC rule. Depth
is measurable: the two-flow matrix became three-flow (a passive victim must be named first),
the signer became an actor whose invariants are service-assumed not code-enforced, and the
impact formula moved from prose to an executed N=3 measurement agreed by two independent runs.
