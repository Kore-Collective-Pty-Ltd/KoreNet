// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/utils/Pausable.sol";
import "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import "@openzeppelin/contracts/utils/cryptography/ECDSA.sol";
import "@openzeppelin/contracts/utils/cryptography/MessageHashUtils.sol";

import "./WrappedAsset.sol";

/**
 * @title LockMintBridge
 * @notice Destination-side of the Kore lock/mint bridge corridor.
 *         Given a federation-attested lock on the origin chain's
 *         EscrowVault, {mintFromLock} mints the matching {WrappedAsset}
 *         to the user on this chain. {burnForUnlock} burns the user's
 *         wrapped asset and emits a {BurnForUnlock} event that the
 *         relayer converts into a release attestation consumed by the
 *         origin chain's EscrowVault.
 *
 *         One LockMintBridge deployment backs many wrapped assets; each
 *         wrapped asset is registered with the (originChainId, originToken)
 *         pair and the contract address. The ``(originChainId, lockId)``
 *         pair uniquely identifies an origin-chain escrow event and can be
 *         minted against at most once — replay is prevented both by
 *         {consumedLocks} and by {usedAttestations}.
 */
contract LockMintBridge is AccessControl, Pausable, ReentrancyGuard {
    using ECDSA for bytes32;
    using MessageHashUtils for bytes32;

    // ── roles ──────────────────────────────────────────────────────────────
    bytes32 public constant PAUSER_ROLE  = keccak256("PAUSER_ROLE");
    bytes32 public constant SIGNER_ROLE  = keccak256("SIGNER_ROLE");
    bytes32 public constant RELAYER_ROLE = keccak256("RELAYER_ROLE");

    // domain separators
    bytes32 private constant _MINT_DOMAIN = keccak256("KORE_LOCKMINT_MINT_V1");

    // ── state ──────────────────────────────────────────────────────────────
    struct AssetRegistration {
        WrappedAsset wrapped;
        uint256 originChainId;
        address originToken;  // address(0) = native on origin
        bool    enabled;
    }

    /// @notice Asset key = keccak256(originChainId, originToken) → registration.
    mapping(bytes32 => AssetRegistration) public registrations;

    uint256 public threshold;
    uint256 public signerCount;
    uint256 public nextBurnId;

    struct MintRecord {
        uint256 originChainId;
        uint256 lockId;
        address wrapped;
        address recipient;
        uint256 amount;
        uint256 mintedAt;
    }

    struct BurnRecord {
        address wrapped;
        address burner;
        uint256 amount;
        uint256 originChainId;
        bytes32 originRecipient;
        uint256 burnedAt;
    }

    mapping(bytes32 => bool)        public consumedLocks;   // key = H(originChainId, lockId)
    mapping(bytes32 => MintRecord)  public mints;           // same key
    mapping(uint256 => BurnRecord)  public burns;
    mapping(bytes32 => bool)        public usedAttestations;

    // ── events ────────────────────────────────────────────────────────────
    event AssetRegistered(
        bytes32 indexed assetKey,
        address indexed wrapped,
        uint256 indexed originChainId,
        address originToken
    );
    event AssetEnabled(bytes32 indexed assetKey, bool enabled);
    event FederationThresholdSet(uint256 threshold, uint256 signerCount);
    event SignerAdded(address indexed signer);
    event SignerRemoved(address indexed signer);
    event MintedFromLock(
        bytes32 indexed lockKey,
        uint256 indexed originChainId,
        uint256 indexed lockId,
        address wrapped,
        address recipient,
        uint256 amount
    );
    event BurnForUnlock(
        uint256 indexed burnId,
        address indexed wrapped,
        address indexed burner,
        uint256 amount,
        uint256 originChainId,
        bytes32 originRecipient
    );

    // ── constructor ───────────────────────────────────────────────────────
    constructor(address admin, uint256 initialThreshold) {
        require(admin != address(0), "lmb: admin=0");
        require(initialThreshold > 0, "lmb: threshold=0");
        threshold = initialThreshold;
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE, admin);
    }

    // ── admin: asset registration ─────────────────────────────────────────
    function assetKey(uint256 originChainId, address originToken) public pure returns (bytes32) {
        return keccak256(abi.encode(originChainId, originToken));
    }

    function registerAsset(
        uint256 originChainId,
        address originToken,
        address wrapped
    )
        external
        onlyRole(DEFAULT_ADMIN_ROLE)
    {
        require(originChainId != 0, "lmb: originChain=0");
        require(wrapped != address(0), "lmb: wrapped=0");
        WrappedAsset wa = WrappedAsset(wrapped);
        require(wa.originChainId() == originChainId, "lmb: originChain-mismatch");
        require(wa.originToken() == originToken, "lmb: originToken-mismatch");

        bytes32 key = assetKey(originChainId, originToken);
        require(address(registrations[key].wrapped) == address(0), "lmb: already-registered");

        registrations[key] = AssetRegistration({
            wrapped:       wa,
            originChainId: originChainId,
            originToken:   originToken,
            enabled:       true
        });
        emit AssetRegistered(key, wrapped, originChainId, originToken);
    }

    function setAssetEnabled(bytes32 key, bool enabled)
        external
        onlyRole(DEFAULT_ADMIN_ROLE)
    {
        require(address(registrations[key].wrapped) != address(0), "lmb: unknown-asset");
        registrations[key].enabled = enabled;
        emit AssetEnabled(key, enabled);
    }

    // ── admin: federation management ──────────────────────────────────────
    function addSigner(address signer) external onlyRole(DEFAULT_ADMIN_ROLE) {
        require(signer != address(0), "lmb: signer=0");
        require(!hasRole(SIGNER_ROLE, signer), "lmb: already signer");
        _grantRole(SIGNER_ROLE, signer);
        signerCount += 1;
        emit SignerAdded(signer);
    }

    function removeSigner(address signer) external onlyRole(DEFAULT_ADMIN_ROLE) {
        require(hasRole(SIGNER_ROLE, signer), "lmb: not signer");
        _revokeRole(SIGNER_ROLE, signer);
        signerCount -= 1;
        require(threshold <= signerCount, "lmb: threshold>signerCount");
        emit SignerRemoved(signer);
    }

    function setThreshold(uint256 newThreshold) external onlyRole(DEFAULT_ADMIN_ROLE) {
        require(newThreshold > 0, "lmb: threshold=0");
        require(newThreshold <= signerCount, "lmb: threshold>signerCount");
        threshold = newThreshold;
        emit FederationThresholdSet(newThreshold, signerCount);
    }

    // ── mint (origin lock → dest mint) ────────────────────────────────────
    function lockKey(uint256 originChainId, uint256 lockId) public pure returns (bytes32) {
        return keccak256(abi.encode(originChainId, lockId));
    }

    function mintDigest(
        uint256 originChainId,
        uint256 lockId,
        address wrapped,
        address recipient,
        uint256 amount
    )
        public
        view
        returns (bytes32)
    {
        return keccak256(
            abi.encode(
                _MINT_DOMAIN,
                block.chainid,
                address(this),
                originChainId,
                lockId,
                wrapped,
                recipient,
                amount
            )
        );
    }

    function mintFromLock(
        uint256 originChainId,
        uint256 lockId,
        address originToken,
        address recipient,
        uint256 amount,
        bytes[] calldata signatures
    )
        external
        whenNotPaused
        nonReentrant
        onlyRole(RELAYER_ROLE)
    {
        require(recipient != address(0), "lmb: recipient=0");
        require(amount > 0, "lmb: zero-amount");

        bytes32 aKey = assetKey(originChainId, originToken);
        AssetRegistration storage reg = registrations[aKey];
        require(address(reg.wrapped) != address(0), "lmb: asset-unregistered");
        require(reg.enabled, "lmb: asset-disabled");

        bytes32 lKey = lockKey(originChainId, lockId);
        require(!consumedLocks[lKey], "lmb: lock-consumed");

        bytes32 digest = mintDigest(originChainId, lockId, address(reg.wrapped), recipient, amount);
        _verifyFederationQuorum(digest, signatures);

        consumedLocks[lKey] = true;
        mints[lKey] = MintRecord({
            originChainId: originChainId,
            lockId:        lockId,
            wrapped:       address(reg.wrapped),
            recipient:     recipient,
            amount:        amount,
            mintedAt:      block.timestamp
        });

        reg.wrapped.bridgeMint(recipient, amount);
        emit MintedFromLock(lKey, originChainId, lockId, address(reg.wrapped), recipient, amount);
    }

    // ── burn (dest burn → origin unlock) ──────────────────────────────────
    /// @notice Burn wrapped asset to initiate a release on the origin chain.
    ///         The user must hold the wrapped asset; no approval is needed
    ///         because the bridge burns directly from the caller via BRIDGE_ROLE.
    ///         Returns the monotonic burnId, which the relayer uses as input
    ///         to {EscrowVault.releaseDigest} on the origin chain.
    function burnForUnlock(
        address wrapped,
        uint256 amount,
        bytes32 originRecipient
    )
        external
        whenNotPaused
        nonReentrant
        returns (uint256 burnId)
    {
        require(amount > 0, "lmb: zero-amount");
        require(originRecipient != bytes32(0), "lmb: recipient=0");
        require(wrapped != address(0), "lmb: wrapped=0");

        WrappedAsset wa = WrappedAsset(wrapped);
        bytes32 aKey = assetKey(wa.originChainId(), wa.originToken());
        AssetRegistration storage reg = registrations[aKey];
        require(address(reg.wrapped) == wrapped, "lmb: asset-unregistered");
        require(reg.enabled, "lmb: asset-disabled");

        wa.bridgeBurn(msg.sender, amount);

        burnId = ++nextBurnId;
        burns[burnId] = BurnRecord({
            wrapped:         wrapped,
            burner:          msg.sender,
            amount:          amount,
            originChainId:   wa.originChainId(),
            originRecipient: originRecipient,
            burnedAt:        block.timestamp
        });

        emit BurnForUnlock(
            burnId,
            wrapped,
            msg.sender,
            amount,
            wa.originChainId(),
            originRecipient
        );
    }

    // ── internal: quorum signature verification ────────────────────────────
    function _verifyFederationQuorum(bytes32 digest, bytes[] calldata signatures) internal {
        require(threshold > 0, "lmb: threshold unset");
        require(signatures.length >= threshold, "lmb: too few sigs");
        require(!usedAttestations[digest], "lmb: digest-replay");

        bytes32 ethHash = digest.toEthSignedMessageHash();

        address[] memory seen = new address[](signatures.length);
        uint256 validCount = 0;
        for (uint256 i = 0; i < signatures.length; i++) {
            address signer = ethHash.recover(signatures[i]);
            require(hasRole(SIGNER_ROLE, signer), "lmb: bad-signer");
            for (uint256 j = 0; j < validCount; j++) {
                require(seen[j] != signer, "lmb: dup-signer");
            }
            seen[validCount] = signer;
            validCount += 1;
        }
        require(validCount >= threshold, "lmb: threshold-not-met");
        usedAttestations[digest] = true;
    }

    // ── pausing ───────────────────────────────────────────────────────────
    function pause()   external onlyRole(PAUSER_ROLE) { _pause(); }
    function unpause() external onlyRole(PAUSER_ROLE) { _unpause(); }
}
