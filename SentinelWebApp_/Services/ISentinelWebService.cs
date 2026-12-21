namespace SentinelWebApp.Services;

public interface ISentinelWebService
{
    Task<ThreatDashboardDto> GetThreatDashboardAsync(string correlationId, CancellationToken ct = default);
    Task<CreateIncidentResultDto> CreateIncidentAsync(CreateIncidentRequestDto request, CancellationToken ct = default);
    Task<UpdateIncidentResultDto> UpdateIncidentAsync(UpdateIncidentRequestDto request, CancellationToken ct = default);
    Task<ResolveIncidentResultDto> ResolveIncidentAsync(ResolveIncidentRequestDto request, CancellationToken ct = default);
    Task<IncidentDto> GetIncidentAsync(string incidentId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<IncidentDto>> GetOpenIncidentsAsync(string? severity = null, string? correlationId = null, CancellationToken ct = default);
    Task<RouteAlertResultDto> RouteAlertAsync(RouteAlertRequestDto request, CancellationToken ct = default);
    Task<OperatorCommandResultDto> ExecuteOperatorCommandAsync(OperatorCommandRequestDto request, CancellationToken ct = default);
    Task<ForensicReportResultDto> GenerateForensicReportAsync(ForensicReportRequestDto request, CancellationToken ct = default);
    Task<ThreatIntelResultDto> GetThreatIntelAsync(ThreatIntelRequestDto request, CancellationToken ct = default);
    Task<BlockEntityResultDto> BlockEntityAsync(BlockEntityRequestDto request, CancellationToken ct = default);
    Task<UnblockEntityResultDto> UnblockEntityAsync(UnblockEntityRequestDto request, CancellationToken ct = default);
    Task<SentinelHealthDto> GetSentinelHealthAsync(string correlationId, CancellationToken ct = default);
    Task<SecurityMetricsDto> GetSecurityMetricsAsync(DateTime from, DateTime to, string correlationId, CancellationToken ct = default);
}

public record ThreatDashboardDto(string ThreatLevel, int OpenIncidents, int CriticalIncidents, int BlockedEntities, int ThreatSignals24h, IReadOnlyList<ThreatSummaryDto> TopThreats, DateTime LastUpdated);
public record ThreatSummaryDto(string ThreatType, int Count, string Severity, DateTime LastSeen);
public record CreateIncidentRequestDto(string Title, string Severity, string Category, string Description, IReadOnlyList<string> AffectedSystemIds, IDictionary<string, string> Evidence, string ReportedBy, string CorrelationId);
public record CreateIncidentResultDto(bool Success, string IncidentId, string Status, DateTime CreatedAt, string? ErrorMessage);
public record UpdateIncidentRequestDto(string IncidentId, string? Status, string? AssignedTo, string? UpdateNote, string OperatorId, string CorrelationId);
public record UpdateIncidentResultDto(bool Success, string IncidentId, DateTime UpdatedAt, string? ErrorMessage);
public record ResolveIncidentRequestDto(string IncidentId, string Resolution, string RootCause, string ResolvedBy, string CorrelationId);
public record ResolveIncidentResultDto(bool Success, string IncidentId, DateTime ResolvedAt, string? ErrorMessage);
public record IncidentDto(string IncidentId, string Title, string Severity, string Category, string Status, string Description, IReadOnlyList<string> AffectedSystemIds, string? AssignedTo, string ReportedBy, DateTime CreatedAt, DateTime? ResolvedAt, string? Resolution);
public record RouteAlertRequestDto(string AlertId, string AlertType, string Severity, string TargetTeam, string Message, IDictionary<string, string> Context, string CorrelationId);
public record RouteAlertResultDto(bool Success, string AlertId, string TargetTeam, IReadOnlyList<string> NotifiedOperators, DateTime RoutedAt, string? ErrorMessage);
public record OperatorCommandRequestDto(string CommandType, IDictionary<string, string> Parameters, string OperatorId, string? ConfirmationCode, string CorrelationId);
public record OperatorCommandResultDto(bool Success, string CommandId, string Status, string Output, DateTime ExecutedAt, string? ErrorMessage);
public record ForensicReportRequestDto(string? IncidentId, string? EntityId, DateTime From, DateTime To, string ReportType, string RequestedBy, string CorrelationId);
public record ForensicReportResultDto(bool Success, string ReportId, string ReportType, string ReportUrl, DateTime GeneratedAt, string? ErrorMessage);
public record ThreatIntelRequestDto(string EntityId, string EntityType, string CorrelationId);
public record ThreatIntelResultDto(bool Success, string EntityId, string RiskScore, IReadOnlyList<ThreatIndicatorDto> Indicators, IReadOnlyList<string> KnownCampaigns, DateTime AssessedAt);
public record ThreatIndicatorDto(string Type, string Value, string Source, decimal ConfidenceScore, DateTime LastSeen);
public record BlockEntityResultDto(bool Success, string EntityId, string EntityType, string BlockReason, DateTime BlockedAt, string? ErrorMessage);
public record BlockEntityRequestDto(string EntityId, string EntityType, string Reason, TimeSpan? Duration, string OperatorId, string CorrelationId);
public record UnblockEntityRequestDto(string EntityId, string Reason, string OperatorId, string CorrelationId);
public record UnblockEntityResultDto(bool Success, string EntityId, DateTime UnblockedAt, string? ErrorMessage);
public record SentinelHealthDto(string Status, string ThreatLevel, int ActiveMonitors, int ActiveBlocklists, long AleretsLast24h, DateTime HealthCheckedAt);
public record SecurityMetricsDto(int TotalIncidents, int ResolvedIncidents, decimal MttrHours, int ThreatSignals, int FalsePositives, int BlockedEntities, DateTime From, DateTime To);
