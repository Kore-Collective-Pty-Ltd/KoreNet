// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * KORENET PROOF OF FUNDS - ONCHAIN REGISTRY STANDARD
 * Version: 1.0.0
 * Stores immutable record hashes & audit approvals for compliance+
 */

contract KoreNetProofOfFundsRegistry {

    struct ProofRecord {
        string documentId;
        string originHash;        // SHA256 hash of JSON evidence file
        string amlStatus;         // PASS | FLAGGED | REVIEW
        string riskGrade;         // A | B | C | D
        uint256 timestamp;
        address approvingOfficer;
    }

    mapping(string => ProofRecord) public records;     // indexed by documentId
    event RecordAnchored(string documentId, string hash, string amlStatus, string grade, uint256 timestamp);

    function anchorProof(
        string memory _documentId,
        string memory _originHash,
        string memory _amlStatus,
        string memory _riskGrade
    ) public {
        records[_documentId] = ProofRecord(
            _documentId,
            _originHash,
            _amlStatus,
            _riskGrade,
            block.timestamp,
            msg.sender
        );

        emit RecordAnchored(_documentId, _originHash, _amlStatus, _riskGrade, block.timestamp);
    }

    function fetchProof(string memory _documentId) public view returns (ProofRecord memory) {
        return records[_documentId];
    }
}
