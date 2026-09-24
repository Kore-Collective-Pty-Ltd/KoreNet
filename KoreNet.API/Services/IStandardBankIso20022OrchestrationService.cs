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

    /// <summary>Commit the vault reservation on a settled acknowledgement, release it on RJCT.</summary>
    Task ResolveReservationAsync(string uetr, CancellationToken ct = default);

    /// <summary>Audit poll: resolve a KoreID to its UETR(s) and pull the authoritative bank status for each.</summary>
    Task<IReadOnlyDictionary<string, StandardBankIso20022AckState?>> PollAckStatesByKoreIdAsync(
        string koreId,
        CancellationToken ct = default);
}
