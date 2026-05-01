// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/security/Pausable.sol";

/**
 * @title RegulatoryRegistrationSystem
 * @dev Handles registration with Bank of Ghana and other regulatory authorities
 * Manages compliance certificates and regulatory reporting
 */
contract RegulatoryRegistrationSystem is AccessControl, ReentrancyGuard, Pausable {
    // Role definitions
    bytes32 public constant REGULATORY_ADMIN_ROLE = keccak256("REGULATORY_ADMIN_ROLE");
    bytes32 public constant COMPLIANCE_OFFICER_ROLE = keccak256("COMPLIANCE_OFFICER_ROLE");
    bytes32 public constant AUDITOR_ROLE = keccak256("AUDITOR_ROLE");
    bytes32 public constant REGISTRATION_OFFICER_ROLE = keccak256("REGISTRATION_OFFICER_ROLE");
    bytes32 public constant EMERGENCY_ROLE = keccak256("EMERGENCY_ROLE");

    // Registration states
    enum RegistrationState {
        Draft,          // 0: Draft registration
        Submitted,      // 1: Submitted for review
        UnderReview,    // 2: Under regulatory review
        Approved,       // 3: Approved by regulator
        Active,         // 4: Active registration
        Suspended,      // 5: Temporarily suspended
        Revoked,        // 6: Registration revoked
        Expired         // 7: Registration expired
    }

    // Certificate types
    enum CertificateType {
        VaultOperator,          // 0: Vault operation certificate
        DigitalCurrency,        // 1: Digital currency issuance
        CrossBorderPayment,     // 2: Cross-border payment services
        EscrowServices,         // 3: Escrow service provider
        PaymentProcessor,       // 4: Payment processing license
        MoneyTransmitter,       // 5: Money transmitter license
        CustodialServices,      // 6: Custodial services
        AMLCompliance          // 7: AML compliance certification
    }

    // Regulatory authority structure
    struct RegulatoryAuthority {
        string name;
        string code;
        string jurisdiction;
        address authorityAddress;
        bool isActive;
        uint256 registeredSince;
    }

    // Registration record
    struct RegistrationRecord {
        bytes32 registrationId;
        address applicant;
        CertificateType certificateType;
        string regulatorCode;
        RegistrationState state;
        uint256 submittedAt;
        uint256 approvedAt;
        uint256 expiresAt;
        bytes32 certificateHash;
        string complianceDetails;
        uint256 renewalCount;
        bool requiresAnnualRenewal;
        mapping(bytes32 => string) supportingDocuments;
        bytes32[] documentHashes;
    }

    // Compliance reporting structure
    struct ComplianceReport {
        bytes32 reportId;
        address reporter;
        string regulatorCode;
        uint256 reportingPeriod;
        bytes32 dataHash;
        uint256 submittedAt;
        bool verified;
        string reportType;
    }

    // Storage
    mapping(string => RegulatoryAuthority) public regulatoryAuthorities;
    mapping(bytes32 => RegistrationRecord) public registrations;
    mapping(address => bytes32[]) public userRegistrations;
    mapping(bytes32 => ComplianceReport) public complianceReports;
    
    string[] public authorityList;
    bytes32[] public allRegistrationIds;
    bytes32[] public allReportIds;
    
    uint256 public totalRegistrations;
    uint256 public activeRegistrations;
    uint256 public totalReports;

    // Configuration
    uint256 public standardValidityPeriod = 365 days; // 1 year
    uint256 public renewalGracePeriod = 30 days;
    uint256 public reportingFrequency = 90 days; // Quarterly

    // Events
    event RegulatoryAuthorityAdded(
        string indexed code,
        string name,
        string jurisdiction,
        address authorityAddress
    );

    event RegistrationSubmitted(
        bytes32 indexed registrationId,
        address indexed applicant,
        CertificateType certificateType,
        string regulatorCode
    );

    event RegistrationApproved(
        bytes32 indexed registrationId,
        address indexed applicant,
        bytes32 certificateHash,
        uint256 expiresAt
    );

    event RegistrationRenewed(
        bytes32 indexed registrationId,
        uint256 newExpirationDate,
        uint256 renewalCount
    );

    event ComplianceReportSubmitted(
        bytes32 indexed reportId,
        address indexed reporter,
        string regulatorCode,
        uint256 reportingPeriod
    );

    event RegulatoryStatusChanged(
        bytes32 indexed registrationId,
        RegistrationState oldState,
        RegistrationState newState,
        string reason
    );

    event CertificateRevoked(
        bytes32 indexed registrationId,
        address revokedBy,
        string reason
    );

    event AuditCompleted(
        bytes32 indexed registrationId,
        address auditor,
        bool passed,
        string auditHash
    );

    /**
     * @dev Constructor sets up regulatory registration system
     */
    constructor() {
        _grantRole(DEFAULT_ADMIN_ROLE, msg.sender);
        _grantRole(REGULATORY_ADMIN_ROLE, msg.sender);
        _grantRole(COMPLIANCE_OFFICER_ROLE, msg.sender);
        _grantRole(AUDITOR_ROLE, msg.sender);
        _grantRole(REGISTRATION_OFFICER_ROLE, msg.sender);
        _grantRole(EMERGENCY_ROLE, msg.sender);

        // Add Bank of Ghana as primary regulatory authority
        _addRegulatoryAuthority(
            "Bank of Ghana",
            "BOG",
            "Ghana",
            msg.sender
        );

        // Add other relevant authorities
        _addRegulatoryAuthority(
            "Ghana Revenue Authority",
            "GRA",
            "Ghana", 
            msg.sender
        );

        _addRegulatoryAuthority(
            "Securities and Exchange Commission Ghana",
            "SEC-GH",
            "Ghana",
            msg.sender
        );
    }

    /**
     * @dev Add regulatory authority
     */
    function addRegulatoryAuthority(
        string memory _name,
        string memory _code,
        string memory _jurisdiction,
        address _authorityAddress
    ) external onlyRole(REGULATORY_ADMIN_ROLE) {
        _addRegulatoryAuthority(_name, _code, _jurisdiction, _authorityAddress);
    }

    /**
     * @dev Internal function to add regulatory authority
     */
    function _addRegulatoryAuthority(
        string memory _name,
        string memory _code,
        string memory _jurisdiction,
        address _authorityAddress
    ) internal {
        require(bytes(_name).length > 0, "Invalid authority name");
        require(bytes(_code).length > 0, "Invalid authority code");
        require(!regulatoryAuthorities[_code].isActive, "Authority already exists");

        regulatoryAuthorities[_code] = RegulatoryAuthority({
            name: _name,
            code: _code,
            jurisdiction: _jurisdiction,
            authorityAddress: _authorityAddress,
            isActive: true,
            registeredSince: block.timestamp
        });

        authorityList.push(_code);

        emit RegulatoryAuthorityAdded(_code, _name, _jurisdiction, _authorityAddress);
    }

    /**
     * @dev Submit registration application
     */
    function submitRegistration(
        CertificateType _certificateType,
        string memory _regulatorCode,
        string memory _complianceDetails,
        bytes32[] memory _documentHashes,
        bool _requiresAnnualRenewal
    ) external nonReentrant whenNotPaused returns (bytes32) {
        require(regulatoryAuthorities[_regulatorCode].isActive, "Invalid regulator");
        require(bytes(_complianceDetails).length > 0, "Compliance details required");
        require(_documentHashes.length > 0, "Supporting documents required");

        // Generate registration ID
        bytes32 registrationId = keccak256(
            abi.encodePacked(
                msg.sender,
                _certificateType,
                _regulatorCode,
                block.timestamp,
                totalRegistrations
            )
        );

        // Create registration record
        RegistrationRecord storage registration = registrations[registrationId];
        registration.registrationId = registrationId;
        registration.applicant = msg.sender;
        registration.certificateType = _certificateType;
        registration.regulatorCode = _regulatorCode;
        registration.state = RegistrationState.Submitted;
        registration.submittedAt = block.timestamp;
        registration.complianceDetails = _complianceDetails;
        registration.requiresAnnualRenewal = _requiresAnnualRenewal;
        registration.documentHashes = _documentHashes;

        // Track registration
        allRegistrationIds.push(registrationId);
        userRegistrations[msg.sender].push(registrationId);
        totalRegistrations++;

        emit RegistrationSubmitted(registrationId, msg.sender, _certificateType, _regulatorCode);

        return registrationId;
    }

    /**
     * @dev Approve registration (regulator only)
     */
    function approveRegistration(
        bytes32 _registrationId,
        bytes32 _certificateHash
    ) external onlyRole(REGISTRATION_OFFICER_ROLE) nonReentrant {
        RegistrationRecord storage registration = registrations[_registrationId];
        require(registration.registrationId == _registrationId, "Registration not found");
        require(
            registration.state == RegistrationState.Submitted ||
            registration.state == RegistrationState.UnderReview,
            "Invalid registration state"
        );

        RegistrationState oldState = registration.state;
        registration.state = RegistrationState.Approved;
        registration.approvedAt = block.timestamp;
        registration.expiresAt = block.timestamp + standardValidityPeriod;
        registration.certificateHash = _certificateHash;

        activeRegistrations++;

        emit RegistrationApproved(
            _registrationId,
            registration.applicant,
            _certificateHash,
            registration.expiresAt
        );

        emit RegulatoryStatusChanged(_registrationId, oldState, RegistrationState.Approved, "Approved by regulator");
    }

    /**
     * @dev Activate approved registration
     */
    function activateRegistration(bytes32 _registrationId) 
        external 
        onlyRole(REGISTRATION_OFFICER_ROLE) 
        nonReentrant 
    {
        RegistrationRecord storage registration = registrations[_registrationId];
        require(registration.registrationId == _registrationId, "Registration not found");
        require(registration.state == RegistrationState.Approved, "Registration not approved");

        RegistrationState oldState = registration.state;
        registration.state = RegistrationState.Active;

        emit RegulatoryStatusChanged(_registrationId, oldState, RegistrationState.Active, "Registration activated");
    }

    /**
     * @dev Renew registration
     */
    function renewRegistration(bytes32 _registrationId) 
        external 
        nonReentrant 
        whenNotPaused 
    {
        RegistrationRecord storage registration = registrations[_registrationId];
        require(registration.registrationId == _registrationId, "Registration not found");
        require(registration.applicant == msg.sender, "Only applicant can renew");
        require(registration.requiresAnnualRenewal, "Registration does not require renewal");
        require(
            registration.state == RegistrationState.Active ||
            (registration.state == RegistrationState.Expired && 
             block.timestamp <= registration.expiresAt + renewalGracePeriod),
            "Cannot renew registration"
        );

        registration.expiresAt = block.timestamp + standardValidityPeriod;
        registration.renewalCount++;
        registration.state = RegistrationState.Active;

        emit RegistrationRenewed(_registrationId, registration.expiresAt, registration.renewalCount);
    }

    /**
     * @dev Submit compliance report
     */
    function submitComplianceReport(
        string memory _regulatorCode,
        uint256 _reportingPeriod,
        bytes32 _dataHash,
        string memory _reportType
    ) external nonReentrant whenNotPaused returns (bytes32) {
        require(regulatoryAuthorities[_regulatorCode].isActive, "Invalid regulator");
        require(_dataHash != bytes32(0), "Invalid data hash");

        // Generate report ID
        bytes32 reportId = keccak256(
            abi.encodePacked(
                msg.sender,
                _regulatorCode,
                _reportingPeriod,
                block.timestamp,
                totalReports
            )
        );

        // Create compliance report
        complianceReports[reportId] = ComplianceReport({
            reportId: reportId,
            reporter: msg.sender,
            regulatorCode: _regulatorCode,
            reportingPeriod: _reportingPeriod,
            dataHash: _dataHash,
            submittedAt: block.timestamp,
            verified: false,
            reportType: _reportType
        });

        allReportIds.push(reportId);
        totalReports++;

        emit ComplianceReportSubmitted(reportId, msg.sender, _regulatorCode, _reportingPeriod);

        return reportId;
    }

    /**
     * @dev Verify compliance report
     */
    function verifyComplianceReport(bytes32 _reportId) 
        external 
        onlyRole(COMPLIANCE_OFFICER_ROLE) 
        nonReentrant 
    {
        ComplianceReport storage report = complianceReports[_reportId];
        require(report.reportId == _reportId, "Report not found");
        require(!report.verified, "Report already verified");

        report.verified = true;
    }

    /**
     * @dev Revoke registration
     */
    function revokeRegistration(
        bytes32 _registrationId,
        string memory _reason
    ) external onlyRole(REGULATORY_ADMIN_ROLE) nonReentrant {
        RegistrationRecord storage registration = registrations[_registrationId];
        require(registration.registrationId == _registrationId, "Registration not found");
        require(
            registration.state == RegistrationState.Active ||
            registration.state == RegistrationState.Suspended,
            "Cannot revoke registration"
        );

        RegistrationState oldState = registration.state;
        registration.state = RegistrationState.Revoked;
        
        if (oldState == RegistrationState.Active) {
            activeRegistrations--;
        }

        emit CertificateRevoked(_registrationId, msg.sender, _reason);
        emit RegulatoryStatusChanged(_registrationId, oldState, RegistrationState.Revoked, _reason);
    }

    /**
     * @dev Conduct audit
     */
    function conductAudit(
        bytes32 _registrationId,
        bool _passed,
        string memory _auditHash
    ) external onlyRole(AUDITOR_ROLE) nonReentrant {
        RegistrationRecord storage registration = registrations[_registrationId];
        require(registration.registrationId == _registrationId, "Registration not found");
        require(registration.state == RegistrationState.Active, "Registration not active");

        emit AuditCompleted(_registrationId, msg.sender, _passed, _auditHash);

        // If audit failed, suspend registration
        if (!_passed) {
            RegistrationState oldState = registration.state;
            registration.state = RegistrationState.Suspended;
            activeRegistrations--;
            
            emit RegulatoryStatusChanged(
                _registrationId, 
                oldState, 
                RegistrationState.Suspended, 
                "Failed regulatory audit"
            );
        }
    }

    /**
     * @dev Get registration details
     */
    function getRegistrationDetails(bytes32 _registrationId)
        external
        view
        returns (
            address applicant,
            CertificateType certificateType,
            string memory regulatorCode,
            RegistrationState state,
            uint256 submittedAt,
            uint256 expiresAt,
            bool requiresRenewal
        )
    {
        RegistrationRecord storage registration = registrations[_registrationId];
        require(registration.registrationId == _registrationId, "Registration not found");

        return (
            registration.applicant,
            registration.certificateType,
            registration.regulatorCode,
            registration.state,
            registration.submittedAt,
            registration.expiresAt,
            registration.requiresAnnualRenewal
        );
    }

    /**
     * @dev Get regulatory authority details
     */
    function getRegulatoryAuthority(string memory _code)
        external
        view
        returns (
            string memory name,
            string memory jurisdiction,
            address authorityAddress,
            bool isActive,
            uint256 registeredSince
        )
    {
        RegulatoryAuthority storage authority = regulatoryAuthorities[_code];
        require(authority.isActive, "Authority not found");

        return (
            authority.name,
            authority.jurisdiction,
            authority.authorityAddress,
            authority.isActive,
            authority.registeredSince
        );
    }

    /**
     * @dev Get system statistics
     */
    function getSystemStatistics()
        external
        view
        returns (
            uint256 total,
            uint256 active,
            uint256 reports,
            uint256 authorities
        )
    {
        return (
            totalRegistrations,
            activeRegistrations,
            totalReports,
            authorityList.length
        );
    }

    /**
     * @dev Check registration status
     */
    function isRegistrationValid(bytes32 _registrationId) external view returns (bool) {
        RegistrationRecord storage registration = registrations[_registrationId];
        
        if (registration.registrationId != _registrationId) return false;
        if (registration.state != RegistrationState.Active) return false;
        if (registration.requiresAnnualRenewal && block.timestamp > registration.expiresAt) return false;
        
        return true;
    }

    /**
     * @dev Get user registrations
     */
    function getUserRegistrations(address _user) external view returns (bytes32[] memory) {
        return userRegistrations[_user];
    }

    /**
     * @dev Get all regulatory authorities
     */
    function getAllAuthorities() external view returns (string[] memory) {
        return authorityList;
    }

    /**
     * @dev Update system configuration
     */
    function updateConfiguration(
        uint256 _validityPeriod,
        uint256 _gracePeriod,
        uint256 _reportingFreq
    ) external onlyRole(REGULATORY_ADMIN_ROLE) {
        standardValidityPeriod = _validityPeriod;
        renewalGracePeriod = _gracePeriod;
        reportingFrequency = _reportingFreq;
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
    function resumeOperations() external onlyRole(REGULATORY_ADMIN_ROLE) {
        _unpause();
    }
}