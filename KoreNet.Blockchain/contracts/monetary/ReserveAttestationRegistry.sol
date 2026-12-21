// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";

/**
 * @title ReserveAttestationRegistry
 * @notice On-chain registry of real-world reserve assets that back the
 *         KoreNet New Monetary Layer (NML) — NCDs, Lloyd's surety bonds,
 *         nostro balances, sovereign treasury holdings.
 * @dev    Each attestation is a signed, evidence-anchored claim by an
 *         authorized attestor (e.g. KoreChain LICK signer, Sentinel, or
 *         a bank's own attestation service). The registry does NOT hold
 *         funds — it holds cryptographic claims about off-chain value.
 *
 *         The MonetaryLayerV2 controller reads {totalAttestedValue} to
 *         enforce the invariant `M1_supply <= totalAttestedValue` when
 *         minting.
 */
contract ReserveAttestationRegistry is AccessControl, ReentrancyGuard {
    bytes32 public constant ATTESTOR_ROLE = keccak256("ATTESTOR_ROLE");
    bytes32 public constant SLASHER_ROLE = keccak256("SLASHER_ROLE");

    enum ReserveKind {
        NCD,
        SuretyBond,
        NostroBalance,
        SovereignTreasury,
        PhysicalBullion
    }

    enum AttestationState {
        None,
        Active,
        Expired,
        Revoked,
        Slashed
    }

    struct Attestation {
        bytes32 attestationId;
        ReserveKind kind;
        uint256 valueUsd6; // USD value scaled to 6 decimals (USDC-style)
        uint64 issuedAt;
        uint64 expiresAt;
        address attestor;
        bytes32 evidenceHash; // SHA-256 of off-chain evidence pack
        AttestationState state;
    }

    mapping(bytes32 => Attestation) private _attestations;
    bytes32[] private _attestationIds;

    // kind => aggregate active USD value (6-decimals)
    mapping(ReserveKind => uint256) public totalByKind;
    uint256 public totalActiveValueUsd6;

    event AttestationRegistered(
        bytes32 indexed attestationId,
        ReserveKind indexed kind,
        uint256 valueUsd6,
        address indexed attestor,
        uint64 expiresAt,
        bytes32 evidenceHash
    );
    event AttestationExpired(bytes32 indexed attestationId, uint256 valueUsd6);
    event AttestationRevoked(
        bytes32 indexed attestationId,
        uint256 valueUsd6,
        string reason
    );
    event AttestationSlashed(
        bytes32 indexed attestationId,
        uint256 valueUsd6,
        string reason
    );

    constructor(address admin) {
        require(admin != address(0), "ReserveAttestation: admin=0");
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(SLASHER_ROLE, admin);
    }

    // ------------------------------------------------------------------
    // Attestor onboarding
    // ------------------------------------------------------------------

    function grantAttestor(address attestor)
        external
        onlyRole(DEFAULT_ADMIN_ROLE)
    {
        require(attestor != address(0), "ReserveAttestation: attestor=0");
        _grantRole(ATTESTOR_ROLE, attestor);
    }

    function revokeAttestor(address attestor)
        external
        onlyRole(DEFAULT_ADMIN_ROLE)
    {
        _revokeRole(ATTESTOR_ROLE, attestor);
    }

    // ------------------------------------------------------------------
    // Core attestation lifecycle
    // ------------------------------------------------------------------

    function registerAttestation(
        bytes32 attestationId,
        ReserveKind kind,
        uint256 valueUsd6,
        uint64 expiresAt,
        bytes32 evidenceHash
    ) external onlyRole(ATTESTOR_ROLE) nonReentrant {
        require(attestationId != bytes32(0), "ReserveAttestation: id=0");
        require(valueUsd6 > 0, "ReserveAttestation: value=0");
        require(
            expiresAt > block.timestamp,
            "ReserveAttestation: already expired"
        );
        require(
            evidenceHash != bytes32(0),
            "ReserveAttestation: evidenceHash=0"
        );

        Attestation storage existing = _attestations[attestationId];
        require(
            existing.state == AttestationState.None,
            "ReserveAttestation: already registered"
        );

        _attestations[attestationId] = Attestation({
            attestationId: attestationId,
            kind: kind,
            valueUsd6: valueUsd6,
            issuedAt: uint64(block.timestamp),
            expiresAt: expiresAt,
            attestor: msg.sender,
            evidenceHash: evidenceHash,
            state: AttestationState.Active
        });
        _attestationIds.push(attestationId);

        totalByKind[kind] += valueUsd6;
        totalActiveValueUsd6 += valueUsd6;

        emit AttestationRegistered(
            attestationId,
            kind,
            valueUsd6,
            msg.sender,
            expiresAt,
            evidenceHash
        );
    }

    /**
     * @notice Flip expired attestations out of the active total.
     *         Anyone may call — it is a pure accounting correction.
     */
    function expireAttestations(bytes32[] calldata ids)
        external
        nonReentrant
    {
        uint256 len = ids.length;
        for (uint256 i; i < len; ++i) {
            Attestation storage a = _attestations[ids[i]];
            if (a.state != AttestationState.Active) continue;
            if (a.expiresAt > block.timestamp) continue;
            a.state = AttestationState.Expired;
            totalByKind[a.kind] -= a.valueUsd6;
            totalActiveValueUsd6 -= a.valueUsd6;
            emit AttestationExpired(a.attestationId, a.valueUsd6);
        }
    }

    function revokeAttestation(bytes32 attestationId, string calldata reason)
        external
        onlyRole(ATTESTOR_ROLE)
        nonReentrant
    {
        Attestation storage a = _attestations[attestationId];
        require(
            a.state == AttestationState.Active,
            "ReserveAttestation: not active"
        );
        require(a.attestor == msg.sender, "ReserveAttestation: not originator");
        a.state = AttestationState.Revoked;
        totalByKind[a.kind] -= a.valueUsd6;
        totalActiveValueUsd6 -= a.valueUsd6;
        emit AttestationRevoked(attestationId, a.valueUsd6, reason);
    }

    function slashAttestation(bytes32 attestationId, string calldata reason)
        external
        onlyRole(SLASHER_ROLE)
        nonReentrant
    {
        Attestation storage a = _attestations[attestationId];
        require(
            a.state == AttestationState.Active,
            "ReserveAttestation: not active"
        );
        a.state = AttestationState.Slashed;
        totalByKind[a.kind] -= a.valueUsd6;
        totalActiveValueUsd6 -= a.valueUsd6;
        emit AttestationSlashed(attestationId, a.valueUsd6, reason);
    }

    // ------------------------------------------------------------------
    // Views
    // ------------------------------------------------------------------

    function getAttestation(bytes32 attestationId)
        external
        view
        returns (Attestation memory)
    {
        return _attestations[attestationId];
    }

    function attestationCount() external view returns (uint256) {
        return _attestationIds.length;
    }

    function attestationIdAt(uint256 idx) external view returns (bytes32) {
        return _attestationIds[idx];
    }
}
