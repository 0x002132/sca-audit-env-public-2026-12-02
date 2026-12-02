package parsers

import (
	"testing"

	"ase/ir"
)

func TestParseFunCCRC32Opcode(t *testing.T) {
	src := []byte(`
const op::set_allocator = "op::set_allocator"c;
global slice owner;
() recv_internal(int msg_value, cell in_msg_full, slice in_msg_body) impure {
    throw_unless(401, equal_slices(owner, owner));
}
`)
	meta := ir.FileMeta{Repo: "ton", RelPath: "escrow.fc", AbsPath: "/tmp/escrow.fc", Language: "func", VMFamily: "ton", LOC: 6}
	fir := ParseFile(meta, src)
	foundOpcode := false
	for _, h := range fir.SeamHints {
		if h.SeamKind == "ton_opcode_ts" && h.SharedKey == "0xebfa1273" {
			foundOpcode = true
		}
	}
	if !foundOpcode {
		t.Fatalf("expected CRC32 opcode 0xebfa1273 in seam hints, got %+v", fir.SeamHints)
	}
}

func TestParseVyperSelfCallAndNestedStateRead(t *testing.T) {
	src := []byte(`# @title CustomVault
total_assets: public(uint256)
balances: public(HashMap[address, uint256])

@internal
def _burn_shares(account: address, shares: uint256):
    self.balances[account] -= shares

@external
def withdraw(shares: uint256) -> uint256:
    self._burn_shares(msg.sender, self.total_assets)
    return shares
`)
	meta := ir.FileMeta{Repo: "vy", RelPath: "vault.vy", AbsPath: "/tmp/vault.vy", Language: "vyper", VMFamily: "evm", LOC: 12}
	fir := ParseFile(meta, src)

	foundContract := false
	for _, s := range fir.Symbols {
		if s.Kind == "contract" && s.Name == "CustomVault" {
			foundContract = true
		}
	}
	if !foundContract {
		t.Fatalf("expected @title CustomVault contract symbol, got %+v", fir.Symbols)
	}

	foundSelfCall := false
	for _, e := range fir.Edges {
		if e.DstName == "_burn_shares" && e.DstQualifier == "self" && e.EdgeKind == "calls" {
			foundSelfCall = true
		}
	}
	if !foundSelfCall {
		t.Fatalf("expected EdgeIR for self._burn_shares, got %+v", fir.Edges)
	}

	foundInnerRead := false
	for _, sf := range fir.StateFlows {
		if sf.StateName == "_burn_shares" && sf.OpKind == "read" {
			t.Fatalf("must not emit fake StateFlowIR read for self._burn_shares(...): %+v", sf)
		}
		if sf.StateName == "total_assets" && sf.OpKind == "read" {
			foundInnerRead = true
		}
	}
	if !foundInnerRead {
		t.Fatalf("expected inner self.total_assets read inside self._burn_shares(...) args, got %+v", fir.StateFlows)
	}
}

