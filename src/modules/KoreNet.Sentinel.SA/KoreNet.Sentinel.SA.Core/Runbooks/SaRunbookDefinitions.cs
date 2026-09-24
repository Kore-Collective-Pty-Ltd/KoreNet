namespace KoreNet.Sentinel.SA.Core.Runbooks;

public static class SaRunbookDefinitions
{
    public static readonly IReadOnlyList<RunbookDefinition> All = new List<RunbookDefinition>
    {
        new()
        {
            Id = "RB-SA-001",
            Name = "Run Single Transaction Remediation",
            TriggerId = "KRPT.SA.REMEDIATION.RUN_TRANSACTION",
            RequiresApproval = false,
            RbacRoles = new[] { "sa-ops", "sa-admin" },
            Description = "Execute deterministic remediation pipeline for a single SA transaction."
        },
        new()
        {
            Id = "RB-SA-002",
            Name = "Run Full SA Sweep",
            TriggerId = "KRPT.SA.REMEDIATION.RUN_SWEEP",
            RequiresApproval = false,
            RbacRoles = new[] { "sa-admin" },
            Description = "Execute full historical sweep across all SA payments."
        },
        new()
        {
            Id = "RB-SA-003",
            Name = "Open Case",
            TriggerId = "KRPT.SA.CASE.OPEN",
            RequiresApproval = false,
            RbacRoles = new[] { "sa-ops", "sa-admin" },
            Description = "Open a new case for a blocker or escalation."
        },
        new()
        {
            Id = "RB-SA-004",
            Name = "Escalate Bank Posting",
            TriggerId = "KRPT.SA.CASE.ESCALATE_BANK_POSTING",
            RequiresApproval = true,
            ApprovalPolicyKey = "sa.escalation.bank-posting",
            RbacRoles = new[] { "sa-admin", "treasury" },
            Description = "Escalate a posting delay case to the bank. Requires approval."
        },
        new()
        {
            Id = "RB-SA-005",
            Name = "Classify Compliance Hold",
            TriggerId = "KRPT.SA.HOLD.CLASSIFY_COMPLIANCE",
            RequiresApproval = true,
            ApprovalPolicyKey = "sa.compliance.classify-hold",
            RbacRoles = new[] { "sa-admin", "compliance" },
            Description = "Classify or reclassify a compliance hold. Requires approval if it changes enforcement outcome."
        },
        new()
        {
            Id = "RB-SA-006",
            Name = "Refresh Internal Channel Cache",
            TriggerId = "KRPT.SA.CHANNEL.REFRESH_INTERNAL",
            RequiresApproval = true,
            ApprovalPolicyKey = "sa.channel.refresh-internal",
            RbacRoles = new[] { "sa-admin" },
            Description = "Refresh internal channel cache (safe, internal-only operation). Requires approval."
        }
    };
}

public sealed record RunbookDefinition
{
    public string Id { get; init; } = string.Empty;
    public string Name { get; init; } = string.Empty;
    public string TriggerId { get; init; } = string.Empty;
    public bool RequiresApproval { get; init; }
    public string? ApprovalPolicyKey { get; init; }
    public string[] RbacRoles { get; init; } = Array.Empty<string>();
    public string Description { get; init; } = string.Empty;
}
