using System.ComponentModel.DataAnnotations;

namespace LAURA.Module.Models;

/// <summary>Workflow definition — a named multi-step automation pipeline.</summary>
public sealed record WorkflowDefinition
{
    [Required] public string WorkflowId { get; init; } = string.Empty;
    [Required] public string WorkflowName { get; init; } = string.Empty;
    [Required] public string Domain { get; init; } = string.Empty;
    [Required] public IReadOnlyList<WorkflowStep> Steps { get; init; } = Array.Empty<WorkflowStep>();
    public string? TriggerCondition { get; init; }
    public bool IsEnabled { get; init; } = true;
}

public sealed record WorkflowStep
{
    [Required] public int StepOrder { get; init; }
    [Required] public string StepId { get; init; } = string.Empty;
    [Required] public string ActionType { get; init; } = string.Empty;
    public string? TargetService { get; init; }
    public string? TargetEndpoint { get; init; }
    public IDictionary<string, string> Parameters { get; init; } = new Dictionary<string, string>();
    public bool ContinueOnError { get; init; } = false;
}

/// <summary>Workflow execution request.</summary>
public sealed record WorkflowExecutionRequest
{
    [Required] public string ExecutionId { get; init; } = string.Empty;
    [Required] public string WorkflowId { get; init; } = string.Empty;
    [Required] public string InitiatorId { get; init; } = string.Empty;
    public IDictionary<string, string> InputData { get; init; } = new Dictionary<string, string>();
}

/// <summary>Workflow execution result.</summary>
public sealed record WorkflowExecutionResult
{
    public string ExecutionId { get; init; } = string.Empty;
    public string WorkflowId { get; init; } = string.Empty;
    public string Status { get; init; } = string.Empty; // PENDING, RUNNING, COMPLETED, FAILED, ABORTED
    public IReadOnlyList<StepResult> StepResults { get; init; } = Array.Empty<StepResult>();
    public string? ErrorMessage { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset StartedAt { get; init; }
    public DateTimeOffset? CompletedAt { get; init; }
}

public sealed record StepResult
{
    public string StepId { get; init; } = string.Empty;
    public int StepOrder { get; init; }
    public string Status { get; init; } = string.Empty;
    public string? Output { get; init; }
    public string? Error { get; init; }
    public DateTimeOffset ExecutedAt { get; init; }
}

/// <summary>Automation rule — triggers workflow on event.</summary>
public sealed record AutomationRule
{
    [Required] public string RuleId { get; init; } = string.Empty;
    [Required] public string EventType { get; init; } = string.Empty;
    [Required] public string WorkflowId { get; init; } = string.Empty;
    public string? Condition { get; init; }
    public bool IsActive { get; init; } = true;
}

/// <summary>Notification event dispatched by L.A.U.R.A.</summary>
public sealed record NotificationEvent
{
    [Required] public string NotificationId { get; init; } = string.Empty;
    [Required] public string RecipientId { get; init; } = string.Empty;
    [Required] public string Channel { get; init; } = string.Empty; // EMAIL, TEAMS, SMS, WEBHOOK, IN_APP
    [Required] public string Subject { get; init; } = string.Empty;
    [Required] public string Body { get; init; } = string.Empty;
    public string Priority { get; init; } = "NORMAL";
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset DispatchedAt { get; init; } = DateTimeOffset.UtcNow;
}
