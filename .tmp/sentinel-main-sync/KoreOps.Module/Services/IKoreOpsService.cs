namespace KoreOps.Module.Services;

public interface IKoreOpsService
{
    Task<DeploymentResultDto> TriggerDeploymentAsync(DeploymentRequestDto request, CancellationToken ct = default);
    Task<RollbackResultDto> TriggerRollbackAsync(RollbackRequestDto request, CancellationToken ct = default);
    Task<CircuitBreakerStateDto> GetCircuitBreakerStateAsync(string serviceId, string correlationId, CancellationToken ct = default);
    Task<CircuitBreakerResultDto> TripCircuitBreakerAsync(string serviceId, string reason, string correlationId, CancellationToken ct = default);
    Task<CircuitBreakerResultDto> ResetCircuitBreakerAsync(string serviceId, string correlationId, CancellationToken ct = default);
    Task<FeatureFlagDto> GetFeatureFlagAsync(string flagKey, string correlationId, CancellationToken ct = default);
    Task<FeatureFlagResultDto> SetFeatureFlagAsync(SetFeatureFlagRequestDto request, CancellationToken ct = default);
    Task<IReadOnlyList<FeatureFlagDto>> ListFeatureFlagsAsync(string? environment = null, string? correlationId = null, CancellationToken ct = default);
    Task<AggregatedHealthDto> GetAggregatedHealthAsync(string? namespaceFilter, string correlationId, CancellationToken ct = default);
    Task<ServiceHealthDto> GetServiceHealthAsync(string serviceId, string correlationId, CancellationToken ct = default);
    Task<RunbookExecutionResultDto> ExecuteRunbookAsync(RunbookExecutionRequestDto request, CancellationToken ct = default);
    Task<IReadOnlyList<RunbookDto>> ListRunbooksAsync(string? category = null, string? correlationId = null, CancellationToken ct = default);
    Task<ScalingResultDto> ScaleServiceAsync(ScalingRequestDto request, CancellationToken ct = default);
    Task<MaintenanceModeResultDto> SetMaintenanceModeAsync(MaintenanceModeRequestDto request, CancellationToken ct = default);
    Task<OpsMetricsDto> GetOpsMetricsAsync(string correlationId, CancellationToken ct = default);
}

public record DeploymentRequestDto(string ServiceName, string ImageTag, string Namespace, IDictionary<string, string>? EnvOverrides, string CorrelationId, string OperatorId);
public record DeploymentResultDto(bool Success, string DeploymentId, string ServiceName, string ImageTag, string Status, DateTime StartedAt, string? ErrorMessage);
public record RollbackRequestDto(string ServiceName, string? TargetRevision, string Namespace, string Reason, string CorrelationId, string OperatorId);
public record RollbackResultDto(bool Success, string ServiceName, string PreviousRevision, string RolledBackTo, DateTime RolledBackAt, string? ErrorMessage);
public record CircuitBreakerStateDto(string ServiceId, string State, int FailureCount, int SuccessThreshold, DateTime StateChangedAt, string? LastFailureReason);
public record CircuitBreakerResultDto(bool Success, string ServiceId, string NewState, DateTime ChangedAt, string? ErrorMessage);
public record FeatureFlagDto(string Key, bool IsEnabled, string? TargetingRule, decimal? RolloutPercentage, string Environment, DateTime UpdatedAt);
public record SetFeatureFlagRequestDto(string Key, bool IsEnabled, string? TargetingRule, decimal? RolloutPercentage, string Environment, string CorrelationId, string OperatorId);
public record FeatureFlagResultDto(bool Success, string Key, bool IsEnabled, DateTime UpdatedAt, string? ErrorMessage);
public record AggregatedHealthDto(string OverallStatus, int TotalServices, int HealthyServices, int DegradedServices, int UnhealthyServices, IReadOnlyList<ServiceHealthDto> Services, DateTime CheckedAt);
public record ServiceHealthDto(string ServiceId, string Status, decimal UptimePct, int FailingChecks, int TotalChecks, DateTime LastChecked, string? Message);
public record RunbookExecutionRequestDto(string RunbookId, IDictionary<string, string> Parameters, string ConfirmationPhrase, string CorrelationId, string OperatorId);
public record RunbookExecutionResultDto(bool Success, string RunbookId, string ExecutionId, string Status, DateTime StartedAt, DateTime? CompletedAt, string? Output, string? ErrorMessage);
public record RunbookDto(string RunbookId, string Name, string Category, string Description, IReadOnlyList<string> RequiredParameters, bool RequiresConfirmation, string? ConfirmationTemplate);
public record ScalingRequestDto(string ServiceName, string Namespace, int TargetReplicas, string Reason, string CorrelationId, string OperatorId);
public record ScalingResultDto(bool Success, string ServiceName, int PreviousReplicas, int TargetReplicas, DateTime ScaledAt, string? ErrorMessage);
public record MaintenanceModeRequestDto(string ServiceName, bool Enable, DateTime? ScheduledEnd, string Reason, string CorrelationId, string OperatorId);
public record MaintenanceModeResultDto(bool Success, string ServiceName, bool MaintenanceEnabled, DateTime? ScheduledEnd, string? ErrorMessage);
public record OpsMetricsDto(int TotalDeployments, int SuccessfulDeployments, int FailedRollbacks, int ActiveCircuitBreakers, int EnabledFeatureFlags, decimal MttrMinutes, DateTime From, DateTime To);
