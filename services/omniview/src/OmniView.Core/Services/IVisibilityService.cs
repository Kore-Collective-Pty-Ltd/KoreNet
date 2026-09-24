using OmniView.Core.Models;

namespace OmniView.Core.Services;

public interface IVisibilityService
{
    Task<IReadOnlyList<VisibilityRecord>> GetRecentAsync(int take = 100, CancellationToken ct = default);
    Task<VisibilityRecord> AddOrUpdateAsync(VisibilityRecord record, CancellationToken ct = default);
    Task<IReadOnlyList<VisibilityRecord>> FindGapsAsync(CancellationToken ct = default);
}