func TestParseGoABISeamsGuardsAndReads(t *testing.T) {
	src := []byte(`package relayer

import "fmt"

type State struct {
	Admin  string
	Bonded uint64
}

func (s *State) Slash(caller string, amt uint64) {
	if caller != s.Admin { panic("UNAUTHORIZED") }
	if s.Bonded < amt { return }
	s.Bonded -= amt
	_ = fmt.Sprintf("bridgeDeposit(address,uint256):to=%s", caller)
	_ = fmt.Sprintf("SELECT * FROM users WHERE id=%d", amt)
	contract.Pack("releaseWithProof", caller, amt)
	_ = abi.Methods["submitBatch"]
	_ = abi.Events["BatchSettled"]
}

func (s *State) Drift(amt uint64) {
	s.Bonded += amt
}
`)
	meta := ir.FileMeta{Repo: "go", RelPath: "relayer.go", AbsPath: "/tmp/relayer.go", Language: "go", VMFamily: "offchain", LOC: 22}
	fir := ParseFile(meta, src)

	wantSeams := map[string]string{
		"bridgeDeposit":    "evm_abi_ts",
		"releaseWithProof": "evm_abi_ts",
		"submitBatch":      "evm_abi_ts",
		"BatchSettled":     "evm_event_ts",
		"users":            "sql_orm_backend",
	}
	gotSeams := make(map[string]string)
	for _, h := range fir.SeamHints {
		gotSeams[h.SharedKey] = h.SeamKind
	}
	for k, v := range wantSeams {
		if gotSeams[k] != v {
			t.Fatalf("missing Go seam %s (%s), got %+v", k, v, fir.SeamHints)
		}
	}

	foundSlashRead := false
	foundSlashGuardedWrite := false
	foundDriftUnguarded := false
	for _, sf := range fir.StateFlows {
		if sf.StateName == "Bonded" && sf.OpKind == "read" && sf.IsGuarded {
			foundSlashRead = true
		}
		if sf.StateName == "Bonded" && sf.OpKind == "decrement" && sf.IsGuarded {
			foundSlashGuardedWrite = true
		}
		if sf.StateName == "Bonded" && sf.OpKind == "increment" && !sf.IsGuarded {
			foundDriftUnguarded = true
		}
	}
	if !foundSlashRead || !foundSlashGuardedWrite || !foundDriftUnguarded {
		t.Fatalf("unexpected Go state flows (read=%v guarded=%v unguarded=%v): %+v",
			foundSlashRead, foundSlashGuardedWrite, foundDriftUnguarded, fir.StateFlows)
	}
}

func TestParseTSHardhatMoveCallGuardsAndStorage(t *testing.T) {
	src := []byte(`import { ethers } from 'hardhat';
import { ERC20PermitMock } from '../typechain-types/index.js';

export interface VaultState {
  paused: boolean;
  totalAssets: bigint;
}

export class JsVault {
  constructor() {
    this.jsReserve = 0n;
  }
}

export async function runFlow(state: VaultState, permitContract: ERC20PermitMock, amt: bigint) {
  if (state.paused) throw new Error('PAUSED');
  state.totalAssets += amt;
  const factory = await ethers.getContractFactory('RescuableMock');
  const mock = await factory.deploy();
  await mock.rescueFunds(amt);
  permitContract.interface.encodeFunctionData('permit', []);
  return {
    instruction: 'deposit_spl',
    targetContract: 'EvmSpoke',
    targetMethod: 'submitSolanaProof',
  };
}

export function buildSui(tx: any, pkg: string) {
  tx.moveCall({ target: ` + "`${pkg}::aggregator_init_action::run`" + `, arguments: [] });
}
`)
	meta := ir.FileMeta{Repo: "ts", RelPath: "client.ts", AbsPath: "/tmp/client.ts", Language: "typescript", VMFamily: "offchain", LOC: 34}
	fir := ParseFile(meta, src)

	var hasPaused, hasTotalAssets, hasJsReserve bool
	for _, st := range fir.Storage {
		switch st.VarName {
		case "paused":
			hasPaused = st.StorageNamespace == "ts_interface"
		case "totalAssets":
			hasTotalAssets = st.StorageNamespace == "ts_interface"
		case "jsReserve":
			hasJsReserve = st.StorageNamespace == "js_class_state"
		}
	}
	if !hasPaused || !hasTotalAssets || !hasJsReserve {
		t.Fatalf("expected TS interface & JS class storage slots, got %+v", fir.Storage)
	}

	if len(fir.Guards) == 0 || fir.Guards[0].GuardName != "if_throw" {
		t.Fatalf("expected TS if_throw guard, got %+v", fir.Guards)
	}

	var hasRead, hasGuardedWrite bool
	for _, sf := range fir.StateFlows {
		if sf.StateName == "paused" && sf.OpKind == "read" && sf.IsGuarded {
			hasRead = true
		}
		if sf.StateName == "totalAssets" && sf.OpKind == "increment" && sf.IsGuarded {
			hasGuardedWrite = true
		}
	}
	if !hasRead || !hasGuardedWrite {
		t.Fatalf("expected TS state read & guarded write, got %+v", fir.StateFlows)
	}

	seamKeys := make(map[string]string)
	for _, h := range fir.SeamHints {
		seamKeys[h.SeamKind+":"+h.SharedKey] = h.SymbolFQN
	}
	for _, req := range []string{
		"evm_abi_ts:rescueFunds",
		"evm_abi_ts:permit",
		"anchor_idl_ts:deposit_spl",
		"evm_abi_ts:submitSolanaProof",
		"move_bcs_bridge:run",
	} {
		if seamKeys[req] == "" {
			t.Fatalf("missing TS seam %s in %+v", req, fir.SeamHints)
		}
	}
}

