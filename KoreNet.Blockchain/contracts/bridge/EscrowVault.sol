// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/utils/Pausable.sol";
import "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import "@openzeppelin/contracts/utils/cryptography/ECDSA.sol";
import "@openzeppelin/contracts/utils/cryptography/MessageHashUtils.sol";

/**
 * @title EscrowVault
 * @notice Source-side vault of the Kore lock/mint bridge corridor.
 *         Users call {lockForMint} to escrow native coin or a whitelisted
 *         ERC20; the vault emits a monotonic {Locked} event that the Kore
 *         relayer converts into a federation-signed attestation consumed by
 *         the paired {LockMintBridge} on the destination chain.
 *
 *         Release on the source side only happens when the user has burned
 *         the wrapped asset on the destination chain. The relayer collects a
 *         federation quorum of {releaseDigest} signatures and calls
 *         {releaseFromBurn} to transfer the locked asset to the user.
 *
 *         Double-spend protection:
 *           - {nextLockId} is monotonic; each {Locked} event is uniquely
 *             keyed by (chainid, address(this), lockId).
 *           - {releasedBurns[(destChainId, burnId)]} prevents the same
 *             destination burn from releasing escrow twice.
 *           - {usedAttestations[digest]} prevents replay of any attestation
 *             across the contract.
 *
 *         Token whitelisting: assets must be enabled by
 *         {DEFAULT_ADMIN_ROLE} before users can lock them. Native coin is
 *         represented by address(0) and must be enabled separately.
 *
 *         Federation management: signers carry {SIGNER_ROLE}; {threshold}
 *         is adjusted by admin and enforced on every release.
 */
