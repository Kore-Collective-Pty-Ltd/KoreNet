using KoreNet.API.Hubs;

namespace KoreNet.API.Services;

/// <summary>
/// </summary>
public interface IUnifiedChatService
{
    Task<ChatServiceResponse> ProcessMessageAsync(ChatServiceRequest request);
    Task<List<ChatMessage>> GetChatHistoryAsync(string sessionId, int limit = 50);
    Task<ChatSession> CreateSessionAsync(string userId, string? vaultId = null);
    Task<bool> EndSessionAsync(string sessionId);
}

public class ChatSession
{
    public string SessionId { get; set; } = string.Empty;
    public string UserId { get; set; } = string.Empty;
    public string? VaultId { get; set; }
    public DateTime CreatedAt { get; set; }
    public DateTime? EndedAt { get; set; }
    public List<ChatMessage> Messages { get; set; } = new();
}

public class ChatMessage
{
    public string MessageId { get; set; } = string.Empty;
    public string SessionId { get; set; } = string.Empty;
    public string Persona { get; set; } = string.Empty;
    public string Role { get; set; } = "user"; // user, assistant, system
    public string Content { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public Dictionary<string, object> Metadata { get; set; } = new();
}
