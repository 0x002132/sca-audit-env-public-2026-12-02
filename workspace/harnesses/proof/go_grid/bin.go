package bin

type Bin struct {
	A, B, Shares uint64
}

func New() *Bin { return &Bin{} }

func (b *Bin) Value() uint64 { return b.A + b.B }

func (b *Bin) Deposit(a, bb uint64) {
	b.A += a
	b.B += bb
	b.Shares += a + bb
}

func (b *Bin) WithdrawAll() {
	if b.Shares == 0 {
		return
	}
	// floor on both legs: the pool keeps the dust
	ra := b.A * b.Shares / b.Shares
	rb := b.B * b.Shares / b.Shares
	b.A -= ra
	b.B -= rb
	b.Shares = 0
}
