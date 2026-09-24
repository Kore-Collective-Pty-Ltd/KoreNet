using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Bankserv.SA.Core.Entities;

public sealed class BankservSettlementConfirmation : AppendOnlyEntity
{
    public Guid TransactionId { get; private set; }
    public DateTime SettlementTimestamp { get; private set; }
    public string PayloadJson { get; private set; } = "{}";
    public string? SettlementReference { get; private set; }

    private BankservSettlementConfirmation() { }

    public static BankservSettlementConfirmation Create(
        Guid tenantId, Guid transactionId, DateTime settlementTs,
        string payloadJson, string? settlementReference = null, string actor = "system")
    {
        var conf = new BankservSettlementConfirmation
        {
            TransactionId = transactionId,
            SettlementTimestamp = settlementTs,
            PayloadJson = payloadJson,
            SettlementReference = settlementReference
        };
        conf.SetTenant(tenantId);
        conf.SetCreatedBy(actor);
        return conf;
    }
}
