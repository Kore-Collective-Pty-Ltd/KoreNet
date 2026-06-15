using KoreNet.Compliance.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Compliance.SA.Core.Entities;

public sealed class ComplianceFlag : BaseEntity
{
    public Guid TransactionId { get; private set; }
    public string AccountHash { get; private set; } = string.Empty;
    public ComplianceFlagType FlagType { get; private set; }
    public ComplianceSource Source { get; private set; }
    public ComplianceFlagStatus Status { get; private set; }

    private ComplianceFlag() { }

    public static ComplianceFlag Create(
        Guid tenantId, Guid transactionId, string accountHash,
        ComplianceFlagType flagType, ComplianceSource source, string actor = "system")
    {
        var flag = new ComplianceFlag
        {
            TransactionId = transactionId,
            AccountHash = accountHash,
            FlagType = flagType,
            Source = source,
            Status = ComplianceFlagStatus.Active
        };
        flag.SetTenant(tenantId);
        flag.SetAudit(actor);
        return flag;
    }

    public void PendReview(string actor) { Status = ComplianceFlagStatus.PendingReview; SetAudit(actor); }
    public void Clear(string actor) { Status = ComplianceFlagStatus.Cleared; SetAudit(actor); }
    public void Escalate(string actor) { Status = ComplianceFlagStatus.Escalated; SetAudit(actor); }
}
