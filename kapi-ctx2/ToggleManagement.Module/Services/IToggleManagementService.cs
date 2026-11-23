namespace ToggleManagement.Module.Services;

public interface IToggleManagementService
{
    Task<ToggleResult> CreateToggleAsync(CreateToggleRequest request, CancellationToken ct = default);
    Task<ToggleResult> UpdateToggleAsync(string toggleId, UpdateToggleRequest request, CancellationToken ct = default);
    Task<ToggleResult> EnableToggleAsync(string toggleId, string environment, string lickSignature, CancellationToken ct = default);
    Task<ToggleResult> DisableToggleAsync(string toggleId, string environment, string lickSignature, CancellationToken ct = default);
    Task<ToggleEntity?> GetToggleAsync(string toggleId, CancellationToken ct = default);
    Task<List<ToggleEntity>> QueryTogglesAsync(ToggleQuery query, CancellationToken ct = default);
    Task<ToggleEvaluationResult> EvaluateToggleAsync(string toggleId, EvaluationContext context, CancellationToken ct = default);
    Task<RolloutResult> ConfigureRolloutAsync(string toggleId, RolloutConfig config, CancellationToken ct = default);
    Task<KillSwitchResult> ActivateKillSwitchAsync(string toggleId, string reason, string lickSignature, CancellationToken ct = default);
    Task<AuditResult> GetToggleAuditAsync(string toggleId, CancellationToken ct = default);
    Task<ToggleSyncResult> SyncTogglesAsync(string sourceEnv, string targetEnv, string lickSignature, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record CreateToggleRequest(string Name, string Type, string Description, string Environment, Dictionary<string, object>? Config = null, Dictionary<string, object>? TargetingRules = null, string? LickSignature = null);
public record UpdateToggleRequest(string? Name = null, string? Description = null, Dictionary<string, object>? Config = null, Dictionary<string, object>? TargetingRules = null);
public record ToggleResult(bool Success, string ToggleId, string Status, string? LickSignature, DateTime Timestamp, string? ErrorMessage);
public record ToggleEntity(string ToggleId, string Name, string Type, string Description, string Environment, string Status, Dictionary<string, object>? Config, DateTime CreatedAt, Dictionary<string, object>? TargetingRules);
public record ToggleQuery(string? Environment = null, string? Type = null, string? Status = null, int Limit = 100);
public record EvaluationContext(string? UserId = null, string? Environment = null, string? Region = null, Dictionary<string, object>? Attributes = null);
public record ToggleEvaluationResult(bool Success, string ToggleId, bool Enabled, string Variant, string? ErrorMessage);
public record RolloutConfig(double Percentage, string Strategy, List<string>? TargetGroups = null, DateTime? StartDate = null, DateTime? EndDate = null);
public record RolloutResult(bool Success, string ToggleId, double Percentage, string Strategy, DateTime Timestamp, string? ErrorMessage);
public record KillSwitchResult(bool Success, string ToggleId, string Status, DateTime Timestamp, string? ErrorMessage);
public record AuditResult(bool Success, string ToggleId, List<Dictionary<string, object>> Entries, string? ErrorMessage);
public record ToggleSyncResult(bool Success, string SourceEnv, string TargetEnv, int SyncedCount, DateTime Timestamp, string? ErrorMessage);

public record CreateToggleRequestDto(string FlagKey, string Name, string Description, bool DefaultValue, string Environment, IReadOnlyList<string>? Tags, string CreatedBy, string CorrelationId);
public record CreateToggleResultDto(bool Success, string FlagKey, string Environment, DateTime CreatedAt, string? ErrorMessage);
public record UpdateToggleRequestDto(string FlagKey, string Environment, bool? IsEnabled, string? Description, string OperatorId, string CorrelationId);
public record UpdateToggleResultDto(bool Success, string FlagKey, bool NewValue, DateTime UpdatedAt, string? ErrorMessage);
public record DeleteToggleResultDto(bool Success, string FlagKey, DateTime DeletedAt, string? ErrorMessage);
public record ToggleDto(string FlagKey, string Name, string Description, bool IsEnabled, string Environment, decimal? RolloutPercentage, string? TargetingRule, bool KillSwitchActive, IReadOnlyList<string> Tags, DateTime CreatedAt, DateTime UpdatedAt);
public record EvaluateToggleRequestDto(string FlagKey, string Environment, string? UserId, string? SegmentId, IDictionary<string, string>? Context, string CorrelationId);
public record EvaluateToggleResultDto(bool Success, string FlagKey, bool Value, string EvaluationReason, string? Variant);
public record SetTargetingRequestDto(string FlagKey, string Environment, string TargetingRule, IReadOnlyList<TargetSegmentDto> Segments, string OperatorId, string CorrelationId);
public record TargetSegmentDto(string SegmentId, string Name, string Rule, bool TargetValue);
public record SetTargetingResultDto(bool Success, string FlagKey, DateTime UpdatedAt, string? ErrorMessage);
public record RolloutRequestDto(string FlagKey, string Environment, decimal RolloutPercentage, string? HashKey, string OperatorId, string CorrelationId);
public record RolloutResultDto(bool Success, string FlagKey, decimal PreviousPercentage, decimal NewPercentage, DateTime UpdatedAt, string? ErrorMessage);
public record KillSwitchResultDto(bool Success, string FlagKey, bool KillSwitchActive, DateTime ChangedAt, string? ErrorMessage);
public record AbTestRequestDto(string FlagKey, string Environment, IReadOnlyList<VariantDto> Variants, decimal ControlPercentage, DateTime EndDate, string Hypothesis, string OperatorId, string CorrelationId);
public record VariantDto(string Name, decimal TrafficPercentage, bool FlagValue);
public record AbTestResultDto(bool Success, string TestId, string FlagKey, DateTime StartDate, DateTime EndDate, string? ErrorMessage);
public record AbTestMetricsDto(string TestId, string FlagKey, IReadOnlyList<VariantMetricsDto> VariantMetrics, string? WinningVariant, decimal StatisticalSignificance, DateTime From, DateTime To);
public record VariantMetricsDto(string VariantName, int ExposureCount, decimal ConversionRate, decimal AverageMetricValue);
public record ToggleAuditDto(string FlagKey, string Environment, IReadOnlyList<ToggleAuditEntryDto> Entries);
public record ToggleAuditEntryDto(string Action, string OperatorId, DateTime Timestamp, IDictionary<string, string>? Changes);
public record BulkEvaluateRequestDto(IReadOnlyList<string> FlagKeys, string Environment, string? UserId, IDictionary<string, string>? Context, string CorrelationId);
public record BulkEvaluateResultDto(bool Success, IDictionary<string, bool> Results, int EvaluatedCount);
