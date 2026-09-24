using KoreToggles.Core.Models;

namespace KoreToggles.Core.Interfaces;

public interface IToggleStore
{
    Task<Toggle?> GetAsync(string name, string scope, CancellationToken ct = default);
    Task SetAsync(Toggle toggle, CancellationToken ct = default);
    Task<IReadOnlyList<Toggle>> GetAllForScopeAsync(string scope, CancellationToken ct = default);
    Task<ToggleChangeRecord?> GetChangeAsync(string changeId, CancellationToken ct = default);
    Task SaveChangeAsync(ToggleChangeRecord change, CancellationToken ct = default);
    Task<IReadOnlyList<ToggleChangeRecord>> GetHistoryAsync(string toggleName, int limit = 50, CancellationToken ct = default);
}
