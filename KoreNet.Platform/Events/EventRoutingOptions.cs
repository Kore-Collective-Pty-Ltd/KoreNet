using KoreNet.Platform.Contracts;

namespace KoreNet.Platform.Events;

/// <summary>
/// Maps platform domain events onto bus topics. Defaults follow the KoreNet error-routing
/// doctrine (governance/compliance and infrastructure failures route to their dedicated
/// topics); everything else routes to platform observability topics. Fully overridable from
/// configuration — no topic is hardcoded at a call site.
/// </summary>
public sealed class EventRoutingOptions
{
    /// <summary>Explicit topic per event type name (e.g. <c>ToolExecuted</c> → <c>korenet-platform-tool-exec</c>).</summary>
    public IDictionary<string, string> TopicByEventType { get; } =
        new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            [nameof(ToolRegistered)] = "korenet-platform-toolhub",
            [nameof(ToolUpdated)] = "korenet-platform-toolhub",
            [nameof(ToolRemoved)] = "korenet-platform-toolhub",
            [nameof(ToolExecuted)] = "korenet-platform-tool-exec",
            [nameof(ToolExecutionFailed)] = "korenet-infrastructure-errors",
            [nameof(WorkflowStarted)] = "korenet-platform-workflow",
            [nameof(WorkflowCompleted)] = "korenet-platform-workflow",
            [nameof(ApprovalRequested)] = "korenet-platform-approvals",
            [nameof(ApprovalCompleted)] = "korenet-platform-approvals",
            [nameof(ApprovalRejected)] = "korenet-platform-approvals",
            [nameof(AgentInvoked)] = "korenet-platform-agents",
            [nameof(AgentCompleted)] = "korenet-platform-agents",
            [nameof(PolicyViolation)] = "korenet-compliance-errors",
        };

    /// <summary>Fallback topic for any event type not explicitly mapped.</summary>
    public string DefaultTopic { get; set; } = "korenet-platform-events";

    /// <summary>
    /// When true (default) a transport failure is logged at Error and swallowed so a bus
    /// outage cannot take down tool execution — the failure remains observable via logs but is
    /// not silently dropped. Set false to make publishing failures propagate to the caller.
    /// </summary>
    public bool ContinueOnTransportError { get; set; } = true;

    /// <summary>Resolves the topic for an event type.</summary>
    public string ResolveTopic(string eventType) =>
        TopicByEventType.TryGetValue(eventType, out var topic) ? topic : DefaultTopic;
}
