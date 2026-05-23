using KoreNet.API.Models;

namespace KoreNet.API.Services;

public interface IFnbIso20022AckStore
{
    void RegisterInitiation(string uetr, string? runbookId, string? fnbPaymentId);
    void UpsertAck(FnbIso20022InboundAckRequest ack);
    bool TryGet(string uetr, out FnbIso20022AckState? state);
}
