using KoreNet.API.Models;

namespace KoreNet.API.Services;

public interface IFnbIso20022AckStore
{
    void RegisterInitiation(FnbIso20022InitiationContext initiation);
    void UpsertAck(FnbIso20022InboundAckRequest ack);
    bool TryGet(string uetr, out FnbIso20022AckState? state);
}
