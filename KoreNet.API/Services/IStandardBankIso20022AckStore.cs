using KoreNet.API.Models;

namespace KoreNet.API.Services;

public interface IStandardBankIso20022AckStore
{
    void RegisterInitiation(string uetr, string? runbookId, string? standardBankPaymentId, string? reservationId = null);
    void UpsertAck(StandardBankIso20022InboundAckRequest ack);
    bool TryGet(string uetr, out StandardBankIso20022AckState? state);
}
