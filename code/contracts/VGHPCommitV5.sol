// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

/// @title VGHPCommitV5 - Commit-Reveal-Verify-Finalize with claim-level, witness-bound attestations,
///        a fixed per-task proposer set, and a per-task verifier set
/// @notice Changes from V4 (review of manuscript v0.6):
///  (1) Accountability after early YES. In V4, finalizeYes() closed the task to reject(), and settle() could run at once.
///      A proposer who revealed an invalid witness at the end of the reveal window and called finalizeYes() right after
///      it closed escaped the invalid-evidence penalty and gained reputation. In V5, reject() stays open until the verify
///      deadline even after YES is finalized, and settle() is only possible after the verify deadline.
///  (2) Per-task verifier set. A verifier must have been registered in a block before the task's creation, and an admitted
///      proposer of a task can never attest or reject on it. V4 checked proposer/verifier separation only at creation,
///      so a later registration let a proposer attest its own witness.
///  (3) createTask rejects an empty commit window and a zero bond.
/// Unchanged from V4: the requester names the n proposers at creation and only they can commit; q0 <= n.
/// Unchanged from V3: claim-level attestations (one per verifier and task) bound to the checked witness and to the
///  task's input and policy hashes; per-witness rejections that do not consume the attestation; witness priority;
///  on-chain rejection of equivocation; anyone may call finalize/finalizeYes/settle.
/// Phases: COMMIT [t0, commitEnd); REVEAL [commitEnd, revealEnd); VERIFY [commitEnd, verifyEnd), verifyEnd >= revealEnd;
///  SETTLE [verifyEnd, inf) once the task is final or escalated.
contract VGHPCommitV5 {
    enum Phase { None, Open, FinalYes, FinalNo, Escalated }
    struct Task {
        uint64 commitEnd; uint64 revealEnd; uint64 verifyEnd;
        uint16 q; uint16 q0; uint16 noReveals; uint16 yesAttest; Phase phase;
        uint128 bond; uint16 nProposers; uint64 createdBlock; bytes32 inputHash; bytes32 policyHash; bytes32 firstAttestedWitness;
    }
    struct Sub { bytes32 c; uint8 label; bool revealed; bool settled; bytes32 evidenceHash; uint16 attests; uint16 rejections; }

    address public immutable registrar;
    uint16 public constant slashNonRevealPct = 50;
    uint16 public constant penaltyInvalidPct = 20;
    mapping(address => bool) public isVerifier;
    mapping(address => uint64) public verifierSince;                                 // registration block of an active verifier
    mapping(address => int64) public reputation;
    mapping(bytes32 => Task) internal _tasks;                                        // read through tasks(id)
    mapping(bytes32 => mapping(address => Sub)) public subs;
    mapping(bytes32 => mapping(address => bool)) public isProposer;                  // task => admitted proposer
    mapping(bytes32 => mapping(address => address)) public attestedWitnessOf;      // task => verifier => proposer
    mapping(bytes32 => mapping(address => mapping(address => bool))) public rejected; // task => verifier => proposer
    uint256 public treasury;
    uint256 public heldBonds;

    event TaskCreated(bytes32 indexed id, uint64 commitEnd, uint64 revealEnd, uint64 verifyEnd, uint16 q, uint16 q0, uint16 n, bytes32 inputHash, bytes32 policyHash);
    event Committed(bytes32 indexed id, address indexed proposer);
    event Revealed(bytes32 indexed id, address indexed proposer, uint8 label, bytes32 evidenceHash);
    event Attested(bytes32 indexed id, address indexed verifier, address indexed proposer, bytes32 evidenceHash);
    event Rejected(bytes32 indexed id, address indexed verifier, address indexed proposer, bytes32 evidenceHash);
    event Finalized(bytes32 indexed id, Phase outcome, bytes32 witness);
    event Settled(bytes32 indexed id, address indexed proposer, uint256 refund, uint256 penalty, int64 reputation);

    constructor() { registrar = msg.sender; }
    /// @notice Full task record (a struct getter, because the automatic getter of 14 fields exceeds the stack limit).
    function tasks(bytes32 id) external view returns (Task memory) { return _tasks[id]; }

    function setVerifier(address v, bool ok) external {
        require(msg.sender == registrar, "auth");
        if (ok && !isVerifier[v]) verifierSince[v] = uint64(block.number);
        if (!ok) verifierSince[v] = 0;
        isVerifier[v] = ok;
    }

    /// @param proposers the fixed proposer set of this task (n = proposers.length), chosen by the requester's policy
    function createTask(bytes32 id, uint64 commitDur, uint64 revealDur, uint64 verifyDur, uint16 q, uint16 q0,
                        uint128 bond, bytes32 inputHash, bytes32 policyHash, address[] calldata proposers) external {
        require(_tasks[id].phase == Phase.None, "exists");
        require(q > 0 && q0 > 0 && commitDur > 0 && revealDur > 0 && verifyDur >= revealDur && bond > 0, "params");
        Task storage t = _tasks[id];
        t.nProposers = _admit(id, proposers, q0);
        uint64 t0 = uint64(block.timestamp);
        t.commitEnd = t0 + commitDur; t.revealEnd = t0 + commitDur + revealDur; t.verifyEnd = t0 + commitDur + verifyDur;
        t.q = q; t.q0 = q0; t.phase = Phase.Open; t.bond = bond; t.createdBlock = uint64(block.number); t.inputHash = inputHash; t.policyHash = policyHash;
        emit TaskCreated(id, t.commitEnd, t.revealEnd, t.verifyEnd, q, q0, t.nProposers, inputHash, policyHash);
    }

    function _admit(bytes32 id, address[] calldata proposers, uint16 q0) internal returns (uint16) {
        uint256 n = proposers.length;
        require(n > 0 && n <= type(uint16).max && q0 <= n, "proposers");
        for (uint256 k = 0; k < n; k++) {
            address p = proposers[k];
            require(p != address(0) && !isProposer[id][p] && !isVerifier[p], "proposer");
            isProposer[id][p] = true;
        }
        return uint16(n);
    }

    function commitmentOf(bytes32 id, address who, uint8 label, bytes32 evidenceHash, bytes32 salt) public view returns (bytes32) {
        return keccak256(abi.encode(block.chainid, address(this), id, who, label, evidenceHash, salt));
    }

    function commit(bytes32 id, bytes32 c) external payable {
        Task storage t = _tasks[id];
        require(t.phase == Phase.Open && block.timestamp < t.commitEnd, "phase");
        require(isProposer[id][msg.sender], "not admitted");
        require(msg.value == t.bond, "bond");
        require(c != bytes32(0) && subs[id][msg.sender].c == bytes32(0), "dup");
        subs[id][msg.sender].c = c;
        heldBonds += msg.value;
        emit Committed(id, msg.sender);
    }

    function reveal(bytes32 id, uint8 label, bytes32 evidenceHash, bytes32 salt) external {
        Task storage t = _tasks[id];
        require(t.phase == Phase.Open && block.timestamp >= t.commitEnd && block.timestamp < t.revealEnd, "phase");
        Sub storage s = subs[id][msg.sender];
        require(!s.revealed && s.c != bytes32(0) && s.c == commitmentOf(id, msg.sender, label, evidenceHash, salt), "open");
        require(label <= 1, "label");
        s.revealed = true; s.label = label; s.evidenceHash = evidenceHash;
        if (label == 0) t.noReveals++;
        emit Revealed(id, msg.sender, label, evidenceHash);
    }

    /// @dev Verifier of this task: registered in an earlier block than the task's creation and not one of its proposers.
    function _checkVerify(bytes32 id, Task storage t, Sub storage s, bytes32 evidenceHash) internal view {
        require(isVerifier[msg.sender] && verifierSince[msg.sender] < t.createdBlock && !isProposer[id][msg.sender], "verifier");
        require(block.timestamp >= t.commitEnd && block.timestamp < t.verifyEnd, "phase");
        require(s.revealed && s.label == 1 && s.evidenceHash == evidenceHash, "no witness");
    }

    /// @notice Claim-level attestation bound to (task, input, claim YES, checked witness, policy); one per verifier and task.
    function attest(bytes32 id, address proposer, bytes32 inputHash, bytes32 policyHash, bytes32 evidenceHash) external {
        Task storage t = _tasks[id];
        Sub storage s = subs[id][proposer];
        require(t.phase == Phase.Open, "phase");
        _checkVerify(id, t, s, evidenceHash);
        require(inputHash == t.inputHash && policyHash == t.policyHash, "binding");
        require(attestedWitnessOf[id][msg.sender] == address(0), "one attestation");
        require(!rejected[id][msg.sender][proposer], "equivocation");
        attestedWitnessOf[id][msg.sender] = proposer;
        s.attests++; t.yesAttest++;
        if (t.firstAttestedWitness == bytes32(0)) t.firstAttestedWitness = evidenceHash;
        emit Attested(id, msg.sender, proposer, evidenceHash);
    }

    /// @notice Per-witness rejection; does not consume the verifier's attestation. Open until the verify deadline, also
    ///         after an early YES, so that invalid evidence is penalized however early the task was finalized.
    function reject(bytes32 id, address proposer, bytes32 evidenceHash) external {
        Task storage t = _tasks[id];
        Sub storage s = subs[id][proposer];
        require(t.phase == Phase.Open || t.phase == Phase.FinalYes, "phase");
        _checkVerify(id, t, s, evidenceHash);
        require(!rejected[id][msg.sender][proposer], "dup");
        require(attestedWitnessOf[id][msg.sender] != proposer, "equivocation");
        rejected[id][msg.sender][proposer] = true;
        s.rejections++;
        emit Rejected(id, msg.sender, proposer, evidenceHash);
    }

    /// @notice Early YES: as soon as the reveal window closed and q attestations exist.
    function finalizeYes(bytes32 id) external {
        Task storage t = _tasks[id];
        require(t.phase == Phase.Open && block.timestamp >= t.revealEnd && t.yesAttest >= t.q, "phase");
        t.phase = Phase.FinalYes;
        emit Finalized(id, Phase.FinalYes, t.firstAttestedWitness);
    }

    /// @notice After the verify (witness) deadline: witness priority, then NO quorum, else escalate.
    function finalize(bytes32 id) external {
        Task storage t = _tasks[id];
        require(t.phase == Phase.Open && block.timestamp >= t.verifyEnd, "phase");
        if (t.yesAttest >= t.q) t.phase = Phase.FinalYes;
        else if (t.noReveals >= t.q0) t.phase = Phase.FinalNo;
        else t.phase = Phase.Escalated;
        emit Finalized(id, t.phase, t.phase == Phase.FinalYes ? t.firstAttestedWitness : bytes32(0));
    }

    /// @notice After the verify deadline: refund the bond minus penalties and update reputation (Table 5 tiers).
    function settle(bytes32 id, address proposer) external {
        Task storage t = _tasks[id];
        require(t.phase == Phase.FinalYes || t.phase == Phase.FinalNo || t.phase == Phase.Escalated, "open");
        require(block.timestamp >= t.verifyEnd, "verify window");
        Sub storage s = subs[id][proposer];
        require(s.c != bytes32(0) && !s.settled, "settled");
        s.settled = true;
        uint256 penalty; int64 dr;
        if (!s.revealed) { penalty = uint256(t.bond) * slashNonRevealPct / 100; dr = -2; }
        else if (s.label == 1 && s.rejections >= t.q) { penalty = uint256(t.bond) * penaltyInvalidPct / 100; dr = -1; }
        else if (t.phase == Phase.Escalated) { dr = 0; }
        else if ((s.label == 1) != (t.phase == Phase.FinalYes)) { dr = -1; }
        else { dr = 1; }
        reputation[proposer] += dr; treasury += penalty;
        uint256 refund = uint256(t.bond) - penalty;
        heldBonds -= uint256(t.bond);
        (bool ok, ) = payable(proposer).call{value: refund}("");
        require(ok, "refund");
        emit Settled(id, proposer, refund, penalty, reputation[proposer]);
    }
}
