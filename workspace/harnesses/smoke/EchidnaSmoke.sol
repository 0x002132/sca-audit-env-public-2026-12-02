// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

// Runtime smoke for the installed fuzzer: the property is false on purpose, so a
// working Echidna must report a failure. This proves the binary can compile and
// fuzz; it is not a target.
contract EchidnaSmoke {
    function echidna_always_false() public pure returns (bool) {
        return false;
    }
}
