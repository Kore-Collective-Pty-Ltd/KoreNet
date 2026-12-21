using Microsoft.Bot.Schema;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;
using Newtonsoft.Json;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Persists Bot Framework <see cref="ConversationReference"/> objects to Redis so that any
/// service in the cluster can send a proactive message into a Teams conversation that was
/// previously established by an inbound message.
/// </summary>
public interface IConversationReferenceStore
{
    /// <summary>Saves (or refreshes) the conversation reference for this conversation.</summary>
    Task SaveAsync(string conversationId, string botAppId, ConversationReference reference, CancellationToken cancellationToken = default);

    /// <summary>Retrieves the conversation reference, or null if not yet cached.</summary>
    Task<ConversationReference?> GetAsync(string conversationId, CancellationToken cancellationToken = default);
}

public sealed class ConversationReferenceStore : IConversationReferenceStore
{
    private readonly IDistributedCache _cache;
    private readonly ILogger<ConversationReferenceStore> _logger;

    // 90-day sliding expiry — active conversations refresh on every inbound message.
    private static readonly DistributedCacheEntryOptions CacheOptions = new()
    {
        SlidingExpiration = TimeSpan.FromDays(90)
    };

    private static readonly JsonSerializerSettings JsonSettings = new()
    {
        NullValueHandling = NullValueHandling.Ignore,
        TypeNameHandling = TypeNameHandling.None
    };

    public ConversationReferenceStore(IDistributedCache cache, ILogger<ConversationReferenceStore> logger)
    {
        _cache = cache;
        _logger = logger;
    }

    public async Task SaveAsync(string conversationId, string botAppId, ConversationReference reference, CancellationToken cancellationToken = default)
    {
        var key = BuildKey(conversationId);
        try
        {
            var json = JsonConvert.SerializeObject(reference, JsonSettings);
            await _cache.SetStringAsync(key, json, CacheOptions, cancellationToken);
            _logger.LogDebug("Saved ConversationReference for conversation {ConversationId} (bot {BotAppId})", conversationId, botAppId);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to save ConversationReference for conversation {ConversationId}", conversationId);
        }
    }

    public async Task<ConversationReference?> GetAsync(string conversationId, CancellationToken cancellationToken = default)
    {
        var key = BuildKey(conversationId);
        try
        {
            var json = await _cache.GetStringAsync(key, cancellationToken);
            if (string.IsNullOrEmpty(json))
                return null;
            return JsonConvert.DeserializeObject<ConversationReference>(json, JsonSettings);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to retrieve ConversationReference for conversation {ConversationId}", conversationId);
            return null;
        }
    }

    // The IDistributedCache instance for this module is configured with InstanceName "korenet:teams:"
    // so the effective Redis key is "korenet:teams:convref:{conversationId}".
    private static string BuildKey(string conversationId) => $"convref:{conversationId}";
}
