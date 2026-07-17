using KoreNet.API.Models;

namespace KoreNet.API.Services;

public interface IStandardBankApiService
{
    Task<StandardBankIso20022InitiationResult> SubmitH2HPain001Async(
        StandardBankIso20022InitiationRequest request,
        CancellationToken ct = default);

    Task<IReadOnlyList<StandardBankIso20022InboundAckRequest>> PollH2HStatusesAsync(
        string uetr,
        string? standardBankPaymentId,
        CancellationToken ct = default);
}
