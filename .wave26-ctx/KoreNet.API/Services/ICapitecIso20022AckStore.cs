using KoreNet.API.Models;

namespace KoreNet.API.Services;

public interface ICapitecIso20022AckStore
{
    void RegisterInitiation(string uetr, string? runbookId, string? capitecPaymentId, string? reservationId = null);
    void UpsertAck(CapitecIso20022InboundAckRequest ack);
    bool TryGet(string uetr, out CapitecIso20022AckState? state);
}
