using KoreNet.API.Models;

namespace KoreNet.API.Services;

public interface ICapitecH2HApiService
{
    Task<CapitecIso20022InitiationResult> SubmitH2HPain001Async(
        CapitecIso20022InitiationRequest request,
        CapitecRail rail = CapitecRail.H2H,
        CancellationToken ct = default);

    /// <summary>Status polling is non-value and stays available on a disarmed rail.</summary>
    Task<IReadOnlyList<CapitecIso20022InboundAckRequest>> PollH2HStatusesAsync(
        string uetr,
        string? standardBankPaymentId,
        CapitecRail rail = CapitecRail.H2H,
        CancellationToken ct = default);
}
