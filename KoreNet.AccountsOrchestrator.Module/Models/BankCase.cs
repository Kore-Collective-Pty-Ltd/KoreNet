namespace KoreNet.AccountsOrchestrator.Module.Models;

public class BankCase
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string BankName { get; set; } = string.Empty;
    public string BIC { get; set; } = string.Empty;
    public string ConnectorName { get; set; } = string.Empty;
    public BankCaseState State { get; set; } = BankCaseState.PENDING;
    public BankCasePhase CurrentPhase { get; set; } = BankCasePhase.Phase0_CapabilityProof;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    public string? ErrorMessage { get; set; }
    public string? HoldReason { get; set; }
    
    public CapabilityProofArtifact? CapabilityProof { get; set; }
    public ProfileLinkReport? ProfileLink { get; set; }
    public AccountPlan? AccountPlan { get; set; }
    public BankPackage? GeneratedPack { get; set; }
    public SubmissionRecord? Submission { get; set; }
    public BankConfirmation? BankConfirmation { get; set; }
    public List<VerifiedAccount> VerifiedAccounts { get; set; } = new();
    public List<CourtesyCommitment> CourtesyCommitments { get; set; } = new();
    public List<CreditFacilityRequest> CreditFacilities { get; set; } = new();
    public ReconciliationReport? ReconciliationReport { get; set; }
    public BroadcastReport? BroadcastReport { get; set; }
    public List<AnchorReceipt> AnchorReceipts { get; set; } = new();
    public List<LiquidityPool> LiquidityPools { get; set; } = new();
    
    public List<UVEvent> Events { get; set; } = new();
    public Dictionary<string, string> Metadata { get; set; } = new();
    public string? IdempotencyKey { get; set; }
    public string? LickSignature { get; set; }
    public bool HumanAckReceived { get; set; } = false;
    public string? HumanAckBy { get; set; }
    public DateTime? HumanAckAt { get; set; }
}

public class CapabilityProofArtifact
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string BankName { get; set; } = string.Empty;
    public string ConnectorName { get; set; } = string.Empty;
    public DateTime ProofTimestamp { get; set; } = DateTime.UtcNow;
    public string Hash { get; set; } = string.Empty;
    public IntrospectionResult Introspection { get; set; } = new();
    public bool IsValid { get; set; }
    public string? FailureReason { get; set; }
}

public class IntrospectionResult
{
    public string? Identity { get; set; }
    public List<string> Scopes { get; set; } = new();
    public List<string> AvailableEndpoints { get; set; } = new();
    public bool SupportsAccountOpening { get; set; }
    public bool SupportsStatements { get; set; }
    public bool SupportsBeneficiaries { get; set; }
    public bool SupportsMandates { get; set; }
    public bool SupportsFacilities { get; set; }
    public Dictionary<string, object> RawResponse { get; set; } = new();
}

public class ProfileLinkReport
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public bool ProfileFound { get; set; }
    public string? CustomerId { get; set; }
    public string? CIF { get; set; }
    public List<ExistingAccount> ExistingAccounts { get; set; } = new();
    public bool RequiresProfileCreation { get; set; }
    public ProfileCreationPack? CreationPack { get; set; }
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

public class ExistingAccount
{
    public string AccountNumber { get; set; } = string.Empty;
    public string? IBAN { get; set; }
    public AccountType Type { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
}

public class ProfileCreationPack
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string EntityName { get; set; } = "Kore Collective Pty Ltd";
    public string EntityType { get; set; } = "Private Company";
    public string RegistrationNumber { get; set; } = string.Empty;
    public string TaxNumber { get; set; } = string.Empty;
    public Address? RegisteredAddress { get; set; }
    public List<DirectorInfo> Directors { get; set; } = new();
    public List<SignatoryInfo> Signatories { get; set; } = new();
    public List<string> RequiredDocuments { get; set; } = new();
    public byte[]? DocumentPdf { get; set; }
    public string? DocumentHash { get; set; }
}

public class SignatoryInfo
{
    public string Name { get; set; } = string.Empty;
    public string Role { get; set; } = string.Empty;
    public KycStatus KycStatus { get; set; }
    public string? IdNumber { get; set; }
}

public class AccountPlan
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public List<PlannedAccount> PlannedAccounts { get; set; } = new();
    public List<AccountAmendment> Amendments { get; set; } = new();
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

