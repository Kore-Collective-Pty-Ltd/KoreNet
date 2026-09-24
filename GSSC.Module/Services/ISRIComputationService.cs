using GSSC.Module.Models;

namespace GSSC.Module.Services;

public interface ISRIComputationService
{
    Task<SRISnapshot> ComputeCurrentSRIAsync();
    Task<List<SRISnapshot>> GetSRITimelineAsync(DateTime since, int limit);
    Task<SRISnapshot?> GetLatestSRIAsync();
    RiskTier ClassifyRiskTier(double score);
}
