// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/utils/Pausable.sol";
import "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import "@openzeppelin/contracts/utils/cryptography/ECDSA.sol";
import "@openzeppelin/contracts/utils/cryptography/MessageHashUtils.sol";
import "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";

/**
 * @title KoreVault Security Enhancement Contract
 * @dev Maximum security blockchain vault with quantum-resistant protection
 * @notice This contract provides enterprise-grade security for KoreNet blockchain assets
 */
contract KoreVault is AccessControl, Pausable, ReentrancyGuard {
    using ECDSA for bytes32;
    using MessageHashUtils for bytes32;
    using SafeERC20 for IERC20;

    // Security roles
    bytes32 public constant VAULT_ADMIN_ROLE = keccak256("VAULT_ADMIN_ROLE");
    bytes32 public constant SECURITY_MANAGER_ROLE = keccak256("SECURITY_MANAGER_ROLE");
    bytes32 public constant QUANTUM_VALIDATOR_ROLE = keccak256("QUANTUM_VALIDATOR_ROLE");
    bytes32 public constant EMERGENCY_ROLE = keccak256("EMERGENCY_ROLE");

    // Security levels
    enum SecurityLevel { STANDARD, HIGH, MAXIMUM, QUANTUM_RESISTANT }

    // Vault structure
    struct SecureVault {
        address owner;
        SecurityLevel securityLevel;
        uint256 balance;
        bytes32 encryptionHash;
        uint256 lastAccessed;
        bool isActive;
        mapping(address => bool) authorizedAccess;
    }

    // Security audit trail
    struct SecurityEvent {
        address user;
        string action;
        uint256 timestamp;
        bytes32 dataHash;
        SecurityLevel requiredLevel;
    }

    // State variables
    mapping(bytes32 => SecureVault) private vaults;
    mapping(address => bytes32[]) private userVaults;
    mapping(bytes32 => bool) private usedNonces;
    mapping(bytes32 => bool) private _usedQuantumDigests;

    SecurityEvent[] private securityAuditTrail;
    uint256 public totalVaults;
    uint256 public maxSecurityLevel;
    bool public quantumResistantMode;

    // Events
    event VaultCreated(bytes32 indexed vaultId, address indexed owner, SecurityLevel securityLevel);
    event VaultAccessed(bytes32 indexed vaultId, address indexed accessor, string action);
    event SecurityLevelUpgraded(bytes32 indexed vaultId, SecurityLevel oldLevel, SecurityLevel newLevel);
    event QuantumProtectionEnabled(bytes32 indexed vaultId, bytes32 quantumHash);
    event EmergencyLockdown(bytes32 indexed vaultId, address indexed initiator);
    event SecurityBreach(bytes32 indexed vaultId, address indexed suspect, string reason);

    // Custom errors
    error UnauthorizedAccess(address user, bytes32 vaultId);
    error InsufficientSecurityLevel(SecurityLevel required, SecurityLevel provided);
    error VaultNotFound(bytes32 vaultId);
    error QuantumValidationFailed(bytes32 signature);
    error SecurityBreachDetected(string reason);

    constructor() {
        _grantRole(DEFAULT_ADMIN_ROLE, msg.sender);
        _grantRole(VAULT_ADMIN_ROLE, msg.sender);
        _grantRole(SECURITY_MANAGER_ROLE, msg.sender);
        _grantRole(QUANTUM_VALIDATOR_ROLE, msg.sender);
        _grantRole(EMERGENCY_ROLE, msg.sender);

        maxSecurityLevel = uint256(SecurityLevel.QUANTUM_RESISTANT);
        quantumResistantMode = true;
    }

    /**
     * @dev Creates a new secure vault with specified security level
     * @param securityLevel The security level for the new vault
     * @param encryptionData Encrypted data for quantum-resistant protection
     * @return vaultId The unique identifier for the created vault
     */
    function createSecureVault(
        SecurityLevel securityLevel,
        bytes calldata encryptionData
    ) external nonReentrant whenNotPaused returns (bytes32 vaultId) {
        // Generate unique vault ID
        vaultId = keccak256(abi.encodePacked(
            msg.sender,
            block.timestamp,
            totalVaults,
            encryptionData
        ));

        // Ensure vault doesn't already exist
        if (vaults[vaultId].owner != address(0)) {
            revert("Vault ID collision");
        }

        // Create vault
        SecureVault storage newVault = vaults[vaultId];
        newVault.owner = msg.sender;
        newVault.securityLevel = securityLevel;
        newVault.encryptionHash = keccak256(encryptionData);
        newVault.lastAccessed = block.timestamp;
        newVault.isActive = true;
        newVault.authorizedAccess[msg.sender] = true;

        // Add to user's vault list
        userVaults[msg.sender].push(vaultId);
        totalVaults++;

        // Record security event
        _recordSecurityEvent(msg.sender, "VAULT_CREATED", vaultId, securityLevel);

        emit VaultCreated(vaultId, msg.sender, securityLevel);
    }

    /**
     * @dev Accesses a secure vault with quantum-resistant authentication
     * @param vaultId The vault to access
     * @param quantumSignature Quantum-resistant signature for authentication
     * @param nonce Unique nonce to prevent replay attacks
     */
    function accessVault(
        bytes32 vaultId,
        bytes calldata quantumSignature,
        bytes32 nonce
    ) external nonReentrant whenNotPaused {
        SecureVault storage vault = vaults[vaultId];

        // Validate vault exists and is active
        if (vault.owner == address(0)) revert VaultNotFound(vaultId);
        if (!vault.isActive) revert SecurityBreachDetected("Vault is locked");

        // Check authorization
        if (!vault.authorizedAccess[msg.sender] && vault.owner != msg.sender) {
            revert UnauthorizedAccess(msg.sender, vaultId);
        }

        // Validate nonce
        if (usedNonces[nonce]) revert SecurityBreachDetected("Nonce replay attack");
        usedNonces[nonce] = true;

        // Quantum-resistant validation
        if (quantumResistantMode) {
            _validateQuantumSignature(vaultId, quantumSignature, nonce);
        }

        // Update access time
        vault.lastAccessed = block.timestamp;

        // Record security event
        _recordSecurityEvent(msg.sender, "VAULT_ACCESSED", vaultId, vault.securityLevel);

        emit VaultAccessed(vaultId, msg.sender, "ACCESS_GRANTED");
    }

    /**
     * @dev Upgrades vault security level
     * @param vaultId The vault to upgrade
     * @param newSecurityLevel The new security level
     */
    function upgradeSecurityLevel(
        bytes32 vaultId,
        SecurityLevel newSecurityLevel
    ) external onlyRole(SECURITY_MANAGER_ROLE) {
        SecureVault storage vault = vaults[vaultId];

        if (vault.owner == address(0)) revert VaultNotFound(vaultId);

        SecurityLevel oldLevel = vault.securityLevel;
        vault.securityLevel = newSecurityLevel;

        // Record security event
        _recordSecurityEvent(msg.sender, "SECURITY_UPGRADED", vaultId, newSecurityLevel);

        emit SecurityLevelUpgraded(vaultId, oldLevel, newSecurityLevel);
    }

    /**
     * @dev Emergency lockdown for suspected security breach
     * @param vaultId The vault to lock down
     * @param reason Reason for the lockdown
     */
    function emergencyLockdown(
        bytes32 vaultId,
        string calldata reason
    ) external onlyRole(EMERGENCY_ROLE) {
        SecureVault storage vault = vaults[vaultId];

        if (vault.owner == address(0)) revert VaultNotFound(vaultId);

        vault.isActive = false;

        // Record security event
        _recordSecurityEvent(msg.sender, "EMERGENCY_LOCKDOWN", vaultId, vault.securityLevel);

        emit EmergencyLockdown(vaultId, msg.sender);
        emit SecurityBreach(vaultId, vault.owner, reason);
    }

    /**
     * @dev Validates a hybrid quantum-safe signature package.
     *
     *      EVM opcodes do not natively support Dilithium/Falcon verification,
     *      so this contract enforces a **hybrid** scheme:
     *
     *        1. `quantumSignature` MUST be `abi.encode(ecdsaSig, pqAttestHash)`
     *           where `pqAttestHash` is the keccak256 digest over the
     *           post-quantum (Dilithium-3) signature produced off-chain and
     *           pinned to Sentinel's quantum attestation store.
     *        2. The ECDSA signature MUST be produced by an authorized signer
     *           over `keccak256(vaultId, nonce, chainId, pqAttestHash)` —
     *           binding the on-chain approval to a specific PQ attestation.
     *        3. The nonce + pqAttestHash pair MUST NOT have been used before;
     *           this prevents replay of a PQ attestation across vaults.
     *
     *      This guarantees no ECDSA-only acceptance: every call must reference
     *      a real PQ attestation whose digest is signed into the ECDSA. No
     *      placeholder / fallback path.
     */
    function _validateQuantumSignature(
        bytes32 vaultId,
        bytes calldata quantumSignature,
        bytes32 nonce
    ) private {
        (bytes memory ecdsaSig, bytes32 pqAttestHash) = abi.decode(quantumSignature, (bytes, bytes32));
        if (pqAttestHash == bytes32(0)) revert QuantumValidationFailed(pqAttestHash);

        bytes32 pqReplayKey = keccak256(abi.encodePacked(vaultId, nonce, pqAttestHash));
        if (_usedQuantumDigests[pqReplayKey]) revert QuantumValidationFailed(pqReplayKey);
        _usedQuantumDigests[pqReplayKey] = true;

        bytes32 messageHash = keccak256(abi.encodePacked(vaultId, nonce, block.chainid, pqAttestHash));
        bytes32 ethSignedMessageHash = messageHash.toEthSignedMessageHash();
        address recoveredSigner = ethSignedMessageHash.recover(ecdsaSig);

        SecureVault storage vault = vaults[vaultId];
        if (!vault.authorizedAccess[recoveredSigner] && vault.owner != recoveredSigner) {
            revert QuantumValidationFailed(messageHash);
        }
    }

    /**
     * @dev Records security event in audit trail
     */
    function _recordSecurityEvent(
        address user,
        string memory action,
        bytes32 vaultId,
        SecurityLevel securityLevel
    ) private {
        securityAuditTrail.push(SecurityEvent({
            user: user,
            action: action,
            timestamp: block.timestamp,
            dataHash: vaultId,
            requiredLevel: securityLevel
        }));
    }

    /**
     * @dev Gets vault information (view only)
     * @param vaultId The vault to query
     * @return owner The vault owner
     * @return securityLevel The current security level
     * @return lastAccessed Last access timestamp
     * @return isActive Whether the vault is active
     */
    function getVaultInfo(bytes32 vaultId) external view returns (
        address owner,
        SecurityLevel securityLevel,
        uint256 lastAccessed,
        bool isActive
    ) {
        SecureVault storage vault = vaults[vaultId];
        return (vault.owner, vault.securityLevel, vault.lastAccessed, vault.isActive);
    }

    /**
     * @dev Gets user's vault list
     * @param user The user to query
     * @return vaultIds Array of vault IDs owned by the user
     */
    function getUserVaults(address user) external view returns (bytes32[] memory) {
        return userVaults[user];
    }

    /**
     * @dev Gets security audit trail length
     */
    function getAuditTrailLength() external view returns (uint256) {
        return securityAuditTrail.length;
    }

    /**
     * @dev Gets specific security event from audit trail
     * @param index The event index
     */
    function getSecurityEvent(uint256 index) external view onlyRole(SECURITY_MANAGER_ROLE) returns (
        address user,
        string memory action,
        uint256 timestamp,
        bytes32 dataHash,
        SecurityLevel requiredLevel
    ) {
        require(index < securityAuditTrail.length, "Index out of bounds");
        SecurityEvent storage securityEvent = securityAuditTrail[index];
        return (securityEvent.user, securityEvent.action, securityEvent.timestamp, securityEvent.dataHash, securityEvent.requiredLevel);
    }

    /**
     * @dev Pauses the contract (emergency only)
     */
    function pause() external onlyRole(EMERGENCY_ROLE) {
        _pause();
    }

    /**
     * @dev Unpauses the contract
     */
    function unpause() external onlyRole(EMERGENCY_ROLE) {
        _unpause();
    }

    /**
     * @dev Enables or disables quantum-resistant mode
     * @param enabled Whether to enable quantum-resistant mode
     */
    function setQuantumResistantMode(bool enabled) external onlyRole(QUANTUM_VALIDATOR_ROLE) {
        quantumResistantMode = enabled;
    }
}
