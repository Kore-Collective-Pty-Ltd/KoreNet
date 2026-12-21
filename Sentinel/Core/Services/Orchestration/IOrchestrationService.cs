using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Sentinel.Core.Services.Orchestration;

public interface IOrchestrationService
{
    Task<WorkflowExecutionResult> ExecuteWorkflowAsync(WorkflowDefinition workflow, CancellationToken cancellationToken = default);
    Task<WorkflowExecutionResult> ExecuteParallelWorkflowAsync(IEnumerable<WorkflowDefinition> workflows, CancellationToken cancellationToken = default);
    Task<DistributedTransactionResult> ExecuteDistributedTransactionAsync(DistributedTransactionDefinition transaction, CancellationToken cancellationToken = default);
    Task<CompensationResult> CompensateFailedWorkflowAsync(string workflowExecutionId, CancellationToken cancellationToken = default);
    Task<WorkflowStatus> GetWorkflowStatusAsync(string workflowExecutionId, CancellationToken cancellationToken = default);
    Task<IEnumerable<WorkflowExecutionResult>> GetWorkflowHistoryAsync(string workflowDefinitionId, int limit = 100, CancellationToken cancellationToken = default);
}

public class WorkflowDefinition
{
    public string WorkflowId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public List<WorkflowStep> Steps { get; set; } = new();
    public Dictionary<string, object> Parameters { get; set; } = new();
    public int MaxRetries { get; set; } = 3;
    public TimeSpan Timeout { get; set; } = TimeSpan.FromMinutes(30);
    public bool EnableCompensation { get; set; } = true;
}

public class WorkflowStep
{
    public string StepId { get; set; } = string.Empty;
    public string ServiceName { get; set; } = string.Empty;
    public string MethodName { get; set; } = string.Empty;
    public Dictionary<string, object> Parameters { get; set; } = new();
    public List<string> DependsOn { get; set; } = new();
    public string? CompensationMethod { get; set; }
    public TimeSpan StepTimeout { get; set; } = TimeSpan.FromMinutes(5);
}

public class WorkflowExecutionResult
{
    public string ExecutionId { get; set; } = string.Empty;
    public string WorkflowId { get; set; } = string.Empty;
    public WorkflowStatus Status { get; set; }
    public DateTime StartedAt { get; set; }
    public DateTime? CompletedAt { get; set; }
    public List<StepExecutionResult> StepResults { get; set; } = new();
    public Dictionary<string, object> Outputs { get; set; } = new();
    public string? ErrorMessage { get; set; }
}

public class StepExecutionResult
{
    public string StepId { get; set; } = string.Empty;
    public string ServiceName { get; set; } = string.Empty;
    public string MethodName { get; set; } = string.Empty;
    public StepStatus Status { get; set; }
    public DateTime StartedAt { get; set; }
    public DateTime? CompletedAt { get; set; }
    public object? Result { get; set; }
    public string? ErrorMessage { get; set; }
    public int RetryCount { get; set; }
}

public class DistributedTransactionDefinition
{
    public string TransactionId { get; set; } = string.Empty;
    public List<TransactionParticipant> Participants { get; set; } = new();
    public TimeSpan TransactionTimeout { get; set; } = TimeSpan.FromMinutes(10);
    public IsolationLevel IsolationLevel { get; set; } = IsolationLevel.ReadCommitted;
}

public class TransactionParticipant
{
    public string ParticipantId { get; set; } = string.Empty;
    public string ServiceName { get; set; } = string.Empty;
    public string CommitMethod { get; set; } = string.Empty;
    public string RollbackMethod { get; set; } = string.Empty;
    public Dictionary<string, object> Parameters { get; set; } = new();
}

public class DistributedTransactionResult
{
    public string TransactionId { get; set; } = string.Empty;
    public TransactionStatus Status { get; set; }
    public DateTime StartedAt { get; set; }
    public DateTime? CompletedAt { get; set; }
    public List<ParticipantResult> ParticipantResults { get; set; } = new();
}

public class ParticipantResult
{
    public string ParticipantId { get; set; } = string.Empty;
    public string ServiceName { get; set; } = string.Empty;
    public ParticipantStatus Status { get; set; }
    public object? CommitResult { get; set; }
    public string? ErrorMessage { get; set; }
}

public class CompensationResult
{
    public string WorkflowExecutionId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public List<CompensationStepResult> CompensationSteps { get; set; } = new();
}

public class CompensationStepResult
{
    public string StepId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string? ErrorMessage { get; set; }
}

public enum WorkflowStatus
{
    Pending,
    Running,
    Completed,
    Failed,
    Compensating,
    Compensated,
    Cancelled
}

public enum StepStatus
{
    Pending,
    Running,
    Completed,
    Failed,
    Skipped,
    Compensated
}

public enum TransactionStatus
{
    Preparing,
    Prepared,
    Committing,
    Committed,
    RollingBack,
    RolledBack,
    Failed
}

public enum ParticipantStatus
{
    Pending,
    Prepared,
    Committed,
    RolledBack,
    Failed
}

public enum IsolationLevel
{
    ReadUncommitted,
    ReadCommitted,
    RepeatableRead,
    Serializable
}
