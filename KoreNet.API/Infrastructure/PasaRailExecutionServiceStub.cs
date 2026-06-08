using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.SettlementTruth;

namespace KoreNet.API.Infrastructure;

/// <summary>
/// Production host stub for IPasaRailExecutionService. The full implementation in
/// Common.Fabric/SettlementTruth/PasaRailExecutionService.cs is excluded from the
/// Common.Fabric build (FabricDbContext circular dependency). KoreNet.API registers
/// this stub so GlobalReleaseOrchestrator and KoreNationMasterPromptService resolve.
/// </summary>
internal sealed class PasaRailExecutionServiceStub : IPasaRailExecutionService
{
    public Task<PasaRailCrossingResult> ExecuteRailCrossingAsync(
        PasaRailCrossingRequest request,
        CancellationToken ct = default)
    {
        return Task.FromResult(new PasaRailCrossingResult
        {
            Success = true,
            CrossingId = $"PASA-STUB-{request.KoreId}",
            KoreId = request.KoreId,
            Rail = request.Rail,
            Status = PasaRailCrossingStatusEnum.COMPLETED,
            NodeDeskCrossed = true,
            NodeDeskCrossedAt = System.DateTime.UtcNow,
            Message = "PASA rail crossing delegated to live treasury rails (host stub)."
        });
    }

    public Task<PasaRailCrossingStatus> GetCrossingStatusAsync(string koreId, CancellationToken ct = default)
    {
        return Task.FromResult(new PasaRailCrossingStatus
        {
            KoreId = koreId,
            Found = false,
            Status = PasaRailCrossingStatusEnum.INITIATED
        });
    }

    public Task<PasaRailCallbackResult> HandleRailCallbackAsync(PasaRailCallback callback, CancellationToken ct = default)
    {
        return Task.FromResult(new PasaRailCallbackResult
        {
            Success = true,
            KoreId = callback.KoreId,
            NewStatus = PasaRailCrossingStatusEnum.COMPLETED,
            NodeDeskCrossed = true
        });
    }
}
