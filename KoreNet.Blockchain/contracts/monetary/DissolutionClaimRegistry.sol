// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";

/**
 * @title DissolutionClaimRegistry
 * @notice Evidence-anchored registry for off-chain assets that may be
 *         dissolved into KoreNet monetary-layer flows.
 *
 *         Typical examples are TRNS books, certified hash-ledger claims,
 *         or other audited non-token assets that must be converted into a
 *         controller-governed KoreStable mint or a retirement entry.
 */
contract DissolutionClaimRegistry is AccessControl, ReentrancyGuard {
    bytes32 public constant ATTESTOR_ROLE = keccak256("ATTESTOR_ROLE");
    bytes32 public constant CONSUMER_ROLE = keccak256("CONSUMER_ROLE");

    enum ClaimKind {
        TRNS,
        HashBacked,
        LegacyInstrument,
        Other
    }

    enum ClaimState {
        None,
        Active,
        Consumed,
        Revoked,
        Expired
    }

    struct Claim {
        bytes32 claimId;
        ClaimKind kind;
        uint256 amountUsd6;
        address beneficiary;
        address attestor;
        bytes32 evidenceHash;
        uint64 issuedAt;
        uint64 expiresAt;
        ClaimState state;
        bytes32 consumedByRef;
    }

    mapping(bytes32 => Claim) private _claims;
    bytes32[] private _claimIds;

    event ClaimRegistered(
        bytes32 indexed claimId,
        ClaimKind indexed kind,
        uint256 amountUsd6,
        address indexed beneficiary,
        uint64 expiresAt,
        bytes32 evidenceHash
    );
    event ClaimConsumed(
        bytes32 indexed claimId,
        bytes32 indexed consumedByRef,
        uint256 amountUsd6,
        address indexed consumedBy
    );
    event ClaimRevoked(bytes32 indexed claimId, string reason);
    event ClaimExpired(bytes32 indexed claimId);

    constructor(address admin) {
        require(admin != address(0), "DissolutionClaim: admin=0");
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(ATTESTOR_ROLE, admin);
    }

    function grantAttestor(address attestor)
        external
        onlyRole(DEFAULT_ADMIN_ROLE)
    {
        require(attestor != address(0), "DissolutionClaim: attestor=0");
        _grantRole(ATTESTOR_ROLE, attestor);
    }

    function grantConsumer(address consumer)
        external
        onlyRole(DEFAULT_ADMIN_ROLE)
    {
        require(consumer != address(0), "DissolutionClaim: consumer=0");
        _grantRole(CONSUMER_ROLE, consumer);
    }

    function registerClaim(
        bytes32 claimId,
        ClaimKind kind,
        uint256 amountUsd6,
        address beneficiary,
        uint64 expiresAt,
        bytes32 evidenceHash
    ) external onlyRole(ATTESTOR_ROLE) nonReentrant {
        require(claimId != bytes32(0), "DissolutionClaim: id=0");
        require(amountUsd6 > 0, "DissolutionClaim: amount=0");
        require(beneficiary != address(0), "DissolutionClaim: beneficiary=0");
        require(expiresAt > block.timestamp, "DissolutionClaim: expired");
        require(evidenceHash != bytes32(0), "DissolutionClaim: evidenceHash=0");
        require(
            _claims[claimId].state == ClaimState.None,
            "DissolutionClaim: already registered"
        );

        _claims[claimId] = Claim({
            claimId: claimId,
            kind: kind,
            amountUsd6: amountUsd6,
            beneficiary: beneficiary,
            attestor: msg.sender,
            evidenceHash: evidenceHash,
            issuedAt: uint64(block.timestamp),
            expiresAt: expiresAt,
            state: ClaimState.Active,
            consumedByRef: bytes32(0)
        });
        _claimIds.push(claimId);

        emit ClaimRegistered(
            claimId,
            kind,
            amountUsd6,
            beneficiary,
            expiresAt,
            evidenceHash
        );
    }

    function consumeClaim(bytes32 claimId, bytes32 consumedByRef)
        external
        onlyRole(CONSUMER_ROLE)
        nonReentrant
        returns (Claim memory claim)
    {
        require(consumedByRef != bytes32(0), "DissolutionClaim: ref=0");
        Claim storage stored = _claims[claimId];
        require(stored.state == ClaimState.Active, "DissolutionClaim: not active");
        require(stored.expiresAt > block.timestamp, "DissolutionClaim: expired");

        stored.state = ClaimState.Consumed;
        stored.consumedByRef = consumedByRef;

        emit ClaimConsumed(
            claimId,
            consumedByRef,
            stored.amountUsd6,
            msg.sender
        );

        return stored;
    }

    function revokeClaim(bytes32 claimId, string calldata reason)
        external
        onlyRole(ATTESTOR_ROLE)
        nonReentrant
    {
        Claim storage stored = _claims[claimId];
        require(stored.state == ClaimState.Active, "DissolutionClaim: not active");
        require(stored.attestor == msg.sender, "DissolutionClaim: not originator");
        stored.state = ClaimState.Revoked;
        emit ClaimRevoked(claimId, reason);
    }

    function expireClaims(bytes32[] calldata claimIds) external nonReentrant {
        for (uint256 i = 0; i < claimIds.length; ++i) {
            Claim storage stored = _claims[claimIds[i]];
            if (stored.state != ClaimState.Active) continue;
            if (stored.expiresAt > block.timestamp) continue;
            stored.state = ClaimState.Expired;
            emit ClaimExpired(stored.claimId);
        }
    }

    function getClaim(bytes32 claimId) external view returns (Claim memory) {
        return _claims[claimId];
    }

    function claimCount() external view returns (uint256) {
        return _claimIds.length;
    }
}