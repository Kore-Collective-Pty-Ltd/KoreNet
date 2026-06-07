using KoreNet.API.Models;
using KoreNet.API.Models.ISO20022;

namespace KoreNet.API.Services;

public interface IStandardBankIso20022OrchestrationService
{
    Task<StandardBankIso20022InitiationResult> SubmitPain001Async(
        StandardBankIso20022InitiationRequest request,
        CancellationToken ct = default);

    Task<FourOne7StandardBankDispatchResult> DispatchFourOne7Async(
        FourOne7StandardBankDispatchRequest request,
        CancellationToken ct = default);

    Task<StandardBankH2HLiquidityBatchResult> DispatchLiquidityBatchAsync(
        StandardBankH2HLiquidityBatchRequest request,
        CancellationToken ct = default);

    Task<StandardBankIso20022AckState?> PollAckStateAsync(string uetr, CancellationToken ct = default);
}
