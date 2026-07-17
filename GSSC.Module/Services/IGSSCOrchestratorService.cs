using GSSC.Module.Models;

namespace GSSC.Module.Services;

public interface IGSSCOrchestratorService
{
    Task<GSSCHealthResponse> GetHealthAsync();
    Task RunStabilityLoopAsync();
    Task<StabilityDashboard> GetDashboardAsync();
    Task<ModeSnapshot> RequestOverrideAsync(OverrideRequest request);
}
