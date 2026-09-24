using Microsoft.AspNetCore.SignalR;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Services;

namespace KoreNet.API.Hubs;

/// <summary>
/// </summary>
[Authorize]
public class UnifiedChatHub : Hub
{
    private readonly ILogger<UnifiedChatHub> _logger;
    private readonly IUnifiedChatService _chatService;
    private readonly IAuditTrail _auditTrail;
    private readonly IKoreIdService _koreIdService;

    public UnifiedChatHub(
        ILogger<UnifiedChatHub> logger,
        IUnifiedChatService chatService,
        IAuditTrail auditTrail,
        IKoreIdService koreIdService)
    {
        _logger = logger;
        _chatService = chatService;
        _auditTrail = auditTrail;
        _koreIdService = koreIdService;
    }

    public override async Task OnConnectedAsync()
    {
        var sessionId = _koreIdService.GenerateKoreId(KoreIdType.ChatSession);
        var userId = Context.User?.Identity?.Name ?? "anonymous";
        
        _logger.LogInformation("Chat connection established for user {UserId} with session {SessionId}", 
            userId, sessionId);

        await _auditTrail.LogAsync("ChatSessionConnected", new
        {
            SessionId = sessionId,
            UserId = userId,
            ConnectionId = Context.ConnectionId,
            Timestamp = DateTime.UtcNow
        });

        await Clients.Caller.SendAsync("SessionInitialized", new
        {
            sessionId,
            timestamp = DateTime.UtcNow,
            availablePersonas = new[]
            {
                "Benjii",
                "Sentinel.Compliance",
                "Sentinel.Security",
                "Sentinel.Finance",
                "Sentinel.Operations",
                "Sentinel.Analytics",
                "Sentinel.Support",
                "NvidiaFoundry",
                "KoreCard.Assistant",
                "Quest.Guide",
                "KoreHQ.Advisor"
            }
        });

        await base.OnConnectedAsync();
    }

    public override async Task OnDisconnectedAsync(Exception? exception)
    {
        var userId = Context.User?.Identity?.Name ?? "anonymous";
        
        _logger.LogInformation("Chat connection closed for user {UserId}", userId);

        await _auditTrail.LogAsync("ChatSessionDisconnected", new
        {
            UserId = userId,
            ConnectionId = Context.ConnectionId,
            Exception = exception?.Message,
            Timestamp = DateTime.UtcNow
        });

        await base.OnDisconnectedAsync(exception);
    }

    /// <summary>
    /// </summary>
    public async Task SendMessage(ChatMessageRequest request)
    {
        var messageId = _koreIdService.GenerateKoreId(KoreIdType.ChatMessage);
        var userId = Context.User?.Identity?.Name ?? "anonymous";

        try
        {
            _logger.LogInformation("Processing chat message {MessageId} for user {UserId} to persona {Persona}", 
                messageId, userId, request.Persona);

            var response = await _chatService.ProcessMessageAsync(new ChatServiceRequest
            {
                MessageId = messageId,
                UserId = userId,
                SessionId = request.SessionId,
                Persona = request.Persona,
                Message = request.Message,
                Context = request.Context,
                VaultId = request.VaultId,
                PageId = request.PageId
            });

            await Clients.Caller.SendAsync("MessageReceived", new
            {
                messageId,
                persona = request.Persona,
                response = response.Response,
                timestamp = DateTime.UtcNow,
                metadata = response.Metadata
            });

            await _auditTrail.LogAsync("ChatMessageProcessed", new
            {
                MessageId = messageId,
                UserId = userId,
                Persona = request.Persona,
                Success = response.Success,
                Timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing chat message {MessageId}", messageId);
            
            await Clients.Caller.SendAsync("MessageError", new
            {
                messageId,
                error = "Failed to process message",
                timestamp = DateTime.UtcNow
            });

            await _auditTrail.LogAsync("ChatMessageFailed", new
            {
                MessageId = messageId,
                UserId = userId,
                Error = ex.Message,
                Timestamp = DateTime.UtcNow
            });
        }
    }

    /// <summary>
    /// </summary>
    public async Task SubscribeToPersona(string persona)
    {
        await Groups.AddToGroupAsync(Context.ConnectionId, $"persona:{persona}");
        await Clients.Caller.SendAsync("SubscribedToPersona", persona);
        
        _logger.LogInformation("User subscribed to persona {Persona}", persona);
    }

    /// <summary>
    /// </summary>
    public async Task UnsubscribeFromPersona(string persona)
    {
        await Groups.RemoveFromGroupAsync(Context.ConnectionId, $"persona:{persona}");
        await Clients.Caller.SendAsync("UnsubscribedFromPersona", persona);
        
        _logger.LogInformation("User unsubscribed from persona {Persona}", persona);
    }

    /// <summary>
    /// </summary>
    public async Task SubscribeToVault(string vaultId)
    {
        await Groups.AddToGroupAsync(Context.ConnectionId, $"vault:{vaultId}");
        await Clients.Caller.SendAsync("SubscribedToVault", vaultId);
        
        _logger.LogInformation("User subscribed to vault {VaultId}", vaultId);
    }

    /// <summary>
    /// </summary>
    public async Task GetChatHistory(string sessionId, int limit = 50)
    {
        try
        {
            var history = await _chatService.GetChatHistoryAsync(sessionId, limit);
            
            await Clients.Caller.SendAsync("ChatHistory", new
            {
                sessionId,
                messages = history,
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving chat history for session {SessionId}", sessionId);
            
            await Clients.Caller.SendAsync("HistoryError", new
            {
                sessionId,
                error = "Failed to retrieve chat history",
                timestamp = DateTime.UtcNow
            });
        }
    }

    /// <summary>
    /// </summary>
    public async Task BroadcastToGroup(string groupName, object notification)
    {
        await Clients.Group(groupName).SendAsync("Notification", notification);
    }
}

public class ChatMessageRequest
{
    public string SessionId { get; set; } = string.Empty;
    public string Persona { get; set; } = "Benjii";
    public string Message { get; set; } = string.Empty;
    public Dictionary<string, object>? Context { get; set; }
    public string? VaultId { get; set; }
    public string? PageId { get; set; }
}

public class ChatServiceRequest
{
    public string MessageId { get; set; } = string.Empty;
    public string UserId { get; set; } = string.Empty;
    public string SessionId { get; set; } = string.Empty;
    public string Persona { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public Dictionary<string, object>? Context { get; set; }
    public string? VaultId { get; set; }
    public string? PageId { get; set; }
}

public class ChatServiceResponse
{
    public bool Success { get; set; }
    public string Response { get; set; } = string.Empty;
    public Dictionary<string, object> Metadata { get; set; } = new();
}
