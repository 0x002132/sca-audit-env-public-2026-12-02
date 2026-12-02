// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

interface IVault {
    function transform(uint256 amount) external returns (uint256);
}

abstract contract BaseOwnableUpgradeable {
    address public owner;
    bool public paused;
    modifier onlyOwner() {
        require(msg.sender == owner, "NOT_OWNER");
        _;
    }
    modifier whenNotPaused() {
        require(!paused, "PAUSED");
        _;
    }
}

contract VaultBase is BaseOwnableUpgradeable {
    uint128 public capA;
    uint128 public capB;
    uint256 public constant MAX_BPS = 10000;
    address public immutable factory;
}

contract VaultImpl is VaultBase, IVault {
    struct Position {
        address owner;
        uint96 shares;
        uint256 debt;
    }

    uint8 public version;
    address public guardian;
    Position public mainPos;
    mapping(address => uint256) public balances;
    uint256 public totalAssets;
    uint256 public exchangeRate;
    uint256 public stepCount;
    string public constant DOMAIN_NAME = "RelayEscrow";

    event RelayNativeDeposit(address indexed sender, uint256 amount);
    event StepExecuted(uint256 idx);

    function depositNative(uint256 amount) external payable whenNotPaused {
        balances[msg.sender] += amount;
        totalAssets += amount;
        emit RelayNativeDeposit(msg.sender, amount);
    }

    function transform(uint256 amount) external returns (uint256) {
        return amount * 2;
    }

    function routeViaInterface(address target, uint256 amt) external onlyOwner returns (uint256) {
        try IVault(target).transform(amt) returns (uint256 res) {
            return res;
        } catch {
            return 0;
        }
    }

    // >12 calls and >12 state writes in one function to verify zero [:8] / 4000-char truncation
    function batchExecuteMany(uint256 x) external onlyOwner {
        _step1(x); _step2(x); _step3(x); _step4(x);
        _step5(x); _step6(x); _step7(x); _step8(x);
        _step9(x); _step10(x); _step11(x); _step12(x);
        _step13(x); _step14(x);
        chain1(x);
        stepCount += 1; stepCount += 1; stepCount += 1; stepCount += 1;
        stepCount += 1; stepCount += 1; stepCount += 1; stepCount += 1;
        stepCount += 1; stepCount += 1; stepCount += 1; stepCount += 1;
        stepCount += 1; stepCount += 1;
    }

    function _step1(uint256 v) internal { totalAssets += v; }
    function _step2(uint256 v) internal { _step1(v); }
    function _step3(uint256 v) internal { _step2(v); }
    function _step4(uint256 v) internal { _step3(v); }
    function _step5(uint256 v) internal { _step4(v); }
    function _step6(uint256 v) internal { _step5(v); }
    function _step7(uint256 v) internal { _step6(v); }
    function _step8(uint256 v) internal { _step7(v); }
    function _step9(uint256 v) internal { _step8(v); }
    function _step10(uint256 v) internal { _step9(v); }
    function _step11(uint256 v) internal { _step10(v); }
    function _step12(uint256 v) internal { _step11(v); }
    function _step13(uint256 v) internal { _step12(v); }
    function _step14(uint256 v) internal { emit StepExecuted(v); }

    function chain1(uint256 v) internal { chain2(v); }
    function chain2(uint256 v) internal { chain3(v); }
    function chain3(uint256 v) internal { chain4(v); }
    function chain4(uint256 v) internal { chain5(v); }
    function chain5(uint256 v) internal { chain6(v); }
    function chain6(uint256 v) internal { totalAssets += v; }

    function emergencyWithdraw(address to) external onlyOwner {
        payable(to).transfer(address(this).balance);
    }

    function withdrawWithRate(address to) external whenNotPaused {
        uint256 amt = balances[msg.sender] * exchangeRate;
        balances[msg.sender] = 0;
        payable(to).transfer(amt);
    }
}
