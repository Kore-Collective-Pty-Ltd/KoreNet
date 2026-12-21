using GSSC.Module.Models;

namespace GSSC.Module.Services;

public interface IDashboardService
{
    Task<StabilityDashboard> GetDashboardAsync();
    Task<List<LiquidityHeatmapEntry>> GetLiquidityHeatmapAsync();
    Task<List<RailCongestionEntry>> GetRailCongestionAsync();
    Task<List<AssetDriftEntry>> GetAssetDriftAsync();
    Task<List<IdentityAnomalyEntry>> GetIdentityAnomaliesAsync();
    Task<List<OnboardingGateEntry>> GetOnboardingGatesAsync();
    Task<List<SovereignViolationEntry>> GetSovereignViolationsAsync();
}