func TestParseRustAuroraAnchorAndSolidityInherited(t *testing.T) {
	rustSrc := []byte(`use anchor_lang::prelude::*;
pub const ADDRESS: Address = make_address(0xe9217bc7, 0x0b7ed1f598ddd3199e80b093fa71124f);
pub const WITHDRAW_TO_NEAR_SELECTOR: [u8; 4] = [0x6b, 0x35, 0x18, 0x48];
pub const ERC20_MINT_SELECTOR: [u8; 4] = [0x40, 0xc1, 0x0f, 0x19];

#[event]
pub struct BridgeDepositEvent {
    pub amount: u64,
}
`)
	rFir := ParseFile(ir.FileMeta{Repo: "r", RelPath: "x.rs", AbsPath: "/tmp/x.rs", Language: "rust", VMFamily: "solana", LOC: 9}, rustSrc)
	hasPrecompile := false
	hasWithdrawSel := false
	hasMintSel := false
	hasEventProd := false
	for _, h := range rFir.SeamHints {
		if h.SeamKind == "evm_precompile" && h.SharedKey == "0xe9217bc70b7ed1f598ddd3199e80b093fa71124f" {
			hasPrecompile = true
		}
		if h.SeamKind == "evm_abi_ts" && h.SharedKey == "withdrawToNear" {
			hasWithdrawSel = true
		}
		if h.SeamKind == "evm_abi_ts" && h.SharedKey == "mint" {
			hasMintSel = true
		}
		if h.SeamKind == "anchor_idl_ts" && h.Role == "producer" && h.SharedKey == "bridge_deposit_event" {
			hasEventProd = true
		}
	}
	if !hasPrecompile || !hasWithdrawSel || !hasMintSel || !hasEventProd {
		t.Fatalf("missing Rust hints (pre=%v w=%v m=%v ev=%v): %+v", hasPrecompile, hasWithdrawSel, hasMintSel, hasEventProd, rFir.SeamHints)
	}

	solSrc := []byte(`pragma solidity ^0.8.20;
contract Base {
    uint256 public totalLocked;
}
contract Derived is Base {
    function bump(uint256 x) external {
        totalLocked += x;
        assembly {
            let ok := call(gas(), 0xe9217bc70b7ed1f598ddd3199e80b093fa71124f, 0, 0, 0, 0, 0)
        }
    }
}
`)
	sFir := ParseFile(ir.FileMeta{Repo: "r", RelPath: "D.sol", AbsPath: "/tmp/D.sol", Language: "solidity", VMFamily: "evm", LOC: 11}, solSrc)
	hasInheritedWrite := false
	hasPrecompileCons := false
	for _, sf := range sFir.StateFlows {
		if sf.StateName == "totalLocked" && sf.ContainerName == "Derived" && sf.OpKind == "increment" {
			hasInheritedWrite = true
		}
	}
	for _, h := range sFir.SeamHints {
		if h.SeamKind == "evm_precompile" && h.Role == "consumer" && h.SharedKey == "0xe9217bc70b7ed1f598ddd3199e80b093fa71124f" {
			hasPrecompileCons = true
		}
	}
	if !hasInheritedWrite || !hasPrecompileCons {
		t.Fatalf("expected Solidity inherited state write (%v) and precompile consumer (%v)", hasInheritedWrite, hasPrecompileCons)
	}
}

