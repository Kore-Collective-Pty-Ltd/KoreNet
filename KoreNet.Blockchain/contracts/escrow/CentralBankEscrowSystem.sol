// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/interfaces/IERC20.sol";

/**
 * @title CentralBankEscrowSystem
 * @dev Secure escrow system for Central Bank Ghana operations
 * Handles multi-party escrow with regulatory compliance
 */
contract CentralBankEscrowSystem is AccessControl, ReentrancyGuard, Pausable {
    // Role definitions
    bytes32 public constant ESCROW_MANAGER_ROLE = keccak256("ESCROW_MANAGER_ROLE");
    bytes32 public constant ESCROW_AGENT_ROLE = keccak256("ESCROW_AGENT_ROLE");
    bytes32 public constant COMPLIANCE_ROLE = keccak256("COMPLIANCE_ROLE");
    bytes32 public constant RELEASE_AUTHORITY_ROLE = keccak256("RELEASE_AUTHORITY_ROLE");
    bytes32 public constant EMERGENCY_ROLE = keccak256("EMERGENCY_ROLE");

    // Escrow states
    enum EscrowState {
        Created,        // 0: Escrow created, awaiting funding
        Funded,         // 1: Escrow funded, awaiting conditions
        InProgress,     // 2: Conditions being verified
        ReadyForRelease,// 3: All conditions met, ready for release
        Released,       // 4: Funds released to beneficiary
        Cancelled,      // 5: Escrow cancelled, funds returned
        Disputed,       // 6: Under dispute resolution
        Emergency       // 7: Emergency state
    }

    // Escrow structure
    struct Escrow {
        bytes32 escrowId;
        address depositor;
        address beneficiary;
        address agent;
        uint256 amount;
        address tokenAddress; // Address(0) for ETH
        EscrowState state;
        uint256 createdAt;
        uint256 releaseConditions;
        bytes32[] conditionHashes;
        mapping(bytes32 => bool) conditionsMet;
        string purpose;
        bool isRegulatory;
        uint256 releaseTime;
        bytes32 complianceHash;
    }

    // Storage
    mapping(bytes32 => Escrow) public escrows;
    mapping(address => bytes32[]) public userEscrows;
    mapping(address => uint256) public agentEscrowCount;
    
    bytes32[] public allEscrowIds;
    uint256 public totalEscrows;
    uint256 public totalValue;
    uint256 public releasedValue;

    // Configuration
    uint256 public minimumEscrowAmount = 1000 * 10**18; // 1000 USD equivalent minimum
    uint256 public maximumEscrowAmount = 1000000000 * 10**18; // 1B USD equivalent maximum
    uint256 public defaultReleaseTime = 7 days;
    uint256 public emergencyReleaseTime = 24 hours;

    // Events
    event EscrowCreated(
        bytes32 indexed escrowId,
        address indexed depositor,
        address indexed beneficiary,
        uint256 amount,
        string purpose
    );

    event EscrowFunded(
        bytes32 indexed escrowId,
        address indexed funder,
        uint256 amount
    );

    event ConditionMet(
        bytes32 indexed escrowId,
        bytes32 indexed conditionHash,
        address verifier
    );

    event EscrowReleased(
        bytes32 indexed escrowId,
        address indexed beneficiary,
        uint256 amount,
        address releaser
    );

    event EscrowCancelled(
        bytes32 indexed escrowId,
        address indexed canceller,
        string reason
    );

    event DisputeRaised(
        bytes32 indexed escrowId,
        address indexed disputer,
        string reason
    );

    event ComplianceVerified(
        bytes32 indexed escrowId,
        bytes32 complianceHash,
        address officer
    );

    event EmergencyAction(
        bytes32 indexed escrowId,
        address indexed actor,
        string action,
        string reason
    );

    /**
     * @dev Constructor sets up escrow system
     */
    constructor() {
        _grantRole(DEFAULT_ADMIN_ROLE, msg.sender);
        _grantRole(ESCROW_MANAGER_ROLE, msg.sender);
        _grantRole(ESCROW_AGENT_ROLE, msg.sender);
        _grantRole(COMPLIANCE_ROLE, msg.sender);
        _grantRole(RELEASE_AUTHORITY_ROLE, msg.sender);
        _grantRole(EMERGENCY_ROLE, msg.sender);
    }

    /**
     * @dev Create new escrow
     */
    function createEscrow(
        address _beneficiary,
        address _agent,
        uint256 _amount,
        address _tokenAddress,
        bytes32[] memory _conditionHashes,
        string memory _purpose,
        bool _isRegulatory
    ) external onlyRole(ESCROW_MANAGER_ROLE) nonReentrant whenNotPaused returns (bytes32) {
        require(_beneficiary != address(0), "Invalid beneficiary");
        require(_agent != address(0), "Invalid agent");
        require(_amount >= minimumEscrowAmount, "Amount below minimum");
        require(_amount <= maximumEscrowAmount, "Amount exceeds maximum");
        require(_conditionHashes.length > 0, "No conditions specified");

        // Generate unique escrow ID
        bytes32 escrowId = keccak256(
            abi.encodePacked(
                block.timestamp,
                msg.sender,
                _beneficiary,
                _amount,
                totalEscrows
            )
        );

        // Create escrow
        Escrow storage escrow = escrows[escrowId];
        escrow.escrowId = escrowId;
        escrow.depositor = msg.sender;
        escrow.beneficiary = _beneficiary;
        escrow.agent = _agent;
        escrow.amount = _amount;
        escrow.tokenAddress = _tokenAddress;
        escrow.state = EscrowState.Created;
        escrow.createdAt = block.timestamp;
        escrow.releaseConditions = _conditionHashes.length;
        escrow.conditionHashes = _conditionHashes;
        escrow.purpose = _purpose;
        escrow.isRegulatory = _isRegulatory;
        escrow.releaseTime = block.timestamp + defaultReleaseTime;

        // Track escrow
        allEscrowIds.push(escrowId);
        userEscrows[msg.sender].push(escrowId);
        userEscrows[_beneficiary].push(escrowId);
        agentEscrowCount[_agent]++;
        totalEscrows++;

        emit EscrowCreated(escrowId, msg.sender, _beneficiary, _amount, _purpose);

        return escrowId;
    }

    /**
     * @dev Fund escrow with tokens or ETH
     */
    function fundEscrow(bytes32 _escrowId) external payable nonReentrant whenNotPaused {
        Escrow storage escrow = escrows[_escrowId];
        require(escrow.escrowId == _escrowId, "Escrow not found");
        require(escrow.state == EscrowState.Created, "Invalid escrow state");
        require(msg.sender == escrow.depositor, "Only depositor can fund");

        if (escrow.tokenAddress == address(0)) {
            // ETH escrow
            require(msg.value == escrow.amount, "Incorrect ETH amount");
        } else {
            // Token escrow
            require(msg.value == 0, "ETH not accepted for token escrow");
            IERC20 token = IERC20(escrow.tokenAddress);
            require(
                token.transferFrom(msg.sender, address(this), escrow.amount),
                "Token transfer failed"
            );
        }

        escrow.state = EscrowState.Funded;
        totalValue += escrow.amount;

        emit EscrowFunded(_escrowId, msg.sender, escrow.amount);
    }

    /**
     * @dev Verify escrow condition
     */
    function verifyCondition(
        bytes32 _escrowId,
        bytes32 _conditionHash
    ) external onlyRole(ESCROW_AGENT_ROLE) nonReentrant {
        Escrow storage escrow = escrows[_escrowId];
        require(escrow.escrowId == _escrowId, "Escrow not found");
        require(escrow.state == EscrowState.Funded || escrow.state == EscrowState.InProgress, "Invalid state");
        require(msg.sender == escrow.agent, "Only assigned agent can verify");
        require(!escrow.conditionsMet[_conditionHash], "Condition already verified");

        // Verify condition is part of escrow
        bool validCondition = false;
        for (uint i = 0; i < escrow.conditionHashes.length; i++) {
            if (escrow.conditionHashes[i] == _conditionHash) {
                validCondition = true;
                break;
            }
        }
        require(validCondition, "Invalid condition hash");

        escrow.conditionsMet[_conditionHash] = true;
        escrow.state = EscrowState.InProgress;

        emit ConditionMet(_escrowId, _conditionHash, msg.sender);

        // Check if all conditions are met
        _checkAllConditions(_escrowId);
    }

    /**
     * @dev Verify compliance for regulatory escrows
     */
    function verifyCompliance(
        bytes32 _escrowId,
        bytes32 _complianceHash
    ) external onlyRole(COMPLIANCE_ROLE) nonReentrant {
        Escrow storage escrow = escrows[_escrowId];
        require(escrow.escrowId == _escrowId, "Escrow not found");
        require(escrow.isRegulatory, "Not a regulatory escrow");
        require(
            escrow.state == EscrowState.InProgress || escrow.state == EscrowState.ReadyForRelease,
            "Invalid state for compliance"
        );

        escrow.complianceHash = _complianceHash;

        emit ComplianceVerified(_escrowId, _complianceHash, msg.sender);

        // Re-check if ready for release
        _checkAllConditions(_escrowId);
    }

    /**
     * @dev Release escrow funds
     */
    function releaseEscrow(bytes32 _escrowId) external onlyRole(RELEASE_AUTHORITY_ROLE) nonReentrant {
        Escrow storage escrow = escrows[_escrowId];
        require(escrow.escrowId == _escrowId, "Escrow not found");
        require(escrow.state == EscrowState.ReadyForRelease, "Not ready for release");
        require(block.timestamp >= escrow.releaseTime, "Release time not reached");
        
        // Additional compliance check for regulatory escrows
        if (escrow.isRegulatory) {
            require(escrow.complianceHash != bytes32(0), "Compliance not verified");
        }

        escrow.state = EscrowState.Released;
        releasedValue += escrow.amount;

        // Transfer funds
        if (escrow.tokenAddress == address(0)) {
            // ETH transfer
            (bool success, ) = escrow.beneficiary.call{value: escrow.amount}("");
            require(success, "ETH transfer failed");
        } else {
            // Token transfer
            IERC20 token = IERC20(escrow.tokenAddress);
            require(token.transfer(escrow.beneficiary, escrow.amount), "Token transfer failed");
        }

        emit EscrowReleased(_escrowId, escrow.beneficiary, escrow.amount, msg.sender);
    }

    /**
     * @dev Cancel escrow and return funds
     */
    function cancelEscrow(
        bytes32 _escrowId,
        string memory _reason
    ) external onlyRole(ESCROW_MANAGER_ROLE) nonReentrant {
        Escrow storage escrow = escrows[_escrowId];
        require(escrow.escrowId == _escrowId, "Escrow not found");
        require(
            escrow.state == EscrowState.Created ||
            escrow.state == EscrowState.Funded ||
            escrow.state == EscrowState.InProgress,
            "Cannot cancel in current state"
        );

        escrow.state = EscrowState.Cancelled;

        // Return funds if escrow was funded
        if (escrow.state == EscrowState.Funded || escrow.state == EscrowState.InProgress) {
            totalValue -= escrow.amount;
            
            if (escrow.tokenAddress == address(0)) {
                // Return ETH
                (bool success, ) = escrow.depositor.call{value: escrow.amount}("");
                require(success, "ETH return failed");
            } else {
                // Return tokens
                IERC20 token = IERC20(escrow.tokenAddress);
                require(token.transfer(escrow.depositor, escrow.amount), "Token return failed");
            }
        }

        emit EscrowCancelled(_escrowId, msg.sender, _reason);
    }

    /**
     * @dev Raise dispute
     */
    function raiseDispute(
        bytes32 _escrowId,
        string memory _reason
    ) external nonReentrant {
        Escrow storage escrow = escrows[_escrowId];
        require(escrow.escrowId == _escrowId, "Escrow not found");
        require(
            msg.sender == escrow.depositor ||
            msg.sender == escrow.beneficiary ||
            msg.sender == escrow.agent,
            "Not authorized to dispute"
        );
        require(
            escrow.state != EscrowState.Released &&
            escrow.state != EscrowState.Cancelled,
            "Cannot dispute in current state"
        );

        escrow.state = EscrowState.Disputed;

        emit DisputeRaised(_escrowId, msg.sender, _reason);
    }

    /**
     * @dev Emergency release (for authorized personnel only)
     */
    function emergencyRelease(
        bytes32 _escrowId,
        string memory _reason
    ) external onlyRole(EMERGENCY_ROLE) nonReentrant {
        Escrow storage escrow = escrows[_escrowId];
        require(escrow.escrowId == _escrowId, "Escrow not found");
        require(escrow.state == EscrowState.Funded || escrow.state == EscrowState.InProgress, "Invalid state");

        escrow.state = EscrowState.Emergency;
        escrow.releaseTime = block.timestamp + emergencyReleaseTime;

        emit EmergencyAction(_escrowId, msg.sender, "EMERGENCY_RELEASE", _reason);
    }

    /**
     * @dev Check if all conditions are met
     */
    function _checkAllConditions(bytes32 _escrowId) internal {
        Escrow storage escrow = escrows[_escrowId];
        
        uint256 metConditions = 0;
        for (uint i = 0; i < escrow.conditionHashes.length; i++) {
            if (escrow.conditionsMet[escrow.conditionHashes[i]]) {
                metConditions++;
            }
        }

        if (metConditions == escrow.releaseConditions) {
            // All conditions met
            if (escrow.isRegulatory && escrow.complianceHash == bytes32(0)) {
                // Regulatory escrow needs compliance verification
                return;
            }
            escrow.state = EscrowState.ReadyForRelease;
        }
    }

    /**
     * @dev Get escrow details
     */
    function getEscrowDetails(bytes32 _escrowId)
        external
        view
        returns (
            address depositor,
            address beneficiary,
            address agent,
            uint256 amount,
            EscrowState state,
            uint256 createdAt,
            string memory purpose,
            bool isRegulatory
        )
    {
        Escrow storage escrow = escrows[_escrowId];
        require(escrow.escrowId == _escrowId, "Escrow not found");
        
        return (
            escrow.depositor,
            escrow.beneficiary,
            escrow.agent,
            escrow.amount,
            escrow.state,
            escrow.createdAt,
            escrow.purpose,
            escrow.isRegulatory
        );
    }

    /**
     * @dev Get escrow condition status
     */
    function getConditionStatus(bytes32 _escrowId, bytes32 _conditionHash)
        external
        view
        returns (bool)
    {
        return escrows[_escrowId].conditionsMet[_conditionHash];
    }

    /**
     * @dev Get system statistics
     */
    function getSystemStatistics()
        external
        view
        returns (
            uint256 total,
            uint256 totalVal,
            uint256 releasedVal,
            uint256 minAmount,
            uint256 maxAmount
        )
    {
        return (
            totalEscrows,
            totalValue,
            releasedValue,
            minimumEscrowAmount,
            maximumEscrowAmount
        );
    }

    /**
     * @dev Update system limits
     */
    function updateLimits(
        uint256 _minAmount,
        uint256 _maxAmount,
        uint256 _defaultReleaseTime
    ) external onlyRole(DEFAULT_ADMIN_ROLE) {
        require(_minAmount < _maxAmount, "Invalid limits");
        
        minimumEscrowAmount = _minAmount;
        maximumEscrowAmount = _maxAmount;
        defaultReleaseTime = _defaultReleaseTime;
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
    function resumeOperations() external onlyRole(DEFAULT_ADMIN_ROLE) {
        _unpause();
    }
}