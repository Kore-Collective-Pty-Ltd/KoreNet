using KoreNet.Cases.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Cases.Core.Entities;

public sealed class Case : BaseEntity
{
    public Guid? TransactionId { get; private set; }
    public CaseType CaseType { get; private set; }
    public CaseSeverity Severity { get; private set; }
    public CaseStatus Status { get; private set; }
    public string Owner { get; private set; } = string.Empty;
    public DateTime? SlaDueAt { get; private set; }
    public string EvidenceJson { get; private set; } = "{}";

    private Case() { }

    public static Case Create(
        Guid tenantId, CaseType caseType, CaseSeverity severity,
        string owner, DateTime? slaDueAt, string evidenceJson,
        Guid? transactionId = null, string actor = "system")
    {
        var c = new Case
        {
            TransactionId = transactionId,
            CaseType = caseType,
            Severity = severity,
            Status = CaseStatus.Open,
            Owner = owner,
            SlaDueAt = slaDueAt,
            EvidenceJson = evidenceJson
        };
        c.SetTenant(tenantId);
        c.SetAudit(actor);
        return c;
    }

    public void Assign(string owner, string actor) { Owner = owner; Status = CaseStatus.InProgress; SetAudit(actor); }
    public void Escalate(string actor) { Status = CaseStatus.Escalated; SetAudit(actor); }
    public void Resolve(string actor) { Status = CaseStatus.Resolved; SetAudit(actor); }
    public void Close(string actor) { Status = CaseStatus.Closed; SetAudit(actor); }
    public void MarkPendingEvidence(string actor) { Status = CaseStatus.PendingEvidence; SetAudit(actor); }
}
