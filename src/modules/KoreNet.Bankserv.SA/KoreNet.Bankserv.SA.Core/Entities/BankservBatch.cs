using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Bankserv.SA.Core.Entities;

public sealed class BankservBatch : BaseEntity
{
    public Guid FileId { get; private set; }
    public string Cycle { get; private set; } = string.Empty;
    public DateTime SubmittedAt { get; private set; }
    public DateTime? AcceptedAt { get; private set; }
    public string TotalsJson { get; private set; } = "{}";
    public int ItemCount { get; private set; }

    private BankservBatch() { }

    public static BankservBatch Create(
        Guid tenantId, Guid fileId, string cycle,
        DateTime submittedAt, int itemCount, string totalsJson, string actor = "system")
    {
        var batch = new BankservBatch
        {
            FileId = fileId,
            Cycle = cycle,
            SubmittedAt = submittedAt,
            ItemCount = itemCount,
            TotalsJson = totalsJson
        };
        batch.SetTenant(tenantId);
        batch.SetAudit(actor);
        return batch;
    }

    public void Accept(string actor) { AcceptedAt = DateTime.UtcNow; SetAudit(actor); }
}
