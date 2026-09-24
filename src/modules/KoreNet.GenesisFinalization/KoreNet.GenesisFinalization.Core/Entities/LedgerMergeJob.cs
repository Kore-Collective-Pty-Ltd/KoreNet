using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GenesisFinalization.Core.Entities;

/// <summary>
/// Global ledger merge job record.
/// Persisted in genesis_ledger schema.
/// </summary>
public sealed class LedgerMergeJob : BaseEntity
{
    public Guid RunId { get; private set; }
    public LedgerType LedgerType { get; private set; }
    public LedgerMergeStatus Status { get; private set; }
    public int DuplicatesDetected { get; private set; }
    public int DuplicatesResolved { get; private set; }
    public int HierarchiesMerged { get; private set; }
    public int BalancesReconciled { get; private set; }
    public DateTime StartedAt { get; private set; }
    public DateTime? CompletedAt { get; private set; }
    public string? MergeStrategyJson { get; private set; }
    public string? ResultJson { get; private set; }

    private LedgerMergeJob() { }

    public static LedgerMergeJob Create(
        Guid tenantId,
        Guid runId,
        LedgerType ledgerType,
        string actor = "genesis-engine")
    {
        var job = new LedgerMergeJob
        {
            RunId = runId,
            LedgerType = ledgerType,
            Status = LedgerMergeStatus.Pending,
            StartedAt = DateTime.UtcNow
        };
        job.SetTenant(tenantId);
        job.SetAudit(actor);
        return job;
    }

    public void UpdateStatus(LedgerMergeStatus status, string actor = "genesis-engine")
    {
        Status = status;
        SetAudit(actor);
    }

    public void Complete(
        int duplicatesDetected,
        int duplicatesResolved,
        int hierarchiesMerged,
        int balancesReconciled,
        string? resultJson,
        string actor = "genesis-engine")
    {
        Status = LedgerMergeStatus.Completed;
        DuplicatesDetected = duplicatesDetected;
        DuplicatesResolved = duplicatesResolved;
        HierarchiesMerged = hierarchiesMerged;
        BalancesReconciled = balancesReconciled;
        CompletedAt = DateTime.UtcNow;
        ResultJson = resultJson;
        SetAudit(actor);
    }

    public void Fail(string? resultJson, string actor = "genesis-engine")
    {
        Status = LedgerMergeStatus.Failed;
        CompletedAt = DateTime.UtcNow;
        ResultJson = resultJson;
        SetAudit(actor);
    }

    public void SetMergeStrategy(string strategyJson, string actor = "genesis-engine")
    {
        MergeStrategyJson = strategyJson;
        SetAudit(actor);
    }
}