public class PlannedAccount
{
    public AccountType Type { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string Purpose { get; set; } = string.Empty;
    public bool IsNew { get; set; } = true;
    public string? ExistingAccountNumber { get; set; }
}

public class AccountAmendment
{
    public string AccountNumber { get; set; } = string.Empty;
    public string AmendmentType { get; set; } = string.Empty;
    public Dictionary<string, string> Changes { get; set; } = new();
}

public class BankPackage
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string BankCaseId { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    public AccountOpeningRequest? AccountOpeningRequest { get; set; }
    public List<MandateLetter> MandateLetters { get; set; } = new();
    public SignatoryMatrix? SignatoryMatrix { get; set; }
    public ContactsSchedule? ContactsSchedule { get; set; }
    public BeneficiariesSchedule? BeneficiariesSchedule { get; set; }
    public List<BeneficiarySchedule> BeneficiarySchedules { get; set; } = new();
    public EvidenceChecklist? EvidenceChecklist { get; set; }
    public byte[]? PackagePdf { get; set; }
    public string? PackageHash { get; set; }
    public string? LickSignature { get; set; }
}

public class AccountOpeningRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string EntityName { get; set; } = "Kore Collective Pty Ltd";
    public string EntityType { get; set; } = "Private Company";
    public string RegistrationNumber { get; set; } = string.Empty;
    public string TaxNumber { get; set; } = string.Empty;
    public string RequestType { get; set; } = "NEW_ACCOUNT";
    public List<RequestedAccount> RequestedAccounts { get; set; } = new();
    public string Purpose { get; set; } = string.Empty;
    public DateTime RequestDate { get; set; } = DateTime.UtcNow;
}

public class MandateLetter
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string IssuingEntity { get; set; } = string.Empty;
    public string MandateType { get; set; } = string.Empty;
    public List<string> AuthorizedSignatories { get; set; } = new();
    public string Purpose { get; set; } = string.Empty;
    public int QuorumRequired { get; set; } = 1;
    public List<string>? AnchorRequiredOneOf { get; set; }
    public bool IsDraft { get; set; } = false;
    public string? DraftReason { get; set; }
    public byte[]? LetterPdf { get; set; }
    public string? LetterHash { get; set; }
}

public class SignatoryMatrix
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public List<SignatoryMatrixEntry> Entries { get; set; } = new();
}

public class SignatoryMatrixEntry
{
    public string Entity { get; set; } = string.Empty;
    public string Role { get; set; } = string.Empty;
    public string SignatoryName { get; set; } = string.Empty;
    public KycStatus KycStatus { get; set; }
    public string AuthorityLevel { get; set; } = string.Empty;
}

