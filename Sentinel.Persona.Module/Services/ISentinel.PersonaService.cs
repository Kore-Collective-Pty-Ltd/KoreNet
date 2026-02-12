namespace Sentinel.Persona.Module.Services;

public interface ISentinelPersonaService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Persona Management
    Task<Persona> CreatePersonaAsync(CreatePersonaRequest request);
    Task<Persona> GetPersonaAsync(string personaId);
    Task<IEnumerable<Persona>> ListPersonasAsync(PersonaQuery query);
    Task<bool> UpdatePersonaAsync(string personaId, PersonaUpdate update);
    Task<bool> DeletePersonaAsync(string personaId);
    Task<bool> ActivatePersonaAsync(string personaId);
    Task<bool> DeactivatePersonaAsync(string personaId);
    
    // Identity Verification
    Task<VerificationResult> VerifyIdentityAsync(VerifyIdentityRequest request);
    Task<VerificationStatus> GetVerificationStatusAsync(string verificationId);
    Task<IEnumerable<VerificationRecord>> GetVerificationHistoryAsync(string personaId);
    Task<bool> RequestReVerificationAsync(string personaId, string reason);
    
    // KYC/AML
    Task<KYCResult> PerformKYCAsync(KYCRequest request);
    Task<KYCStatus> GetKYCStatusAsync(string personaId);
    Task<AMLScreeningResult> PerformAMLScreeningAsync(string personaId);
    Task<IEnumerable<AMLAlert>> GetAMLAlertsAsync(string personaId);
    Task<bool> ResolveAMLAlertAsync(string alertId, AMLResolution resolution);
    
    // Risk Assessment
    Task<RiskProfile> GetRiskProfileAsync(string personaId);
    Task<RiskProfile> UpdateRiskProfileAsync(string personaId, RiskAssessment assessment);
    Task<IEnumerable<RiskFactor>> GetRiskFactorsAsync(string personaId);
    Task<bool> AddRiskFactorAsync(string personaId, RiskFactor factor);
    Task<bool> RemoveRiskFactorAsync(string personaId, string factorId);
    
    // Document Management
    Task<Document> UploadDocumentAsync(string personaId, UploadDocumentRequest request);
    Task<Document> GetDocumentAsync(string documentId);
    Task<IEnumerable<Document>> GetPersonaDocumentsAsync(string personaId);
    Task<bool> VerifyDocumentAsync(string documentId);
    Task<bool> RejectDocumentAsync(string documentId, string reason);
    Task<bool> DeleteDocumentAsync(string documentId);
    
    // Watchlist Management
    Task<bool> AddToWatchlistAsync(string personaId, WatchlistEntry entry);
    Task<bool> RemoveFromWatchlistAsync(string personaId, string watchlistId);
    Task<IEnumerable<WatchlistEntry>> GetWatchlistEntriesAsync(string personaId);
    Task<WatchlistScreeningResult> ScreenAgainstWatchlistsAsync(string personaId);
    
    // Audit & Compliance
    Task<IEnumerable<AuditEvent>> GetAuditEventsAsync(string personaId, AuditQuery query);
    Task<ComplianceReport> GenerateComplianceReportAsync(string personaId);
    Task<IEnumerable<ComplianceIssue>> GetComplianceIssuesAsync(string personaId);
}

// Persona Types
public record CreatePersonaRequest(string FirstName, string LastName, string Email, PersonaType Type, Dictionary<string, object>? Attributes = null);
public record Persona(string PersonaId, string FirstName, string LastName, string Email, PersonaType Type, PersonaState State, KYCStatus KYCStatus, RiskLevel RiskLevel, DateTime CreatedAt, DateTime LastUpdated);
public record PersonaQuery(PersonaType? Type = null, PersonaState? State = null, KYCStatus? KYCStatus = null, int Limit = 100);
public record PersonaUpdate(string? FirstName = null, string? LastName = null, string? Email = null, Dictionary<string, object>? Attributes = null);
public enum PersonaType { Individual, Business, Institution }
public enum PersonaState { Active, Inactive, Suspended, Blocked }

