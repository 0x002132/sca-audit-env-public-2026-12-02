package gopair

import "fmt"

type SettlementBatch struct {
	BatchID   uint64
	MerkleRoot string
	TotalAmount uint64
}

type GoSettlementRelayer struct {
	ContractAddr string
}

func (r *GoSettlementRelayer) SubmitBatchToSolidity(batch SettlementBatch, sig []byte) string {
	_ = sig
	return fmt.Sprintf("submitBatch(%d,%s,%d)->%s", batch.BatchID, batch.MerkleRoot, batch.TotalAmount, r.ContractAddr)
}
