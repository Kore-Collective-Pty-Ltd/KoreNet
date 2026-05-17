using AFRA.Module.Models;

namespace AFRA.Module.Services;

public interface IResourceRegistryService
{
    Task<ResourceAsset> RegisterAssetAsync(ResourceAsset asset, CancellationToken ct);
    Task<ResourceAsset?> GetAssetAsync(string assetId, CancellationToken ct);
    Task<IReadOnlyList<ResourceAsset>> GetByNationAsync(string nationCode, CancellationToken ct);
    Task<IReadOnlyList<ResourceAsset>> GetByTypeAsync(string resourceType, CancellationToken ct);
}

public interface ICommodityValuationService
{
    Task<CommodityValuation> GetValuationAsync(string commodityCode, CancellationToken ct);
    Task<IReadOnlyList<CommodityValuation>> GetAllValuationsAsync(CancellationToken ct);
}

public interface IReserveBackingService
{
    Task<ReserveBackingContribution> SubmitBackingAsync(ReserveBackingContribution contribution, CancellationToken ct);
    Task<IReadOnlyList<ReserveBackingContribution>> GetPendingContributionsAsync(CancellationToken ct);
    Task<decimal> GetTotalReserveBackingUsdAsync(CancellationToken ct);
}
