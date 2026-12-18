namespace UCC.Module.Services;

public interface IUCCService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // UCC Filing Management
    Task<UCCFiling> CreateFilingAsync(CreateFilingRequest request);
    Task<UCCFiling> GetFilingAsync(string filingId);
    Task<IEnumerable<UCCFiling>> ListFilingsAsync(FilingQuery query);
    Task<bool> UpdateFilingAsync(string filingId, FilingUpdate update);
    Task<bool> TerminateFilingAsync(string filingId, TerminationRequest request);
    Task<bool> AmendFilingAsync(string filingId, AmendmentRequest request);
    Task<bool> ContinueFilingAsync(string filingId, ContinuationRequest request);
    
    // Debtor Management
    Task<Debtor> AddDebtorAsync(string filingId, AddDebtorRequest request);
    Task<Debtor> GetDebtorAsync(string debtorId);
    Task<IEnumerable<Debtor>> GetFilingDebtorsAsync(string filingId);
    Task<bool> UpdateDebtorAsync(string debtorId, DebtorUpdate update);
    Task<bool> RemoveDebtorAsync(string filingId, string debtorId);
    
    // Secured Party Management
    Task<SecuredParty> AddSecuredPartyAsync(string filingId, AddSecuredPartyRequest request);
    Task<SecuredParty> GetSecuredPartyAsync(string partyId);
    Task<IEnumerable<SecuredParty>> GetFilingSecuredPartiesAsync(string filingId);
    Task<bool> UpdateSecuredPartyAsync(string partyId, SecuredPartyUpdate update);
    Task<bool> RemoveSecuredPartyAsync(string filingId, string partyId);
    
    // Collateral Management
    Task<Collateral> AddCollateralAsync(string filingId, AddCollateralRequest request);
    Task<Collateral> GetCollateralAsync(string collateralId);
    Task<IEnumerable<Collateral>> GetFilingCollateralAsync(string filingId);
    Task<bool> UpdateCollateralAsync(string collateralId, CollateralUpdate update);
    Task<bool> RemoveCollateralAsync(string filingId, string collateralId);
    
    // Search & Verification
    Task<SearchResult> SearchFilingsAsync(SearchRequest request);
    Task<VerificationResult> VerifyFilingAsync(string filingId);
    Task<LienStatus> CheckLienStatusAsync(string debtorName, string jurisdiction);
    Task<IEnumerable<UCCFiling>> GetDebtorFilingsAsync(string debtorName);
    
    // Jurisdiction Management
    Task<Jurisdiction> GetJurisdictionAsync(string jurisdictionCode);
    Task<IEnumerable<Jurisdiction>> ListJurisdictionsAsync();
    Task<JurisdictionRequirements> GetJurisdictionRequirementsAsync(string jurisdictionCode);
    Task<decimal> CalculateFilingFeeAsync(string jurisdictionCode, FilingType filingType);
    
    // Document Management
    Task<FilingDocument> AttachDocumentAsync(string filingId, AttachDocumentRequest request);
    Task<FilingDocument> GetDocumentAsync(string documentId);
    Task<IEnumerable<FilingDocument>> GetFilingDocumentsAsync(string filingId);
    Task<bool> RemoveDocumentAsync(string filingId, string documentId);
    
    // Audit & Compliance
    Task<IEnumerable<FilingEvent>> GetFilingHistoryAsync(string filingId);
    Task<ComplianceReport> GenerateComplianceReportAsync(string filingId);
}

