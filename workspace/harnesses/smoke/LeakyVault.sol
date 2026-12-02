// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

// Smoke target for the property harness. Withdraw pays one wei more than deposit,
// so total assets can exceed the sum of deposits. Echidna must break the property.
contract LeakyVault {
    mapping(address => uint256) public shares;
    uint256 public totalShares;
    uint256 public held;

    function deposit(uint256 amount) external {
        require(amount > 0 && amount < 1e24, "amount");
        shares[msg.sender] += amount;
        totalShares += amount;
        held += amount;
    }

    function withdraw(uint256 amount) external {
        require(shares[msg.sender] >= amount, "shares");
        shares[msg.sender] -= amount;
        totalShares -= amount;
        held -= amount;
        payable(msg.sender).transfer(amount + 1);
    }

    receive() external payable {
        held += msg.value;
    }
}
