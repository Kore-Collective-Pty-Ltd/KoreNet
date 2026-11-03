namespace KoreCRM.Module.Services;

public interface IKoreCRMService
{
    Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default);
    Task<HealthCheckResult> GetHealthAsync();

    // Contact CRUD
    Task<ContactDto> CreateContactAsync(CreateContactDto dto, CancellationToken ct = default);
    Task<ContactDto?> GetContactAsync(string contactId, CancellationToken ct = default);
    Task<ContactDto> UpdateContactAsync(string contactId, UpdateContactDto dto, CancellationToken ct = default);
    Task<ContactDto> DeleteContactAsync(string contactId, bool permanent = false, CancellationToken ct = default);
    Task<List<ContactDto>> SearchContactsAsync(SearchContactsDto dto, CancellationToken ct = default);

    // Beneficiary linking
    Task<BeneficiaryLinkDto> LinkBeneficiaryAsync(string contactId, string beneficiaryId, bool isPrimary = false, CancellationToken ct = default);
    Task UnlinkBeneficiaryAsync(string contactId, string beneficiaryId, CancellationToken ct = default);
    Task<List<BeneficiaryLinkDto>> GetContactBeneficiariesAsync(string contactId, CancellationToken ct = default);

    // KYC/Compliance
    Task<ContactDto> UpdateKYCStatusAsync(string contactId, KYCUpdateDto dto, CancellationToken ct = default);
    Task<ScreeningResultDto> RunSanctionsScreeningAsync(string contactId, CancellationToken ct = default);

    // Interactions
    Task<InteractionDto> AddInteractionAsync(string contactId, AddInteractionDto dto, CancellationToken ct = default);
    Task<List<InteractionDto>> GetInteractionsAsync(string contactId, string? interactionType = null, int limit = 50, CancellationToken ct = default);

    // Notes
    Task<NoteDto> AddNoteAsync(string contactId, AddNoteDto dto, CancellationToken ct = default);
    Task<List<NoteDto>> GetNotesAsync(string contactId, CancellationToken ct = default);

    // Relationships
    Task<RelationshipDto> AddRelationshipAsync(AddRelationshipDto dto, CancellationToken ct = default);
    Task<List<RelationshipDto>> GetRelationshipsAsync(string contactId, string direction = "all", CancellationToken ct = default);

    // Payment / Settlement tracking
    Task<PaymentRecordDto> RecordPaymentAsync(string contactId, RecordPaymentDto dto, CancellationToken ct = default);
    Task<SettlementRecordDto> RecordSettlementAsync(string contactId, RecordSettlementDto dto, CancellationToken ct = default);

    // 360 view
    Task<Contact360Dto> GetContact360Async(string contactId, CancellationToken ct = default);

    // Dashboard
    Task<DashboardDto> GetDashboardAsync(CancellationToken ct = default);

    // Dead-letter queue — rejected orchestration events are retained for
    // operator triage, never silently dropped
    Task<CrmDlqEntryDto> DeadLetterAsync(CreateCrmDlqEntryDto dto, CancellationToken ct = default);
    Task<CrmDlqStatsDto> GetDlqStatsAsync(CancellationToken ct = default);

    // Approvals — four-eyes gates for orchestrated operations
    Task<CrmApprovalDto> RequestApprovalAsync(string contactId, CreateCrmApprovalDto dto, CancellationToken ct = default);
    Task<CrmApprovalDto?> GetApprovalAsync(string approvalId, CancellationToken ct = default);
    Task<List<CrmApprovalDto>> GetApprovalQueueAsync(string? status, string? contactId, int limit, CancellationToken ct = default);
}

// --- DTOs ---

public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp);

public record CreateContactDto(
    string ContactType, string Title, string FirstName, string LastName,
    string FullName, string OrganizationName, string RegistrationNumber,
    string TaxId, string Email, string Phone, string Mobile, string Website,
    string AddressLine1, string AddressLine2, string City, string StateProvince,
    string PostalCode, string Country, string PrimaryBic, string PrimaryAccount,
    string PrimaryBankName, string PrimaryBranchCode, string PrimaryCurrency,
    string Segment, string Tier, List<string> Tags, string TenantId,
    string AssignedTo, string SourceOfFunds, string SourceOfWealth, string CreatedBy
);

