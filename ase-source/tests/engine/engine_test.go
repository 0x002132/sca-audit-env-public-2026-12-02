package engine_test

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"ase/analyze"
	"ase/indexer"
	"ase/store"
)

func fixturesDir(t *testing.T) string {
	t.Helper()
	wd, err := os.Getwd()
	if err != nil {
		t.Fatal(err)
	}
	dir := filepath.Join(wd, "fixtures")
	if _, err := os.Stat(dir); err != nil {
		t.Fatalf("fixtures dir missing at %s: %v", dir, err)
	}
	return dir
}

func TestPolyglotFixturesAndDeepAnalyzers(t *testing.T) {
	tmpDir := t.TempDir()
	dbPath := filepath.Join(tmpDir, "polyglot.db")

	summary, err := indexer.RunIndex(indexer.IndexOptions{
		Roots:  []string{fixturesDir(t)},
		DBPath: dbPath,
	})
	if err != nil {
		t.Fatalf("RunIndex failed: %v", err)
	}

	expectedLangs := []string{
		"solidity", "move", "rust", "cairo", "func",
		"typescript", "python", "go", "vyper", "sql", "shell", "json_abi",
	}
	for _, lang := range expectedLangs {
		if summary.Languages[lang] == 0 {
			t.Errorf("expected language %q to be indexed, got counts=%v", lang, summary.Languages)
		}
	}
	if summary.PeakRSSKB <= 0 {
		t.Errorf("expected positive peak_rss_kb, got %d", summary.PeakRSSKB)
	}

	db, err := store.Open(dbPath, true)
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()

	// 1. Verify Zero [:8] Truncation (>12 calls & >12 state writes in batchExecuteMany)
	cgBatch, err := db.QueryCallgraph("batchExecuteMany", "callees", 15, "")
	if err != nil {
		t.Fatal(err)
	}
	hop1Count := 0
	maxHop := 0
	for _, c := range cgBatch.Callees {
		if c.Hop == 1 {
			hop1Count++
		}
		if c.Hop > maxHop {
			maxHop = c.Hop
		}
	}
	if hop1Count < 14 {
		t.Errorf("truncation detected! expected >=14 direct callees from batchExecuteMany, got %d", hop1Count)
	}
	if maxHop < 5 {
		t.Errorf("expected multi-hop call chain >= 5 hops, got maxHop=%d", maxHop)
	}

	sfBatch, err := db.QueryStateflow("stepCount", "", false)
	if err != nil {
		t.Fatal(err)
	}
	if len(sfBatch.Transitions) < 14 {
		t.Errorf("truncation detected! expected >=14 state_flows for stepCount, got %d", len(sfBatch.Transitions))
	}

	// 2. Verify Interface Dispatch & Try/Catch tracking
	cgRoute, err := db.QueryCallgraph("routeViaInterface", "callees", 3, "")
	if err != nil {
		t.Fatal(err)
	}
	foundInterfaceDispatch := false
	for _, c := range cgRoute.Callees {
		if c.Name == "transform" && c.ResolutionStatus == "interface_dispatched" && c.IsInTryCatch {
			foundInterfaceDispatch = true
			break
		}
	}
	if !foundInterfaceDispatch {
		t.Errorf("expected interface_dispatched edge in try/catch to transform, got callees=%+v", cgRoute.Callees)
	}

	// 3. Verify EVM C3 MRO & Exact 32-Byte Slot Packing & Constant/Immutable Exclusion
	stor, err := db.QueryStorage("VaultImpl", "")
	if err != nil {
		t.Fatal(err)
	}
	if len(stor.Layouts) == 0 {
		t.Fatal("expected VaultImpl storage layout")
	}
	vl := stor.Layouts[0]
	expectedC3 := []string{"BaseOwnableUpgradeable", "VaultBase", "IVault", "VaultImpl"}
	if len(vl.C3MRO) != len(expectedC3) {
		t.Fatalf("unexpected C3 MRO: got %v want %v", vl.C3MRO, expectedC3)
	}
	for i := range expectedC3 {
		if vl.C3MRO[i] != expectedC3[i] {
			t.Errorf("C3[%d]: got %s want %s (full=%v)", i, vl.C3MRO[i], expectedC3[i], vl.C3MRO)
		}
	}
	slotByVar := make(map[string]store.StorageSlotRecord)
	for _, s := range vl.Slots {
		slotByVar[s.VarName] = s
	}
	if _, hasConst := slotByVar["MAX_BPS"]; hasConst {
		t.Errorf("constant MAX_BPS must not occupy storage slot")
	}
	if _, hasImmut := slotByVar["factory"]; hasImmut {
		t.Errorf("immutable factory must not occupy storage slot")
	}
	// owner (20B) + paused (1B) pack into slot 0
	if slotByVar["owner"].SlotIndex != 0 || slotByVar["paused"].SlotIndex != 0 || !slotByVar["paused"].IsPacked {
		t.Errorf("expected owner+paused packed in slot 0, got owner=%+v paused=%+v", slotByVar["owner"], slotByVar["paused"])
	}
	// capA (16B) + capB (16B) pack into slot 1
	if slotByVar["capA"].SlotIndex != 1 || slotByVar["capB"].SlotIndex != 1 || slotByVar["capB"].ByteOffset != 16 || !slotByVar["capB"].IsPacked {
		t.Errorf("expected capA+capB packed in slot 1, got capA=%+v capB=%+v", slotByVar["capA"], slotByVar["capB"])
	}
	// version (1B) + guardian (20B) pack into slot 2
	if slotByVar["version"].SlotIndex != 2 || slotByVar["guardian"].SlotIndex != 2 || slotByVar["guardian"].ByteOffset != 1 || !slotByVar["guardian"].IsPacked {
		t.Errorf("expected version+guardian packed in slot 2, got version=%+v guardian=%+v", slotByVar["version"], slotByVar["guardian"])
	}
	// nested struct mainPos.owner (20B) + mainPos.shares (12B) pack in slot 3, mainPos.debt in slot 4
	if slotByVar["mainPos.owner"].SlotIndex != 3 || slotByVar["mainPos.shares"].SlotIndex != 3 || slotByVar["mainPos.debt"].SlotIndex != 4 {
		t.Errorf("expected nested struct packing in slots 3..4, got owner=%+v shares=%+v debt=%+v",
			slotByVar["mainPos.owner"], slotByVar["mainPos.shares"], slotByVar["mainPos.debt"])
	}
	if len(vl.Collisions) == 0 {
		t.Errorf("expected non_gap_upgradeable_shadow warning on BaseOwnableUpgradeable")
	}

	// 4. Verify Recovery Paths & Independence Analysis
	rec, err := db.QueryRecovery("", "")
	if err != nil {
		t.Fatal(err)
	}
	var foundEmerg, foundRateWithdraw bool
	for _, r := range rec.RecoveryPaths {
		if r.FQN == "fixtures::VaultImpl::emergencyWithdraw" {
			foundEmerg = true
			if !r.IndependentOfCorruptedState || r.BlockedWhenPaused {
				t.Errorf("expected emergencyWithdraw to be independent and unblocked by pause, got %+v", r)
			}
		}
		if r.FQN == "fixtures::VaultImpl::withdrawWithRate" {
			foundRateWithdraw = true
			if r.IndependentOfCorruptedState || !r.BlockedWhenPaused {
				t.Errorf("expected withdrawWithRate to be pause-blocked and state-dependent, got %+v", r)
			}
		}
	}
	if !foundEmerg || !foundRateWithdraw {
		t.Errorf("missing expected recovery paths: emerg=%v rate=%v", foundEmerg, foundRateWithdraw)
	}

	// 5. Verify ALL 8 Seam Families
	seams, err := db.QuerySeams("", "", "")
	if err != nil {
		t.Fatal(err)
	}
	requiredSeamKinds := []string{
		"evm_abi_ts",
		"evm_event_ts",
		"anchor_idl_ts",
		"near_ext_contract",
		"near_ft_callback",
		"ton_opcode_ts",
		"ton_getter_ts",
		"move_bcs_bridge",
		"cairo_bridge",
		"bridge_domain_sep",
		"sql_orm_backend",
		"shell_cast_abi",
	}
	for _, sk := range requiredSeamKinds {
		if seams.ByKind[sk] == 0 {
			t.Errorf("expected seam kind %q to be linked, got by_kind=%v", sk, seams.ByKind)
		}
	}
}

