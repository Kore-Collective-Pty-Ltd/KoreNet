namespace GeneralBenjii.CommandCenter.Module.Services;

/// <summary>
/// General Benjii Command Center Service Interface — Version 7.7.7
/// QU.E.S.T. system module for orchestration, monitoring, and command execution
/// </summary>
public interface IBenjiiCommandCenterService
{
    Task<CommandResult> ExecuteCommandAsync(CommandRequest request, CancellationToken ct = default);
    Task<CommandResult> GetCommandStatusAsync(string commandId, CancellationToken ct = default);
    Task<List<CommandRecord>> GetCommandHistoryAsync(string? module, DateTime? from, DateTime? to, int limit = 100, CancellationToken ct = default);
    Task<SystemStatus> GetSystemStatusAsync(CancellationToken ct = default);
    Task<CommandResult> EmergencyHaltAsync(string authorityId, string reason, string lickSignature, CancellationToken ct = default);
    Task<CommandResult> ResumeOperationsAsync(string authorityId, string lickSignature, CancellationToken ct = default);
    Task<OrchestratorStatus> GetOrchestratorStatusAsync(CancellationToken ct = default);
    Task<CommandResult> TriggerOrchestrationAsync(OrchestrationRequest request, CancellationToken ct = default);
    Task<MonitoringDashboard> GetMonitoringDashboardAsync(CancellationToken ct = default);
    Task<CommandResult> SetAlertThresholdAsync(string metric, decimal threshold, string lickSignature, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record CommandRequest(string CommandType, string TargetModule, Dictionary<string, object> Parameters, string RequestedBy, string LickSignature, string Priority = "Normal");
public record CommandResult(bool Success, string CommandId, string Status, string? TransactionHash, DateTime Timestamp, string? ErrorMessage, Dictionary<string, object>? Results = null);
public record CommandRecord(string CommandId, string CommandType, string TargetModule, string Status, string RequestedBy, DateTime ExecutedAt, TimeSpan Duration, string? ErrorMessage);
public record SystemStatus(string OverallStatus, Dictionary<string, ModuleStatus> Modules, int ActiveCommands, int PendingCommands, DateTime LastUpdated);
public record ModuleStatus(string Name, string Status, string Version, DateTime LastHeartbeat, int ActiveOperations);
public record OrchestratorStatus(string State, int ActiveWorkflows, int PendingWorkflows, int CompletedToday, Dictionary<string, string> WorkflowStates);
public record OrchestrationRequest(string WorkflowType, Dictionary<string, object> Parameters, string RequestedBy, string LickSignature, int Priority = 5);
public record MonitoringDashboard(int TotalModules, int HealthyModules, int UnhealthyModules, Dictionary<string, double> Metrics, List<AlertInfo> ActiveAlerts, DateTime AsOf);
public record AlertInfo(string AlertId, string Severity, string Message, string Module, DateTime TriggeredAt);
