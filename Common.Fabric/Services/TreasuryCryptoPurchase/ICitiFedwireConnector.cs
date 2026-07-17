using System;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    public interface ICitiFedwireConnector
    {
        Task<FedwireInitiationResponse> InitiateFedwireAsync(
            FedwireInitiationRequest request,
            CancellationToken ct = default);

        Task<FedwireAckResponse> WaitForAcknowledgementAsync(
            string imad,
            TimeSpan timeout,
            bool useDirectBankAccess = false,
            CancellationToken ct = default);

        Task<FedwireAckResponse> WaitForSettlementAsync(
            string imad,
            TimeSpan timeout,
            bool useDirectBankAccess = false,
            CancellationToken ct = default);

        Task<FedwireAckResponse> GetFedwireStatusAsync(
            string imad,
            CancellationToken ct = default);
    }
}
