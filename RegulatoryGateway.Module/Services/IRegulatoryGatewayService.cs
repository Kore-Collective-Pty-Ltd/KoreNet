namespace RegulatoryGateway.Module.Services;

/// <summary>
/// Regulatory gateway — multi-jurisdictional compliance enforcement,
/// cross-border reporting, and real-time regulatory data feeds.
/// </summary>
public interface IRegulatoryGatewayService
{
    // Cross-Border Compliance Gates
    Task<GatewayCheckResultDto> EvaluateTransactionAsync(EvaluateTransactionRequestDto request, CancellationToken cancellationToken = default);
    Task<GatewayCheckResultDto> EvaluateOnboardingAsync(string koreId, string[] targetJurisdictions, CancellationToken cancellationToken = default);
    Task<GatewayCheckResultDto> EvaluateProductAsync(string entityId, string productType, string[] targetMarkets, CancellationToken cancellationToken = default);

    // Regulatory Filings
    Task<FilingResultDto> SubmitSarb470ReportAsync(Sarb470RequestDto request, CancellationToken cancellationToken = default);
    Task<FilingResultDto> SubmitFatfGoAmlReportAsync(FatfGoAmlRequestDto request, CancellationToken cancellationToken = default);
    Task<FilingResultDto> SubmitCbsReportAsync(string entityId, string reportType, DateTime reportDate, Dictionary<string, object> data, CancellationToken cancellationToken = default);
    Task<FilingResultDto> SubmitDoraIncidentReportAsync(DoraIncidentRequestDto request, CancellationToken cancellationToken = default);

    // Regulatory Data Feeds
    Task<SanctionsListDto> GetActiveSanctionsListsAsync(string[] jurisdictions, CancellationToken cancellationToken = default);
    Task<RegulatoryRuleDto[]> GetActiveRulesAsync(string jurisdiction, string productCategory, CancellationToken cancellationToken = default);
    Task<ExchangeRateDto[]> GetRegulatoryExchangeRatesAsync(string[] currencyPairs, string rateAuthority, CancellationToken cancellationToken = default);

    // Licence & Registration Status
    Task<LicenceStatusDto> CheckLicenceStatusAsync(string entityId, string licenceType, string jurisdiction, CancellationToken cancellationToken = default);
    Task<RegistrationStatusDto> GetRegistrationStatusAsync(string entityId, string[] registries, CancellationToken cancellationToken = default);
}

// ── DTOs ──────────────────────────────────────────────────────────────────────

public record EvaluateTransactionRequestDto(string CorrelationId, string FromKoreId, string ToKoreId, string FromJurisdiction, string ToJurisdiction, decimal Amount, string Currency, string TransactionType, Dictionary<string, string> Purpose);
public record Sarb470RequestDto(string EntityId, string ReportPeriod, string ReportingEntityCode, decimal TotalOutflows, decimal TotalInflows, string[] CorridorsReported, Dictionary<string, object> LineItems);
public record FatfGoAmlRequestDto(string EntityId, string ReportType, string CorrelationId, string SubjectKoreId, decimal TransactionAmount, string Currency, string[] InvolvedJurisdictions, Dictionary<string, object> Details);
public record DoraIncidentRequestDto(string EntityId, string IncidentId, string Severity, DateTime DetectedAt, DateTime? ResolvedAt, string IncidentType, string Description, bool IsOngoing, Dictionary<string, object> Details);

public record GatewayCheckResultDto(bool Permitted, string CheckId, string Decision, string[] AppliedRules, string[] BlockedBy, string[] RequiredActions, string CorrelationId, DateTime CheckedAt);
public record FilingResultDto(bool Success, string FilingId, string RegulatoryBody, string? ReferenceNumber, string Status, string? RejectionReason, DateTime SubmittedAt);
public record SanctionsListDto(string[] ListIds, string[] Jurisdictions, DateTime LastUpdated, int TotalEntries);
public record RegulatoryRuleDto(string RuleId, string Jurisdiction, string Category, string Description, bool IsActive, DateTime EffectiveFrom, DateTime? EffectiveTo, Dictionary<string, object> Parameters);
public record ExchangeRateDto(string CurrencyPair, decimal Rate, string Authority, DateTime EffectiveDate);
public record LicenceStatusDto(string EntityId, string LicenceType, string Jurisdiction, string Status, DateTime? IssuedDate, DateTime? ExpiryDate, string[] Conditions);
public record RegistrationStatusDto(string EntityId, Dictionary<string, string> ByRegistry, string[] PendingRegistrations, DateTime AsOf);
