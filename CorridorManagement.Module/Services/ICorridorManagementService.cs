namespace CorridorManagement.Module.Services;

public interface ICorridorManagementService
{
    Task<CorridorResult> CreateCorridorAsync(CreateCorridorRequest request, CancellationToken ct = default);
    Task<CorridorResult> UpdateCorridorAsync(string corridorId, UpdateCorridorRequest request, CancellationToken ct = default);
    Task<CorridorResult> ActivateCorridorAsync(string corridorId, string lickSignature, CancellationToken ct = default);
    Task<CorridorResult> SuspendCorridorAsync(string corridorId, string reason, string lickSignature, CancellationToken ct = default);
    Task<CorridorEntity?> GetCorridorAsync(string corridorId, CancellationToken ct = default);
    Task<List<CorridorEntity>> QueryCorridorsAsync(CorridorQuery query, CancellationToken ct = default);
    Task<RouteResult> ResolveRouteAsync(RouteRequest request, CancellationToken ct = default);
    Task<FeeResult> GetCorridorFeesAsync(string corridorId, decimal amount, string currency, CancellationToken ct = default);
    Task<SlaResult> GetCorridorSlaAsync(string corridorId, CancellationToken ct = default);
    Task<CorridorHealthResult> GetCorridorHealthAsync(string corridorId, CancellationToken ct = default);
    Task<List<CorridorEntity>> GetCrossBorderCorridorsAsync(string sourceCountry, string destinationCountry, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record CreateCorridorRequest(string Name, string SourceCountry, string DestinationCountry, string Currency, string RailType, Dictionary<string, object>? FeeConfig, Dictionary<string, object>? SlaConfig, Dictionary<string, object>? Metadata, string LickSignature);
public record UpdateCorridorRequest(string? Name, string? Status, Dictionary<string, object>? FeeConfig, Dictionary<string, object>? SlaConfig, Dictionary<string, object>? Metadata);
public record CorridorQuery(string? SourceCountry, string? DestinationCountry, string? Status, int Limit = 100);
public record CorridorResult(bool Success, string CorridorId, string Status, string? LickSignature, DateTime Timestamp, string? Error);
public record CorridorEntity(string CorridorId, string Name, string SourceCountry, string DestinationCountry, string Currency, string RailType, string Status, Dictionary<string, object>? FeeConfig, DateTime CreatedAt, Dictionary<string, object>? Metadata);
public record RouteResult(bool Success, string CorridorId, string Rail, decimal EstimatedFee, string EstimatedTime, string? Error);
public record RouteRequest(string SourceCountry, string DestinationCountry, string Currency, decimal Amount, string? PreferredRail);
public record FeeResult(bool Success, string CorridorId, decimal Fee, string Currency, string FeeType, string? Error);
public record SlaResult(bool Success, string CorridorId, string SettlementTime, decimal Uptime, int FailureRate, string? Error);
public record CorridorHealthResult(bool Success, string CorridorId, string HealthStatus, decimal Latency, int PendingTransactions, string? Error);
