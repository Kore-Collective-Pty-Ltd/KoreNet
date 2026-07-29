using KoreNet.API.Models;

namespace KoreNet.API.Services;

public interface IStandardBankApiService
{
    Task<StandardBankIso20022InitiationResult> SubmitH2HPain001Async(
        StandardBankIso20022InitiationRequest request,
        StandardBankRail rail = StandardBankRail.H2H,
        CancellationToken ct = default);

    /// <summary>Status polling is non-value and stays available on a disarmed rail.</summary>
    Task<IReadOnlyList<StandardBankIso20022InboundAckRequest>> PollH2HStatusesAsync(
        string uetr,
        string? standardBankPaymentId,
        StandardBankRail rail = StandardBankRail.H2H,
        CancellationToken ct = default);
}
