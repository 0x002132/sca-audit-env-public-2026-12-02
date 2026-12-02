package analyze

import (
	"testing"

	"ase/ir"
)

func TestSolStorageOrderAndPacking(t *testing.T) {
	bases := map[string][]string{
		"Init": {},
		"Own":  {"Init"},
		"Impl": {"Own"},
	}
	order := SolStorageOrder("Impl", bases)
	want := []string{"Init", "Own", "Impl"}
	if len(order) != len(want) {
		t.Fatalf("got %v want %v", order, want)
	}
	for i := range want {
		if order[i] != want[i] {
			t.Errorf("order[%d] = %s, want %s", i, order[i], want[i])
		}
	}

	vars := map[string][]ir.StorageFieldIR{
		"Init": {{VarName: "initialized", VarType: "uint8", Line: 1}},
		"Own":  {{VarName: "owner", VarType: "address", Line: 2}},
		"Impl": {
			{VarName: "CONST", VarType: "uint256", IsConstantOrImmut: true, Line: 3},
			{VarName: "count", VarType: "uint256", Line: 4},
		},
	}
	layout := ComputeEVMContractLayout("Impl", 1, order, vars, nil, map[string]bool{}, map[string]bool{})
	if len(layout) != 3 {
		t.Fatalf("expected 3 storage fields (constant excluded), got %d", len(layout))
	}
	if layout[0].SlotIndex != 0 || layout[1].SlotIndex != 0 || !layout[1].IsPacked {
		t.Errorf("expected initialized+owner packed in slot 0, got %+v %+v", layout[0], layout[1])
	}
	if layout[2].SlotIndex != 1 {
		t.Errorf("expected count in slot 1, got %+v", layout[2])
	}
}

func TestEVMTypeSizeAndContractAddressPacking(t *testing.T) {
	if sz, dyn, arr := EVMTypeSize("address payable", nil); sz != 20 || dyn || arr {
		t.Fatalf("expected address payable=20, got sz=%d dyn=%v arr=%v", sz, dyn, arr)
	}
	if sz, dyn, arr := EVMTypeSize("IERC20", nil); sz != 20 || dyn || arr {
		t.Fatalf("expected IERC20=20, got sz=%d dyn=%v arr=%v", sz, dyn, arr)
	}

	order := []string{"Router"}
	vars := map[string][]ir.StorageFieldIR{
		"Router": {
			{VarName: "hub", VarType: "RelayHub", Line: 1},
			{VarName: "fee", VarType: "uint96", Line: 2},
		},
	}
	addrTypes := map[string]bool{"RelayHub": true}
	layout := ComputeEVMContractLayout("Router", 10, order, vars, nil, map[string]bool{}, addrTypes)
	if len(layout) != 2 {
		t.Fatalf("expected 2 fields, got %d", len(layout))
	}
	if layout[0].SlotIndex != 0 || layout[0].ByteOffset != 0 || layout[0].ByteSize != 20 || !layout[0].IsPacked {
		t.Fatalf("unexpected hub slot: %+v", layout[0])
	}
	if layout[1].SlotIndex != 0 || layout[1].ByteOffset != 20 || layout[1].ByteSize != 12 || !layout[1].IsPacked {
		t.Fatalf("unexpected fee slot: %+v", layout[1])
	}
}
