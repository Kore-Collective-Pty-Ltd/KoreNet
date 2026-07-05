using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Payments.SA.Core.Entities;

public sealed class ClearingConfirmation : BaseEntity
{
    public Guid TransactionId { get; private set; }
    public ClearingRail ClearingRail { get; private set; }
    public string ConfirmationReference { get; private set; } = string.Empty;
    public string? BankservActionCode { get; private set; }
    public string? SwiftAckNak { get; private set; }
    public DateTime ConfirmationTimestamp { get; private set; }
    public string PayloadJson { get; private set; } = "{}";
    public string? ResponseCode { get; private set; }
    public string? ResponseMessage { get; private set; }
    public bool IsSuccessful { get; private set; }
    public string? SettlementCycleId { get; private set; }

    private ClearingConfirmation() { }

    public static ClearingConfirmation Create(
        Guid tenantId,
        Guid transactionId,
        ClearingRail clearingRail,
        string confirmationReference,
        string payloadJson,
        bool isSuccessful,
        string? responseCode = null,
        string? responseMessage = null,
        string? bankservActionCode = null,
        string? swiftAckNak = null,
        string? settlementCycleId = null,
        string actor = "system")
    {
        var confirmation = new ClearingConfirmation
        {
            TransactionId = transactionId,
            ClearingRail = clearingRail,
            ConfirmationReference = confirmationReference,
            PayloadJson = payloadJson,
            IsSuccessful = isSuccessful,
            ResponseCode = responseCode,
            ResponseMessage = responseMessage,
            BankservActionCode = bankservActionCode,
            SwiftAckNak = swiftAckNak,
            SettlementCycleId = settlementCycleId,
            ConfirmationTimestamp = DateTime.UtcNow
        };

        confirmation.SetTenant(tenantId);
        confirmation.SetAudit(actor);
        return confirmation;
    }
}
