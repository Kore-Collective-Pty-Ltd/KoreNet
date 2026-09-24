// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/security/Pausable.sol";

/**
 * @title KoreNet Proof-of-Funds On-chain Registry
 * @notice Immutable anchoring of compliance evidence (AML / risk grading)
 *         per documentId. Production implementation: write access is
 *         restricted to the `COMPLIANCE_OFFICER` role, every anchor records
 *         a monotonically-increasing version per documentId (previous
 *         versions preserved), and a SHA-256 / keccak-compatible hex hash is
 *         enforced so "originHash" cannot be an empty or decorative string.
 */
contract KoreNetProofOfFundsRegistry is AccessControl, Pausable {
    bytes32 public constant COMPLIANCE_OFFICER = keccak256("COMPLIANCE_OFFICER");
    bytes32 public constant AUDITOR_ROLE       = keccak256("AUDITOR_ROLE");
    bytes32 public constant PAUSER_ROLE        = keccak256("PAUSER_ROLE");

    struct ProofRecord {
        string  documentId;
        bytes32 originHash;        // hash of the canonical JSON evidence file
        string  amlStatus;         // PASS | FLAGGED | REVIEW
        string  riskGrade;         // A | B | C | D
        uint256 timestamp;
        address approvingOfficer;
        uint256 version;           // 1-based, monotonic per documentId
        bool    revoked;
        string  revocationReason;
    }

    // Latest record per documentId (indexed by keccak(documentId) to enforce string uniqueness).
    mapping(bytes32 => ProofRecord) private _latest;
    // Full version history per documentId.
    mapping(bytes32 => ProofRecord[]) private _history;

    event RecordAnchored(
        string indexed documentId,
        bytes32 originHash,
        string  amlStatus,
        string  riskGrade,
        uint256 version,
        uint256 timestamp,
        address approvingOfficer
    );
    event RecordRevoked(string indexed documentId, uint256 version, string reason, address by);

    error InvalidDocumentId();
    error InvalidOriginHash();
    error InvalidAmlStatus();
    error InvalidRiskGrade();
    error RecordNotFound(string documentId);
    error AlreadyRevoked(string documentId, uint256 version);

    constructor(address admin) {
        require(admin != address(0), "PoF: admin=0");
        _grantRole(DEFAULT_ADMIN_ROLE,  admin);
        _grantRole(COMPLIANCE_OFFICER,  admin);
        _grantRole(AUDITOR_ROLE,        admin);
        _grantRole(PAUSER_ROLE,         admin);
    }

    function pause()   external onlyRole(PAUSER_ROLE) { _pause(); }
    function unpause() external onlyRole(PAUSER_ROLE) { _unpause(); }

    function anchorProof(
        string calldata documentId,
        bytes32 originHash,
        string calldata amlStatus,
        string calldata riskGrade
    ) external onlyRole(COMPLIANCE_OFFICER) whenNotPaused returns (uint256 version) {
        if (bytes(documentId).length == 0) revert InvalidDocumentId();
        if (originHash == bytes32(0)) revert InvalidOriginHash();
        if (!_isValidAml(amlStatus)) revert InvalidAmlStatus();
        if (!_isValidRisk(riskGrade)) revert InvalidRiskGrade();

        bytes32 key = keccak256(bytes(documentId));
        version = _history[key].length + 1;

        ProofRecord memory rec = ProofRecord({
            documentId:       documentId,
            originHash:       originHash,
            amlStatus:        amlStatus,
            riskGrade:        riskGrade,
            timestamp:        block.timestamp,
            approvingOfficer: msg.sender,
            version:          version,
            revoked:          false,
            revocationReason: ""
        });

        _latest[key] = rec;
        _history[key].push(rec);

        emit RecordAnchored(documentId, originHash, amlStatus, riskGrade, version, block.timestamp, msg.sender);
    }

    function revokeLatest(string calldata documentId, string calldata reason) external onlyRole(COMPLIANCE_OFFICER) {
        bytes32 key = keccak256(bytes(documentId));
        ProofRecord storage rec = _latest[key];
        if (rec.timestamp == 0) revert RecordNotFound(documentId);
        if (rec.revoked) revert AlreadyRevoked(documentId, rec.version);
        rec.revoked = true;
        rec.revocationReason = reason;
        // Mirror to history as well
        _history[key][rec.version - 1].revoked = true;
        _history[key][rec.version - 1].revocationReason = reason;
        emit RecordRevoked(documentId, rec.version, reason, msg.sender);
    }

    function fetchProof(string calldata documentId) external view returns (ProofRecord memory) {
        bytes32 key = keccak256(bytes(documentId));
        ProofRecord memory rec = _latest[key];
        if (rec.timestamp == 0) revert RecordNotFound(documentId);
        return rec;
    }

    function versionCount(string calldata documentId) external view returns (uint256) {
        return _history[keccak256(bytes(documentId))].length;
    }

    function fetchVersion(string calldata documentId, uint256 version) external view returns (ProofRecord memory) {
        ProofRecord[] storage hist = _history[keccak256(bytes(documentId))];
        require(version >= 1 && version <= hist.length, "PoF: bad version");
        return hist[version - 1];
    }

    function _isValidAml(string calldata s) private pure returns (bool) {
        bytes32 h = keccak256(bytes(s));
        return h == keccak256("PASS") || h == keccak256("FLAGGED") || h == keccak256("REVIEW");
    }

    function _isValidRisk(string calldata s) private pure returns (bool) {
        bytes32 h = keccak256(bytes(s));
        return h == keccak256("A") || h == keccak256("B") || h == keccak256("C") || h == keccak256("D");
    }
}
