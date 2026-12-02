// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract IncrementalCounter {
    uint256 public count;
    address public owner;

    event CountIncremented(uint256 newCount);

    constructor() {
        owner = msg.sender;
    }

    function increment(uint256 delta) external {
        count += delta;
        emit CountIncremented(count);
    }

    function resetCounter() external {
        require(msg.sender == owner, "only owner");
        count = 0;
    }
}
