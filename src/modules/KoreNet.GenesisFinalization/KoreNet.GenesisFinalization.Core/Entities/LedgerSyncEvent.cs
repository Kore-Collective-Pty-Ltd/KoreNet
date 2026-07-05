using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GenesisFinalization.Core.Entities;

/// <summary>
/// Ledger synchronization event record.
/// Persisted in genesis_ledger schema.
/// </summary>
public sealed class LedgerSyncEvent : BaseEntity
{
    public Guid RunId { get; private set; }
    public LedgerType LedgerType { get; private set; }
    public LedgerSyncStatus Status { get; private set; }
    public string? ChecksumValue { get; private set; }
    public bool CrossNodeParityConfirmed { get; private set; }
    public DateTime StartedAt { get; private set; }
    public DateTime? CompletedAt { get; private set; }
    public string? DetailJson { get; private set; }

    private LedgerSyncEvent() { }

    public static LedgerSyncEvent Create(
        Guid tenantId,
        Guid runId,
        LedgerType ledgerType,
        string actor = "genesis-engine")
    {
        var evt = new LedgerSyncEvent
        {
            RunId = runId,
            LedgerType = ledgerType,
            Status = LedgerSyncStatus.Pending,
            StartedAt = DateTime.UtcNow
        };
        evt.SetTenant(tenantId);
        evt.SetAudit(actor);
        return evt;
    }

    public void UpdateStatus(LedgerSyncStatus status, string actor = "genesis-engine")
    {
        Status = status;
        SetAudit(actor);
    }

    public void Complete(
        string checksumValue,
        bool crossNodeParityConfirmed,
        string? detailJson,
        string actor = "genesis-engine")
    {
        Status = LedgerSyncStatus.Completed;
        ChecksumValue = checksumValue;
        CrossNodeParityConfirmed = crossNodeParityConfirmed;
        CompletedAt = DateTime.UtcNow;
        DetailJson = detailJson;
        SetAudit(actor);
    }

    public void Fail(string? detailJson, string actor = "genesis-engine")
    {
        Status = LedgerSyncStatus.Failed;
        CompletedAt = DateTime.UtcNow;
        DetailJson = detailJson;
        SetAudit(actor);
    }
}
