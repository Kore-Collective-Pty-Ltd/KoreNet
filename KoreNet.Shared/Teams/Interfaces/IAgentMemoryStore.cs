using KoreNet.Shared.Teams.DTOs;

namespace KoreNet.Shared.Teams.Interfaces;

/// <summary>
/// Interface for the Teams agent memory store.
/// Tracks conversation context, recent commands, and active case/transaction references
/// so the bot can provide contextual responses across multiple interactions.
/// </summary>
public interface IAgentMemoryStore
{
    /// <summary>
    /// Gets the conversation memory for a specific conversation.
    /// Returns null if no memory exists for this conversation.
    /// </summary>
    Task<AgentConversationMemory?> GetConversationMemoryAsync(
        string conversationId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Records a command execution in the conversation memory.
    /// Creates the conversation memory if it doesn't exist.
    /// Updates active context (case, bank, koreId) based on the entry.
    /// </summary>
    Task RecordCommandAsync(
        AgentMemoryEntry entry,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Sets the active case context for a conversation.
    /// </summary>
    Task SetActiveCaseAsync(
        string conversationId,
        Guid caseId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets the active case ID for a conversation, if any.
    /// </summary>
    Task<Guid?> GetActiveCaseAsync(
        string conversationId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets recent command entries for a conversation.
    /// </summary>
    /// <param name="conversationId">Teams conversation ID</param>
    /// <param name="limit">Maximum number of entries to return</param>
    /// <param name="cancellationToken">Cancellation token</param>
    Task<IReadOnlyList<AgentMemoryEntry>> GetRecentEntriesAsync(
        string conversationId,
        int limit = 10,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Clears the memory for a specific conversation.
    /// </summary>
    Task ClearConversationMemoryAsync(
        string conversationId,
        CancellationToken cancellationToken = default);
}
