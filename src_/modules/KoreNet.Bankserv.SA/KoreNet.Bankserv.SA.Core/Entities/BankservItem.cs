using KoreNet.Bankserv.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Bankserv.SA.Core.Entities;

public sealed class BankservItem : BaseEntity
{
    public Guid BatchId { get; private set; }
    public string TxnMatchKey { get; private set; } = string.Empty;
    public string? ExternalReference { get; private set; }
    public decimal Amount { get; private set; }
    public string Currency { get; private set; } = "ZAR";
    public BankservItemStatus Status { get; private set; }
    public string PayloadJson { get; private set; } = "{}";

    private BankservItem() { }

    public static BankservItem Create(
        Guid tenantId, Guid batchId, string txnMatchKey,
        decimal amount, string currency, string payloadJson,
        string? externalReference = null, string actor = "system")
    {
        var item = new BankservItem
        {
            BatchId = batchId,
            TxnMatchKey = txnMatchKey,
            ExternalReference = externalReference,
            Amount = Math.Round(amount, 4),
            Currency = currency.ToUpperInvariant(),
            Status = BankservItemStatus.Pending,
            PayloadJson = payloadJson
        };
        item.SetTenant(tenantId);
        item.SetAudit(actor);
        return item;
    }

    public void MarkAccepted(string actor) { Status = BankservItemStatus.Accepted; SetAudit(actor); }
    public void MarkRejected(string actor) { Status = BankservItemStatus.Rejected; SetAudit(actor); }
    public void MarkReturned(string actor) { Status = BankservItemStatus.Returned; SetAudit(actor); }
    public void MarkSettled(string actor) { Status = BankservItemStatus.Settled; SetAudit(actor); }
}
