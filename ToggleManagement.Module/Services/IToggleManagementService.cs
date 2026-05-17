namespace ToggleManagement.Module.Services;

public interface IToggleManagementService
{
    Task<CreateToggleResultDto> CreateToggleAsync(CreateToggleRequestDto request, CancellationToken ct = default);
    Task<UpdateToggleResultDto> UpdateToggleAsync(UpdateToggleRequestDto request, CancellationToken ct = default);
    Task<DeleteToggleResultDto> DeleteToggleAsync(string flagKey, string environment, string operatorId, string correlationId, CancellationToken ct = default);
    Task<ToggleDto> GetToggleAsync(string flagKey, string environment, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<ToggleDto>> ListTogglesAsync(string? environment = null, string? tag = null, string? correlationId = null, CancellationToken ct = default);
    Task<EvaluateToggleResultDto> EvaluateToggleAsync(EvaluateToggleRequestDto request, CancellationToken ct = default);
    Task<SetTargetingResultDto> SetTargetingRuleAsync(SetTargetingRequestDto request, CancellationToken ct = default);
    Task<RolloutResultDto> SetGradualRolloutAsync(RolloutRequestDto request, CancellationToken ct = default);
    Task<KillSwitchResultDto> TriggerKillSwitchAsync(string flagKey, string environment, string reason, string operatorId, string correlationId, CancellationToken ct = default);
    Task<KillSwitchResultDto> DisableKillSwitchAsync(string flagKey, string environment, string operatorId, string correlationId, CancellationToken ct = default);
    Task<AbTestResultDto> CreateAbTestAsync(AbTestRequestDto request, CancellationToken ct = default);
    Task<AbTestMetricsDto> GetAbTestMetricsAsync(string testId, string correlationId, CancellationToken ct = default);
    Task<ToggleAuditDto> GetToggleAuditAsync(string flagKey, string environment, DateTime from, DateTime to, string correlationId, CancellationToken ct = default);
    Task<BulkEvaluateResultDto> BulkEvaluateAsync(BulkEvaluateRequestDto request, CancellationToken ct = default);
}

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
