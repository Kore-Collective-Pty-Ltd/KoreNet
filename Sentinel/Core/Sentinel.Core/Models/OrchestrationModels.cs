using System;
using System.Collections.Generic;

namespace Sentinel.Core.Models;

public class WorkflowDefinition
{
    public string WorkflowId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public List<WorkflowStep> Steps { get; set; } = new();
}

public class WorkflowStep
{
    public string StepId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
}

public class WorkflowExecutionRequest
{
    public string WorkflowId { get; set; } = string.Empty;
    public Dictionary<string, object> Parameters { get; set; } = new();
}

public class WorkflowExecutionResult
{
    public string ExecutionId { get; set; } = string.Empty;
    public string WorkflowId { get; set; } = string.Empty;
    public WorkflowExecutionState State { get; set; }
    public List<StepResult> StepResults { get; set; } = new();
}

public class StepResult
{
    public string StepId { get; set; } = string.Empty;
    public bool Success { get; set; }
}

public enum WorkflowExecutionState
{
    Pending,
    Running,
    Completed,
    Failed,
    Compensating
}

public class ParallelWorkflowRequest
{
    public List<string> WorkflowIds { get; set; } = new();
}

public class ParallelExecutionResult
{
    public Dictionary<string, WorkflowExecutionResult> Results { get; set; } = new();
}

public class DistributedTransaction
{
    public string TransactionId { get; set; } = string.Empty;
    public List<TransactionParticipant> Participants { get; set; } = new();
}

public class TransactionParticipant
{
    public string ParticipantId { get; set; } = string.Empty;
}

public class CompensationAction
{
    public string ActionId { get; set; } = string.Empty;
    public string TargetStep { get; set; } = string.Empty;
}

public class CompensationResult
{
    public bool Success { get; set; }
    public string CompensationId { get; set; } = string.Empty;
}

public class ExecutionMetrics
{
    public TimeSpan Duration { get; set; }
    public int StepCount { get; set; }
}

public class ExecutionTimeline
{
    public List<TimelineEvent> Events { get; set; } = new();
}

public class TimelineEvent
{
    public DateTime Timestamp { get; set; }
    public string EventType { get; set; } = string.Empty;
}
