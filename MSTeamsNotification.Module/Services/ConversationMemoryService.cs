using System.Collections.Concurrent;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using OpenAI.Chat;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Manages conversation history and memory for each Teams conversation thread.
/// Provides full conversation context to enable seamless multi-turn dialogues with agents.
/// </summary>
public interface IConversationMemoryService
{
    Task<List<ChatMessage>> GetConversationHistoryAsync(string conversationId, string personaName);
    Task AddMessageAsync(string conversationId, string personaName, ChatMessage message);
    Task ClearConversationAsync(string conversationId);
    Task<ConversationMetadata> GetMetadataAsync(string conversationId);
}

public class ConversationMemoryService : IConversationMemoryService
{
    private readonly ILogger<ConversationMemoryService> _logger;
    private readonly ConcurrentDictionary<string, ConversationThread> _conversations = new();
    private readonly int _maxMessagesPerThread = 50; // Configurable
    private readonly TimeSpan _conversationTimeout = TimeSpan.FromHours(24);

    public ConversationMemoryService(ILogger<ConversationMemoryService> logger)
    {
        _logger = logger;
    }

    public Task<List<ChatMessage>> GetConversationHistoryAsync(string conversationId, string personaName)
    {
        var key = GetKey(conversationId, personaName);
        
        if (!_conversations.TryGetValue(key, out var thread))
        {
            _logger.LogInformation("Creating new conversation thread: {ConversationId} for {Persona}", conversationId, personaName);
            thread = new ConversationThread
            {
                ConversationId = conversationId,
                PersonaName = personaName,
                Messages = new List<ChatMessage>(),
                CreatedAt = DateTime.UtcNow,
                LastActivityAt = DateTime.UtcNow
            };
            _conversations[key] = thread;
        }
        else
        {
            // Check if conversation expired
            if (DateTime.UtcNow - thread.LastActivityAt > _conversationTimeout)
            {
                _logger.LogInformation("Conversation expired, resetting: {ConversationId}", conversationId);
                thread.Messages.Clear();
                thread.CreatedAt = DateTime.UtcNow;
            }
            
            thread.LastActivityAt = DateTime.UtcNow;
        }

        var history = thread.Messages.ToList();
        _logger.LogDebug("Retrieved {Count} messages for conversation {ConversationId}", history.Count, conversationId);
        
        return Task.FromResult(history);
    }

    public Task AddMessageAsync(string conversationId, string personaName, ChatMessage message)
    {
        var key = GetKey(conversationId, personaName);
        
        if (!_conversations.TryGetValue(key, out var thread))
        {
            thread = new ConversationThread
            {
                ConversationId = conversationId,
                PersonaName = personaName,
                Messages = new List<ChatMessage>(),
                CreatedAt = DateTime.UtcNow,
                LastActivityAt = DateTime.UtcNow
            };
            _conversations[key] = thread;
        }

        thread.Messages.Add(message);
        thread.LastActivityAt = DateTime.UtcNow;
        thread.MessageCount++;

        // Trim old messages if exceeding max
        if (thread.Messages.Count > _maxMessagesPerThread)
        {
            // Keep system message + recent messages
            var systemMessages = thread.Messages.Where(m => m is SystemChatMessage).ToList();
            var recentMessages = thread.Messages.Skip(thread.Messages.Count - _maxMessagesPerThread + systemMessages.Count).ToList();
            
            thread.Messages.Clear();
            thread.Messages.AddRange(systemMessages.Concat(recentMessages.Where(m => m is not SystemChatMessage)));
            
            _logger.LogInformation("Trimmed conversation to {Count} messages", thread.Messages.Count);
        }

        _logger.LogDebug("Added message to conversation {ConversationId}, total: {Count}", conversationId, thread.Messages.Count);
        return Task.CompletedTask;
    }

    public Task ClearConversationAsync(string conversationId)
    {
        var keysToRemove = _conversations.Keys.Where(k => k.StartsWith($"{conversationId}:")).ToList();
        
        foreach (var key in keysToRemove)
        {
            _conversations.TryRemove(key, out _);
        }

        _logger.LogInformation("Cleared {Count} conversation threads for {ConversationId}", keysToRemove.Count, conversationId);
        return Task.CompletedTask;
    }

    public Task<ConversationMetadata> GetMetadataAsync(string conversationId)
    {
        var threads = _conversations.Values
            .Where(t => t.ConversationId == conversationId)
            .ToList();

        var metadata = new ConversationMetadata
        {
            ConversationId = conversationId,
            ThreadCount = threads.Count,
            TotalMessages = threads.Sum(t => t.MessageCount),
            Personas = threads.Select(t => t.PersonaName).ToList(),
            CreatedAt = threads.Any() ? threads.Min(t => t.CreatedAt) : DateTime.UtcNow,
            LastActivityAt = threads.Any() ? threads.Max(t => t.LastActivityAt) : DateTime.UtcNow
        };

        return Task.FromResult(metadata);
    }

    private static string GetKey(string conversationId, string personaName) 
        => $"{conversationId}:{personaName}";

    private class ConversationThread
    {
        public string ConversationId { get; set; } = string.Empty;
        public string PersonaName { get; set; } = string.Empty;
        public List<ChatMessage> Messages { get; set; } = new();
        public DateTime CreatedAt { get; set; }
        public DateTime LastActivityAt { get; set; }
        public int MessageCount { get; set; }
    }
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