func TestSolidityC3Diamond(t *testing.T) {
	// Diamond: contract D is B, C; contract B is A; contract C is A
	// In Solidity `is B, C`, C is more derived than B:
	// L[A] = [A], L[B] = [B, A], L[C] = [C, A], L[D] = [D, C, B, A] -> storage order: [A, B, C, D]
	bases := map[string][]string{
		"A": {},
		"B": {"A"},
		"C": {"A"},
		"D": {"B", "C"},
	}
	got := analyze.SolStorageOrder("D", bases)
	want := []string{"A", "B", "C", "D"}
	if len(got) != len(want) {
		t.Fatalf("got %v want %v", got, want)
	}
	for i := range want {
		if got[i] != want[i] {
			t.Errorf("index %d: got %s want %s (full=%v)", i, got[i], want[i], got)
		}
	}
}

func TestIncrementalStoragePreservationAndZeroChangeExit(t *testing.T) {
	tmpDir := t.TempDir()
	repoDir := filepath.Join(tmpDir, "repo")
	if err := os.MkdirAll(repoDir, 0o755); err != nil {
		t.Fatal(err)
	}
	vaultSrc, err := os.ReadFile(filepath.Join(fixturesDir(t), "Vault.sol"))
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(repoDir, "Vault.sol"), vaultSrc, 0o644); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(repoDir, "worker.py"), []byte("def ping():\n    return 1\n"), 0o644); err != nil {
		t.Fatal(err)
	}

	dbPath := filepath.Join(tmpDir, "inc.db")
	cold, err := indexer.RunIndex(indexer.IndexOptions{Roots: []string{repoDir}, DBPath: dbPath})
	if err != nil {
		t.Fatalf("cold index failed: %v", err)
	}

	readVaultSlots := func() []string {
		db, err := store.Open(dbPath, true)
		if err != nil {
			t.Fatal(err)
		}
		defer db.Close()
		stor, err := db.QueryStorage("VaultImpl", "")
		if err != nil {
			t.Fatal(err)
		}
		if len(stor.Layouts) != 1 {
			t.Fatalf("expected 1 VaultImpl layout, got %d", len(stor.Layouts))
		}
		var names []string
		for _, s := range stor.Layouts[0].Slots {
			names = append(names, fmt.Sprintf("%s@%d:%d:%d", s.VarName, s.SlotIndex, s.ByteOffset, s.ByteSize))
		}
		return names
	}
	coldSlots := readVaultSlots()

	// Touch unrelated python file and re-run --incremental
	if err := os.WriteFile(filepath.Join(repoDir, "worker.py"), []byte("def ping():\n    return 2\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	inc1, err := indexer.RunIndex(indexer.IndexOptions{Roots: []string{repoDir}, DBPath: dbPath, Incremental: true})
	if err != nil {
		t.Fatalf("incremental index failed: %v", err)
	}
	if inc1.FilesIndexed != 1 || inc1.StorageSlots != cold.StorageSlots {
		t.Fatalf("expected 1 file reindexed & identical storage_slots (%d vs %d), got %+v", cold.StorageSlots, inc1.StorageSlots, inc1)
	}
	afterTouchSlots := readVaultSlots()
	if strings.Join(coldSlots, "|") != strings.Join(afterTouchSlots, "|") {
		t.Fatalf("incremental storage corruption!\ncold:  %v\nafter: %v", coldSlots, afterTouchSlots)
	}

	// 0-change --incremental early exit
	inc0, err := indexer.RunIndex(indexer.IndexOptions{Roots: []string{repoDir}, DBPath: dbPath, Incremental: true})
	if err != nil {
		t.Fatalf("0-change incremental index failed: %v", err)
	}
	if inc0.FilesIndexed != 0 || inc0.FilesSkippedUnchanged != 2 || inc0.StorageSlots != cold.StorageSlots {
		t.Fatalf("expected 0-change early exit with 2 skipped, got %+v", inc0)
	}
}

func TestCrossContractStructScopingAndNestedStruct(t *testing.T) {
	tmpDir := t.TempDir()
	sol := `// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

contract C1 {
    struct Config {
        uint256 a;
        uint256 b;
    }
    Config public cfg1;
}

contract C2 {
    struct Config {
        uint128 x;
        uint128 y;
    }
    Config public cfg2;
}

contract NestedBig {
    struct InnerBig {
        uint256 a;
        uint256 b;
    }
    struct Outer {
        InnerBig inner;
        uint8 flag;
    }
    Outer public outerVar;
    uint256 public afterOuter;
}
`
	solPath := filepath.Join(tmpDir, "Structs.sol")
	if err := os.WriteFile(solPath, []byte(sol), 0o644); err != nil {
		t.Fatal(err)
	}
	dbPath := filepath.Join(tmpDir, "structs.db")
	if _, err := indexer.RunIndex(indexer.IndexOptions{Roots: []string{solPath}, DBPath: dbPath}); err != nil {
		t.Fatal(err)
	}
	db, err := store.Open(dbPath, true)
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()

	// Check C1 vs C2 Config scoping
	s1, err := db.QueryStorage("C1", "")
	if err != nil || len(s1.Layouts) != 1 || len(s1.Layouts[0].Slots) != 2 {
		t.Fatalf("expected C1 to have 2 slots (cfg1.a, cfg1.b), got %+v err=%v", s1, err)
	}
	if s1.Layouts[0].Slots[0].VarName != "cfg1.a" || s1.Layouts[0].Slots[0].ByteSize != 32 ||
		s1.Layouts[0].Slots[1].VarName != "cfg1.b" || s1.Layouts[0].Slots[1].SlotIndex != 1 {
		t.Fatalf("unexpected C1 slots: %+v", s1.Layouts[0].Slots)
	}

	s2, err := db.QueryStorage("C2", "")
	if err != nil || len(s2.Layouts) != 1 || len(s2.Layouts[0].Slots) != 2 {
		t.Fatalf("expected C2 to have 2 slots (cfg2.x, cfg2.y), got %+v err=%v", s2, err)
	}
	if s2.Layouts[0].Slots[0].VarName != "cfg2.x" || s2.Layouts[0].Slots[0].ByteSize != 16 ||
		s2.Layouts[0].Slots[1].VarName != "cfg2.y" || s2.Layouts[0].Slots[1].SlotIndex != 0 || s2.Layouts[0].Slots[1].ByteOffset != 16 {
		t.Fatalf("unexpected C2 slots: %+v", s2.Layouts[0].Slots)
	}

	// Check NestedBig multi-slot struct-in-struct
	sn, err := db.QueryStorage("NestedBig", "")
	if err != nil || len(sn.Layouts) != 1 {
		t.Fatalf("expected NestedBig layout, got %+v err=%v", sn, err)
	}
	byName := make(map[string]store.StorageSlotRecord)
	for _, sl := range sn.Layouts[0].Slots {
		byName[sl.VarName] = sl
	}
	if byName["outerVar.inner.a"].SlotIndex != 0 ||
		byName["outerVar.inner.b"].SlotIndex != 1 ||
		byName["outerVar.flag"].SlotIndex != 2 ||
		byName["afterOuter"].SlotIndex != 3 {
		t.Fatalf("unexpected NestedBig slot indices: %+v", sn.Layouts[0].Slots)
	}
}

func TestIncrementalDanglingEdgesAndInterfaceRedispatch(t *testing.T) {
	tmpDir := t.TempDir()
	repo := filepath.Join(tmpDir, "plug")
	if err := os.MkdirAll(repo, 0o755); err != nil {
		t.Fatal(err)
	}

	callerSol := `pragma solidity ^0.8.24;
interface IPlugin {
    function runPlugin(uint256 x) external returns (uint256);
}
contract Caller {
    function trigger(address p, uint256 x) external returns (uint256) {
        Lib.helper(x);
        return IPlugin(p).runPlugin(x);
    }
}
`
	libSol1 := `pragma solidity ^0.8.24;
library Lib {
    function helper(uint256 x) internal pure returns (uint256) { return x + 1; }
}
`
	oldPluginSol := `pragma solidity ^0.8.24;
contract OldPlugin is IPlugin {
    function runPlugin(uint256 x) external returns (uint256) { return x * 2; }
}
`
	if err := os.WriteFile(filepath.Join(repo, "Caller.sol"), []byte(callerSol), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(repo, "Lib.sol"), []byte(libSol1), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(repo, "OldPlugin.sol"), []byte(oldPluginSol), 0o644); err != nil {
		t.Fatal(err)
	}

	dbPath := filepath.Join(tmpDir, "plug.db")
	if _, err := indexer.RunIndex(indexer.IndexOptions{Roots: []string{repo}, DBPath: dbPath}); err != nil {
		t.Fatal(err)
	}

	// Mutate Lib.sol, delete OldPlugin.sol, add NewPlugin.sol
	libSol2 := `pragma solidity ^0.8.24;
library Lib {
    function helperV2(uint256 x) internal pure returns (uint256) { return x + 2; }
}
`
	newPluginSol := `pragma solidity ^0.8.24;
contract NewPlugin is IPlugin {
    function runPlugin(uint256 x) external returns (uint256) { return x * 3; }
}
`
	if err := os.WriteFile(filepath.Join(repo, "Lib.sol"), []byte(libSol2), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := os.Remove(filepath.Join(repo, "OldPlugin.sol")); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(repo, "NewPlugin.sol"), []byte(newPluginSol), 0o644); err != nil {
		t.Fatal(err)
	}

	if _, err := indexer.RunIndex(indexer.IndexOptions{Roots: []string{repo}, DBPath: dbPath, Incremental: true}); err != nil {
		t.Fatal(err)
	}

	db, err := store.Open(dbPath, true)
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()

	// Verify 0 dangling dst_symbol_id references
	st, err := db.Prepare(`SELECT COUNT(*) FROM edges e LEFT JOIN symbols s ON s.symbol_id = e.dst_symbol_id WHERE e.dst_symbol_id IS NOT NULL AND s.symbol_id IS NULL`)
	if err != nil {
		t.Fatal(err)
	}
	ok, err := st.Step()
	if err != nil || !ok {
		_ = st.Finalize()
		t.Fatalf("dangling check query failed: ok=%v err=%v", ok, err)
	}
	dangling := st.ColInt(0)
	_ = st.Finalize()
	if dangling != 0 {
		t.Fatalf("expected 0 dangling edges.dst_symbol_id, got %d", dangling)
	}

	// Verify NewPlugin::runPlugin is dispatched from unchanged Caller.sol and Lib.helper is in UnresolvedEdges
	cg, err := db.QueryCallgraph("trigger", "callees", 3, "")
	if err != nil {
		t.Fatal(err)
	}
	foundNewPlugin := false
	for _, c := range cg.Callees {
		if c.FQN == "plug::NewPlugin::runPlugin" && c.ResolutionStatus == "interface_dispatched" {
			foundNewPlugin = true
		}
		if strings.Contains(c.FQN, "OldPlugin") {
			t.Fatalf("unexpected stale OldPlugin callee: %+v", c)
		}
	}
	if !foundNewPlugin {
		t.Fatalf("expected plug::NewPlugin::runPlugin in callees, got %+v", cg.Callees)
	}
	foundUnresolvedHelper := false
	for _, u := range cg.UnresolvedEdges {
		if u.DstName == "helper" {
			foundUnresolvedHelper = true
		}
	}
	if !foundUnresolvedHelper {
		t.Fatalf("expected mutated Lib.helper to appear in unresolved_edges, got %+v", cg.UnresolvedEdges)
	}
}

func TestRecoveryTransitiveAndHelperAuthGuards(t *testing.T) {
	tmpDir := t.TempDir()
	sol := `pragma solidity ^0.8.24;

error Unauthorized();

contract RecAndGuards {
    address public owner;
    uint256 public exchangeRate;
    uint256 public secret;
    mapping(address => uint256) public balances;

    function _checkOwner() internal view {
        if (msg.sender != owner) {
            revert Unauthorized();
        }
    }

    function _calcAmount(uint256 shares) internal view returns (uint256) {
        return shares * exchangeRate;
    }

    function setSecretViaHelper(uint256 x) external {
        _checkOwner();
        secret = x;
    }

    function emergencyWithdrawIndirect(address to, uint256 shares) external {
        _checkOwner();
        uint256 amt = _calcAmount(shares);
        payable(to).transfer(amt);
    }

    function withdrawBalances(address to) external {
        uint256 amt = balances[msg.sender];
        balances[msg.sender] = 0;
        payable(to).transfer(amt);
    }
}
`
	solPath := filepath.Join(tmpDir, "RecGuards.sol")
	if err := os.WriteFile(solPath, []byte(sol), 0o644); err != nil {
		t.Fatal(err)
	}
	dbPath := filepath.Join(tmpDir, "rg.db")
	if _, err := indexer.RunIndex(indexer.IndexOptions{Roots: []string{solPath}, DBPath: dbPath}); err != nil {
		t.Fatal(err)
	}
	db, err := store.Open(dbPath, true)
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()

	// Check helper auth guard propagation on setSecretViaHelper
	cg, err := db.QueryCallgraph("setSecretViaHelper", "both", 2, "")
	if err != nil {
		t.Fatal(err)
	}
	if len(cg.RootSymbols) != 1 || cg.RootSymbols[0].IsUnprivilegedCallable {
		t.Fatalf("expected setSecretViaHelper is_unprivileged_callable=false via _checkOwner, got %+v", cg.RootSymbols)
	}

	// Check transitive recovery state dependence + balances
	rec, err := db.QueryRecovery("", "")
	if err != nil {
		t.Fatal(err)
	}
	byFQN := make(map[string]store.RecoveryRecord)
	for _, r := range rec.RecoveryPaths {
		byFQN[r.FQN] = r
	}
	ind, ok := byFQN[filepath.Base(tmpDir)+"::RecAndGuards::emergencyWithdrawIndirect"]
	if !ok {
		t.Fatalf("missing emergencyWithdrawIndirect in recovery_paths: %+v", byFQN)
	}
	if ind.IndependentOfCorruptedState {
		t.Fatalf("expected emergencyWithdrawIndirect to be state-dependent (transitive exchangeRate), got %+v", ind)
	}
	wb, ok := byFQN[filepath.Base(tmpDir)+"::RecAndGuards::withdrawBalances"]
	if !ok {
		t.Fatalf("missing withdrawBalances in recovery_paths: %+v", byFQN)
	}
	if wb.IndependentOfCorruptedState {
		t.Fatalf("expected withdrawBalances to be state-dependent (balances), got %+v", wb)
	}
}

func TestSolidityInterfaceCastNoDuplicateAndNoReturnsEdge(t *testing.T) {
	tmpDir := t.TempDir()
	dbPath := filepath.Join(tmpDir, "iface.db")
	if _, err := indexer.RunIndex(indexer.IndexOptions{
		Roots:  []string{filepath.Join(fixturesDir(t), "Vault.sol")},
		DBPath: dbPath,
	}); err != nil {
		t.Fatal(err)
	}
	db, err := store.Open(dbPath, true)
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()

	cg, err := db.QueryCallgraph("routeViaInterface", "callees", 2, "")
	if err != nil {
		t.Fatal(err)
	}
	transformEdges := 0
	for _, c := range cg.Callees {
		if c.Name == "transform" {
			transformEdges++
			if c.EdgeKind != "calls_interface" {
				t.Errorf("expected calls_interface edge to transform, got %+v", c)
			}
		}
	}
	if transformEdges == 0 {
		t.Fatalf("expected at least 1 interface edge to transform, got %+v", cg.Callees)
	}
	for _, u := range cg.UnresolvedEdges {
		if u.DstName == "returns" {
			t.Fatalf("spurious 'returns' call edge in unresolved_edges: %+v", u)
		}
	}
}

func TestSlicePayloadBudgetCrossRepoSeamsYarnSkipAndStatsSnapshot(t *testing.T) {
	tmpDir := t.TempDir()

	// 1. Two unrelated repos both defining/calling withdraw() + .yarn dir + hub contract
	repoA := filepath.Join(tmpDir, "repoA")
	repoB := filepath.Join(tmpDir, "repoB")
	yarnDir := filepath.Join(repoA, ".yarn", "releases")
	if err := os.MkdirAll(yarnDir, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.MkdirAll(repoB, 0o755); err != nil {
		t.Fatal(err)
	}

	// Huge .yarn bundle should be skipped
	if err := os.WriteFile(filepath.Join(yarnDir, "yarn-berry.cjs"), []byte("function withdraw() { return 1; }\n"), 0o644); err != nil {
		t.Fatal(err)
	}

	var solA strings.Builder
	solA.WriteString("pragma solidity ^0.8.24;\ncontract HubA {\n")
	for i := 0; i < 80; i++ {
		fmt.Fprintf(&solA, "    uint256 public slotVar%d;\n", i)
	}
	solA.WriteString("    function withdraw(uint256 x) external {\n")
	for i := 0; i < 120; i++ {
		fmt.Fprintf(&solA, "        _h%d(x);\n", i)
	}
	solA.WriteString("    }\n")
	for i := 0; i < 120; i++ {
		fmt.Fprintf(&solA, "    function _h%d(uint256 v) internal { slotVar%d += v; }\n", i, i%80)
	}
	solA.WriteString("}\n")
	if err := os.WriteFile(filepath.Join(repoA, "HubA.sol"), []byte(solA.String()), 0o644); err != nil {
		t.Fatal(err)
	}

	// Same-repo TS client referencing withdraw via viem ABI
	tsA := "import { parseAbi } from 'viem';\nexport const HUB_ABI = parseAbi([\n  \"function withdraw(uint256 x)\"\n]);\n"
	if err := os.WriteFile(filepath.Join(repoA, "clientA.ts"), []byte(tsA), 0o644); err != nil {
		t.Fatal(err)
	}

	// Unrelated repoB TS client also referencing withdraw via viem ABI (must NOT link across repos)
	tsB := "import { parseAbi } from 'viem';\nexport const OTHER_ABI = parseAbi([\n  \"function withdraw(uint256 x)\"\n]);\n"
	if err := os.WriteFile(filepath.Join(repoB, "clientB.ts"), []byte(tsB), 0o644); err != nil {
		t.Fatal(err)
	}

	dbPath := filepath.Join(tmpDir, "scale_guard.db")
	summary, err := indexer.RunIndex(indexer.IndexOptions{
		Roots:  []string{repoA, repoB},
		DBPath: dbPath,
	})
	if err != nil {
		t.Fatal(err)
	}
	// .yarn/releases/yarn-berry.cjs must be skipped: only HubA.sol, clientA.ts, clientB.ts = 3 files
	if summary.FilesIndexed != 3 {
		t.Fatalf("expected 3 indexed files (.yarn skipped), got %d (%v)", summary.FilesIndexed, summary.Languages)
	}

	db, err := store.Open(dbPath, true)
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()

	// Cross-repo seams: repoA::HubA::withdraw must NOT link to repoB::clientB::runB
	seams, err := db.QuerySeams("evm_abi_ts", "", "withdraw")
	if err != nil {
		t.Fatal(err)
	}
	for _, sm := range seams.Seams {
		if sm.ProducerRepo != sm.ConsumerRepo {
			t.Fatalf("unexpected cross-repo Cartesian evm_abi_ts seam: %+v", sm)
		}
	}
	if seams.Total == 0 {
		t.Fatalf("expected same-repo evm_abi_ts seam inside repoA")
	}

	// Strict <= 40 KB slice payload budget on HubA.withdraw
	sl, err := db.QuerySlice("withdraw", 3, 150, "repoA")
	if err != nil {
		t.Fatal(err)
	}
	encoded, err := json.MarshalIndent(sl, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	if len(encoded) > 40960 {
		t.Fatalf("QuerySlice payload exceeded 40 KB budget: %d bytes", len(encoded))
	}
	if sl.OmittedItems <= 0 {
		t.Fatalf("expected omitted_items > 0 when trimming 120 callees + 80 slots, got %d", sl.OmittedItems)
	}

	// Materialized L0 stats snapshot in meta
	snapJSON, err := db.GetMeta("stats_snapshot_json")
	if err != nil || snapJSON == "" {
		t.Fatalf("expected stats_snapshot_json in meta, got err=%v len=%d", err, len(snapJSON))
	}
	stats, err := db.QueryStats(dbPath)
	if err != nil || stats.FilesCount != 3 {
		t.Fatalf("unexpected QueryStats from materialized snapshot: %+v err=%v", stats, err)
	}
}

func TestDefectsABCEndToEnd(t *testing.T) {
	tmpDir := t.TempDir()

	// Repo 1: Vyper self.<fn>(), TS recoverLargeState, Go<->Solidity, NEAR<->Aurora, Solana->TS->EVM, Move 2024<->TS module isolation, Cairo<->Solidity, Hardhat/Ethers
	repo1 := filepath.Join(tmpDir, "poly_repo")
	if err := os.MkdirAll(repo1, 0o755); err != nil {
		t.Fatal(err)
	}
	write := func(rel, content string) {
		p := filepath.Join(repo1, rel)
		if err := os.MkdirAll(filepath.Dir(p), 0o755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(p, []byte(content), 0o644); err != nil {
			t.Fatal(err)
		}
	}

	// Defect A: Vyper self.<fn>
	write("vault.vy", `total_assets: public(uint256)
@internal
def _preview(x: uint256) -> uint256:
    return x + self.total_assets
@external
def deposit(x: uint256) -> uint256:
    return self._preview(x)
`)

	// Defect B: rescue vs crypto recover
	write("recovery.ts", `export interface Reg { totalProcessed: bigint; owner: string; }
export function recoverLargeState(reg: Reg, caller: string): bigint {
  if (caller !== reg.owner) throw new Error('auth');
  const v = reg.totalProcessed;
  reg.totalProcessed = 0n;
  return v;
}
`)
	write("ECDSA.sol", `pragma solidity ^0.8.20;
library ECDSA {
    function recover(bytes32 h, bytes memory sig) internal pure returns (address) { return address(0); }
    function tryRecover(bytes32 h, bytes memory sig) internal pure returns (address) { return address(0); }
    function recover_v_r_s(bytes32 h, uint8 v, bytes32 r, bytes32 s) internal pure returns (address) { return address(0); }
}
`)

	// Defect C1 + C2 + C4 + C5 + C6
	write("relayer.go", `package main
import "fmt"
func Relay(amt uint64) string { return fmt.Sprintf("submitBatch(%d)->0x1", amt) }
`)
	write("Spoke.sol", `pragma solidity ^0.8.20;
contract Spoke {
    function submitBatch(uint64 batchId) external {}
    function receiveFromNear(address sender, uint256 amt) external {}
    function withdrawToNear(bytes memory to, uint256 amt) external {
        assembly { let r := call(gas(), 0xe9217bc70b7ed1f598ddd3199e80b093fa71124f, 0, 0, 0, 0, 0) }
    }
    function sendToL2(uint256 to, uint256 sel, uint256[] calldata p) external {
        starknetCore.sendMessageToL2(to, sel, p);
    }
    function rescueFunds(address to) external {}
}
`)
	write("near.rs", `use near_sdk::{ext_contract, near};
#[ext_contract(ext_aurora)]
pub trait Aurora { fn receive_from_near(&mut self, sender: String, amt: u128); }
pub const ADDRESS: Address = make_address(0xe9217bc7, 0x0b7ed1f598ddd3199e80b093fa71124f);
pub const WITHDRAW_TO_NEAR_SELECTOR: [u8; 4] = [0x6b, 0x35, 0x18, 0x48];
`)
	write("mod_a.move", `module pkg::mod_a;
public entry fun run() {}
`)
	write("mod_b.move", `module pkg::mod_b;
public entry fun run() {}
`)
	write("sui_sdk.ts", `export function callModA(tx: any, pkg: string) {
  tx.moveCall({ target: ` + "`${pkg}::mod_a::run`" + `, arguments: [] });
}
`)
	write("bridge.cairo", `#[starknet::contract]
mod L2Bridge {
    #[l1_handler]
    fn on_deposit(ref self: ContractState) {}
}
`)
	write("spoke.test.ts", `import { ethers } from 'hardhat';
describe('Spoke', function () {
  it('rescues', async function () {
    const F = await ethers.getContractFactory('Spoke');
    const c = await F.deploy();
    await c.rescueFunds('0x0');
  });
});
`)

	// Repo 2: Unrelated repo with mod_a::run and precompile 0xe921... to verify cross-repo isolation
	repo2 := filepath.Join(tmpDir, "other_repo")
	if err := os.MkdirAll(repo2, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(repo2, "other_mod_a.move"), []byte("module pkg::mod_a;\npublic entry fun run() {}\n"), 0o644); err != nil {
		t.Fatal(err)
	}

	dbPath := filepath.Join(tmpDir, "defects.db")
	if _, err := indexer.RunIndex(indexer.IndexOptions{Roots: []string{repo1, repo2}, DBPath: dbPath}); err != nil {
		t.Fatal(err)
	}
	db, err := store.Open(dbPath, true)
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()

	// Verify Defect A
	cg, err := db.QueryCallgraph("deposit", "callees", 2, "poly_repo")
	if err != nil {
		t.Fatal(err)
	}
	foundPreview := false
	for _, c := range cg.Callees {
		if c.Name == "_preview" {
			foundPreview = true
		}
	}
	if !foundPreview {
		t.Fatalf("Defect A: expected _preview in deposit callees, got %+v", cg.Callees)
	}

	// Verify Defect B
	rec, err := db.QueryRecovery("", "")
	if err != nil {
		t.Fatal(err)
	}
	foundRecoverLarge := false
	for _, r := range rec.RecoveryPaths {
		if strings.Contains(r.FQN, "recoverLargeState") {
			foundRecoverLarge = true
		}
		if strings.Contains(r.FQN, "ECDSA") {
			t.Fatalf("Defect B: crypto ECDSA recovery leaked into recovery_paths: %+v", r)
		}
	}
	if !foundRecoverLarge {
		t.Fatalf("Defect B: recoverLargeState missing from recovery_paths: %+v", rec.RecoveryPaths)
	}

	// Verify Defect C seams + module/repo isolation
	seams, err := db.QuerySeams("", "", "")
	if err != nil {
		t.Fatal(err)
	}
	var gotGo, gotNear, gotPrecompile, gotSelector, gotMoveA, gotCairo, gotHardhat bool
	for _, sm := range seams.Seams {
		switch {
		case sm.SeamKind == "evm_abi_ts" && sm.SharedKey == "submitBatch":
			gotGo = true
		case sm.SeamKind == "near_ext_contract" && sm.SharedKey == "receive_from_near":
			gotNear = true
		case sm.SeamKind == "evm_precompile" && sm.SharedKey == "0xe9217bc70b7ed1f598ddd3199e80b093fa71124f":
			gotPrecompile = true
		case sm.SeamKind == "evm_abi_ts" && sm.SharedKey == "withdrawToNear":
			gotSelector = true
		case sm.SeamKind == "move_bcs_bridge" && sm.SharedKey == "run":
			if strings.Contains(sm.ProducerName, "mod_b") {
				t.Fatalf("Defect C4: Move module isolation failed, matched mod_b: %+v", sm)
			}
			if sm.ProducerRepo != sm.ConsumerRepo {
				t.Fatalf("Defect C4: Move TS cross-repo leakage: %+v", sm)
			}
			if strings.Contains(sm.ProducerName, "mod_a") {
				gotMoveA = true
			}
		case sm.SeamKind == "cairo_bridge" && sm.SharedKey == "starknet_l1_to_l2":
			gotCairo = true
		case sm.SeamKind == "evm_abi_ts" && sm.SharedKey == "rescueFunds":
			gotHardhat = true
		}
	}
	if !gotGo || !gotNear || !gotPrecompile || !gotSelector || !gotMoveA || !gotCairo || !gotHardhat {
		t.Fatalf("missing Defect C seams (go=%v near=%v pre=%v sel=%v move=%v cairo=%v hh=%v): %+v",
			gotGo, gotNear, gotPrecompile, gotSelector, gotMoveA, gotCairo, gotHardhat, seams.Seams)
	}
}

func TestSameNameContractStorageIsolationAndCrossFileC3(t *testing.T) {
	tmpDir := t.TempDir()
	repoA := filepath.Join(tmpDir, "repo_a")
	repoB := filepath.Join(tmpDir, "repo_b")
	write := func(base, rel, content string) {
		p := filepath.Join(base, rel)
		if err := os.MkdirAll(filepath.Dir(p), 0o755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(p, []byte(content), 0o644); err != nil {
			t.Fatal(err)
		}
	}

	// Cross-repo same-name Vault.sol + cross-file C3 inheritance in repo_a
	write(repoA, "BaseUpgradeable.sol", `pragma solidity ^0.8.24;
abstract contract BaseUpgradeable {
    address public owner;
}
`)
	write(repoA, "Vault.sol", `pragma solidity ^0.8.24;
import "./BaseUpgradeable.sol";
contract Vault is BaseUpgradeable {
    uint256 public repoAVar;
}
`)
	write(repoB, "Vault.sol", `pragma solidity ^0.8.24;
contract Vault {
    address public repoBAddr;
    uint96 public repoBPacked;
}
`)

	// Same-repo two RelayAllocator contracts (prod + test/v2)
	write(repoA, "contracts/RelayAllocator.sol", `pragma solidity ^0.8.24;
contract RelayAllocator {
    mapping(bytes32 => bool) public payloadBuilders;
    uint256 public prodCount;
}
`)
	write(repoA, "test/v2/RelayAllocator.sol", `pragma solidity ^0.8.24;
contract RelayAllocator {
    uint256 public v2Flag;
    mapping(bytes32 => bool) public payloadBuilders;
}
`)

	dbPath := filepath.Join(tmpDir, "isolated.db")
	if _, err := indexer.RunIndex(indexer.IndexOptions{Roots: []string{repoA, repoB}, DBPath: dbPath}); err != nil {
		t.Fatal(err)
	}
	db, err := store.Open(dbPath, true)
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()

	vaultStor, err := db.QueryStorage("Vault", "")
	if err != nil {
		t.Fatal(err)
	}
	if len(vaultStor.Layouts) != 2 {
		t.Fatalf("expected 2 separate Vault layouts (repo_a vs repo_b), got %d: %+v", len(vaultStor.Layouts), vaultStor.Layouts)
	}
	byFQN := make(map[string]store.StorageLayoutGroup)
	for _, lay := range vaultStor.Layouts {
		byFQN[lay.ContractFQN] = lay
	}
	va, okA := byFQN["repo_a::Vault"]
	vb, okB := byFQN["repo_b::Vault"]
	if !okA || !okB {
		t.Fatalf("expected repo_a::Vault and repo_b::Vault, got %+v", vaultStor.Layouts)
	}
	if va.ContractSymbolID == vb.ContractSymbolID || va.ContractSymbolID == 0 || vb.ContractSymbolID == 0 {
		t.Fatalf("expected distinct non-zero contract_symbol_ids, got %d vs %d", va.ContractSymbolID, vb.ContractSymbolID)
	}
	if len(va.C3MRO) != 2 || va.C3MRO[0] != "BaseUpgradeable" || va.C3MRO[1] != "Vault" {
		t.Fatalf("expected cross-file C3 MRO [BaseUpgradeable, Vault] for repo_a::Vault, got %v", va.C3MRO)
	}
	if len(va.Collisions) == 0 {
		t.Fatalf("expected non_gap_upgradeable_shadow collision warning for repo_a::Vault")
	}
	if len(va.Slots) != 2 || va.Slots[0].VarName != "owner" || va.Slots[1].VarName != "repoAVar" || va.Slots[1].SlotIndex != 1 {
		t.Fatalf("unexpected repo_a::Vault slots: %+v", va.Slots)
	}
	if len(vb.Slots) != 2 || vb.Slots[0].VarName != "repoBAddr" || vb.Slots[0].SlotIndex != 0 || vb.Slots[1].VarName != "repoBPacked" || vb.Slots[1].SlotIndex != 0 || vb.Slots[1].ByteOffset != 20 {
		t.Fatalf("unexpected repo_b::Vault slots: %+v", vb.Slots)
	}

	raStor, err := db.QueryStorage("RelayAllocator", "")
	if err != nil {
		t.Fatal(err)
	}
	if len(raStor.Layouts) != 2 {
		t.Fatalf("expected 2 separate RelayAllocator layouts, got %d: %+v", len(raStor.Layouts), raStor.Layouts)
	}
	for _, lay := range raStor.Layouts {
		if len(lay.Slots) != 2 {
			t.Fatalf("expected exactly 2 slots in unmerged RelayAllocator (%s), got %+v", lay.FilePath, lay.Slots)
		}
		seen := make(map[string]bool)
		for _, s := range lay.Slots {
			if seen[s.VarName] {
				t.Fatalf("duplicate slot %s in RelayAllocator %s", s.VarName, lay.FilePath)
			}
			seen[s.VarName] = true
		}
	}
}

func TestSolidityUDVTAndContractTypeWidth(t *testing.T) {
	tmpDir := t.TempDir()
	repo := filepath.Join(tmpDir, "udvt_repo")
	if err := os.MkdirAll(repo, 0o755); err != nil {
		t.Fatal(err)
	}
	hubSol := `pragma solidity ^0.8.24;
contract RelayHub {
    uint256 public id;
}
`
	marketSol := `pragma solidity ^0.8.24;
import "./RelayHub.sol";

type Price is uint128;

contract Market {
    type Qty is uint128;
    Price public price;
    uint128 public other;
    RelayHub public hub;
    uint96 public fee;
    Qty public qty;
}
`
	if err := os.WriteFile(filepath.Join(repo, "RelayHub.sol"), []byte(hubSol), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(repo, "Market.sol"), []byte(marketSol), 0o644); err != nil {
		t.Fatal(err)
	}

	dbPath := filepath.Join(tmpDir, "udvt.db")
	if _, err := indexer.RunIndex(indexer.IndexOptions{Roots: []string{repo}, DBPath: dbPath}); err != nil {
		t.Fatal(err)
	}
	db, err := store.Open(dbPath, true)
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()

	stor, err := db.QueryStorage("Market", "")
	if err != nil || len(stor.Layouts) != 1 {
		t.Fatalf("expected 1 Market layout, got %+v err=%v", stor, err)
	}
	byVar := make(map[string]store.StorageSlotRecord)
	for _, s := range stor.Layouts[0].Slots {
		byVar[s.VarName] = s
	}
	if byVar["price"].SlotIndex != 0 || byVar["price"].ByteOffset != 0 || byVar["price"].ByteSize != 16 || !byVar["price"].IsPacked {
		t.Fatalf("expected price (UDVT uint128) at slot 0 off 0 size 16 packed, got %+v", byVar["price"])
	}
	if byVar["other"].SlotIndex != 0 || byVar["other"].ByteOffset != 16 || byVar["other"].ByteSize != 16 || !byVar["other"].IsPacked {
		t.Fatalf("expected other at slot 0 off 16 size 16 packed, got %+v", byVar["other"])
	}
	if byVar["hub"].SlotIndex != 1 || byVar["hub"].ByteOffset != 0 || byVar["hub"].ByteSize != 20 || !byVar["hub"].IsPacked {
		t.Fatalf("expected hub (RelayHub) at slot 1 off 0 size 20 packed, got %+v", byVar["hub"])
	}
	if byVar["fee"].SlotIndex != 1 || byVar["fee"].ByteOffset != 20 || byVar["fee"].ByteSize != 12 || !byVar["fee"].IsPacked {
		t.Fatalf("expected fee (uint96) at slot 1 off 20 size 12 packed, got %+v", byVar["fee"])
	}
	if byVar["qty"].SlotIndex != 2 || byVar["qty"].ByteOffset != 0 || byVar["qty"].ByteSize != 16 {
		t.Fatalf("expected qty (contract-scoped UDVT uint128) at slot 2 off 0 size 16, got %+v", byVar["qty"])
	}
}

func TestMoveCapGuardAndHelperPropagation(t *testing.T) {
	tmpDir := t.TempDir()
	moveSrc := `module cap_app::vault {
    struct AdminCap has key { id: UID }
    struct Pool has key { id: UID, fee: u64 }

    public entry fun set_fee(_cap: &AdminCap, pool: &mut Pool, new_fee: u64) {
        pool.fee = new_fee;
    }

    fun _assert_admin(_cap: &AdminCap) {}

    public entry fun guarded_via_helper(cap: &AdminCap, pool: &mut Pool) {
        _assert_admin(cap);
    }

    public entry fun swap(pool: &mut Pool, ctx: &mut TxContext) {}
}
`
	movePath := filepath.Join(tmpDir, "vault.move")
	if err := os.WriteFile(movePath, []byte(moveSrc), 0o644); err != nil {
		t.Fatal(err)
	}
	dbPath := filepath.Join(tmpDir, "move_cap.db")
	if _, err := indexer.RunIndex(indexer.IndexOptions{Roots: []string{movePath}, DBPath: dbPath}); err != nil {
		t.Fatal(err)
	}
	db, err := store.Open(dbPath, true)
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()

	slSet, err := db.QuerySlice("set_fee", 2, 100, "")
	if err != nil || slSet.Definition == nil {
		t.Fatalf("query slice set_fee failed: %v", err)
	}
	if slSet.Definition.IsUnprivilegedCallable {
		t.Fatalf("expected set_fee is_unprivileged_callable=false")
	}
	foundMoveCap := false
	for _, g := range slSet.Guards {
		if g.GuardKind == "move_cap" && g.GuardName == "AdminCap" && g.RoleOrAuthority == "AdminCap" {
			foundMoveCap = true
		}
	}
	if !foundMoveCap {
		t.Fatalf("expected move_cap guard on set_fee, got %+v", slSet.Guards)
	}

	cgHelper, err := db.QueryCallgraph("guarded_via_helper", "both", 2, "")
	if err != nil || len(cgHelper.RootSymbols) != 1 {
		t.Fatalf("query callgraph guarded_via_helper failed: %v", err)
	}
	if cgHelper.RootSymbols[0].IsUnprivilegedCallable {
		t.Fatalf("expected guarded_via_helper is_unprivileged_callable=false")
	}

	cgSwap, err := db.QueryCallgraph("swap", "both", 2, "")
	if err != nil || len(cgSwap.RootSymbols) != 1 {
		t.Fatalf("query callgraph swap failed: %v", err)
	}
	if !cgSwap.RootSymbols[0].IsUnprivilegedCallable {
		t.Fatalf("expected swap is_unprivileged_callable=true, got %+v", cgSwap.RootSymbols[0])
	}
}
