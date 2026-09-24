namespace KoreNet.Companion.Core;

/// <summary>A posture reading plus whether it came from the offline cache.</summary>
public sealed record PostureSnapshot(
    OverviewDto Overview,
    Posture Posture,
    bool FromCache,
    TimeSpan? CacheAge,
    string? Error);

/// <summary>
/// Offline-first orchestration: tries the live Agent OS, caches the result, and
/// falls back to the last-known-good snapshot when the network is unavailable.
/// </summary>
public sealed class CompanionService
{
    private readonly AgentOsClient _client;
    private readonly OfflineCache<OverviewDto> _cache;

    public CompanionService(AgentOsClient client, OfflineCache<OverviewDto>? cache = null)
    {
        _client = client;
        _cache = cache ?? new OfflineCache<OverviewDto>();
    }

    public async Task<PostureSnapshot> RefreshAsync(CancellationToken ct = default)
    {
        try
        {
            var overview = await _client.GetOverviewAsync(ct)
                ?? throw new InvalidOperationException("empty overview response");
            _cache.Set(overview);
            return new PostureSnapshot(
                overview, PostureMap.Parse(overview.Posture), false, null, null);
        }
        catch (Exception ex)
        {
            var (cached, age) = _cache.Get();
            if (cached is not null)
            {
                return new PostureSnapshot(
                    cached, PostureMap.Parse(cached.Posture), true, age, ex.Message);
            }
            throw;
        }
    }
}
