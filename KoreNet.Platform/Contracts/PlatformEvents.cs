namespace KoreNet.Platform.Contracts;

/// <summary>
/// Marker interface implemented by every platform domain event. Enforces the
/// correlation standard on all events published to the event bus.
/// </summary>
public interface IPlatformEvent
{
    /// <summary>Stable event type name (e.g. <c>ToolRegistered</c>).</summary>
    string EventType { get; }

    /// <summary>End-to-end correlation identifier.</summary>
    string CorrelationId { get; }

    /// <summary>Identifier of the action that caused this event.</summary>
    string? CausationId { get; }

    /// <summary>UTC time the event occurred.</summary>
    DateTimeOffset TimestampUtc { get; }

    /// <summary>Tenant the event belongs to (null = platform tenant).</summary>
    string? TenantId { get; }
}

/// <summary>Base record carrying the mandatory correlation fields for all events.</summary>
public abstract record PlatformEvent : IPlatformEvent
{
    /// <inheritdoc />
    public abstract string EventType { get; }

    /// <inheritdoc />
    public string CorrelationId { get; init; } = string.Empty;

    /// <inheritdoc />
    public string? CausationId { get; init; }

    /// <inheritdoc />
    public DateTimeOffset TimestampUtc { get; init; } = DateTimeOffset.UtcNow;

    /// <inheritdoc />
    public string? TenantId { get; init; }
}

public sealed record ToolRegistered : PlatformEvent
{
    public override string EventType => nameof(ToolRegistered);
    public required string Tool { get; init; }
    public required string Version { get; init; }
    public required string Category { get; init; }
}

public sealed record ToolUpdated : PlatformEvent
{
    public override string EventType => nameof(ToolUpdated);
    public required string Tool { get; init; }
    public required string Version { get; init; }
    public required string Change { get; init; }
}

public sealed record ToolRemoved : PlatformEvent
{
    public override string EventType => nameof(ToolRemoved);
    public required string Tool { get; init; }
}

public sealed record ToolExecuted : PlatformEvent
{
    public override string EventType => nameof(ToolExecuted);
    public required string Tool { get; init; }
    public required string Version { get; init; }
    public required double DurationMs { get; init; }
    public required double RiskScore { get; init; }
}

public sealed record ToolExecutionFailed : PlatformEvent
{
    public override string EventType => nameof(ToolExecutionFailed);
    public required string Tool { get; init; }
    public required string Version { get; init; }
    public required string ErrorCode { get; init; }
    public required string ErrorMessage { get; init; }
}

public sealed record WorkflowStarted : PlatformEvent
{
    public override string EventType => nameof(WorkflowStarted);
    public required string OrchestrationId { get; init; }
    public required string PlanName { get; init; }
}

public sealed record WorkflowCompleted : PlatformEvent
{
    public override string EventType => nameof(WorkflowCompleted);
    public required string OrchestrationId { get; init; }
    public required string Status { get; init; }
}

public sealed record ApprovalRequested : PlatformEvent
{
    public override string EventType => nameof(ApprovalRequested);
    public required string ApprovalId { get; init; }
    public required string Tool { get; init; }
    public required string Reason { get; init; }
}

public sealed record ApprovalCompleted : PlatformEvent
{
    public override string EventType => nameof(ApprovalCompleted);
    public required string ApprovalId { get; init; }
    public required string ApprovedBy { get; init; }
}

public sealed record ApprovalRejected : PlatformEvent
{
    public override string EventType => nameof(ApprovalRejected);
    public required string ApprovalId { get; init; }
    public required string RejectedBy { get; init; }
    public required string Reason { get; init; }
}

public sealed record AgentInvoked : PlatformEvent
{
    public override string EventType => nameof(AgentInvoked);
    public required string AgentId { get; init; }
    public required string Capability { get; init; }
}

public sealed record AgentCompleted : PlatformEvent
{
    public override string EventType => nameof(AgentCompleted);
    public required string AgentId { get; init; }
    public required string Status { get; init; }
}

public sealed record PolicyViolation : PlatformEvent
{
    public override string EventType => nameof(PolicyViolation);
    public required string Tool { get; init; }
    public required string Policy { get; init; }
    public required string Detail { get; init; }
}
