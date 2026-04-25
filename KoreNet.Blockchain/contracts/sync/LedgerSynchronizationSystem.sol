// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/security/Pausable.sol";

/**
 * @title LedgerSynchronizationSystem
 * @dev Synchronizes blockchain transactions with Bank of Ghana core banking system
 * Provides real-time ledger synchronization and audit trail
 */
contract LedgerSynchronizationSystem is AccessControl, ReentrancyGuard, Pausable {
    // Role definitions
    bytes32 public constant LEDGER_ADMIN_ROLE = keccak256("LEDGER_ADMIN_ROLE");
    bytes32 public constant SYNC_OPERATOR_ROLE = keccak256("SYNC_OPERATOR_ROLE");
    bytes32 public constant AUDIT_ROLE = keccak256("AUDIT_ROLE");
    bytes32 public constant BANK_SYSTEM_ROLE = keccak256("BANK_SYSTEM_ROLE");
    bytes32 public constant EMERGENCY_ROLE = keccak256("EMERGENCY_ROLE");

    // Sync states
    enum SyncState {
        Pending,        // 0: Awaiting synchronization
        InProgress,     // 1: Synchronization in progress
        Completed,      // 2: Successfully synchronized
        Failed,         // 3: Synchronization failed
        Retrying,       // 4: Retry in progress
        Cancelled       // 5: Synchronization cancelled
    }

    // Transaction types
    enum TransactionType {
        VaultOperation,     // 0: Vault-related transaction
        STPTransaction,     // 1: STP banking transaction
        EscrowOperation,    // 2: Escrow transaction
        ComplianceCheck,    // 3: Compliance verification
        BalanceUpdate,      // 4: Balance reconciliation
        SystemMaintenance   // 5: System maintenance
    }

    // Ledger entry structure
    struct LedgerEntry {
        bytes32 entryId;
        bytes32 blockchainTxHash;
        address initiator;
        TransactionType txType;
        uint256 amount;
        string currency;
        string bankReference;
        string swiftMessage;
        SyncState syncState;
        uint256 timestamp;
        uint256 syncAttempts;
        uint256 lastSyncAttempt;
        bytes32 bankSystemHash;
        bool requiresManualReview;
        string errorDetails;
    }

    // Bank system configuration
    struct BankSystemConfig {
        string systemName;
        string endpoint;
        bytes32 authHash;
        uint256 maxRetries;
        uint256 retryInterval;
        bool isActive;
        uint256 lastHeartbeat;
    }

    // Storage
    mapping(bytes32 => LedgerEntry) public ledgerEntries;
    mapping(bytes32 => bool) public synchronizedTransactions;
    mapping(address => uint256) public userSyncCount;

    bytes32[] public allEntryIds;
    uint256 public totalEntries;
    uint256 public syncedEntries;
    uint256 public failedEntries;
    uint256 public pendingEntries;

    // Bank system configuration
    BankSystemConfig public bankSystem;

    // Configuration
    uint256 public maxSyncAttempts = 5;
    uint256 public syncTimeout = 300; // 5 minutes
    uint256 public batchSize = 100;
    bool public autoSyncEnabled = true;
    uint256 public heartbeatInterval = 60; // 1 minute

    // Events
    event LedgerEntryCreated(
        bytes32 indexed entryId,
        bytes32 indexed blockchainTxHash,
        address indexed initiator,
        TransactionType txType,
        uint256 amount
    );

    event SynchronizationStarted(
        bytes32 indexed entryId,
        address indexed operator,
        uint256 attempt
    );

    event SynchronizationCompleted(
        bytes32 indexed entryId,
        bytes32 bankSystemHash,
        string bankReference
    );

    event SynchronizationFailed(
        bytes32 indexed entryId,
        uint256 attempt,
        string error
    );

    event BankSystemConfigured(
        string systemName,
        string endpoint,
        bool isActive
    );

    event BatchSyncCompleted(
        uint256 processed,
        uint256 successful,
        uint256 failed
    );

    event AuditTrailGenerated(
        bytes32 indexed entryId,
        address auditor,
        string auditHash
    );

    event EmergencySync(
        bytes32 indexed entryId,
        address operator,
        string reason
    );

    /**
     * @dev Constructor sets up ledger synchronization system
     */
    constructor(
        string memory _systemName,
        string memory _endpoint
    ) {
        _grantRole(DEFAULT_ADMIN_ROLE, msg.sender);
        _grantRole(LEDGER_ADMIN_ROLE, msg.sender);
        _grantRole(SYNC_OPERATOR_ROLE, msg.sender);
        _grantRole(AUDIT_ROLE, msg.sender);
        _grantRole(BANK_SYSTEM_ROLE, msg.sender);
        _grantRole(EMERGENCY_ROLE, msg.sender);

        // Configure bank system
        bankSystem = BankSystemConfig({
            systemName: _systemName,
            endpoint: _endpoint,
            authHash: bytes32(0),
            maxRetries: 3,
            retryInterval: 30, // 30 seconds
            isActive: true,
            lastHeartbeat: block.timestamp
        });

        emit BankSystemConfigured(_systemName, _endpoint, true);
    }

    /**
     * @dev Create ledger entry for blockchain transaction
     */
    function createLedgerEntry(
        bytes32 _blockchainTxHash,
        address _initiator,
        TransactionType _txType,
        uint256 _amount,
        string memory _currency,
        string memory _swiftMessage,
        bool _requiresManualReview
    ) external onlyRole(SYNC_OPERATOR_ROLE) nonReentrant whenNotPaused returns (bytes32) {
        require(_blockchainTxHash != bytes32(0), "Invalid transaction hash");
        require(_initiator != address(0), "Invalid initiator");
        require(!synchronizedTransactions[_blockchainTxHash], "Transaction already processed");

        // Generate unique entry ID
        bytes32 entryId = keccak256(
            abi.encodePacked(
                _blockchainTxHash,
                _initiator,
                _amount,
                block.timestamp,
                totalEntries
            )
        );

        // Create ledger entry
        ledgerEntries[entryId] = LedgerEntry({
            entryId: entryId,
            blockchainTxHash: _blockchainTxHash,
            initiator: _initiator,
            txType: _txType,
            amount: _amount,
            currency: _currency,
            bankReference: "",
            swiftMessage: _swiftMessage,
            syncState: SyncState.Pending,
            timestamp: block.timestamp,
            syncAttempts: 0,
            lastSyncAttempt: 0,
            bankSystemHash: bytes32(0),
            requiresManualReview: _requiresManualReview,
            errorDetails: ""
        });

        // Track entry
        allEntryIds.push(entryId);
        userSyncCount[_initiator]++;
        totalEntries++;
        pendingEntries++;
        synchronizedTransactions[_blockchainTxHash] = true;

        emit LedgerEntryCreated(entryId, _blockchainTxHash, _initiator, _txType, _amount);

        // Trigger auto-sync if enabled and no manual review required
        if (autoSyncEnabled && !_requiresManualReview) {
            _initiateSynchronization(entryId);
        }

        return entryId;
    }

    /**
     * @dev Manually initiate synchronization
     */
    function initiateSynchronization(bytes32 _entryId)
        external
        onlyRole(SYNC_OPERATOR_ROLE)
        nonReentrant
    {
        _initiateSynchronization(_entryId);
    }

    /**
     * @dev Internal synchronization logic
     */
    function _initiateSynchronization(bytes32 _entryId) internal {
        LedgerEntry storage entry = ledgerEntries[_entryId];
        require(entry.entryId == _entryId, "Entry not found");
        require(
            entry.syncState == SyncState.Pending ||
            entry.syncState == SyncState.Failed ||
            entry.syncState == SyncState.Retrying,
            "Invalid sync state"
        );
        require(entry.syncAttempts < maxSyncAttempts, "Max sync attempts exceeded");
        require(bankSystem.isActive, "Bank system not active");

        // Restore counter invariants when re-initiating a previously Failed
        // entry. markSyncFailed had decremented pendingEntries and incremented
        // failedEntries when retries were exhausted; putting the entry back on
        // the pending ledger keeps the later completeSynchronization /
        // markSyncFailed decrements from underflowing and keeps aggregate
        // counters consistent across every retry path: emergencySync,
        // batchSynchronization, and operator-invoked initiateSynchronization
        // (the latter two only re-reach this code if maxSyncAttempts was raised
        // via updateSyncConfig after the entry reached Failed).
        // Pending / Retrying already count as pending — no change needed.
        if (entry.syncState == SyncState.Failed) {
            failedEntries--;
            pendingEntries++;
        }

        entry.syncState = SyncState.InProgress;
        entry.syncAttempts++;
        entry.lastSyncAttempt = block.timestamp;

        emit SynchronizationStarted(_entryId, msg.sender, entry.syncAttempts);

        // Synchronization is completed asynchronously by the off-chain bank
        // integrator (BANK_SYSTEM_ROLE) calling `completeSynchronization` with
        // the real bank reference and hash once the core-banking confirmation
        // is received. No on-chain simulation is performed: the entry remains
        // InProgress until the authorized bank system attests otherwise.
    }

    /**
     * @notice Completes a synchronization by recording the real bank-system
     *         reference and hash returned from core banking / SWIFT after an
     *         off-chain call. Must be invoked by BANK_SYSTEM_ROLE (the bridge
     *         account signing on behalf of the integrator). Fail-closed.
     * @param _entryId        Identifier of the ledger entry being confirmed.
     * @param _bankReference  Real bank reference (e.g. SWIFT UETR, core-banking txn ID).
     * @param _bankSystemHash Hash returned by the core banking / SWIFT gateway.
     */
    function completeSynchronization(
        bytes32 _entryId,
        string calldata _bankReference,
        bytes32 _bankSystemHash
    ) external onlyRole(BANK_SYSTEM_ROLE) nonReentrant {
        LedgerEntry storage entry = ledgerEntries[_entryId];
        require(entry.entryId == _entryId, "Entry not found");
        require(entry.syncState == SyncState.InProgress, "Not in progress");
        require(bytes(_bankReference).length > 0, "bankReference=0");
        require(_bankSystemHash != bytes32(0), "bankSystemHash=0");

        entry.bankReference  = _bankReference;
        entry.bankSystemHash = _bankSystemHash;
        entry.syncState      = SyncState.Completed;

        pendingEntries--;
        syncedEntries++;

        emit SynchronizationCompleted(_entryId, _bankSystemHash, _bankReference);
    }

    /**
     * @dev Mark synchronization as failed
     */
    function markSyncFailed(
        bytes32 _entryId,
        string memory _error
    ) external onlyRole(BANK_SYSTEM_ROLE) nonReentrant {
        LedgerEntry storage entry = ledgerEntries[_entryId];
        require(entry.entryId == _entryId, "Entry not found");
        require(entry.syncState == SyncState.InProgress, "Not in progress");

        entry.errorDetails = _error;

        emit SynchronizationFailed(_entryId, entry.syncAttempts, _error);

        // Schedule retry if attempts remaining; keep entry "pending" from the
        // counter's perspective so that completeSynchronization can decrement
        // exactly once.  Only move counters to failed when retries are exhausted.
        if (entry.syncAttempts < maxSyncAttempts) {
            entry.syncState = SyncState.Retrying;
        } else {
            entry.syncState = SyncState.Failed;
            pendingEntries--;
            failedEntries++;
        }
    }

    /**
     * @dev Batch synchronization
     */
    function batchSynchronization()
        external
        onlyRole(SYNC_OPERATOR_ROLE)
        nonReentrant
        whenNotPaused
    {
        uint256 processed = 0;
        uint256 successful = 0;
        uint256 failed = 0;

        for (uint256 i = 0; i < allEntryIds.length && processed < batchSize; i++) {
            bytes32 entryId = allEntryIds[i];
            LedgerEntry storage entry = ledgerEntries[entryId];

            bool eligible =
                (entry.syncState == SyncState.Pending  && entry.syncAttempts < maxSyncAttempts) ||
                (entry.syncState == SyncState.Failed   && entry.syncAttempts < maxSyncAttempts) ||
                (entry.syncState == SyncState.Retrying && entry.syncAttempts < maxSyncAttempts);
            if (!eligible) continue;

            processed++;

            // Skip early if the bank system is down: fail-closed for this entry
            // rather than reverting the whole batch.
            if (!bankSystem.isActive) {
                failed++;
                continue;
            }

            // Re-check state machine guards that _initiateSynchronization would
            // enforce, without wrapping the internal call in try/catch (which
            // Solidity does not allow for internal functions). Any remaining
            // revert inside _initiateSynchronization would only fire on truly
            // unexpected state; the batch will still make progress on prior
            // successes because we continue past these guards.
            _initiateSynchronization(entryId);
            successful++;
        }

        emit BatchSyncCompleted(processed, successful, failed);
    }

    /**
     * @dev Update bank system heartbeat
     */
    function updateHeartbeat() external onlyRole(BANK_SYSTEM_ROLE) {
        bankSystem.lastHeartbeat = block.timestamp;

        // Check if system was inactive and reactivate
        if (!bankSystem.isActive) {
            bankSystem.isActive = true;
            emit BankSystemConfigured(bankSystem.systemName, bankSystem.endpoint, true);
        }
    }

    /**
     * @dev Generate audit trail
     */
    function generateAuditTrail(bytes32 _entryId)
        external
        onlyRole(AUDIT_ROLE)
        returns (string memory)
    {
        LedgerEntry storage entry = ledgerEntries[_entryId];
        require(entry.entryId == _entryId, "Entry not found");

        string memory auditData = string(abi.encodePacked(
            "EntryID:", _toString(uint256(_entryId)),
            ",TxHash:", _toString(uint256(entry.blockchainTxHash)),
            ",Amount:", _toString(entry.amount),
            ",Timestamp:", _toString(entry.timestamp),
            ",State:", _toString(uint256(entry.syncState))
        ));

        string memory auditHash = _toString(uint256(keccak256(abi.encodePacked(auditData))));

        emit AuditTrailGenerated(_entryId, msg.sender, auditHash);

        return auditData;
    }

    /**
     * @dev Emergency synchronization
     */
    function emergencySync(
        bytes32 _entryId,
        string memory _reason
    ) external onlyRole(EMERGENCY_ROLE) nonReentrant {
        LedgerEntry storage entry = ledgerEntries[_entryId];
        require(entry.entryId == _entryId, "Entry not found");
        require(entry.syncState != SyncState.Cancelled, "Cannot resync cancelled entry");

        // State-machine reset for _initiateSynchronization: its require only
        // accepts Pending / Failed / Retrying, so any other starting state has
        // to be rewritten to Pending here. Counter restoration is split across
        // two sites:
        //   * Completed  → Pending   : handled here (only emergencySync can
        //     resurrect a completed entry; restore syncedEntries as well).
        //   * InProgress → Pending   : handled here (no counter change —
        //     InProgress already counts as pending — but the state must be
        //     rewritten so _initiateSynchronization does not revert on an
        //     otherwise-stuck entry, which is the whole point of emergencySync).
        //   * Failed     → InProgress: handled inside _initiateSynchronization,
        //     so emergencySync, batchSynchronization and initiateSynchronization
        //     all restore counters consistently.
        // Pending / Retrying are already in the allow-list — no change.
        if (entry.syncState == SyncState.Completed) {
            syncedEntries--;
            pendingEntries++;
            entry.syncState = SyncState.Pending;
        } else if (entry.syncState == SyncState.InProgress) {
            entry.syncState = SyncState.Pending;
        }

        // Reset sync attempts for emergency sync
        entry.syncAttempts = 0;

        emit EmergencySync(_entryId, msg.sender, _reason);

        // Force synchronization (handles Failed → Pending counter restoration)
        _initiateSynchronization(_entryId);
    }

    /**
     * @dev Get entry details (basic info)
     */
    function getEntryDetails(bytes32 _entryId)
        external
        view
        returns (
            bytes32 blockchainTxHash,
            address initiator,
            TransactionType txType,
            uint256 amount,
            SyncState syncState
        )
    {
        LedgerEntry storage entry = ledgerEntries[_entryId];
        require(entry.entryId == _entryId, "Entry not found");

        return (
            entry.blockchainTxHash,
            entry.initiator,
            entry.txType,
            entry.amount,
            entry.syncState
        );
    }

    /**
     * @dev Get entry sync info
     */
    function getEntrySyncInfo(bytes32 _entryId)
        external
        view
        returns (
            string memory currency,
            uint256 timestamp,
            string memory bankReference,
            uint256 syncAttempts
        )
    {
        LedgerEntry storage entry = ledgerEntries[_entryId];
        require(entry.entryId == _entryId, "Entry not found");

        return (
            entry.currency,
            entry.timestamp,
            entry.bankReference,
            entry.syncAttempts
        );
    }

    /**
     * @dev Get synchronization statistics
     */
    function getSyncStatistics()
        external
        view
        returns (
            uint256 total,
            uint256 synced,
            uint256 failed,
            uint256 pending,
            bool systemActive
        )
    {
        return (
            totalEntries,
            syncedEntries,
            failedEntries,
            pendingEntries,
            bankSystem.isActive
        );
    }

    /**
     * @dev Configure bank system
     */
    function configureBankSystem(
        string memory _systemName,
        string memory _endpoint,
        bytes32 _authHash,
        uint256 _maxRetries,
        uint256 _retryInterval
    ) external onlyRole(LEDGER_ADMIN_ROLE) {
        bankSystem.systemName = _systemName;
        bankSystem.endpoint = _endpoint;
        bankSystem.authHash = _authHash;
        bankSystem.maxRetries = _maxRetries;
        bankSystem.retryInterval = _retryInterval;
        bankSystem.lastHeartbeat = block.timestamp;

        emit BankSystemConfigured(_systemName, _endpoint, bankSystem.isActive);
    }

    /**
     * @dev Update sync configuration
     */
    function updateSyncConfig(
        uint256 _maxAttempts,
        uint256 _timeout,
        uint256 _batchSize,
        bool _autoSync
    ) external onlyRole(LEDGER_ADMIN_ROLE) {
        maxSyncAttempts = _maxAttempts;
        syncTimeout = _timeout;
        batchSize = _batchSize;
        autoSyncEnabled = _autoSync;
    }

    /**
     * @dev Check system health
     */
    function checkSystemHealth() external view returns (bool) {
        return (
            bankSystem.isActive &&
            (block.timestamp - bankSystem.lastHeartbeat) <= (heartbeatInterval * 2)
        );
    }

    /**
     * @dev Emergency pause
     */
    function emergencyPause() external onlyRole(EMERGENCY_ROLE) {
        _pause();
    }

    /**
     * @dev Resume operations
     */
    function resumeOperations() external onlyRole(LEDGER_ADMIN_ROLE) {
        _unpause();
    }

    /**
     * @dev Convert uint to string (helper function)
     */
    function _toString(uint256 value) internal pure returns (string memory) {
        if (value == 0) {
            return "0";
        }
        uint256 temp = value;
        uint256 digits;
        while (temp != 0) {
            digits++;
            temp /= 10;
        }
        bytes memory buffer = new bytes(digits);
        while (value != 0) {
            digits -= 1;
            buffer[digits] = bytes1(uint8(48 + uint256(value % 10)));
            value /= 10;
        }
        return string(buffer);
    }
}
