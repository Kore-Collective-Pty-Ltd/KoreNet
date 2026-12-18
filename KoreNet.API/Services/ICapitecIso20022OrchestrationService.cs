using KoreNet.API.Models;
using KoreNet.API.Models.ISO20022;

namespace KoreNet.API.Services;

public interface ICapitecIso20022OrchestrationService
{
    Task<CapitecIso20022InitiationResult> SubmitPain001Async(
        CapitecIso20022InitiationRequest request,
        CancellationToken ct = default);

    Task<FourOne7CapitecDispatchResult> DispatchFourOne7Async(
        FourOne7CapitecDispatchRequest request,
        CancellationToken ct = default);

    Task<CapitecH2HLiquidityBatchResult> DispatchLiquidityBatchAsync(
        CapitecH2HLiquidityBatchRequest request,
        CancellationToken ct = default);

    Task<CapitecIso20022AckState?> PollAckStateAsync(string uetr, CancellationToken ct = default);

    /// <summary>Commit the vault reservation on a settled acknowledgement, release it on RJCT.</summary>
    Task ResolveReservationAsync(string uetr, CancellationToken ct = default);

    /// <summary>Audit poll: resolve a KoreID to its UETR(s) and pull the authoritative bank status for each.</summary>
    Task<IReadOnlyDictionary<string, CapitecIso20022AckState?>> PollAckStatesByKoreIdAsync(
        string koreId,
        CancellationToken ct = default);
}