func TestParsePythonDataclassReadsAndMove2024Cairo(t *testing.T) {
	pySrc := []byte(`from dataclasses import dataclass

@dataclass
class KeeperState:
    signer: str
    total: int = 0

def refund(state: KeeperState, amt: int, event_name: str) -> int:
    assert state.total >= amt and event_name == 'VaultRebalanced'
    state.total -= amt
    return amt
`)
	pFir := ParseFile(ir.FileMeta{Repo: "p", RelPath: "k.py", AbsPath: "/tmp/k.py", Language: "python", VMFamily: "offchain", LOC: 11}, pySrc)
	if len(pFir.Storage) != 2 || pFir.Storage[0].StorageNamespace != "python_dataclass" {
		t.Fatalf("expected 2 python_dataclass storage fields, got %+v", pFir.Storage)
	}
	hasPyRead, hasPyDec := false, false
	for _, sf := range pFir.StateFlows {
		if sf.StateName == "total" && sf.OpKind == "read" {
			hasPyRead = true
		}
		if sf.StateName == "total" && sf.OpKind == "decrement" {
			hasPyDec = true
		}
	}
	if !hasPyRead || !hasPyDec {
		t.Fatalf("expected Python total read (%v) and decrement (%v): %+v", hasPyRead, hasPyDec, pFir.StateFlows)
	}

	moveSrc := []byte(`module switchboard::aggregator_init_action;

public entry fun run() {}
`)
	mFir := ParseFile(ir.FileMeta{Repo: "m", RelPath: "agg.move", AbsPath: "/tmp/agg.move", Language: "move", VMFamily: "move_sui", LOC: 3}, moveSrc)
	foundMoveRun := false
	for _, h := range mFir.SeamHints {
		if h.SeamKind == "move_bcs_bridge" && h.SharedKey == "run" && h.Details["module"] == "aggregator_init_action" {
			foundMoveRun = true
		}
	}
	if !foundMoveRun {
		t.Fatalf("expected Move 2024 module-scoped seam hint, got %+v", mFir.SeamHints)
	}

	cairoSrc := []byte(`#[starknet::contract]
mod Bridge {
    #[l1_handler]
    fn on_l1(ref self: ContractState) {}
    #[external(v0)]
    fn withdraw_l1(ref self: ContractState) {
        let _ = send_message_to_l1_syscall(0, array![].span());
    }
}
`)
	cFir := ParseFile(ir.FileMeta{Repo: "c", RelPath: "b.cairo", AbsPath: "/tmp/b.cairo", Language: "cairo", VMFamily: "starknet", LOC: 9}, cairoSrc)
	hasL1ToL2, hasL2ToL1 := false, false
	for _, h := range cFir.SeamHints {
		if h.SharedKey == "starknet_l1_to_l2" {
			hasL1ToL2 = true
		}
		if h.SharedKey == "starknet_l2_to_l1" {
			hasL2ToL1 = true
		}
	}
	if !hasL1ToL2 || !hasL2ToL1 {
		t.Fatalf("expected Cairo Starknet L1<->L2 seam hints (%v, %v): %+v", hasL1ToL2, hasL2ToL1, cFir.SeamHints)
	}
}

