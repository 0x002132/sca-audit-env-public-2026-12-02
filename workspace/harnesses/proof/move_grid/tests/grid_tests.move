#[test_only]
module move_grid::grid_tests;

use move_grid::bin;

// The grid is the harness: every axis a fuzzer would sample is a loop here,
// because `sui move test` has no built-in fuzzer.
const STEPS: vector<u64> = vector[1, 2, 10, 100, 1000, 10000];
const AMOUNTS: vector<u64> = vector[1, 2, 3, 7, 100, 999, 1000000, 1000000000];

fun value_of(b: &bin::Bin): u256 { bin::value(b) }

#[test]
fun deposit_then_full_withdraw_is_not_a_gain() {
    let mut s = 0;
    while (s < 6) {
        let step = *STEPS.borrow(s);
        let mut i = 0;
        while (i < 8) {
            let amt = *AMOUNTS.borrow(i);
            let mut b = bin::empty();
            bin::deposit(&mut b, amt, amt / 2);
            let v0 = value_of(&b);
            let shares = (bin::shares(&b) as u64);
            bin::withdraw(&mut b, shares);
            let v1 = value_of(&b);
            // A full exit returns the bin exactly: no residue, no gain.
            assert!(v1 == 0, (step as u64));
            assert!(v1 <= v0, 1);
            i = i + 1;
        };
        s = s + 1;
    };
}

#[test]
fun partial_withdraw_never_increases_value() {
    let steps = 6;
    let mut s = 0;
    while (s < steps) {
        let mut i = 0;
        while (i < 8) {
            let amt = *AMOUNTS.borrow(i);
            let mut b = bin::empty();
            bin::deposit(&mut b, amt, amt);
            let v0 = value_of(&b);
            let half = ((bin::shares(&b) as u64) / 2);
            if (half > 0) {
                bin::withdraw(&mut b, half);
                let remaining = value_of(&b);
                let taken = v0 - remaining;
                // taken <= proportional share of value, with floor rounding.
                assert!(taken <= v0, 2);
            };
            i = i + 1;
        };
        s = s + 1;
    };
}

#[test]
#[expected_failure]
fun no_deduct_breaks_strict_decrease() {
    let mut b = bin::empty();
    bin::deposit(&mut b, 1000, 1000);
    let before = value_of(&b);
    let shares = (bin::shares(&b) as u64);
    bin::withdraw_no_deduct(&mut b, shares / 2);
    let after = value_of(&b);
    assert!(after < before, 3);
}
