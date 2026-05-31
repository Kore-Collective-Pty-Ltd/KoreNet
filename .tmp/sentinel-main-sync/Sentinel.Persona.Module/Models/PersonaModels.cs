namespace Sentinel.Persona.Module.Services;

public record Persona(
    string PersonaId,
    string FullName,
    string PersonaType,
    string? Email,
    string Status,
    string KycLevel,
    string RiskLevel,
    DateTime CreatedAt);

public record CreatePersonaRequest(
    string FullName,
    string PersonaType,
    string? Email = null,
    string? DateOfBirth = null,
    string? Nationality = null,
    Dictionary<string, string>? Metadata = null);

public record PersonaQuery(
    string? PersonaType = null,
    string? Status = null,
    int Limit = 20,
    int Offset = 0);

public record PersonaUpdate(
    string? FullName = null,
    string? Email = null,
    Dictionary<string, string>? Metadata = null);

public record VerifyIdentityRequest(
    string PersonaId,
    string VerificationType,
    string? DocumentType = null,
    string? DocumentData = null);

public record VerificationResult(
    string VerificationId,
    string Status,
    decimal Score,
    string Provider,
    DateTime InitiatedAt);

public record VerificationStatus(
    string VerificationId,
    string Status,
    DateTime? CompletedAt,
    string? FailureReason);

public record VerificationRecord(
    string VerificationId,
    string Type,
    string Status,
    DateTime Timestamp,
    string Provider);

public record KYCRequest(
    string PersonaId,
    string Level,
    List<string>? Documents = null,
    string? Provider = null);

public record KYCResult(
    string KycId,
    string Status,
    string Level,
    decimal Score,
    DateTime PerformedAt);

public record KYCStatus(
    string PersonaId,
    string Status,
    string Level,
    DateTime LastChecked,
    DateTime? ExpiresAt);

public record AMLScreeningResult(
    string ScreeningId,
    string PersonaId,
    string Status,
    int MatchCount,
    string RiskLevel,
    DateTime PerformedAt);

public record AMLAlert(
    string AlertId,
    string Type,
    string Severity,
    string Description,
    string Status,
    DateTime Timestamp);

public record AMLResolution(
    string Decision,
    string Notes,
    string ResolvedBy);

public record RiskProfile(
    string PersonaId,
    decimal RiskScore,
    string RiskLevel,
    DateTime LastAssessed);

public record RiskAssessment(
    decimal RiskScore,
    string RiskLevel,
    List<string>? Factors = null,
    string? AssessedBy = null);

public record RiskFactor(
    string FactorId,
    string Type,
    string Description,
    decimal Impact,
    DateTime AddedAt);

public record UploadDocumentRequest(
    string DocumentType,
    string FileName,
    string ContentType,
    string DataBase64);

public record Document(
    string DocumentId,
    string DocumentType,
    string FileName,
    string Status,
    DateTime UploadedAt,
    DateTime? VerifiedAt);

public record WatchlistEntry(
    string WatchlistId,
    string ListName,
    string Reason,
    DateTime AddedAt,
    DateTime? ExpiresAt);

public record WatchlistScreeningResult(
    string ScreeningId,
    string PersonaId,
    int MatchCount,
    string Status,
    DateTime PerformedAt);

public record AuditQuery(
    DateTime? From = null,
    DateTime? To = null,
    string? EventType = null,
    int Limit = 50);

public record AuditEvent(
    string EventId,
    string EventType,
    string Description,
    DateTime Timestamp,
    string PerformedBy);

public record ComplianceReport(
    string ReportId,
    string PersonaId,
    string KycStatus,
    string AmlStatus,
    string RiskLevel,
    int IssueCount,
    DateTime GeneratedAt);

public record ComplianceIssue(
    string IssueId,
    string Type,
    string Severity,
    string Description,
    string Status,
    DateTime DetectedAt);
