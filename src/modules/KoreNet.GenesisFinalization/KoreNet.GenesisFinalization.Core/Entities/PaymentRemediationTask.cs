using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GenesisFinalization.Core.Entities;

/// <summary>
/// Payment remediation task generated during Genesis.
/// Persisted in genesis_remediation schema.
/// </summary>
public sealed class PaymentRemediationTask : BaseEntity
{
    public Guid RunId { get; private set; }
    public PaymentAnomalyType AnomalyType { get; private set; }
    public RemediationTaskStatus Status { get; private set; }
    public string Description { get; private set; } = string.Empty;
    public string? AffectedEntityRef { get; private set; }
    public string? RecommendedAction { get; private set; }
    public DateTime? ResolvedAt { get; private set; }
    public string? ResolutionNotes { get; private set; }
    public string? DetailJson { get; private set; }

    private PaymentRemediationTask() { }

    public static PaymentRemediationTask Create(
        Guid tenantId,
        Guid runId,
        PaymentAnomalyType anomalyType,
        string description,
        string? affectedEntityRef,
        string? recommendedAction,
        string? detailJson = null,
        string actor = "genesis-engine")
    {
        var task = new PaymentRemediationTask
        {
            RunId = runId,
            AnomalyType = anomalyType,
            Status = RemediationTaskStatus.Detected,
            Description = description,
            AffectedEntityRef = affectedEntityRef,
            RecommendedAction = recommendedAction,
            DetailJson = detailJson
        };
        task.SetTenant(tenantId);
        task.SetAudit(actor);
        return task;
    }

    public void Queue(string actor = "genesis-engine")
    {
        Status = RemediationTaskStatus.Queued;
        SetAudit(actor);
    }

    public void Resolve(string notes, string actor = "genesis-engine")
    {
        Status = RemediationTaskStatus.Resolved;
        ResolvedAt = DateTime.UtcNow;
        ResolutionNotes = notes;
        SetAudit(actor);
    }

    public void Escalate(string actor = "genesis-engine")
    {
        Status = RemediationTaskStatus.Escalated;
        SetAudit(actor);
    }
}
