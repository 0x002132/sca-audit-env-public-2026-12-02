// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract LeadingSpaceEdge {
    uint256 public edgeCount;
    address public guardian;

    function recordLeadingEdge(uint256 v) external {
        require(msg.sender == guardian, "only guardian");
        edgeCount += v;
    }
}
