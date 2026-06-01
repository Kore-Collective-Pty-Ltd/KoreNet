using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using OpenAI.Chat;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Manages conversation history for each Teams conversation thread.
/// Redis-backed for persistence across pod restarts and multi-replica deployments.
/// </summary>
public interface IConversationMemoryService
{
    Task<List<ChatMessage>> GetConversationHistoryAsync(string conversationId, string personaName);
    Task AddMessageAsync(string conversationId, string personaName, string role, string content);
    Task ClearConversationAsync(string conversationId);
    Task<ConversationMetadata> GetMetadataAsync(string conversationId);
}

public class ConversationMemoryService : IConversationMemoryService
{
    private readonly ILogger<ConversationMemoryService> _logger;
    private readonly IDistributedCache _cache;
    private readonly int _maxMessagesPerThread;
    private static readonly TimeSpan ConversationTtl = TimeSpan.FromHours(24);

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        WriteIndented = false,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
    };

    public ConversationMemoryService(
        ILogger<ConversationMemoryService> logger,
        IDistributedCache cache,
        IConfiguration configuration)
    {
        _logger = logger;
        _cache = cache;
        _maxMessagesPerThread = configuration.GetValue("TeamsMemory:MaxMessages", 50);
    }

    public async Task<List<ChatMessage>> GetConversationHistoryAsync(string conversationId, string personaName)
    {
        var key = GetThreadKey(conversationId, personaName);
        try
        {
            var json = await _cache.GetStringAsync(key);
            if (string.IsNullOrEmpty(json))
            {
                _logger.LogInformation("New conversation thread {ConversationId}/{Persona}", conversationId, personaName);
                return new List<ChatMessage>();
            }

            var thread = JsonSerializer.Deserialize<StoredThread>(json, JsonOptions);
            if (thread == null) return new List<ChatMessage>();

            if (DateTime.UtcNow - thread.LastActivityAt > ConversationTtl)
            {
                _logger.LogInformation("Conversation {ConversationId}/{Persona} expired, resetting", conversationId, personaName);
                await _cache.RemoveAsync(key);
                return new List<ChatMessage>();
            }

            return thread.Messages.Select(ToMessage).ToList();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to read conversation history {ConversationId}/{Persona}", conversationId, personaName);
            return new List<ChatMessage>();
        }
    }

    public async Task AddMessageAsync(string conversationId, string personaName, string role, string content)
    {
        var key = GetThreadKey(conversationId, personaName);
        try
        {
            StoredThread thread;
            var existing = await _cache.GetStringAsync(key);
            if (!string.IsNullOrEmpty(existing))
                thread = JsonSerializer.Deserialize<StoredThread>(existing, JsonOptions)
                    ?? new StoredThread { ConversationId = conversationId, PersonaName = personaName };
            else
                thread = new StoredThread { ConversationId = conversationId, PersonaName = personaName, CreatedAt = DateTime.UtcNow };

            thread.Messages.Add(new StoredMessage(role, content));
            thread.LastActivityAt = DateTime.UtcNow;
            thread.MessageCount++;

            // Always retain the system prompt + most recent conversation turns
            if (thread.Messages.Count > _maxMessagesPerThread)
            {
                var systemMsgs = thread.Messages.Where(m => m.Role == "system").ToList();
                var recent = thread.Messages
                    .Where(m => m.Role != "system")
                    .TakeLast(_maxMessagesPerThread - systemMsgs.Count)
                    .ToList();
                thread.Messages = [.. systemMsgs, .. recent];
                _logger.LogDebug("Trimmed {ConversationId}/{Persona} to {Count} messages", conversationId, personaName, thread.Messages.Count);
            }

            await _cache.SetStringAsync(key, JsonSerializer.Serialize(thread, JsonOptions),
                new DistributedCacheEntryOptions { AbsoluteExpirationRelativeToNow = ConversationTtl });

            await UpdatePersonaIndexAsync(conversationId, personaName);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to persist message to {ConversationId}/{Persona}", conversationId, personaName);
        }
    }

    public async Task ClearConversationAsync(string conversationId)
    {
        var indexKey = GetIndexKey(conversationId);
        try
        {
            var indexJson = await _cache.GetStringAsync(indexKey);
            var personas = string.IsNullOrEmpty(indexJson)
                ? new HashSet<string>()
                : JsonSerializer.Deserialize<HashSet<string>>(indexJson, JsonOptions) ?? new HashSet<string>();

            foreach (var persona in personas)
                await _cache.RemoveAsync(GetThreadKey(conversationId, persona));

            await _cache.RemoveAsync(indexKey);
            _logger.LogInformation("Cleared conversation {ConversationId} ({Count} persona threads)", conversationId, personas.Count);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to clear conversation {ConversationId}", conversationId);
        }
    }

    public async Task<ConversationMetadata> GetMetadataAsync(string conversationId)
    {
        var indexKey = GetIndexKey(conversationId);
        try
        {
            var indexJson = await _cache.GetStringAsync(indexKey);
            var personas = string.IsNullOrEmpty(indexJson)
                ? new HashSet<string>()
                : JsonSerializer.Deserialize<HashSet<string>>(indexJson, JsonOptions) ?? new HashSet<string>();

            var threads = new List<StoredThread>();
            foreach (var persona in personas)
            {
                var json = await _cache.GetStringAsync(GetThreadKey(conversationId, persona));
                if (!string.IsNullOrEmpty(json))
                {
                    var t = JsonSerializer.Deserialize<StoredThread>(json, JsonOptions);
                    if (t != null) threads.Add(t);
                }
            }

            return new ConversationMetadata
            {
                ConversationId = conversationId,
                ThreadCount = threads.Count,
                TotalMessages = threads.Sum(t => t.MessageCount),
                Personas = threads.Select(t => t.PersonaName).ToList(),
                CreatedAt = threads.Count > 0 ? threads.Min(t => t.CreatedAt) : DateTime.UtcNow,
                LastActivityAt = threads.Count > 0 ? threads.Max(t => t.LastActivityAt) : DateTime.UtcNow
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get metadata for conversation {ConversationId}", conversationId);
            return new ConversationMetadata { ConversationId = conversationId };
        }
    }

    private async Task UpdatePersonaIndexAsync(string conversationId, string personaName)
    {
        var indexKey = GetIndexKey(conversationId);
        try
        {
            var indexJson = await _cache.GetStringAsync(indexKey);
            var personas = string.IsNullOrEmpty(indexJson)
                ? new HashSet<string>()
                : JsonSerializer.Deserialize<HashSet<string>>(indexJson, JsonOptions) ?? new HashSet<string>();

            if (personas.Add(personaName))
            {
                await _cache.SetStringAsync(indexKey,
                    JsonSerializer.Serialize(personas, JsonOptions),
                    new DistributedCacheEntryOptions
                    {
                        AbsoluteExpirationRelativeToNow = ConversationTtl.Add(TimeSpan.FromHours(1))
                    });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to update persona index for {ConversationId}", conversationId);
        }
    }

    private static string GetThreadKey(string conversationId, string personaName)
        => $"korenet:teams:thread:{conversationId}:{personaName}";

    private static string GetIndexKey(string conversationId)
        => $"korenet:teams:index:{conversationId}";

    private static ChatMessage ToMessage(StoredMessage m) => m.Role switch
    {
        "system"    => new SystemChatMessage(m.Text),
        "assistant" => new AssistantChatMessage(m.Text),
        _           => new UserChatMessage(m.Text)
    };

    private class StoredThread
    {
        public string ConversationId { get; set; } = string.Empty;
        public string PersonaName { get; set; } = string.Empty;
        public List<StoredMessage> Messages { get; set; } = new();
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime LastActivityAt { get; set; } = DateTime.UtcNow;
        public int MessageCount { get; set; }
    }

    private record StoredMessage(string Role, string Text);
}

public record ConversationMetadata
{
    public string ConversationId { get; init; } = string.Empty;
    public int ThreadCount { get; init; }
    public int TotalMessages { get; init; }
    public List<string> Personas { get; init; } = new();
    public DateTime CreatedAt { get; init; }
    public DateTime LastActivityAt { get; init; }
}
