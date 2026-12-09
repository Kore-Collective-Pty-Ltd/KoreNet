using StackExchange.Redis;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// First-writer-wins store for Human Authority decision records, keyed by the
/// card's <c>decisionId</c>. Atomic across bot replicas.
/// </summary>
public interface IHumanAuthorityDecisionStore
{
    /// <returns><c>Recorded</c> = true when this call wrote the record; otherwise the record already stored.</returns>
    Task<(bool Recorded, string Record)> TryRecordAsync(Guid decisionId, string record, CancellationToken cancellationToken);
}

public sealed class RedisHumanAuthorityDecisionStore(IConnectionMultiplexer redis) : IHumanAuthorityDecisionStore
{
    private static readonly TimeSpan Retention = TimeSpan.FromDays(400);

    public async Task<(bool Recorded, string Record)> TryRecordAsync(Guid decisionId, string record, CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var db = redis.GetDatabase();
        RedisKey key = $"korenet:teams:human-authority:decision:{decisionId:D}";
        if (await db.StringSetAsync(key, record, Retention, When.NotExists)) return (true, record);
        var existing = await db.StringGetAsync(key);
        if (existing.IsNullOrEmpty)
            throw new InvalidOperationException("Decision record conflict could not be resolved");
        return (false, existing.ToString());
    }
}
