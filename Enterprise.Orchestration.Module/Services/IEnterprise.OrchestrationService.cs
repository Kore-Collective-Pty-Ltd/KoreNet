namespace Enterprise.Orchestration.Module.Services;

public interface IEnterpriseOrchestrationService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Workflow Management
    Task<Workflow> CreateWorkflowAsync(CreateWorkflowRequest request);
    Task<Workflow> GetWorkflowAsync(string workflowId);
    Task<IEnumerable<Workflow>> ListWorkflowsAsync(WorkflowQuery query);
    Task<bool> UpdateWorkflowAsync(string workflowId, WorkflowUpdate update);
    Task<bool> DeleteWorkflowAsync(string workflowId);
    Task<bool> EnableWorkflowAsync(string workflowId);
    Task<bool> DisableWorkflowAsync(string workflowId);
    
    // Workflow Execution
    Task<WorkflowInstance> StartWorkflowAsync(StartWorkflowRequest request);
    Task<WorkflowInstance> GetWorkflowInstanceAsync(string instanceId);
    Task<IEnumerable<WorkflowInstance>> GetWorkflowInstancesAsync(WorkflowInstanceQuery query);
    Task<bool> PauseWorkflowInstanceAsync(string instanceId);
    Task<bool> ResumeWorkflowInstanceAsync(string instanceId);
    Task<bool> CancelWorkflowInstanceAsync(string instanceId, string reason);
    Task<bool> RetryWorkflowInstanceAsync(string instanceId);
    
    // Step Management
    Task<WorkflowStep> GetStepAsync(string instanceId, string stepId);
    Task<IEnumerable<WorkflowStep>> GetStepsAsync(string instanceId);
    Task<bool> RetryStepAsync(string instanceId, string stepId);
    Task<bool> SkipStepAsync(string instanceId, string stepId, string reason);
    Task<StepOutput> GetStepOutputAsync(string instanceId, string stepId);
    
    // Task Queue
    Task<OrchestrationTask> EnqueueTaskAsync(EnqueueTaskRequest request);
    Task<OrchestrationTask> GetTaskAsync(string taskId);
    Task<IEnumerable<OrchestrationTask>> GetPendingTasksAsync(TaskQuery query);
    Task<bool> CancelTaskAsync(string taskId, string reason);
    Task<bool> PrioritizeTaskAsync(string taskId, int priority);
    
    // Scheduling
    Task<Schedule> CreateScheduleAsync(CreateScheduleRequest request);
    Task<Schedule> GetScheduleAsync(string scheduleId);
    Task<IEnumerable<Schedule>> ListSchedulesAsync(ScheduleQuery query);
    Task<bool> UpdateScheduleAsync(string scheduleId, ScheduleUpdate update);
    Task<bool> DeleteScheduleAsync(string scheduleId);
    Task<bool> EnableScheduleAsync(string scheduleId);
    Task<bool> DisableScheduleAsync(string scheduleId);
    Task<IEnumerable<ScheduleExecution>> GetScheduleExecutionsAsync(string scheduleId, int limit = 100);
    
    // Event Processing
    Task<bool> PublishEventAsync(PublishEventRequest request);
    Task<bool> SubscribeToEventAsync(EventSubscription subscription);
    Task<bool> UnsubscribeFromEventAsync(string subscriptionId);
    Task<IEnumerable<EventSubscription>> GetEventSubscriptionsAsync(string? eventType = null);
    
    // Monitoring & Analytics
    Task<OrchestrationMetrics> GetMetricsAsync(DateTime from, DateTime to);
    Task<IEnumerable<WorkflowMetrics>> GetWorkflowMetricsAsync(string workflowId, DateTime from, DateTime to);
    Task<IEnumerable<OrchestrationAlert>> GetActiveAlertsAsync();
    Task<bool> AcknowledgeAlertAsync(string alertId);
}

