using GSSC.Module.Models;

namespace GSSC.Module.Services;

public interface IModeTransitionService
{
    Task<ModeSnapshot> GetCurrentModeAsync();
    Task<ModeSnapshot> TransitionModeAsync(StabilityMode targetMode, string reason, string authorizedBy, double currentSRI);
    Task<ModeSnapshot> EvaluateAndTransitionAsync(double currentSRI);
    Task<List<ModeSnapshot>> GetModeHistoryAsync(int limit);
    StabilityMode DetermineTargetMode(double sri);
}
