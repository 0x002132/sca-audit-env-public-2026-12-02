#!/usr/bin/env python3
"""interaction_matrix — make the invisible visible: the interleaving matrix of two flows.

Why this exists (operator 2026-11-17): the valid findings hide in the WINDOW between two
steps of another actor's flow, where no single function is wrong. A per-bounds probe cannot
see that; a matrix can. This prints every legal ordering of two flows and marks the cells
where one order moves value and the reverse does not — the finding-shaped cells (the T-18
control is exactly a reversed cell).

usage: interaction_matrix.py --flow-a "deposit" --steps-a "observe rate,mint shares" \
                             --flow-b "correction" --steps-b "interval elapses,write rate" \
                             [--asset "the holders claim"] [--actor "a passive holder"]
exit 0 always: it prints the matrix; the judgment (which cell to execute) stays with the agent.
"""
import argparse
import itertools


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--flow-a", required=True)
    ap.add_argument("--steps-a", required=True, help="comma-separated steps of flow A")
    ap.add_argument("--flow-b", required=True)
    ap.add_argument("--steps-b", required=True, help="comma-separated steps of flow B")
    ap.add_argument("--flow-c", default="", help="optional third flow: the passive victim's own flow")
    ap.add_argument("--steps-c", default="", help="comma-separated steps of flow C")
    ap.add_argument("--asset", default="the value at stake")
    ap.add_argument("--actor", default="an actor who signs nothing")
    a = ap.parse_args()
    sa = [s.strip() for s in a.steps_a.split(",") if s.strip()]
    sb = [s.strip() for s in a.steps_b.split(",") if s.strip()]
    print(f"## interaction matrix: {a.flow_a} x {a.flow_b}")
    print(f"asset: {a.asset} | the actor who must not be harmed: {a.actor}")
    print()
    print(f"| # | ordering | the window it opens | verdict to fill |")
    print(f"|---|---|---|---|")
    n = 0
    # whole-flow orderings: A then B, B then A, and every single interleaving of steps
    n += 1
    print(f"| {n} | {a.flow_a} fully before {a.flow_b} | none (the control) | expect: no delta |")
    n += 1
    print(f"| {n} | {a.flow_b} fully before {a.flow_a} | none (the mirror) | expect: no delta |")
    for ia in range(1, len(sa)):
        # A's first ia steps, then all of B, then A's rest: the window is B inside A
        head, tail = sa[:ia], sa[ia:]
        n += 1
        window = f"{a.flow_b} lands between `{' -> '.join(head)}` and `{' -> '.join(tail)}`"
        print(f"| {n} | {' -> '.join(head)} >> [{a.flow_b}] >> {' -> '.join(tail)} | {window} | EXECUTE THIS CELL |")
    for ib in range(1, len(sb)):
        head, tail = sb[:ib], sb[ib:]
        n += 1
        window = f"{a.flow_a} lands between `{' -> '.join(head)}` and `{' -> '.join(tail)}`"
        print(f"| {n} | {' -> '.join(head)} >> [{a.flow_a}] >> {' -> '.join(tail)} | {window} | EXECUTE THIS CELL |")
    if a.flow_c and a.steps_c:
        sc = [x.strip() for x in a.steps_c.split(",") if x.strip()]
        print()
        print(f"### third flow (the passive actor): {a.flow_c}")
        print(f"| # | the three-flow interleaving | the window it opens | verdict to fill |")
        print(f"|---|---|---|---|")
        for ic in range(len(sc) + 1):
            head, tail = sc[:ic], sc[ic:]
            n += 1
            where = f"{a.flow_a} x {a.flow_b} land inside {a.flow_c} between `{' -> '.join(head) or '(start)'}` and `{' -> '.join(tail) or '(end)'}`"
            print(f"| {n} | {a.flow_c}: {' -> '.join(head) or '(start)'} >> [{a.flow_a} x {a.flow_b}] >> {' -> '.join(tail) or '(end)'} | {where} | EXECUTE THIS CELL if one ordering moves value onto the passive actor |")
    print()
    print("next: execute each EXECUTE-THIS-CELL row at -vvvv with the reversed ordering as the")
    print("control; a cell whose reversal removes the delta is the finding-shaped row.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
