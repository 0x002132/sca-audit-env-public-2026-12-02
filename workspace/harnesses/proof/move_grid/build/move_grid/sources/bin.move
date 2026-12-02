module move_grid::bin;

// The accounting shape a DLMM bin uses: value = a * price + (b << 64).
// Deposit mints a share; withdraw burns it. Rounding is floored on both sides.

const EAmount: u64 = 1;

public struct Bin has copy, drop {
    a: u128,
    b: u128,
    shares: u128,
}

public fun empty(): Bin {
    Bin { a: 0, b: 0, shares: 0 }
}

public fun shares(bin: &Bin): u128 { bin.shares }

public fun value(bin: &Bin): u256 {
    (bin.a as u256) * 1_000_000u256 + ((bin.b as u256) << 64)
}

public fun deposit(bin: &mut Bin, a: u64, b: u64) {
    assert!(a > 0 || b > 0, EAmount);
    bin.a = bin.a + (a as u128);
    bin.b = bin.b + (b as u128);
    bin.shares = bin.shares + (a as u128) + (b as u128);
}

public fun withdraw(bin: &mut Bin, shares: u64) {
    assert!((shares as u128) <= bin.shares, EAmount);
    let s = shares as u128;
    let ret_a = (bin.a * s) / bin.shares;
    let ret_b = (bin.b * s) / bin.shares;
    bin.a = bin.a - ret_a;
    bin.b = bin.b - ret_b;
    bin.shares = bin.shares - s;
}

// Negative control: burns shares without removing value from the bin.
// A property that checks "remaining value strictly decreased" must catch it.
public fun withdraw_no_deduct(bin: &mut Bin, shares: u64) {
    assert!((shares as u128) <= bin.shares, EAmount);
    bin.shares = bin.shares - (shares as u128);
}