public class ContactSchedule
{
    public string Name { get; set; } = string.Empty;
    public string Role { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public string? Phone { get; set; }
}

public class BeneficiarySchedule
{
    public string Name { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public string? IBAN { get; set; }
    public string BIC { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
}

public class EvidenceChecklist
{
    public List<string> RequiredFromBank { get; set; } = new()
    {
        "CIF/Customer Profile ID",
        "Account Numbers/IBAN",
        "Mandate IDs",
        "Beneficiary IDs",
        "Facility IDs (if applicable)"
    };
    public List<string> AcceptedFormats { get; set; } = new()
    {
        "OpenAPI Response (JSON)",
        "MT940 / MT950 Statement",
        "camt.053 / camt.054 (ISO 20022)",
        "Bank Portal Export",
        "Official Confirmation Letter (PDF)"
    };
}

public class ContactsSchedule
{
    public ContactEntry? PrimaryContact { get; set; }
    public List<ContactEntry> SecondaryContacts { get; set; } = new();
}

public class ContactEntry
{
    public string Name { get; set; } = string.Empty;
    public string Role { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public string? Phone { get; set; }
}

public class BeneficiariesSchedule
{
    public List<BeneficiaryEntry> Beneficiaries { get; set; } = new();
}

public class BeneficiaryEntry
{
    public string Name { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public string? IBAN { get; set; }
    public string BIC { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
}

public class RequestedAccount
{
    public AccountType Type { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string Purpose { get; set; } = string.Empty;
}

public class Address
{
    public string Line1 { get; set; } = string.Empty;
    public string? Line2 { get; set; }
    public string City { get; set; } = string.Empty;
    public string Province { get; set; } = string.Empty;
    public string PostalCode { get; set; } = string.Empty;
    public string Country { get; set; } = string.Empty;
}

public class DirectorInfo
{
    public string Name { get; set; } = string.Empty;
    public string IdNumber { get; set; } = string.Empty;
    public string Role { get; set; } = string.Empty;
    public bool IsAuthorizedSignatory { get; set; }
}

public class SubmissionRecord
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public SubmissionChannel Channel { get; set; }
    public DateTime SubmittedAt { get; set; } = DateTime.UtcNow;
    public string? SubmittedBy { get; set; }
    public string? ReceiptId { get; set; }
    public string? TicketNumber { get; set; }
    public string? EmailHash { get; set; }
    public string? ApiResponseId { get; set; }
    public Dictionary<string, string> SubmissionEvidence { get; set; } = new();
}

public class BankConfirmation
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public EvidenceSourceType SourceType { get; set; }
    public DateTime ReceivedAt { get; set; } = DateTime.UtcNow;
    public string? CIF { get; set; }
    public string? CustomerProfileId { get; set; }
    public List<ConfirmedAccount> ConfirmedAccounts { get; set; } = new();
    public List<ConfirmedMandate> ConfirmedMandates { get; set; } = new();
    public List<ConfirmedBeneficiary> ConfirmedBeneficiaries { get; set; } = new();
    public List<ConfirmedFacility> ConfirmedFacilities { get; set; } = new();
    public string? RawEvidenceHash { get; set; }
    public string? Provenance { get; set; }
}

public class ConfirmedAccount
{
    public string AccountNumber { get; set; } = string.Empty;
    public string? IBAN { get; set; }
    public AccountType Type { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public DateTime? OpenedDate { get; set; }
}

public class ConfirmedMandate
{
    public string MandateId { get; set; } = string.Empty;
    public string MandateType { get; set; } = string.Empty;
    public List<string> Signatories { get; set; } = new();
    public string Status { get; set; } = string.Empty;
}

public class ConfirmedBeneficiary
{
    public string BeneficiaryId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
}

public class ConfirmedFacility
{
    public string FacilityId { get; set; } = string.Empty;
    public string FacilityType { get; set; } = string.Empty;
    public decimal? Limit { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
}

public class VerifiedAccount
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string AccountNumber { get; set; } = string.Empty;
    public string? IBAN { get; set; }
    public AccountType Type { get; set; }
    public string Currency { get; set; } = string.Empty;
    public AccountState State { get; set; } = AccountState.VERIFIED;
    public string BankName { get; set; } = string.Empty;
    public string BIC { get; set; } = string.Empty;
    public DateTime VerifiedAt { get; set; } = DateTime.UtcNow;
    public string? StatementEvidenceHash { get; set; }
    public string? PortalEvidenceHash { get; set; }
}

public class CourtesyCommitment
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string BankCaseId { get; set; } = string.Empty;
    public string SourceAccountId { get; set; } = string.Empty;
    public string TargetAccountId { get; set; } = string.Empty;
    public decimal CommittedAmount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public CourtesyDepositState State { get; set; } = CourtesyDepositState.COMMITMENT_DECLARED;
    public string? FacilityRequestId { get; set; }
    public DateTime DeclaredAt { get; set; } = DateTime.UtcNow;
    public DateTime? AcceptedAt { get; set; }
    public DateTime? FundedAt { get; set; }
    public DateTime? UpdatedAt { get; set; }
    public string? FundingEvidenceHash { get; set; }
}

public class CreditFacilityRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string BankCaseId { get; set; } = string.Empty;
    public string FacilityType { get; set; } = string.Empty;
    public decimal RequestedLimit { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string LinkedAccountId { get; set; } = string.Empty;
    public FacilityState State { get; set; } = FacilityState.FACILITY_REQUESTED;
    public string? FacilityId { get; set; }
    public decimal? ApprovedLimit { get; set; }
    public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
    public DateTime? VerifiedAt { get; set; }
    public DateTime? UpdatedAt { get; set; }
    public string? ApprovalEvidenceHash { get; set; }
    public byte[]? RequestPackPdf { get; set; }
    public string? LickSignature { get; set; }
    public bool HumanAckReceived { get; set; } = false;
}

public class LiquidityPool
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public LiquidityPoolType PoolType { get; set; }
    public string Name { get; set; } = string.Empty;
    public List<string> LinkedAccountIds { get; set; } = new();
    public List<string> LinkedFacilityIds { get; set; } = new();
    public decimal TotalBalance { get; set; }
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime? UpdatedAt { get; set; }
}

public class ReconciliationReport
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string BankCaseId { get; set; } = string.Empty;
    public DateTime ReconciledAt { get; set; } = DateTime.UtcNow;
    public string ReportHash { get; set; } = string.Empty;
    public int KoreLedgerRecordCount { get; set; }
    public int CoreLedgerRecordCount { get; set; }
    public bool IsReconciled { get; set; }
    public List<ReconciliationDiscrepancy> Discrepancies { get; set; } = new();
    public List<EvidenceHashRecord> EvidenceHashes { get; set; } = new();
}

public class ReconciliationDiscrepancy
{
    public string Type { get; set; } = string.Empty;
    public string AccountId { get; set; } = string.Empty;
    public string? KoreLedgerValue { get; set; }
    public string? CoreLedgerValue { get; set; }
    public string Description { get; set; } = string.Empty;
}

public class EvidenceHashRecord
{
    public string AccountId { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public string EvidenceType { get; set; } = string.Empty;
    public string Hash { get; set; } = string.Empty;
}

public class LedgerRecord
{
    public string LedgerType { get; set; } = string.Empty;
    public string AccountId { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public string? IBAN { get; set; }
    public string Currency { get; set; } = string.Empty;
    public decimal Balance { get; set; }
    public DateTime LastSyncedAt { get; set; } = DateTime.UtcNow;
    public string BankName { get; set; } = string.Empty;
    public string BIC { get; set; } = string.Empty;
}

public class MergeResult
{
    public DateTime MergedAt { get; set; } = DateTime.UtcNow;
    public List<MergedLedgerRecord> MergedRecords { get; set; } = new();
    public List<LedgerRecord> OrphanedKoreLedgerRecords { get; set; } = new();
    public List<LedgerRecord> OrphanedCoreLedgerRecords { get; set; } = new();
    public bool IsFullyMerged { get; set; }
}

public class MergedLedgerRecord
{
    public string AccountId { get; set; } = string.Empty;
    public decimal KoreLedgerBalance { get; set; }
    public decimal CoreLedgerBalance { get; set; }
    public bool IsConsistent { get; set; }
}

public class BroadcastReport
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string BankCaseId { get; set; } = string.Empty;
    public DateTime BroadcastedAt { get; set; } = DateTime.UtcNow;
    public string ReportHash { get; set; } = string.Empty;
    public List<BroadcastTargetResult> Targets { get; set; } = new();
    public bool AllTargetsSuccessful { get; set; }
}

public class BroadcastTargetResult
{
    public string TargetName { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string? MessageId { get; set; }
    public string? ErrorMessage { get; set; }
    public DateTime BroadcastedAt { get; set; } = DateTime.UtcNow;
}

public class BroadcastPayload
{
    public string BankCaseId { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public string BIC { get; set; } = string.Empty;
    public string State { get; set; } = string.Empty;
    public DateTime BroadcastTimestamp { get; set; } = DateTime.UtcNow;
    public List<BroadcastAccountRecord> Accounts { get; set; } = new();
    public string? ReconciliationHash { get; set; }
    public bool IsReconciled { get; set; }
    public List<string> EvidenceHashes { get; set; } = new();
}

public class BroadcastAccountRecord
{
    public string AccountId { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public string? IBAN { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string Type { get; set; } = string.Empty;
    public string State { get; set; } = string.Empty;
}

public class AnchorReceipt
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string ArtifactType { get; set; } = string.Empty;
    public string ArtifactId { get; set; } = string.Empty;
    public string Hash { get; set; } = string.Empty;
    public string? TransactionHash { get; set; }
    public long? BlockNumber { get; set; }
    public bool Success { get; set; }
    public string? ErrorMessage { get; set; }
    public DateTime AnchoredAt { get; set; } = DateTime.UtcNow;
}

public class UVEvent
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public UVEventType EventType { get; set; }
    public string BankCaseId { get; set; } = string.Empty;
    public string? DeltaId { get; set; }
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public Dictionary<string, object> Payload { get; set; } = new();
}

public class DeltaAction
{
    public string BankCaseId { get; set; } = string.Empty;
    public DeltaType DeltaType { get; set; }
    public DateTime AppliedAt { get; set; } = DateTime.UtcNow;
    public string Result { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string? ErrorMessage { get; set; }
}
