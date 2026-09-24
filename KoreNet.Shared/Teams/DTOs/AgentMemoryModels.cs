using System.Text.Json.Serialization;

namespace KoreNet.Shared.Teams.DTOs;

/// <summary>
/// Represents a single entry in the agent's conversation memory.
/// Each entry captures a command, its context, and the outcome.
/// </summary>
public sealed class AgentMemoryEntry
{
    /// <summary>
    /// Unique entry ID
    /// </summary>
    [JsonPropertyName("id")]
    public Guid Id { get; set; }

    /// <summary>
    /// Teams conversation ID this entry belongs to
    /// </summary>
    [JsonPropertyName("conversationId")]
    public string ConversationId { get; set; } = string.Empty;

    /// <summary>
    /// AAD Object ID of the user who issued the command
    /// </summary>
    [JsonPropertyName("userAadId")]
    public string UserAadId { get; set; } = string.Empty;

    /// <summary>
    /// Display name of the user
    /// </summary>
    [JsonPropertyName("userDisplayName")]
    public string UserDisplayName { get; set; } = string.Empty;

    /// <summary>
    /// The command that was executed (e.g., TRACE, ESCALATE, CASE)
    /// </summary>
    [JsonPropertyName("command")]
    public string Command { get; set; } = string.Empty;

    /// <summary>
    /// Raw command arguments
    /// </summary>
    [JsonPropertyName("args")]
    public string[] Args { get; set; } = Array.Empty<string>();

    /// <summary>
    /// Case ID if the command was related to a case
    /// </summary>
    [JsonPropertyName("caseId")]
    public Guid? CaseId { get; set; }

    /// <summary>
    /// KoreId if the command referenced a transaction
    /// </summary>
    [JsonPropertyName("koreId")]
    public Guid? KoreId { get; set; }

    /// <summary>
    /// Bank code if the command referenced a bank
    /// </summary>
    [JsonPropertyName("bank")]
    public string? Bank { get; set; }

    /// <summary>
    /// Whether the command succeeded
    /// </summary>
    [JsonPropertyName("success")]
    public bool Success { get; set; }

    /// <summary>
    /// Brief summary of the command outcome
    /// </summary>
    [JsonPropertyName("summary")]
    public string Summary { get; set; } = string.Empty;

    /// <summary>
    /// Correlation ID for tracing
    /// </summary>
    [JsonPropertyName("correlationId")]
    public Guid CorrelationId { get; set; }

    /// <summary>
    /// When the entry was created
    /// </summary>
    [JsonPropertyName("timestamp")]
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Represents the agent's memory for a specific conversation.
/// Tracks recent commands, active case context, and user interactions.
/// </summary>
public sealed class AgentConversationMemory
{
    /// <summary>
    /// Teams conversation ID
    /// </summary>
    [JsonPropertyName("conversationId")]
    public string ConversationId { get; set; } = string.Empty;

    /// <summary>
    /// The currently active case in this conversation (last referenced case)
    /// </summary>
    [JsonPropertyName("activeCaseId")]
    public Guid? ActiveCaseId { get; set; }

    /// <summary>
    /// Bank context for this conversation (last referenced bank)
    /// </summary>
    [JsonPropertyName("activeBank")]
    public string? ActiveBank { get; set; }

    /// <summary>
    /// Last KoreId referenced in this conversation
    /// </summary>
    [JsonPropertyName("activeKoreId")]
    public Guid? ActiveKoreId { get; set; }

    /// <summary>
    /// Recent command history for this conversation (most recent first)
    /// </summary>
    [JsonPropertyName("entries")]
    public List<AgentMemoryEntry> Entries { get; set; } = new();

    /// <summary>
    /// When this conversation memory was first created
    /// </summary>
    [JsonPropertyName("createdAt")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    /// <summary>
    /// When this conversation memory was last updated
    /// </summary>
    [JsonPropertyName("lastActivityAt")]
    public DateTime LastActivityAt { get; set; } = DateTime.UtcNow;

    /// <summary>
    /// Number of commands processed in this conversation
    /// </summary>
    [JsonPropertyName("commandCount")]
    public int CommandCount { get; set; }

    /// <summary>
    /// Map of user AAD IDs to display names seen in this conversation
    /// </summary>
    [JsonPropertyName("knownUsers")]
    public Dictionary<string, string> KnownUsers { get; set; } = new();
}
