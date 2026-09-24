using OmniView.Core.Models;

namespace OmniView.Core.Services;

public interface IVisibilityRepairEngine
{
    Task<IReadOnlyList<VisibilityRepairAction>> BuildRepairPlanAsync(CancellationToken ct = default);
}
