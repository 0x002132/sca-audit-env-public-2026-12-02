#[derive(Default, Debug, Clone)]
pub struct Bin {
    pub a: u128,
    pub b: u128,
    pub shares: u128,
}

impl Bin {
    pub fn empty() -> Self { Self::default() }
    pub fn value(&self) -> u128 { self.a + self.b }
    pub fn deposit(&mut self, a: u128, b: u128) {
        self.a += a; self.b += b; self.shares += a + b;
    }
    pub fn withdraw_all(&mut self) {
        if self.shares == 0 { return; }
        self.a -= self.a * self.shares / self.shares;
        self.b -= self.b * self.shares / self.shares;
        self.shares = 0;
    }
}
