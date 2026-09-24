using KoreNet.Clearing.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Clearing.SA.Core.Entities;

public sealed class ClearingReconciliationLog : AppendOnlyEntity
{
    public Guid TransactionId { get; private set; }
    public ReconState ReconState { get; private set; }
    public string Notes { get; private set; } = string.Empty;
    public string EvidenceJson { get; private set; } = "{}";

    private ClearingReconciliationLog() { }

    public static ClearingReconciliationLog Create(
        Guid tenantId, Guid transactionId, ReconState reconState,
        string notes, string evidenceJson, string actor = "system")
    {
        var log = new ClearingReconciliationLog
        {
            TransactionId = transactionId,
            ReconState = reconState,
            Notes = notes,
            EvidenceJson = evidenceJson
        };
        log.SetTenant(tenantId);
        log.SetCreatedBy(actor);
        return log;
    }
}
