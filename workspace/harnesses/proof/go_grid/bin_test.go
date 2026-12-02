package bin

import (
	"math/rand"
	"testing"
	"testing/quick"
)

func TestDepositWithdrawNoGain(t *testing.T) {
	prop := func(a uint32, b uint32) bool {
		bin := New()
		if a == 0 && b == 0 {
			return true
		}
		before := bin.Value()
		bin.Deposit(uint64(a%100000)+1, uint64(b%100000)+1)
		bin.WithdrawAll()
		return bin.Value() <= before && bin.Shares == 0
	}
	if err := quick.Check(prop, &quick.Config{MaxCount: 4096, Rand: rand.New(rand.NewSource(1))}); err != nil {
		t.Fatal(err)
	}
}