public record UpdateContactDto(
    string? FirstName, string? LastName, string? FullName, string? Email,
    string? Phone, string? Mobile, string? Country, string? PrimaryBic,
    string? PrimaryAccount, string? Status, string? Segment, string? Tier,
    string? AssignedTo, string? UpdatedBy
);

public record SearchContactsDto(
    string? Name, string? Email, string? Country, string? ContactType,
    string? Status, string? KycStatus, string? RiskRating, string? TenantId,
    string? Bic, string? Segment, string? Tag, int Limit = 100, int Offset = 0
);

public record ContactDto(
    string ContactId, string ContactType, string Status, string FullName,
    string OrganizationName, string Email, string Phone, string Country,
    string PrimaryBic, string PrimaryAccount, string KycStatus, string RiskRating,
    string SanctionsStatus, string TenantId, int TotalPayments,
    double TotalPaymentValueZar, int TotalSettlements, string CreatedAt,
    string LickSignature, string JsonData
);

public record BeneficiaryLinkDto(
    string LinkId, string ContactId, string BeneficiaryId,
    bool IsPrimary, string LinkedAt
);

public record KYCUpdateDto(
    string KycStatus, string Reviewer, string ExpiryAt,
    string? RiskRating, string? PepStatus, string? SanctionsStatus
);

public record ScreeningResultDto(
    string ContactId, string FullName, string Country,
    string OverallStatus, double RiskScore, string ScreenedAt,
    bool PepHit, bool SanctionsHit, string JsonData
);

public record AddInteractionDto(
    string InteractionType, string Subject, string Description,
    string Outcome, string PerformedBy, string ReferenceId, string ReferenceType
);

public record InteractionDto(
    string InteractionId, string ContactId, string InteractionType,
    string Subject, string Description, string PerformedBy, string CreatedAt
);

public record AddNoteDto(string Title, string Body, string Author, bool Pinned);

public record NoteDto(
    string NoteId, string ContactId, string Title, string Body,
    string Author, bool Pinned, string CreatedAt
);

public record AddRelationshipDto(
    string SourceContactId, string TargetContactId,
    string RelationshipType, string Description,
    string EffectiveFrom, string EffectiveTo
);

public record RelationshipDto(
    string RelationshipId, string SourceContactId, string TargetContactId,
    string RelationshipType, string Description, string CreatedAt
);

public record RecordPaymentDto(
    double AmountZar, string KoreId, string Uetr,
    string PaymentType, string BeneficiaryId
);

public record PaymentRecordDto(string ContactId, int TotalPayments, double TotalPaymentValueZar);

public record RecordSettlementDto(string SettlementId, double AmountZar, string SettlementType);

public record SettlementRecordDto(string ContactId, int TotalSettlements);

public record Contact360Dto(
    ContactDto Contact, List<BeneficiaryLinkDto> Beneficiaries,
    List<InteractionDto> Interactions, List<NoteDto> Notes,
    List<RelationshipDto> Relationships, string JsonData
);

public record DashboardDto(
    int TotalContacts, int ActiveContacts, int TotalBeneficiaryLinks,
    int TotalInteractions, int TotalNotes, int TotalRelationships,
    int AuditEntries, string JsonData
);

public record CreateCrmDlqEntryDto(
    string Source, string EventType, string Reason, string Payload,
    string? ContactId, string? RelatedId);

public record CrmDlqEntryDto(
    string DlqId, string Source, string EventType, string Reason,
    string Payload, string? ContactId, string? RelatedId, string CreatedAt);

public record CreateCrmApprovalDto(
    string ApprovalType, string Title, string Description,
    double Amount, string Currency, string RequestedBy,
    int RequiredApprovals, List<string>? EligibleApprovers,
    string? RelatedId, string? RelatedType, string? ExpiresAt);

public record CrmApprovalDto(
    string ApprovalId, string ContactId, string ApprovalType, string Title,
    string Description, double Amount, string Currency, string RequestedBy,
    int RequiredApprovals, List<string> EligibleApprovers, List<string> ApprovedBy,
    string Status, string? RelatedId, string? RelatedType, string CreatedAt);

public record CrmDlqStatsDto(int Total, int Active, int Replayed, int Purged);
