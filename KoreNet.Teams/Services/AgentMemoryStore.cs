using System.Collections.Concurrent;
using Microsoft.Extensions.Logging;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;

namespace KoreNet.Teams.Services;

/// <summary>
/// In-memory implementation of the agent memory store.
/// Tracks conversation context with automatic TTL expiry for idle conversations.
/// In production, this could be backed by Azure Table Storage or Redis.
/// </summary>
public sealed class AgentMemoryStore : IAgentMemoryStore
{
    private readonly ConcurrentDictionary<string, AgentConversationMemory> _conversations = new();
    private readonly ILogger<AgentMemoryStore> _logger;

    /// <summary>
    /// Maximum number of entries to retain per conversation
    /// </summary>
    private const int MaxEntriesPerConversation = 50;

    /// <summary>
    /// TTL for idle conversations (24 hours)
    /// </summary>
    private static readonly TimeSpan ConversationTtl = TimeSpan.FromHours(24);

    public AgentMemoryStore(ILogger<AgentMemoryStore> logger)
    {
        _logger = logger;
    }

    /// <inheritdoc />
    public Task<AgentConversationMemory?> GetConversationMemoryAsync(
        string conversationId,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrEmpty(conversationId))
            return Task.FromResult<AgentConversationMemory?>(null);

        if (_conversations.TryGetValue(conversationId, out var memory))
        {
            // Check TTL
            if (DateTime.UtcNow - memory.LastActivityAt > ConversationTtl)
            {
                _conversations.TryRemove(conversationId, out _);
                _logger.LogDebug("Conversation {ConversationId} memory expired after {Ttl}", conversationId, ConversationTtl);
                return Task.FromResult<AgentConversationMemory?>(null);
            }

            return Task.FromResult<AgentConversationMemory?>(memory);
        }

        return Task.FromResult<AgentConversationMemory?>(null);
    }

    /// <inheritdoc />
    public Task RecordCommandAsync(
        AgentMemoryEntry entry,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrEmpty(entry.ConversationId))
            return Task.CompletedTask;

        var memory = _conversations.GetOrAdd(entry.ConversationId, id => new AgentConversationMemory
        {
            ConversationId = id,
            CreatedAt = DateTime.UtcNow
        });

        lock (memory)
        {
            // Add entry at the beginning (most recent first)
            memory.Entries.Insert(0, entry);

            // Trim to max entries
            if (memory.Entries.Count > MaxEntriesPerConversation)
            {
                memory.Entries.RemoveRange(MaxEntriesPerConversation, memory.Entries.Count - MaxEntriesPerConversation);
            }

            // Update active context from the entry
            if (entry.CaseId.HasValue)
                memory.ActiveCaseId = entry.CaseId;

            if (!string.IsNullOrEmpty(entry.Bank))
                memory.ActiveBank = entry.Bank;

            if (entry.KoreId.HasValue)
                memory.ActiveKoreId = entry.KoreId;

            // Track user
            if (!string.IsNullOrEmpty(entry.UserAadId) && !string.IsNullOrEmpty(entry.UserDisplayName))
                memory.KnownUsers[entry.UserAadId] = entry.UserDisplayName;

            memory.CommandCount++;
            memory.LastActivityAt = DateTime.UtcNow;
        }

        _logger.LogDebug(
            "Recorded command {Command} in conversation {ConversationId}. Active case: {CaseId}, entries: {Count}",
            entry.Command, entry.ConversationId, memory.ActiveCaseId, memory.Entries.Count);

        // Periodically purge expired conversations
        PurgeExpiredConversations();

        return Task.CompletedTask;
    }

    /// <inheritdoc />
    public Task SetActiveCaseAsync(
        string conversationId,
        Guid caseId,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrEmpty(conversationId))
            return Task.CompletedTask;

        var memory = _conversations.GetOrAdd(conversationId, id => new AgentConversationMemory
        {
            ConversationId = id,
            CreatedAt = DateTime.UtcNow
        });

        lock (memory)
        {
            memory.ActiveCaseId = caseId;
            memory.LastActivityAt = DateTime.UtcNow;
        }

        return Task.CompletedTask;
    }

    /// <inheritdoc />
    public Task<Guid?> GetActiveCaseAsync(
        string conversationId,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrEmpty(conversationId))
            return Task.FromResult<Guid?>(null);

        if (_conversations.TryGetValue(conversationId, out var memory))
        {
            if (DateTime.UtcNow - memory.LastActivityAt <= ConversationTtl)
                return Task.FromResult(memory.ActiveCaseId);
        }

        return Task.FromResult<Guid?>(null);
    }

    /// <inheritdoc />
    public Task<IReadOnlyList<AgentMemoryEntry>> GetRecentEntriesAsync(
        string conversationId,
        int limit = 10,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrEmpty(conversationId))
            return Task.FromResult<IReadOnlyList<AgentMemoryEntry>>(Array.Empty<AgentMemoryEntry>());

        if (_conversations.TryGetValue(conversationId, out var memory))
        {
            if (DateTime.UtcNow - memory.LastActivityAt > ConversationTtl)
            {
                _conversations.TryRemove(conversationId, out _);
                return Task.FromResult<IReadOnlyList<AgentMemoryEntry>>(Array.Empty<AgentMemoryEntry>());
            }

            lock (memory)
            {
                var entries = memory.Entries.Take(limit).ToList().AsReadOnly();
                return Task.FromResult<IReadOnlyList<AgentMemoryEntry>>(entries);
            }
        }

        return Task.FromResult<IReadOnlyList<AgentMemoryEntry>>(Array.Empty<AgentMemoryEntry>());
    }

    /// <inheritdoc />
    public Task ClearConversationMemoryAsync(
        string conversationId,
        CancellationToken cancellationToken = default)
    {
        if (!string.IsNullOrEmpty(conversationId))
        {
            _conversations.TryRemove(conversationId, out _);
            _logger.LogInformation("Cleared memory for conversation {ConversationId}", conversationId);
        }

        return Task.CompletedTask;
    }

    /// <summary>
    /// Purges expired conversations to prevent unbounded memory growth.
    /// Called periodically during RecordCommand.
    /// </summary>
    private void PurgeExpiredConversations()
    {
        // Only purge when collection gets large to avoid overhead on every call
        if (_conversations.Count < 100)
            return;

        var expiredKeys = _conversations
            .Where(kvp => DateTime.UtcNow - kvp.Value.LastActivityAt > ConversationTtl)
            .Select(kvp => kvp.Key)
            .ToList();

        foreach (var key in expiredKeys)
        {
            _conversations.TryRemove(key, out _);
        }

        if (expiredKeys.Count > 0)
        {
            _logger.LogInformation("Purged {Count} expired conversation memories", expiredKeys.Count);
        }
    }
}