contract EscrowVault is AccessControl, Pausable, ReentrancyGuard {
    using SafeERC20 for IERC20;
    using ECDSA for bytes32;
    using MessageHashUtils for bytes32;

    // ── roles ──────────────────────────────────────────────────────────────
    bytes32 public constant PAUSER_ROLE  = keccak256("PAUSER_ROLE");
    bytes32 public constant SIGNER_ROLE  = keccak256("SIGNER_ROLE");
    bytes32 public constant RELAYER_ROLE = keccak256("RELAYER_ROLE");

    // domain separators — prefixed into every attestation hash to prevent
    // cross-domain signature replay.
    bytes32 private constant _RELEASE_DOMAIN = keccak256("KORE_ESCROWVAULT_RELEASE_V1");

    // ── state ──────────────────────────────────────────────────────────────
    address public constant NATIVE = address(0);

    mapping(address => bool) public assetEnabled; // token => enabled (native = 0x0)

    uint256 public threshold;       // M-of-N federation quorum
    uint256 public signerCount;     // N, kept in sync with SIGNER_ROLE grants
    uint256 public nextLockId;      // monotonic counter

    struct LockRecord {
        address asset;        // NATIVE or ERC20 address
        address depositor;    // original locker
        uint256 amount;       // in asset-native units
        uint256 destChainId;  // target EVM chain id
        bytes32 destRecipient; // bytes32 to accommodate non-EVM destinations
        uint256 lockedAt;
    }

    mapping(uint256 => LockRecord) public locks;                  // lockId => record
    mapping(bytes32 => bool)       public releasedBurns;          // key = H(destChainId, burnId)
    mapping(bytes32 => bool)       public usedAttestations;

    // ── events ─────────────────────────────────────────────────────────────
    event AssetEnabled(address indexed asset, bool enabled);
    event FederationThresholdSet(uint256 threshold, uint256 signerCount);
    event SignerAdded(address indexed signer);
    event SignerRemoved(address indexed signer);
    event Locked(
        uint256 indexed lockId,
        address indexed asset,
        address indexed depositor,
        uint256 amount,
        uint256 destChainId,
        bytes32 destRecipient
    );
    event Released(
        bytes32 indexed burnKey,
        uint256 indexed destChainId,
        uint256 indexed burnId,
        address asset,
        address recipient,
        uint256 amount,
        address relayer
    );

    // ── constructor ───────────────────────────────────────────────────────
    constructor(address admin, uint256 initialThreshold) {
        require(admin != address(0), "vault: admin=0");
        require(initialThreshold > 0, "vault: threshold=0");
        threshold = initialThreshold;
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE, admin);
    }

    // ── admin: asset whitelist ────────────────────────────────────────────
    function setAssetEnabled(address asset, bool enabled)
        external
        onlyRole(DEFAULT_ADMIN_ROLE)
    {
        assetEnabled[asset] = enabled;
        emit AssetEnabled(asset, enabled);
    }

    // ── admin: federation management ──────────────────────────────────────
    function addSigner(address signer) external onlyRole(DEFAULT_ADMIN_ROLE) {
        require(signer != address(0), "vault: signer=0");
        require(!hasRole(SIGNER_ROLE, signer), "vault: already signer");
        _grantRole(SIGNER_ROLE, signer);
        signerCount += 1;
        emit SignerAdded(signer);
    }

    function removeSigner(address signer) external onlyRole(DEFAULT_ADMIN_ROLE) {
        require(hasRole(SIGNER_ROLE, signer), "vault: not signer");
        _revokeRole(SIGNER_ROLE, signer);
        signerCount -= 1;
        require(threshold <= signerCount, "vault: threshold>signerCount");
        emit SignerRemoved(signer);
    }

    function setThreshold(uint256 newThreshold) external onlyRole(DEFAULT_ADMIN_ROLE) {
        require(newThreshold > 0, "vault: threshold=0");
        require(newThreshold <= signerCount, "vault: threshold>signerCount");
        threshold = newThreshold;
        emit FederationThresholdSet(newThreshold, signerCount);
    }

    // ── lock (source → dest) ──────────────────────────────────────────────
    /// @notice Lock native coin to be minted as wrapped asset on destChainId.
    function lockNative(uint256 destChainId, bytes32 destRecipient)
        external
        payable
        whenNotPaused
        nonReentrant
        returns (uint256 lockId)
    {
        require(assetEnabled[NATIVE], "vault: native-disabled");
        require(msg.value > 0, "vault: zero-amount");
        require(destChainId != 0 && destChainId != block.chainid, "vault: bad-destChain");
        require(destRecipient != bytes32(0), "vault: recipient=0");

        lockId = ++nextLockId;
        locks[lockId] = LockRecord({
            asset:         NATIVE,
            depositor:     msg.sender,
            amount:        msg.value,
            destChainId:   destChainId,
            destRecipient: destRecipient,
            lockedAt:      block.timestamp
        });

        emit Locked(lockId, NATIVE, msg.sender, msg.value, destChainId, destRecipient);
    }

    /// @notice Lock an ERC20 to be minted as wrapped asset on destChainId.
    function lockERC20(
        address token,
        uint256 amount,
        uint256 destChainId,
        bytes32 destRecipient
    )
        external
        whenNotPaused
        nonReentrant
        returns (uint256 lockId)
    {
        require(token != address(0), "vault: token=0");
        require(assetEnabled[token], "vault: asset-disabled");
        require(amount > 0, "vault: zero-amount");
        require(destChainId != 0 && destChainId != block.chainid, "vault: bad-destChain");
        require(destRecipient != bytes32(0), "vault: recipient=0");

        uint256 balBefore = IERC20(token).balanceOf(address(this));
        IERC20(token).safeTransferFrom(msg.sender, address(this), amount);
        uint256 received = IERC20(token).balanceOf(address(this)) - balBefore;
        require(received == amount, "vault: fee-on-transfer unsupported");

        lockId = ++nextLockId;
        locks[lockId] = LockRecord({
            asset:         token,
            depositor:     msg.sender,
            amount:        amount,
            destChainId:   destChainId,
            destRecipient: destRecipient,
            lockedAt:      block.timestamp
        });

        emit Locked(lockId, token, msg.sender, amount, destChainId, destRecipient);
    }

    // ── release (dest burn → source unlock) ────────────────────────────────
    function burnKey(uint256 destChainId, uint256 burnId) public pure returns (bytes32) {
        return keccak256(abi.encode(destChainId, burnId));
    }

    function releaseDigest(
        uint256 destChainId,
        uint256 burnId,
        address asset,
        address recipient,
        uint256 amount
    )
        public
        view
        returns (bytes32)
    {
        return keccak256(
            abi.encode(
                _RELEASE_DOMAIN,
                block.chainid,
                address(this),
                destChainId,
                burnId,
                asset,
                recipient,
                amount
            )
        );
    }

    /// @notice Federation-attested release following a burn on destChainId.
    ///         Anyone with RELAYER_ROLE may submit; the release is permissionless
    ///         in beneficiary (recipient is encoded in the signed digest).
    function releaseFromBurn(
        uint256 destChainId,
        uint256 burnId,
        address asset,
        address recipient,
        uint256 amount,
        bytes[] calldata signatures
    )
        external
        whenNotPaused
        nonReentrant
        onlyRole(RELAYER_ROLE)
    {
        require(recipient != address(0), "vault: recipient=0");
        require(amount > 0, "vault: zero-amount");

        bytes32 bKey = burnKey(destChainId, burnId);
        require(!releasedBurns[bKey], "vault: burn-used");

        bytes32 digest = releaseDigest(destChainId, burnId, asset, recipient, amount);
        _verifyFederationQuorum(digest, signatures);

        releasedBurns[bKey] = true;

        if (asset == NATIVE) {
            (bool ok, ) = payable(recipient).call{value: amount}("");
            require(ok, "vault: native-send-failed");
        } else {
            IERC20(asset).safeTransfer(recipient, amount);
        }

        emit Released(bKey, destChainId, burnId, asset, recipient, amount, msg.sender);
    }

    // ── internal: quorum signature verification ────────────────────────────
    function _verifyFederationQuorum(bytes32 digest, bytes[] calldata signatures) internal {
        require(threshold > 0, "vault: threshold unset");
        require(signatures.length >= threshold, "vault: too few sigs");
        require(!usedAttestations[digest], "vault: digest-replay");

        bytes32 ethHash = digest.toEthSignedMessageHash();

        address[] memory seen = new address[](signatures.length);
        uint256 validCount = 0;
        for (uint256 i = 0; i < signatures.length; i++) {
            address signer = ethHash.recover(signatures[i]);
            require(hasRole(SIGNER_ROLE, signer), "vault: bad-signer");
            for (uint256 j = 0; j < validCount; j++) {
                require(seen[j] != signer, "vault: dup-signer");
            }
            seen[validCount] = signer;
            validCount += 1;
        }
        require(validCount >= threshold, "vault: threshold-not-met");
        usedAttestations[digest] = true;
    }

    // ── pausing ───────────────────────────────────────────────────────────
    function pause()   external onlyRole(PAUSER_ROLE) { _pause(); }
    function unpause() external onlyRole(PAUSER_ROLE) { _unpause(); }

    // Deliberately no receive()/fallback(): native locks must go through
    // lockNative() so every credit is recorded with a depositor + destChain.
}