func TestParseSolidityUDVTAndImports(t *testing.T) {
	src := []byte(`// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "./Base.sol";
type Price is uint128;

contract Market {
    type FeeBps is uint16;
    Price public price;
    FeeBps public fee;
}
`)
	fir := ParseFile(ir.FileMeta{Repo: "dex", RelPath: "Market.sol", AbsPath: "/tmp/Market.sol", Language: "solidity", VMFamily: "evm", LOC: 11}, src)

	foundImport := false
	for _, e := range fir.Edges {
		if e.EdgeKind == "imports" && e.DstName == "./Base.sol" {
			foundImport = true
		}
	}
	if !foundImport {
		t.Fatalf("expected imports edge for ./Base.sol, got %+v", fir.Edges)
	}

	udvts := make(map[string]string)
	for _, s := range fir.Symbols {
		if s.Kind == "type_alias" {
			if u, ok := s.Meta["underlying_type"].(string); ok {
				udvts[s.ParentName+":"+s.Name] = u
			}
		}
	}
	if udvts[":Price"] != "uint128" || udvts["Market:FeeBps"] != "uint16" {
		t.Fatalf("expected file-level and contract-scoped UDVTs, got %+v", udvts)
	}
	if len(fir.Storage) != 2 || fir.Storage[0].VarName != "price" || fir.Storage[1].VarName != "fee" {
		t.Fatalf("expected only price and fee as state vars (not type alias), got %+v", fir.Storage)
	}
}

func TestParseMoveCapabilityGuards(t *testing.T) {
	src := []byte(`module vault::cap_vault {
    struct AdminCap has key { id: UID }
    struct OwnerCap has key { id: UID }
    struct Pool has key { id: UID, fee: u64 }

    public entry fun set_fee(_cap: &AdminCap, pool: &mut Pool, new_fee: u64) {
        pool.fee = new_fee;
    }

    public entry fun migrate(cap: &mut OwnerCap, _pub: &sui::package::Publisher, _tc: &TreasuryCap<SUI>) {}

    public entry fun custom(_c: &VaultCapability, _g: &GovernanceCap) {}

    public entry fun swap(pool: &mut Pool, coin: &Coin<SUI>, bal: &Balance<SUI>, clock: &Clock, uid: &UID, ctx: &mut TxContext) {}
}
`)
	fir := ParseFile(ir.FileMeta{Repo: "sui_app", RelPath: "cap_vault.move", AbsPath: "/tmp/cap_vault.move", Language: "move", VMFamily: "move_sui", LOC: 14}, src)

	unprivByName := make(map[string]bool)
	for _, s := range fir.Symbols {
		if s.Kind == "function" {
			unprivByName[s.Name] = s.IsUnprivilegedCallable
		}
	}
	if unprivByName["set_fee"] {
		t.Fatalf("expected set_fee IsUnprivilegedCallable=false")
	}
	if unprivByName["migrate"] {
		t.Fatalf("expected migrate IsUnprivilegedCallable=false")
	}
	if unprivByName["custom"] {
		t.Fatalf("expected custom IsUnprivilegedCallable=false")
	}
	if !unprivByName["swap"] {
		t.Fatalf("expected swap IsUnprivilegedCallable=true")
	}

	capsByFn := make(map[string][]string)
	for _, g := range fir.Guards {
		if g.GuardKind == "move_cap" {
			capsByFn[g.FunctionFQN] = append(capsByFn[g.FunctionFQN], g.GuardName)
		}
	}
	if len(capsByFn["sui_app::cap_vault::set_fee"]) != 1 || capsByFn["sui_app::cap_vault::set_fee"][0] != "AdminCap" {
		t.Fatalf("expected AdminCap move_cap guard on set_fee, got %+v", capsByFn)
	}
	if len(capsByFn["sui_app::cap_vault::migrate"]) != 3 {
		t.Fatalf("expected 3 move_cap guards on migrate, got %+v", capsByFn["sui_app::cap_vault::migrate"])
	}
	if len(capsByFn["sui_app::cap_vault::custom"]) != 2 {
		t.Fatalf("expected 2 move_cap guards on custom, got %+v", capsByFn["sui_app::cap_vault::custom"])
	}
	if len(capsByFn["sui_app::cap_vault::swap"]) != 0 {
		t.Fatalf("expected 0 move_cap guards on swap, got %+v", capsByFn["sui_app::cap_vault::swap"])
	}
}
