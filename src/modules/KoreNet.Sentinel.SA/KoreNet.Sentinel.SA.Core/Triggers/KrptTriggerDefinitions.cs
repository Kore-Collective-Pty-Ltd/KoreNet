namespace KoreNet.Sentinel.SA.Core.Triggers;

public static class KrptTriggerDefinitions
{
    public const string RunTransaction = "KRPT.SA.REMEDIATION.RUN_TRANSACTION";
    public const string RunSweep = "KRPT.SA.REMEDIATION.RUN_SWEEP";
    public const string CaseOpen = "KRPT.SA.CASE.OPEN";
    public const string CaseEscalateBankPosting = "KRPT.SA.CASE.ESCALATE_BANK_POSTING";
    public const string HoldClassifyCompliance = "KRPT.SA.HOLD.CLASSIFY_COMPLIANCE";
    public const string ChannelRefreshInternal = "KRPT.SA.CHANNEL.REFRESH_INTERNAL";
}

public sealed record KrptTriggerRequest
{
    public string TriggerId { get; init; } = string.Empty;
    public string Actor { get; init; } = string.Empty;
    public string Reason { get; init; } = string.Empty;
    public string CorrelationId { get; init; } = string.Empty;
    public Dictionary<string, string> Parameters { get; init; } = new Dictionary<string, string>();
    public bool RequiresApproval { get; init; }
    public string? ApprovalPolicyKey { get; init; }

    /// Caller's token, forwarded so the downstream endpoint enforces that caller's RBAC rather than a service identity.
    public string? BearerToken { get; init; }
}

public sealed record KrptTriggerResult
{
    public string TriggerId { get; init; } = string.Empty;
    public bool Success { get; init; }
    public string Status { get; init; } = string.Empty;
    public string Details { get; init; } = string.Empty;
    public Dictionary<string, string> OutputLinks { get; init; } = new Dictionary<string, string>();
    public DateTime ExecutedAt { get; init; } = DateTime.UtcNow;
    public string CorrelationId { get; init; } = string.Empty;
}