// Verification Types
public record VerifyIdentityRequest(string PersonaId, VerificationType Type, Dictionary<string, object> Data);
public record VerificationResult(string VerificationId, string PersonaId, VerificationType Type, bool IsVerified, decimal ConfidenceScore, IEnumerable<VerificationCheck> Checks, DateTime VerifiedAt);
public record VerificationStatus(string VerificationId, VerificationState State, decimal Progress, string? CurrentStep, DateTime LastUpdated);
public record VerificationRecord(string VerificationId, VerificationType Type, VerificationState State, DateTime PerformedAt, string? PerformedBy);
public record VerificationCheck(string CheckName, bool Passed, string? Message, decimal? Score);
public enum VerificationType { Document, Biometric, Address, Phone, Email, Liveness }
public enum VerificationState { Pending, InProgress, Completed, Failed, Expired }

// KYC Types
public record KYCRequest(string PersonaId, KYCLevel Level, IEnumerable<string> DocumentIds);
public record KYCResult(string PersonaId, KYCStatus Status, KYCLevel Level, IEnumerable<KYCCheck> Checks, DateTime CompletedAt);
public record KYCCheck(string CheckName, bool Passed, string? Message);
public enum KYCStatus { NotStarted, Pending, Approved, Rejected, Expired }
public enum KYCLevel { Basic, Standard, Enhanced }

// AML Types
public record AMLScreeningResult(string PersonaId, bool HasMatches, IEnumerable<AMLMatch> Matches, DateTime ScreenedAt);
public record AMLMatch(string MatchId, string Source, string MatchedName, decimal MatchScore, string Category);
public record AMLAlert(string AlertId, string PersonaId, string Type, string Description, AlertSeverity Severity, DateTime CreatedAt, bool IsResolved);
public record AMLResolution(string ResolvedBy, string Resolution, bool IsFalsePositive);
public enum AlertSeverity { Low, Medium, High, Critical }

// Risk Types
public record RiskProfile(string PersonaId, RiskLevel OverallRisk, decimal RiskScore, IEnumerable<RiskFactor> Factors, DateTime LastAssessed);
public record RiskAssessment(RiskLevel Level, decimal Score, string? Reason);
public record RiskFactor(string FactorId, string Name, string Category, decimal Impact, string Description, DateTime AddedAt);
public enum RiskLevel { Low, Medium, High, Critical }

// Document Types
public record UploadDocumentRequest(DocumentType Type, string FileName, byte[] Content, Dictionary<string, object>? Metadata = null);
public record Document(string DocumentId, string PersonaId, DocumentType Type, string FileName, DocumentState State, DateTime UploadedAt, DateTime? VerifiedAt);
public enum DocumentType { Passport, DriversLicense, NationalID, ProofOfAddress, BankStatement, TaxReturn, Other }
public enum DocumentState { Pending, Verified, Rejected, Expired }

// Watchlist Types
public record WatchlistEntry(string WatchlistId, string WatchlistName, string Reason, DateTime AddedAt, string? AddedBy);
public record WatchlistScreeningResult(string PersonaId, int TotalWatchlists, int Matches, IEnumerable<WatchlistMatch> MatchDetails, DateTime ScreenedAt);
public record WatchlistMatch(string WatchlistId, string WatchlistName, decimal MatchScore, string MatchedField);

// Audit Types
public record AuditEvent(string EventId, string PersonaId, string EventType, string Description, DateTime Timestamp, string? PerformedBy, Dictionary<string, object>? Details = null);
public record AuditQuery(string? EventType = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public record ComplianceReport(string PersonaId, KYCStatus KYCStatus, RiskLevel RiskLevel, int OpenAlerts, int ResolvedAlerts, IEnumerable<ComplianceIssue> Issues, DateTime GeneratedAt);
public record ComplianceIssue(string IssueId, string Type, string Description, string Severity, DateTime DetectedAt, bool IsResolved);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActivePersonas, int PendingVerifications);
