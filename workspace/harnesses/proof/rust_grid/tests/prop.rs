use proptest::prelude::*;
use rust_grid::Bin;

proptest! {
    #![proptest_config(ProptestConfig::with_cases(2048))]
    #[test]
    fn deposit_withdraw_no_gain(a in 1u128..1_000_000, b in 1u128..1_000_000) {
        let mut bin = Bin::empty();
        let before = bin.value();
        bin.deposit(a, b);
        bin.withdraw_all();
        prop_assert!(bin.value() <= before);
        prop_assert_eq!(bin.shares, 0);
    }
}
