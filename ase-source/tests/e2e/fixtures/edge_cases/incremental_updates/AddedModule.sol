// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract AddedModule {
    uint256 public addedTotal;

    function addValue(uint256 v) external {
        addedTotal += v;
    }
}
