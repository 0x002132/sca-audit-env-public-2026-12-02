package analyze

import "testing"

func TestClassifyRecoveryKindExcludesCryptoRecovery(t *testing.T) {
	shouldRescue := []string{
		"recoverLargeState",
		"recoverERC20",
		"recoverFunds",
		"recoverStuckTokens",
	}
	for _, fn := range shouldRescue {
		if got := classifyRecoveryKind(fn); got != "rescue" {
			t.Errorf("classifyRecoveryKind(%q) = %q, want %q", fn, got, "rescue")
		}
	}

	shouldExclude := []string{
		"ecrecover",
		"ecrecovery",
		"tryRecover",
		"recover",
		"recover_address",
		"recoverAddress",
		"recover_public_key",
		"recoverPublicKey",
		"recover_key",
		"recoverKey",
		"recoverSigner",
		"recoverFromSignature",
		"recover_v_r_s",
		"recover_r_vs",
	}
	for _, fn := range shouldExclude {
		if got := classifyRecoveryKind(fn); got != "" {
			t.Errorf("classifyRecoveryKind(%q) = %q, want empty (crypto recovery excluded)", fn, got)
		}
	}
}
