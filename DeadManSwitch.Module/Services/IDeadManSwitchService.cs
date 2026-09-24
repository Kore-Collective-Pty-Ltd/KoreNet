namespace DeadManSwitch.Module.Services;

public interface IDeadManSwitchService
{
    Task<RegisterHeartbeatResultDto> RegisterHeartbeatAsync(RegisterHeartbeatRequestDto request, CancellationToken ct = default);
    Task<HeartbeatResultDto> SendHeartbeatAsync(string switchId, string operatorId, string correlationId, CancellationToken ct = default);
    Task<HeartbeatStatusDto> GetHeartbeatStatusAsync(string switchId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<HeartbeatStatusDto>> GetAllSwitchStatusAsync(string correlationId, CancellationToken ct = default);
    Task<ConfigureTriggerResultDto> ConfigureTriggerAsync(ConfigureTriggerRequestDto request, CancellationToken ct = default);
    Task<TriggerActionResultDto> ManuallyTriggerAsync(string switchId, string reason, string operatorId, string correlationId, CancellationToken ct = default);
    Task<DisableSwitchResultDto> DisableSwitchAsync(string switchId, string reason, string operatorId, string correlationId, CancellationToken ct = default);
    Task<EnableSwitchResultDto> EnableSwitchAsync(string switchId, string operatorId, string correlationId, CancellationToken ct = default);
    Task<EmergencyActionResultDto> ExecuteEmergencyActionAsync(EmergencyActionRequestDto request, CancellationToken ct = default);
    Task<SovereignContinuityResultDto> InitiateSovereignContinuityAsync(SovereignContinuityRequestDto request, CancellationToken ct = default);
    Task<AlertEscalationResultDto> EscalateAlertAsync(EscalateAlertRequestDto request, CancellationToken ct = default);
    Task<SwitchAuditDto> GetAuditLogAsync(string switchId, DateTime from, DateTime to, string correlationId, CancellationToken ct = default);
    Task<DeadManSwitchHealthDto> GetSystemHealthAsync(string correlationId, CancellationToken ct = default);
}

public record RegisterHeartbeatRequestDto(string SwitchName, string OwnerService, TimeSpan HeartbeatInterval, TimeSpan MaxMissedHeartbeats, IReadOnlyList<string> EmergencyActions, IReadOnlyList<string> AlertRecipients, string CorrelationId);
public record RegisterHeartbeatResultDto(bool Success, string SwitchId, string SwitchName, DateTime RegisteredAt, DateTime FirstHeartbeatDue, string? ErrorMessage);
public record HeartbeatResultDto(bool Success, string SwitchId, DateTime ReceivedAt, DateTime NextDue, bool OverrideTrigger, string? ErrorMessage);
public record HeartbeatStatusDto(string SwitchId, string SwitchName, string Status, DateTime LastHeartbeat, DateTime NextDue, int MissedCount, bool IsTriggered, bool IsEnabled);
public record ConfigureTriggerRequestDto(string SwitchId, IReadOnlyList<TriggerConditionDto> Conditions, TimeSpan GracePeriod, string OperatorId, string CorrelationId);
public record TriggerConditionDto(string ConditionType, string Parameter, string Operator, string Value);
public record ConfigureTriggerResultDto(bool Success, string SwitchId, int ConditionCount, DateTime UpdatedAt, string? ErrorMessage);
public record TriggerActionResultDto(bool Success, string SwitchId, string TriggerReason, IReadOnlyList<string> ActionsExecuted, DateTime TriggeredAt, string? ErrorMessage);
public record DisableSwitchResultDto(bool Success, string SwitchId, DateTime DisabledAt, string? ErrorMessage);
public record EnableSwitchResultDto(bool Success, string SwitchId, DateTime EnabledAt, DateTime NextHeartbeatDue, string? ErrorMessage);
public record EmergencyActionRequestDto(string SwitchId, string ActionType, IDictionary<string, string> Parameters, string OperatorId, string CorrelationId);
public record EmergencyActionResultDto(bool Success, string SwitchId, string ActionType, string ActionStatus, DateTime ExecutedAt, string? Output, string? ErrorMessage);
public record SovereignContinuityRequestDto(string SwitchId, string ContinuityPlan, string AuthorisationCode, string OperatorId, string CorrelationId);
public record SovereignContinuityResultDto(bool Success, string SwitchId, string ContinuityPlan, IReadOnlyList<string> ActivatedSystems, DateTime ActivatedAt, string? ErrorMessage);
public record EscalateAlertRequestDto(string SwitchId, string AlertLevel, IReadOnlyList<string> Recipients, string Message, string CorrelationId);
public record AlertEscalationResultDto(bool Success, string SwitchId, string AlertId, IReadOnlyList<string> NotifiedRecipients, DateTime EscalatedAt, string? ErrorMessage);
public record SwitchAuditDto(string SwitchId, IReadOnlyList<SwitchAuditEntryDto> Entries);
public record SwitchAuditEntryDto(string EventType, string? ActorId, DateTime Timestamp, IDictionary<string, string>? Details);
public record DeadManSwitchHealthDto(string Status, int TotalSwitches, int ActiveSwitches, int TriggeredSwitches, int DisabledSwitches, int OverdueHeartbeats, DateTime HealthCheckedAt);
