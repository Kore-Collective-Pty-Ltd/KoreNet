using KoreNet.Bankserv.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Bankserv.SA.Core.Entities;

public sealed class BankservReturn : AppendOnlyEntity
{
    public Guid? ItemId { get; private set; }
    public Guid? TransactionId { get; private set; }
    public string ReasonCode { get; private set; } = string.Empty;
    public string ReasonText { get; private set; } = string.Empty;
    public BankservReturnReasonCategory ReasonCategory { get; private set; }
    public DateTime ReturnedAt { get; private set; }
    public string PayloadJson { get; private set; } = "{}";

    private BankservReturn() { }

    public static BankservReturn Create(
        Guid tenantId, string reasonCode, string reasonText,
        BankservReturnReasonCategory category, string payloadJson,
        Guid? itemId = null, Guid? transactionId = null, string actor = "system")
    {
        var ret = new BankservReturn
        {
            ItemId = itemId,
            TransactionId = transactionId,
            ReasonCode = reasonCode,
            ReasonText = reasonText,
            ReasonCategory = category,
            ReturnedAt = DateTime.UtcNow,
            PayloadJson = payloadJson
        };
        ret.SetTenant(tenantId);
        ret.SetCreatedBy(actor);
        return ret;
    }
}
