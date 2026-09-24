using KoreNet.Treasury.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Treasury.SA.Core.Entities;

public sealed class PrefundingEvent : AppendOnlyEntity
{
    public Guid TransactionId { get; private set; }
    public PrefundingStatus Status { get; private set; }
    public string EvidenceJson { get; private set; } = "{}";

    private PrefundingEvent() { }

    public static PrefundingEvent Create(
        Guid tenantId, Guid transactionId, PrefundingStatus status,
        string evidenceJson, string actor = "system")
    {
        var evt = new PrefundingEvent
        {
            TransactionId = transactionId,
            Status = status,
            EvidenceJson = evidenceJson
        };
        evt.SetTenant(tenantId);
        evt.SetCreatedBy(actor);
        return evt;
    }
}