// Filing Types
public record CreateFilingRequest(FilingType Type, string Jurisdiction, IEnumerable<AddDebtorRequest> Debtors, IEnumerable<AddSecuredPartyRequest> SecuredParties, IEnumerable<AddCollateralRequest> Collateral);
public record UCCFiling(string FilingId, string FilingNumber, FilingType Type, string Jurisdiction, FilingStatus Status, DateTime FiledDate, DateTime? ExpirationDate, DateTime? LapseDate, IEnumerable<Debtor> Debtors, IEnumerable<SecuredParty> SecuredParties, IEnumerable<Collateral> Collateral);
public record FilingQuery(FilingType? Type = null, string? Jurisdiction = null, FilingStatus? Status = null, string? DebtorName = null, int Limit = 100);
public record FilingUpdate(IEnumerable<AddCollateralRequest>? AdditionalCollateral = null, Dictionary<string, object>? Metadata = null);
public record TerminationRequest(string Reason, string AuthorizedBy);
public record AmendmentRequest(AmendmentType Type, Dictionary<string, object> Changes, string AuthorizedBy);
public record ContinuationRequest(string AuthorizedBy);
public enum FilingType { UCC1, UCC3, UCC5, UCC11 }
public enum FilingStatus { Pending, Active, Amended, Continued, Terminated, Lapsed }
public enum AmendmentType { Collateral, Debtor, SecuredParty, Assignment, Subordination }

// Debtor Types
public record AddDebtorRequest(string Name, DebtorType Type, string? OrganizationId = null, Address? Address = null);
public record Debtor(string DebtorId, string Name, DebtorType Type, string? OrganizationId, Address? Address, DateTime AddedAt);
public record DebtorUpdate(string? Name = null, Address? Address = null);
public enum DebtorType { Individual, Organization, Trust }

// Secured Party Types
public record AddSecuredPartyRequest(string Name, SecuredPartyType Type, Address? Address = null, string? ContactEmail = null);
public record SecuredParty(string PartyId, string Name, SecuredPartyType Type, Address? Address, string? ContactEmail, DateTime AddedAt);
public record SecuredPartyUpdate(string? Name = null, Address? Address = null, string? ContactEmail = null);
public enum SecuredPartyType { Lender, Assignee, Representative }

// Collateral Types
public record AddCollateralRequest(string Description, CollateralType Type, decimal? EstimatedValue = null);
public record Collateral(string CollateralId, string Description, CollateralType Type, decimal? EstimatedValue, DateTime AddedAt);
public record CollateralUpdate(string? Description = null, decimal? EstimatedValue = null);
public enum CollateralType { Inventory, Equipment, Accounts, GeneralIntangibles, Instruments, ChattelPaper, AllAssets }

// Search Types
public record SearchRequest(string? DebtorName = null, string? SecuredPartyName = null, string? Jurisdiction = null, string? FilingNumber = null);
public record SearchResult(IEnumerable<UCCFiling> Filings, int TotalCount, DateTime SearchedAt);
public record VerificationResult(string FilingId, bool IsValid, FilingStatus Status, DateTime? ExpirationDate, IEnumerable<string> Issues);
public record LienStatus(string DebtorName, string Jurisdiction, int ActiveLiens, IEnumerable<LienSummary> Liens);
public record LienSummary(string FilingNumber, string SecuredParty, DateTime FiledDate, FilingStatus Status);

// Jurisdiction Types
public record Jurisdiction(string Code, string Name, string State, string FilingOffice, string ContactInfo);
public record JurisdictionRequirements(string JurisdictionCode, IEnumerable<string> RequiredFields, IEnumerable<string> AcceptedDocumentTypes, int FilingDurationYears);

// Document Types
public record AttachDocumentRequest(string FileName, string DocumentType, byte[] Content);
public record FilingDocument(string DocumentId, string FilingId, string FileName, string DocumentType, DateTime UploadedAt);

// Common Types
public record Address(string Line1, string? Line2, string City, string State, string PostalCode, string Country);
public record FilingEvent(string EventId, string FilingId, string EventType, string Description, DateTime Timestamp, string? PerformedBy);
public record ComplianceReport(string FilingId, bool IsCompliant, IEnumerable<ComplianceIssue> Issues, DateTime GeneratedAt);
public record ComplianceIssue(string IssueId, string Type, string Description, string Severity);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveFilings, int PendingFilings);
