using KoreNet.API.Models;

namespace KoreNet.API.Services;

public interface IFnbIso20022OrchestrationService
{
    Task<FnbIso20022InitiationResult> SubmitPain001Async(FnbIso20022InitiationRequest request, CancellationToken ct = default);
    Task<FourOne7FnbDispatchResult> DispatchFourOne7Async(FourOne7FnbDispatchRequest request, CancellationToken ct = default);
    Task<FnbIso20022AckState?> PollAckStateAsync(string uetr, CancellationToken ct = default);

    /// <summary>Commits the reservation on a settled ack, releases it on a rejection.</summary>
    Task ResolveReservationAsync(string uetr, CancellationToken ct = default);
}
