"""Tests for defensive anti-weaponization, read-mediation, and source hygiene."""

from __future__ import annotations

import ast
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from defensive.ase_client import AseClient
from defensive.models import ClaimSpec
from defensive.safety import (
    SafetyViolationError,
    validate_ase_command,
    validate_claim_payload,
    validate_compiler_smt_source,
    validate_no_target_read_path,
    validate_safe_output_path,
    validate_solc_command,
)


class SafetyTests(unittest.TestCase):
    def test_rejects_forbidden_json_keys(self) -> None:
        for bad_key in ("calldata", "private_key", "rpc_url", "exploit_payload", "raw_tx"):
            with self.subTest(bad_key=bad_key):
                payload = {"claim_id": "X", bad_key: "placeholder"}
                with self.assertRaises(SafetyViolationError):
                    validate_claim_payload(payload)

    def test_rejects_weaponized_text_and_eval(self) -> None:
        bad_strings = [
            "vm.prank(attacker)",
            "vm.deal(attacker, 10 ether)",
            "eth_sendRawTransaction(tx)",
            "cast send 0x1234",
            "eval('1+1')",
            "exec('import os')",
            "getattr(__builtins__, 'eval')('1+1')",
            "getattr(__builtins__, 'ev' + 'al')('1+1')",
            "getattr(builtins_mod, 'e' + 'v' + 'a' + 'l')('1+1')",
            'getattr(mod, "ev" "al")',
            "getattr(mod, ('e'+'v') + 'al')",
            "getattr(mod, ('e' + ('v' + 'a')) + 'l')",
            "getattr(mod(), 'eval')",
            "getattr(mod(), 'ex' 'ec')",
            "getattr(a(b()), 'eval')",
            "subprocess.run('id', shell=1)",
            "abi.encodeWithSelector(0x2e1a7d4d, 100)",
            "abi\n.encodeWithSelector(0x2e1a7d4d, 100)",
            "abi . encodeCall(Foo.bar, (1))",
            "abi.encodeWithSignature('withdraw(uint256)', 100)",
            "0x" + ("ab" * 70),
            "0X" + ("ab" * 70),
            "0x2e1a7d4d" + ("00" * 32),
            "payload_0x" + ("ab" * 40),
        ]
        for text in bad_strings:
            with self.subTest(text=text[:32]):
                with self.assertRaises(SafetyViolationError):
                    validate_claim_payload({"claim_id": "X", "notes": text})

    def test_allows_legitimate_defensive_symbols_and_32_byte_hashes(self) -> None:
        payload = {
            "claim_id": "CLM-SAFE",
            "notes": (
                "FlashloanLiquidator.sol checked; hash=0x"
                + ("cd" * 32)
                + "; sha256_0x"
                + ("ef" * 32)
            ),
        }
        validate_claim_payload(payload)

    def test_defect6_blocks_all_six_bypass_vectors(self) -> None:
        bypass_strings = [
            "vm.startBroadcast(attackerPk); target.drain(); vm.stopBroadcast();",
            "vm.broadcast(pk);",
            "vm.createSelectFork('mainnet');",
            "vm.rollFork(19000000);",
            "vm.ffi(args);",
            "hevm.prank(address(0xdead))",
            "iface.encodeFunctionData('withdraw', ['1000000000000000000'])",
            "abi.encodePacked(bytes4(keccak256('withdraw(uint256)')), uint256(100))",
            "bytes.fromhex('a9059cbb000000000000000000000000')",
        ]
        for text in bypass_strings:
            with self.subTest(bypass=text[:40]):
                with self.assertRaises(SafetyViolationError):
                    validate_claim_payload({"claim_id": "BYPASS", "notes": text})

        low_level_call_src = (
            "contract ExploitStub { function f(address payable t) public { "
            "(bool ok,) = t.call{value: 1 ether}(''); assert(ok); } }"
        )
        with self.assertRaises(SafetyViolationError):
            validate_compiler_smt_source(low_level_call_src)
        with self.assertRaises(SafetyViolationError):
            validate_claim_payload(
                {
                    "claim_id": "BYPASS-CALL",
                    "compiler_smt": {"engine": "bmc", "target_source": low_level_call_src},
                }
            )

        for plain_call in (
            "contract ExploitPlain { function f(address t) public { (bool ok,) = t.call(''); assert(ok); } }",
            "contract ExploitStatic { function f(address t) public view { (bool ok,) = t.staticcall(''); assert(ok); } }",
        ):
            with self.subTest(plain_call=plain_call[:45]):
                with self.assertRaises(SafetyViolationError):
                    validate_compiler_smt_source(plain_call)
                with self.assertRaises(SafetyViolationError):
                    validate_claim_payload(
                        {
                            "claim_id": "BYPASS-PLAIN-CALL",
                            "compiler_smt": {"engine": "bmc", "target_source": plain_call},
                        }
                    )

        # Benign method names ending in 'call' (e.g. obj.callMe()) must remain allowed
        validate_compiler_smt_source(
            "contract Benign { function callMe(uint x) public pure returns (uint) { return x; } "
            "function check(uint x) public view { uint y = this.callMe(x); assert(y == x); } }"
        )

    def test_blocks_protected_target_read_and_write_paths(self) -> None:
        with self.assertRaises(SafetyViolationError):
            validate_no_target_read_path("/root/SMART_CONTRACT_AUDIT/targets/ember/EmberVault.sol")
        with self.assertRaises(SafetyViolationError):
            validate_no_target_read_path("/root/.gemini/antigravity/scratch/aurora-audit/omni-bridge")
        with self.assertRaises(SafetyViolationError):
            validate_safe_output_path("/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase")
        with self.assertRaises(SafetyViolationError):
            validate_safe_output_path("/root/.gemini/antigravity/scratch/all-seeing-eyes/engine/foo.py")

    def test_blocks_sqlite3_cli_and_inline_interpreter(self) -> None:
        bad_cmds = [
            ["sqlite3", "db.sqlite", "SELECT * FROM symbols;"],
            ["python3", "-c", "print(1)"],
            ["python3", "-cimport os"],
            ["python3", "-m", "sqlite3", "db.sqlite"],
            ["bash", "-c", "ls"],
            ["dash", "-c", "id"],
            ["/bin/sh", "stats"],
            ["/usr/bin/env", "sqlite3", "db.sqlite"],
            ["node", "--eval", "console.log(1)"],
            ["/usr/local/bin/othertool", "--json"],
        ]
        for cmd in bad_cmds:
            with self.subTest(cmd=cmd):
                with self.assertRaises(SafetyViolationError):
                    validate_ase_command(cmd)
        validate_ase_command(["/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase", "stats", "--db", "a.db", "--json"])

    def test_ase_client_blocks_shell_symlink_ase_bin(self) -> None:
        with self.assertRaises(SafetyViolationError):
            AseClient(db_path="/tmp/nonexistent_unused_for_test.db" if False else ROOT / "README.md", ase_bin="/bin/sh")

    def test_compiler_smt_source_and_solc_command_guards(self) -> None:
        validate_compiler_smt_source("contract C { function f(uint x) public pure { assert(x == x); } }")
        for bad_src in (
            'import "./Other.sol"; contract C { function f() public pure { assert(true); } }',
            'import /*bypass*/ "./Other.sol"; contract C { function f() public pure { assert(true); } }',
            "contract C { function f() public pure { assembly { stop() } assert(true); } }",
            "contract C { function f(uint x) public pure returns (uint) { assembly /*bypass*/ { x := 42 } assert(x == 42); return x; } }",
            'contract C { function f(uint x) public pure returns (uint) { assembly ("memory-safe") { x := 42 } assert(x == 42); return x; } }',
            'contract C { function f(uint x) public pure returns (uint) { assembly "evmasm" { x := 42 } assert(x == 42); return x; } }',
            'contract C { function f(uint x) public pure returns (uint) { assembly /*c*/ ("memory-safe") /*c*/ { x := 42 } assert(x == 42); return x; } }',
            'contract C { function f(uint x) public pure returns (bytes memory) { assert(x == x); return abi /*c*/ . encodeWithSelector(0x2e1a7d4d, x); } }',
            'contract C { function f(uint x) public pure returns (bytes memory) { assert(x == x); return abi // c\n . encodeCall(C.f, (x)); } }',
            "contract C { function f(address a) public { a.delegatecall(''); assert(true); } }",
            "contract C { function f() public view returns (address) { assert(tx . origin != address(0)); return tx . origin; } }",
            "contract C { function f() public pure { uint x = 1; } }",
            "contract C { function f() public pure { // assert(true);\n uint x = 1; } }",
            "contract C { function f() public pure { /* assert(true); */ uint x = 1; } }",
        ):
            with self.subTest(bad_src=bad_src[:40]):
                with self.assertRaises(SafetyViolationError):
                    validate_compiler_smt_source(bad_src)
        with self.assertRaises(SafetyViolationError):
            validate_solc_command(["/bin/sh", "-c", "id"])
        validate_solc_command(["/root/.svm/0.8.30/solc-0.8.30", "--model-checker-engine", "bmc", "Check.sol"])

    def test_all_declarative_claims_pass_safety_and_schema(self) -> None:
        claim_files = sorted((ROOT / "defensive" / "claims").glob("*.json"))
        self.assertGreaterEqual(len(claim_files), 8)
        for cf in claim_files:
            with self.subTest(claim=cf.name):
                raw = json.loads(cf.read_text(encoding="utf-8"))
                validate_claim_payload(raw)
                spec = ClaimSpec.from_dict(raw)
                self.assertTrue(spec.claim_id)
                self.assertTrue(spec.target.symbol)

    def test_defensive_python_sources_contain_no_unsafe_primitives(self) -> None:
        py_files = sorted((ROOT / "defensive").glob("*.py"))
        self.assertGreaterEqual(len(py_files), 7)
        for pf in py_files:
            text = pf.read_text(encoding="utf-8")
            tree = ast.parse(text)
            with self.subTest(file=pf.name):
                self.assertNotIn("shell=True", text)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                        self.assertNotIn(node.func.id, {"eval", "exec", "__import__"})
                if pf.name != "safety.py":
                    self.assertNotIn("sqlite3", text)


if __name__ == "__main__":
    unittest.main()
