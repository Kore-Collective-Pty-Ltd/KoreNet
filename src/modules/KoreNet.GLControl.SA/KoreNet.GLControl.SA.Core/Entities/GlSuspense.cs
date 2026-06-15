using KoreNet.GLControl.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GLControl.SA.Core.Entities;

public sealed class GlSuspense : BaseEntity
{
    public Guid TransactionId { get; private set; }
    public SuspenseState SuspenseState { get; private set; }
    public string GlRefs { get; private set; } = string.Empty;
    public string EvidenceJson { get; private set; } = "{}";

    private GlSuspense() { }

    public static GlSuspense Create(
        Guid tenantId, Guid transactionId, string glRefs,
        string evidenceJson, string actor = "system")
    {
        var s = new GlSuspense
        {
            TransactionId = transactionId,
            SuspenseState = SuspenseState.Active,
            GlRefs = glRefs,
            EvidenceJson = evidenceJson
        };
        s.SetTenant(tenantId);
        s.SetAudit(actor);
        return s;
    }

    public void RequestRelease(string actor) { SuspenseState = SuspenseState.PendingRelease; SetAudit(actor); }
    public void ConfirmRelease(string actor) { SuspenseState = SuspenseState.Released; SetAudit(actor); }
    public void Escalate(string actor) { SuspenseState = SuspenseState.Escalated; SetAudit(actor); }
}
