// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;
/// @title VoteBaseline - minimal on-chain majority vote used as the gas baseline (no commitments, witnesses or bonds)
contract VoteBaseline {
    struct Task { uint16 yes; uint16 no; uint16 n; bool done; uint8 outcome; }
    mapping(bytes32 => Task) public tasks;
    mapping(bytes32 => mapping(address => bool)) public voted;
    function createTask(bytes32 id, uint16 n) external { require(tasks[id].n == 0 && n > 0, "exists"); tasks[id].n = n; }
    function vote(bytes32 id, uint8 label) external {
        Task storage t = tasks[id];
        require(t.n > 0 && !t.done && !voted[id][msg.sender], "vote");
        voted[id][msg.sender] = true;
        if (label == 1) t.yes++; else t.no++;
    }
    function finalize(bytes32 id) external {
        Task storage t = tasks[id];
        require(!t.done && (t.yes + t.no) * 2 > t.n, "early");
        t.done = true; t.outcome = t.yes * 2 > t.n ? 1 : 0;
    }
}
