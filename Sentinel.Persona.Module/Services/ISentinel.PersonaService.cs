namespace Sentinel.Persona.Module.Services;

public interface ISentinelPersonaService
{
    // Training / orchestration
    Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default);
    Task<ServiceResult> TrainPersonaAsync(string personaName, TrainingRequest request, CancellationToken cancellationToken = default);
    Task<ServiceResult> TrainAllPersonasAsync(CancellationToken cancellationToken = default);
    Task<PersonaStatus> GetPersonaStatusAsync(string personaName, CancellationToken cancellationToken = default);
    Task<HealthCheckResult> GetHealthAsync();

    // Persona CRUD
    Task<Persona> CreatePersonaAsync(CreatePersonaRequest request);
    Task<Persona> GetPersonaAsync(string personaId);
    Task<IEnumerable<Persona>> ListPersonasAsync(PersonaQuery query);
    Task<bool> UpdatePersonaAsync(string personaId, PersonaUpdate update);
    Task<bool> DeletePersonaAsync(string personaId);
    Task<bool> ActivatePersonaAsync(string personaId);
    Task<bool> DeactivatePersonaAsync(string personaId);

    // Identity verification
    Task<VerificationResult> VerifyIdentityAsync(VerifyIdentityRequest request);
    Task<VerificationStatus> GetVerificationStatusAsync(string verificationId);
    Task<IEnumerable<VerificationRecord>> GetVerificationHistoryAsync(string personaId);
    Task<bool> RequestReVerificationAsync(string personaId, string reason);

    // KYC
    Task<KYCResult> PerformKYCAsync(KYCRequest request);
    Task<KYCStatus> GetKYCStatusAsync(string personaId);

    // AML
    Task<AMLScreeningResult> PerformAMLScreeningAsync(string personaId);
    Task<IEnumerable<AMLAlert>> GetAMLAlertsAsync(string personaId);
    Task<bool> ResolveAMLAlertAsync(string alertId, AMLResolution resolution);

    // Risk
    Task<RiskProfile> GetRiskProfileAsync(string personaId);
    Task<RiskProfile> UpdateRiskProfileAsync(string personaId, RiskAssessment assessment);
    Task<IEnumerable<RiskFactor>> GetRiskFactorsAsync(string personaId);
    Task<bool> AddRiskFactorAsync(string personaId, RiskFactor factor);
    Task<bool> RemoveRiskFactorAsync(string personaId, string factorId);

    // Documents
    Task<Document> UploadDocumentAsync(string personaId, UploadDocumentRequest request);
    Task<Document> GetDocumentAsync(string documentId);
    Task<IEnumerable<Document>> GetPersonaDocumentsAsync(string personaId);
    Task<bool> VerifyDocumentAsync(string documentId);
    Task<bool> RejectDocumentAsync(string documentId, string reason);
    Task<bool> DeleteDocumentAsync(string documentId);

    // Watchlist
    Task<bool> AddToWatchlistAsync(string personaId, WatchlistEntry entry);
    Task<bool> RemoveFromWatchlistAsync(string personaId, string watchlistId);
    Task<IEnumerable<WatchlistEntry>> GetWatchlistEntriesAsync(string personaId);
    Task<WatchlistScreeningResult> ScreenAgainstWatchlistsAsync(string personaId);

    // Audit & compliance
    Task<IEnumerable<AuditEvent>> GetAuditEventsAsync(string personaId, AuditQuery query);
    Task<ComplianceReport> GenerateComplianceReportAsync(string personaId);
    Task<IEnumerable<ComplianceIssue>> GetComplianceIssuesAsync(string personaId);
}

public record ServiceRequest(string Operation, Dictionary<string, object>? Parameters = null);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
public record TrainingRequest(string? ModuleName = null, bool RunAllModules = false);
public record PersonaStatus(string Name, string Status, int TrainingCompletion, DateTime LastTrainingDate);
public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActivePersonas = 0, int TrainedPersonas = 0);
