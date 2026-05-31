// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/interfaces/IERC20.sol";

/**
 * @title ABSANostroConnector
 * @dev Secure connector for ABSA Bank Ghana Limited nostro account integration
 * Handles STP (Straight-Through Processing) and regulatory compliance
 */
contract ABSANostroConnector is AccessControl, ReentrancyGuard, Pausable {
    // Role definitions
    bytes32 public constant NOSTRO_ADMIN_ROLE = keccak256("NOSTRO_ADMIN_ROLE");
    bytes32 public constant STP_OPERATOR_ROLE = keccak256("STP_OPERATOR_ROLE");
    bytes32 public constant COMPLIANCE_OFFICER_ROLE = keccak256("COMPLIANCE_OFFICER_ROLE");
    bytes32 public constant EMERGENCY_ROLE = keccak256("EMERGENCY_ROLE");

    // ABSA Ghana Bank Details
    struct ABSABankDetails {
        string bankName;
        string swiftCode;
        string nostroAccountNumber;
        string accountName;
        address vaultAddress;
        bool isActive;
        uint256 dailyTransactionLimit;
        uint256 singleTransactionLimit;
    }

    // STP Transaction Structure
    struct STPTransaction {
        bytes32 transactionId;
        address initiator;
        uint256 amount;
        string currency;
        string referenceNumber;
        uint8 status; // 0: Pending, 1: Processing, 2: Completed, 3: Failed, 4: Cancelled
        uint256 timestamp;
        bytes32 nostroReference;
        bool isRegulatory;
    }

    // Nostro Account Configuration
    ABSABankDetails public absaNostroAccount;
    
    // Transaction tracking
    mapping(bytes32 => STPTransaction) public stpTransactions;
    mapping(address => uint256) public dailyTransactionVolume;
    mapping(address => uint256) public lastTransactionDate;
    
    // Daily limits reset tracking
    mapping(address => uint256) public lastLimitReset;
    
    // Transaction counters
    uint256 public totalTransactions;
    uint256 public completedTransactions;
    uint256 public failedTransactions;

    // Events
    event NostroAccountConfigured(
        string indexed bankName,
        string swiftCode,
        string nostroAccount,
        address vaultAddress
    );
    
    event STPTransactionInitiated(
        bytes32 indexed transactionId,
        address indexed initiator,
        uint256 amount,
        string currency,
        string referenceNumber
    );
    
    event STPTransactionCompleted(
        bytes32 indexed transactionId,
        bytes32 nostroReference,
        uint256 timestamp
    );
    
    event STPTransactionFailed(
        bytes32 indexed transactionId,
        string reason,
        uint256 timestamp
    );
    
    event DailyLimitUpdated(
        uint256 oldLimit,
        uint256 newLimit,
        address updatedBy
    );

    event ComplianceAlert(
        bytes32 indexed transactionId,
        address indexed account,
        string alertType,
        string details
    );

    /**
     * @dev Constructor sets up ABSA nostro account configuration
     */
    constructor(
        string memory _bankName,
        string memory _swiftCode,
        string memory _nostroAccount,
        string memory _accountName,
        address _vaultAddress
    ) {
        _grantRole(DEFAULT_ADMIN_ROLE, msg.sender);
        _grantRole(NOSTRO_ADMIN_ROLE, msg.sender);
        _grantRole(STP_OPERATOR_ROLE, msg.sender);
        _grantRole(COMPLIANCE_OFFICER_ROLE, msg.sender);
        _grantRole(EMERGENCY_ROLE, msg.sender);

        // Configure ABSA nostro account
        absaNostroAccount = ABSABankDetails({
            bankName: _bankName,
            swiftCode: _swiftCode,
            nostroAccountNumber: _nostroAccount,
            accountName: _accountName,
            vaultAddress: _vaultAddress,
            isActive: true,
            dailyTransactionLimit: 100000000 * 10**18, // 100M USD equivalent
            singleTransactionLimit: 10000000 * 10**18  // 10M USD equivalent
        });

        emit NostroAccountConfigured(_bankName, _swiftCode, _nostroAccount, _vaultAddress);
    }

    /**
     * @dev Initiate STP transaction through ABSA nostro account
     */
    function initiateSTPTransaction(
        uint256 _amount,
        string memory _currency,
        string memory _referenceNumber,
        bool _isRegulatory
    ) external onlyRole(STP_OPERATOR_ROLE) nonReentrant whenNotPaused returns (bytes32) {
        require(_amount > 0, "Amount must be greater than zero");
        require(absaNostroAccount.isActive, "Nostro account is not active");
        
        // Check single transaction limit
        require(_amount <= absaNostroAccount.singleTransactionLimit, "Exceeds single transaction limit");
        
        // Check and update daily limits
        _checkDailyLimit(msg.sender, _amount);
        
        // Generate unique transaction ID
        bytes32 transactionId = keccak256(
            abi.encodePacked(
                block.timestamp,
                msg.sender,
                _amount,
                _currency,
                _referenceNumber,
                totalTransactions
            )
        );

        // Create STP transaction
        stpTransactions[transactionId] = STPTransaction({
            transactionId: transactionId,
            initiator: msg.sender,
            amount: _amount,
            currency: _currency,
            referenceNumber: _referenceNumber,
            status: 0, // Pending
            timestamp: block.timestamp,
            nostroReference: bytes32(0),
            isRegulatory: _isRegulatory
        });

        totalTransactions++;

        // Update daily volume
        dailyTransactionVolume[msg.sender] += _amount;
        lastTransactionDate[msg.sender] = block.timestamp;

        emit STPTransactionInitiated(transactionId, msg.sender, _amount, _currency, _referenceNumber);

        // Trigger compliance check if regulatory transaction
        if (_isRegulatory) {
            emit ComplianceAlert(
                transactionId,
                msg.sender,
                "REGULATORY_TRANSACTION",
                "Central bank regulatory transaction initiated"
            );
        }

        return transactionId;
    }

    /**
     * @dev Complete STP transaction (called by authorized operator)
     */
    function completeSTPTransaction(
        bytes32 _transactionId,
        bytes32 _nostroReference
    ) external onlyRole(STP_OPERATOR_ROLE) nonReentrant {
        STPTransaction storage transaction = stpTransactions[_transactionId];
        require(transaction.transactionId == _transactionId, "Transaction not found");
        require(transaction.status == 0 || transaction.status == 1, "Transaction not in pending/processing state");

        transaction.status = 2; // Completed
        transaction.nostroReference = _nostroReference;
        
        completedTransactions++;

        emit STPTransactionCompleted(_transactionId, _nostroReference, block.timestamp);
    }

    /**
     * @dev Fail STP transaction with reason
     */
    function failSTPTransaction(
        bytes32 _transactionId,
        string memory _reason
    ) external onlyRole(STP_OPERATOR_ROLE) nonReentrant {
        STPTransaction storage transaction = stpTransactions[_transactionId];
        require(transaction.transactionId == _transactionId, "Transaction not found");
        require(transaction.status == 0 || transaction.status == 1, "Transaction not in pending/processing state");

        transaction.status = 3; // Failed
        failedTransactions++;

        // Adjust daily volume for failed transaction
        if (dailyTransactionVolume[transaction.initiator] >= transaction.amount) {
            dailyTransactionVolume[transaction.initiator] -= transaction.amount;
        }

        emit STPTransactionFailed(_transactionId, _reason, block.timestamp);
    }

    /**
     * @dev Update nostro account configuration
     */
    function updateNostroAccount(
        uint256 _dailyLimit,
        uint256 _singleLimit,
        bool _isActive
    ) external onlyRole(NOSTRO_ADMIN_ROLE) {
        require(_singleLimit <= _dailyLimit, "Single transaction limit cannot exceed daily limit");
        
        uint256 oldDailyLimit = absaNostroAccount.dailyTransactionLimit;
        
        absaNostroAccount.dailyTransactionLimit = _dailyLimit;
        absaNostroAccount.singleTransactionLimit = _singleLimit;
        absaNostroAccount.isActive = _isActive;

        emit DailyLimitUpdated(oldDailyLimit, _dailyLimit, msg.sender);
    }

    /**
     * @dev Check and enforce daily transaction limits
     */
    function _checkDailyLimit(address _account, uint256 _amount) internal {
        uint256 today = block.timestamp / 1 days;
        uint256 lastReset = lastLimitReset[_account] / 1 days;
        
        // Reset daily volume if it's a new day
        if (today > lastReset) {
            dailyTransactionVolume[_account] = 0;
            lastLimitReset[_account] = block.timestamp;
        }
        
        require(
            dailyTransactionVolume[_account] + _amount <= absaNostroAccount.dailyTransactionLimit,
            "Daily transaction limit exceeded"
        );
    }

    /**
     * @dev Get transaction details
     */
    function getTransactionDetails(bytes32 _transactionId) 
        external 
        view 
        returns (STPTransaction memory) 
    {
        return stpTransactions[_transactionId];
    }

    /**
     * @dev Get nostro account statistics
     */
    function getNostroStatistics() 
        external 
        view 
        returns (
            uint256 total,
            uint256 completed,
            uint256 failed,
            uint256 dailyLimit,
            uint256 singleLimit,
            bool active
        ) 
    {
        return (
            totalTransactions,
            completedTransactions,
            failedTransactions,
            absaNostroAccount.dailyTransactionLimit,
            absaNostroAccount.singleTransactionLimit,
            absaNostroAccount.isActive
        );
    }

    /**
     * @dev Get account daily usage
     */
    function getDailyUsage(address _account) 
        external 
        view 
        returns (uint256 used, uint256 limit, uint256 remaining) 
    {
        uint256 today = block.timestamp / 1 days;
        uint256 lastReset = lastLimitReset[_account] / 1 days;
        
        uint256 usedAmount = (today > lastReset) ? 0 : dailyTransactionVolume[_account];
        
        return (
            usedAmount,
            absaNostroAccount.dailyTransactionLimit,
            absaNostroAccount.dailyTransactionLimit - usedAmount
        );
    }

    /**
     * @dev Emergency pause (compliance requirement)
     */
    function emergencyPause() external onlyRole(EMERGENCY_ROLE) {
        _pause();
        emit ComplianceAlert(
            bytes32(0),
            msg.sender,
            "EMERGENCY_PAUSE",
            "Nostro connector paused by emergency role"
        );
    }

    /**
     * @dev Resume operations
     */
    function resumeOperations() external onlyRole(NOSTRO_ADMIN_ROLE) {
        _unpause();
    }

    /**
     * @dev Compliance reporting function
     */
    function generateComplianceReport() 
        external 
        view 
        onlyRole(COMPLIANCE_OFFICER_ROLE)
        returns (
            string memory bankName,
            string memory swiftCode,
            uint256 totalTxns,
            uint256 completedTxns,
            uint256 failedTxns,
            bool isActive
        ) 
    {
        return (
            absaNostroAccount.bankName,
            absaNostroAccount.swiftCode,
            totalTransactions,
            completedTransactions,
            failedTransactions,
            absaNostroAccount.isActive
        );
    }
}