// Workflow Types
public record CreateWorkflowRequest(string Name, string Description, IEnumerable<StepDefinition> Steps, WorkflowConfig? Config = null);
public record Workflow(string WorkflowId, string Name, string Description, IEnumerable<StepDefinition> Steps, WorkflowConfig Config, WorkflowState State, DateTime CreatedAt, DateTime LastModified);
public record WorkflowQuery(WorkflowState? State = null, string? NameContains = null, int Limit = 100);
public record WorkflowUpdate(string? Name = null, string? Description = null, IEnumerable<StepDefinition>? Steps = null, WorkflowConfig? Config = null);
public record WorkflowConfig(int MaxRetries, TimeSpan Timeout, bool ContinueOnError, Dictionary<string, object>? Variables = null);
public record StepDefinition(string StepId, string Name, string Type, Dictionary<string, object> Parameters, IEnumerable<string>? DependsOn = null, StepConfig? Config = null);
public record StepConfig(int MaxRetries, TimeSpan Timeout, bool ContinueOnError);
public enum WorkflowState { Draft, Active, Disabled, Archived }

// Instance Types
public record StartWorkflowRequest(string WorkflowId, Dictionary<string, object>? Input = null, string? CorrelationId = null);
public record WorkflowInstance(string InstanceId, string WorkflowId, string WorkflowName, InstanceState State, Dictionary<string, object>? Input, Dictionary<string, object>? Output, DateTime StartedAt, DateTime? CompletedAt, string? ErrorMessage);
public record WorkflowInstanceQuery(string? WorkflowId = null, InstanceState? State = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public enum InstanceState { Running, Paused, Completed, Failed, Cancelled }

// Step Types
public record WorkflowStep(string StepId, string InstanceId, string Name, string Type, StepState State, DateTime? StartedAt, DateTime? CompletedAt, int RetryCount, string? ErrorMessage);
public record StepOutput(string StepId, Dictionary<string, object>? Data, DateTime Timestamp);
public enum StepState { Pending, Running, Completed, Failed, Skipped }

// Task Types
public record EnqueueTaskRequest(string TaskType, Dictionary<string, object> Payload, int Priority = 0, DateTime? ScheduledFor = null);
public record OrchestrationTask(string TaskId, string TaskType, Dictionary<string, object> Payload, int Priority, TaskState State, DateTime CreatedAt, DateTime? ScheduledFor, DateTime? StartedAt, DateTime? CompletedAt);
public record TaskQuery(string? TaskType = null, TaskState? State = null, int Limit = 100);
public enum TaskState { Pending, Scheduled, Running, Completed, Failed, Cancelled }

// Schedule Types
public record CreateScheduleRequest(string Name, string WorkflowId, string CronExpression, Dictionary<string, object>? Input = null, bool IsEnabled = true);
public record Schedule(string ScheduleId, string Name, string WorkflowId, string CronExpression, Dictionary<string, object>? Input, bool IsEnabled, DateTime? LastRun, DateTime? NextRun, DateTime CreatedAt);
public record ScheduleQuery(string? WorkflowId = null, bool? IsEnabled = null, int Limit = 100);
public record ScheduleUpdate(string? Name = null, string? CronExpression = null, Dictionary<string, object>? Input = null);
public record ScheduleExecution(string ExecutionId, string ScheduleId, string InstanceId, DateTime ScheduledTime, DateTime? ActualTime, bool Success, string? ErrorMessage);

// Event Types
public record PublishEventRequest(string EventType, Dictionary<string, object> Payload, string? CorrelationId = null);
public record EventSubscription(string SubscriptionId, string EventType, string WorkflowId, string? Filter, bool IsEnabled, DateTime CreatedAt);

// Monitoring Types
public record OrchestrationMetrics(int TotalWorkflows, int ActiveInstances, int CompletedInstances, int FailedInstances, decimal AverageExecutionTime, DateTime From, DateTime To);
public record WorkflowMetrics(string WorkflowId, int Executions, int Successes, int Failures, decimal AverageExecutionTime, decimal SuccessRate, DateTime From, DateTime To);
public record OrchestrationAlert(string AlertId, string Type, string Message, AlertSeverity Severity, DateTime CreatedAt, bool IsAcknowledged);
public enum AlertSeverity { Info, Warning, Error, Critical }

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveWorkflows, int RunningInstances);
