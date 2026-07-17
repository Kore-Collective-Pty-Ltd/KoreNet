namespace KoreOrch.Module.Services;

public interface IOrchestrationService
{
    Task<WorkflowInstance> StartWorkflowAsync(WorkflowStartRequest request);
    Task<WorkflowInstance> GetWorkflowStatusAsync(string workflowId);
    Task<bool> CancelWorkflowAsync(string workflowId, string reason);
    Task<bool> RetryWorkflowStepAsync(string workflowId, string stepId);
    Task<IEnumerable<WorkflowDefinition>> GetWorkflowDefinitionsAsync();
    Task<bool> CreateWorkflowDefinitionAsync(WorkflowDefinition definition);
    Task<bool> UpdateWorkflowDefinitionAsync(WorkflowDefinition definition);
    Task<IEnumerable<WorkflowInstance>> GetActiveWorkflowsAsync();
    Task<WorkflowHistory> GetWorkflowHistoryAsync(string workflowId);
    Task<bool> PauseWorkflowAsync(string workflowId);
    Task<bool> ResumeWorkflowAsync(string workflowId);
    Task<OrchestrationMetrics> GetOrchestrationMetricsAsync(DateTime from, DateTime to);
    Task<IEnumerable<ScheduledWorkflow>> GetScheduledWorkflowsAsync();
    Task<bool> ScheduleWorkflowAsync(ScheduledWorkflowRequest request);
    Task<bool> CancelScheduledWorkflowAsync(string scheduleId);
}

public record WorkflowStartRequest(
    string WorkflowType, string InitiatorId,
    Dictionary<string, object> Parameters, int? Priority,
    string? CorrelationId);

public record WorkflowInstance(
    string WorkflowId, string WorkflowType, string Status,
    DateTime StartedAt, DateTime? CompletedAt,
    string InitiatorId, string CurrentStep,
    IEnumerable<WorkflowStep> Steps, Dictionary<string, object> Context,
    string? ErrorMessage);

public record WorkflowStep(
    string StepId, string Name, string Status,
    DateTime? StartedAt, DateTime? CompletedAt,
    string? ErrorMessage, Dictionary<string, object>? Output);

public record WorkflowDefinition(
    string DefinitionId, string Name, string Description,
    string Version, IEnumerable<StepDefinition> Steps,
    Dictionary<string, string> InputSchema, bool IsEnabled);

public record StepDefinition(
    string StepId, string Name, string Type,
    Dictionary<string, object> Configuration,
    string[] DependsOn, int TimeoutSeconds, int RetryCount);

public record WorkflowHistory(
    string WorkflowId, IEnumerable<WorkflowHistoryEntry> Entries);

public record WorkflowHistoryEntry(
    DateTime Timestamp, string Event, string StepId,
    string Description, Dictionary<string, object>? Data);

public record OrchestrationMetrics(
    DateTime FromDate, DateTime ToDate,
    int TotalWorkflows, int CompletedWorkflows,
    int FailedWorkflows, int ActiveWorkflows,
    double AverageDurationSeconds, Dictionary<string, int> WorkflowsByType,
    Dictionary<string, double> AverageDurationByType);

public record ScheduledWorkflow(
    string ScheduleId, string WorkflowType, string CronExpression,
    DateTime? NextRun, DateTime? LastRun, bool IsEnabled,
    Dictionary<string, object> Parameters);

public record ScheduledWorkflowRequest(
    string WorkflowType, string CronExpression,
    Dictionary<string, object> Parameters, bool IsEnabled);
