using KoreNet.Clearing.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Clearing.SA.Core.Entities;

public sealed class MismatchCase : BaseEntity
{
    public Guid TransactionId { get; private set; }
    public MismatchType MismatchType { get; private set; }
    public MismatchSeverity Severity { get; private set; }
    public string EvidenceJson { get; private set; } = "{}";
    public string? ResolutionNotes { get; private set; }
    public bool IsResolved { get; private set; }

    private MismatchCase() { }

    public static MismatchCase Create(
        Guid tenantId, Guid transactionId, MismatchType mismatchType,
        MismatchSeverity severity, string evidenceJson, string actor = "system")
    {
        var mc = new MismatchCase
        {
            TransactionId = transactionId,
            MismatchType = mismatchType,
            Severity = severity,
            EvidenceJson = evidenceJson,
            IsResolved = false
        };
        mc.SetTenant(tenantId);
        mc.SetAudit(actor);
        return mc;
    }

    public void Resolve(string notes, string actor)
    {
        IsResolved = true;
        ResolutionNotes = notes;
        SetAudit(actor);
    }
}
