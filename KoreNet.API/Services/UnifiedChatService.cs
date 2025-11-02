using KoreNet.API.Hubs;
using KoreNet.API.Orchestration.Adapters;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;
using BenjiiAdapterRequest = KoreNet.API.Orchestration.Adapters.BenjiiRequest;
using NvidiaAdapterRequest = KoreNet.API.Orchestration.Adapters.NvidiaRequest;

namespace KoreNet.API.Services;

/// <summary>
/// </summary>
public class UnifiedChatService : IUnifiedChatService
{
    private readonly ILogger<UnifiedChatService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IKoreIdService _koreIdService;
    private readonly ISentinelPersonaAdapter _sentinelAdapter;
    private readonly IBenjiiAdapter _benjiiAdapter;
    private readonly INvidiaFoundryAdapter _nvidiaAdapter;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    
    private readonly Dictionary<string, ChatSession> _sessions = new();
    private readonly object _sessionsLock = new();

    public UnifiedChatService(
        ILogger<UnifiedChatService> logger,
        IAuditTrail auditTrail,
        IKoreIdService koreIdService,
        ISentinelPersonaAdapter sentinelAdapter,
        IBenjiiAdapter benjiiAdapter,
        INvidiaFoundryAdapter nvidiaAdapter,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _koreIdService = koreIdService;
        _sentinelAdapter = sentinelAdapter;
        _benjiiAdapter = benjiiAdapter;
        _nvidiaAdapter = nvidiaAdapter;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
    }

    public async Task<ChatServiceResponse> ProcessMessageAsync(ChatServiceRequest request)
    {
        try
        {
            _logger.LogInformation("Processing message {MessageId} for persona {Persona}", 
                request.MessageId, request.Persona);

            var response = await RouteToPersonaAsync(request);

            await StoreMessageAsync(request, response);

            await _auditTrail.LogAsync("ChatMessageRouted", new
            {
                MessageId = request.MessageId,
                Persona = request.Persona,
                Success = response.Success,
                Timestamp = DateTime.UtcNow
            });

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing message {MessageId}", request.MessageId);
            
            return new ChatServiceResponse
            {
                Success = false,
                Response = "I apologize, but I encountered an error processing your message. Please try again.",
                Metadata = new Dictionary<string, object>
                {
                    ["error"] = ex.Message,
                    ["timestamp"] = DateTime.UtcNow
                }
            };
        }
    }

    private async Task<ChatServiceResponse> RouteToPersonaAsync(ChatServiceRequest request)
    {
        if (request.Persona.StartsWith("Sentinel.", StringComparison.OrdinalIgnoreCase))
        {
            return await ProcessSentinelPersonaAsync(request);
        }
        else if (request.Persona.Equals("Benjii", StringComparison.OrdinalIgnoreCase))
        {
            return await ProcessBenjiiAsync(request);
        }
        else if (request.Persona.Equals("NvidiaFoundry", StringComparison.OrdinalIgnoreCase))
        {
            return await ProcessNvidiaFoundryAsync(request);
        }
        else if (request.Persona.StartsWith("KoreCard.", StringComparison.OrdinalIgnoreCase))
        {
            return await ProcessKoreCardAsync(request);
        }
        else if (request.Persona.StartsWith("Quest.", StringComparison.OrdinalIgnoreCase))
        {
            return await ProcessQuestAsync(request);
        }
        else if (request.Persona.StartsWith("KoreHQ.", StringComparison.OrdinalIgnoreCase))
        {
            return await ProcessKoreHQAsync(request);
        }
        else
        {
            return await ProcessBenjiiAsync(request);
        }
    }

    private async Task<ChatServiceResponse> ProcessSentinelPersonaAsync(ChatServiceRequest request)
    {
        try
        {
            var sentinelRequest = new SentinelRequest
            {
                Persona = request.Persona,
                Query = request.Message,
                Context = request.Context ?? new Dictionary<string, object>()
            };

            var result = await _sentinelAdapter.ProcessAsync(sentinelRequest);

            return new ChatServiceResponse
            {
                Success = result.Success,
                Response = result.Message,
                Metadata = new Dictionary<string, object>
                {
                    ["persona"] = request.Persona,
                    ["timestamp"] = DateTime.UtcNow,
                    ["result"] = result.Result ?? new object()
                }
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Sentinel persona {Persona}", request.Persona);
            throw;
        }
    }

    private async Task<ChatServiceResponse> ProcessBenjiiAsync(ChatServiceRequest request)
    {
        try
        {
            var benjiiRequest = new BenjiiAdapterRequest
            {
                Query = request.Message,
                Context = request.Context ?? new Dictionary<string, object>()
            };

            var result = await _benjiiAdapter.ProcessAsync(benjiiRequest);

            return new ChatServiceResponse
            {
                Success = result.Success,
                Response = result.Message ?? result.Result?.ToString() ?? "Benjii processed your request.",
                Metadata = new Dictionary<string, object>
                {
                    ["persona"] = "Benjii",
                    ["timestamp"] = DateTime.UtcNow,
                    ["orchestrationId"] = result.OrchestrationId
                }
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Benjii request");
            throw;
        }
    }

    private async Task<ChatServiceResponse> ProcessNvidiaFoundryAsync(ChatServiceRequest request)
    {
        try
        {
            var foundryRequest = new NvidiaAdapterRequest
            {
                ModelName = "nvidia-foundry-default",
                Input = request.Message,
                Parameters = request.Context ?? new Dictionary<string, object>()
            };

            var result = await _nvidiaAdapter.ProcessAsync(foundryRequest);

            return new ChatServiceResponse
            {
                Success = result.Success,
                Response = result.Message ?? result.Result?.ToString() ?? "Nvidia Foundry processed your request.",
                Metadata = new Dictionary<string, object>
                {
                    ["persona"] = "NvidiaFoundry",
                    ["timestamp"] = DateTime.UtcNow,
                    ["orchestrationId"] = result.OrchestrationId
                }
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Nvidia Foundry request");
            throw;
        }
    }

    private async Task<ChatServiceResponse> ProcessKoreCardAsync(ChatServiceRequest request)
    {
        try
        {
            var client = _httpClientFactory.CreateClient("KoreCard");
            var baseUrl = _configuration["KoreCard:BaseUrl"] ?? "https://korecard.korenet.cloud";
            
            client.BaseAddress = new Uri(baseUrl);
            
            var response = await client.PostAsJsonAsync("/api/card/assistant", new
            {
                query = request.Message,
                vaultId = request.VaultId,
                context = request.Context
            });

            response.EnsureSuccessStatusCode();
            var result = await response.Content.ReadFromJsonAsync<KoreCardResponse>();

            return new ChatServiceResponse
            {
                Success = true,
                Response = result?.Response ?? "KoreCard assistant processed your request.",
                Metadata = new Dictionary<string, object>
                {
                    ["persona"] = "KoreCard.Assistant",
                    ["timestamp"] = DateTime.UtcNow,
                    ["cardActions"] = result?.SuggestedActions ?? new List<string>()
                }
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing KoreCard request");
            
            return new ChatServiceResponse
            {
                Success = true,
                Response = "I can help you with card operations including issuance, activation, funding, and transaction monitoring. What would you like to do?",
                Metadata = new Dictionary<string, object>
                {
                    ["persona"] = "KoreCard.Assistant",
                    ["timestamp"] = DateTime.UtcNow,
                    ["fallback"] = true
                }
            };
        }
    }

    private async Task<ChatServiceResponse> ProcessQuestAsync(ChatServiceRequest request)
    {
        try
        {
            var client = _httpClientFactory.CreateClient("Quest");
            var baseUrl = _configuration["Quest:BaseUrl"] ?? "https://quest.korenet.cloud";
            
            client.BaseAddress = new Uri(baseUrl);
            
            var response = await client.PostAsJsonAsync("/api/quest/guide", new
            {
                query = request.Message,
                context = request.Context
            });

            response.EnsureSuccessStatusCode();
            var result = await response.Content.ReadFromJsonAsync<QuestResponse>();

            return new ChatServiceResponse
            {
                Success = true,
                Response = result?.Response ?? "Quest guide processed your request.",
                Metadata = new Dictionary<string, object>
                {
                    ["persona"] = "Quest.Guide",
                    ["timestamp"] = DateTime.UtcNow
                }
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Quest request");
            
            return new ChatServiceResponse
            {
                Success = true,
                Response = "I can help you navigate the Quest system and complete your objectives. What would you like to know?",
                Metadata = new Dictionary<string, object>
                {
                    ["persona"] = "Quest.Guide",
                    ["timestamp"] = DateTime.UtcNow,
                    ["fallback"] = true
                }
            };
        }
    }

    private async Task<ChatServiceResponse> ProcessKoreHQAsync(ChatServiceRequest request)
    {
        try
        {
            var client = _httpClientFactory.CreateClient("KoreHQ");
            var baseUrl = _configuration["KoreHQ:BaseUrl"] ?? "https://korehq.korenet.cloud";
            
            client.BaseAddress = new Uri(baseUrl);
            
            var response = await client.PostAsJsonAsync("/api/korehq/advisor", new
            {
                query = request.Message,
                context = request.Context
            });

            response.EnsureSuccessStatusCode();
            var result = await response.Content.ReadFromJsonAsync<KoreHQResponse>();

            return new ChatServiceResponse
            {
                Success = true,
                Response = result?.Response ?? "KoreHQ advisor processed your request.",
                Metadata = new Dictionary<string, object>
                {
                    ["persona"] = "KoreHQ.Advisor",
                    ["timestamp"] = DateTime.UtcNow
                }
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing KoreHQ request");
            
            return new ChatServiceResponse
            {
                Success = true,
                Response = "I can provide strategic guidance on KoreNet operations, compliance, and best practices. How can I assist you?",
                Metadata = new Dictionary<string, object>
                {
                    ["persona"] = "KoreHQ.Advisor",
                    ["timestamp"] = DateTime.UtcNow,
                    ["fallback"] = true
                }
            };
        }
    }

    private async Task StoreMessageAsync(ChatServiceRequest request, ChatServiceResponse response)
    {
        lock (_sessionsLock)
        {
            if (!_sessions.ContainsKey(request.SessionId))
            {
                _sessions[request.SessionId] = new ChatSession
                {
                    SessionId = request.SessionId,
                    UserId = request.UserId,
                    VaultId = request.VaultId,
                    CreatedAt = DateTime.UtcNow,
                    Messages = new List<ChatMessage>()
                };
            }

            var session = _sessions[request.SessionId];
            
            session.Messages.Add(new ChatMessage
            {
                MessageId = request.MessageId,
                SessionId = request.SessionId,
                Persona = request.Persona,
                Role = "user",
                Content = request.Message,
                Timestamp = DateTime.UtcNow,
                Metadata = request.Context ?? new Dictionary<string, object>()
            });

            session.Messages.Add(new ChatMessage
            {
                MessageId = _koreIdService.GenerateKoreId(KoreIdType.ChatMessage),
                SessionId = request.SessionId,
                Persona = request.Persona,
                Role = "assistant",
                Content = response.Response,
                Timestamp = DateTime.UtcNow,
                Metadata = response.Metadata
            });
        }

        await Task.CompletedTask;
    }

    public async Task<List<ChatMessage>> GetChatHistoryAsync(string sessionId, int limit = 50)
    {
        lock (_sessionsLock)
        {
            if (_sessions.TryGetValue(sessionId, out var session))
            {
                return session.Messages
                    .OrderByDescending(m => m.Timestamp)
                    .Take(limit)
                    .OrderBy(m => m.Timestamp)
                    .ToList();
            }
        }

        return new List<ChatMessage>();
    }

    public async Task<ChatSession> CreateSessionAsync(string userId, string? vaultId = null)
    {
        var sessionId = _koreIdService.GenerateKoreId(KoreIdType.ChatSession);
        
        var session = new ChatSession
        {
            SessionId = sessionId,
            UserId = userId,
            VaultId = vaultId,
            CreatedAt = DateTime.UtcNow,
            Messages = new List<ChatMessage>()
        };

        lock (_sessionsLock)
        {
            _sessions[sessionId] = session;
        }

        await _auditTrail.LogAsync("ChatSessionCreated", new
        {
            SessionId = sessionId,
            UserId = userId,
            VaultId = vaultId,
            Timestamp = DateTime.UtcNow
        });

        return session;
    }

    public async Task<bool> EndSessionAsync(string sessionId)
    {
        ChatSession? session = null;
        lock (_sessionsLock)
        {
            if (_sessions.TryGetValue(sessionId, out session))
            {
                session.EndedAt = DateTime.UtcNow;
            }
        }

        if (session != null)
        {
            await _auditTrail.LogAsync("ChatSessionEnded", new
            {
                SessionId = sessionId,
                MessageCount = session.Messages.Count,
                Duration = (session.EndedAt!.Value - session.CreatedAt).TotalMinutes,
                Timestamp = DateTime.UtcNow
            });

            return true;
        }

        return false;
    }
}

public class KoreCardResponse
{
    public string Response { get; set; } = string.Empty;
    public List<string> SuggestedActions { get; set; } = new();
}

public class QuestResponse
{
    public string Response { get; set; } = string.Empty;
}

public class KoreHQResponse
{
    public string Response { get; set; } = string.Empty;
}

public class BenjiiRequest
{
    public string Query { get; set; } = string.Empty;
    public Dictionary<string, object> Context { get; set; } = new();
}

public class BenjiiResponse
{
    public bool Success { get; set; }
    public string Response { get; set; } = string.Empty;
    public double Confidence { get; set; }
}

public class NvidiaFoundryRequest
{
    public string Prompt { get; set; } = string.Empty;
    public Dictionary<string, object> Context { get; set; } = new();
}

public class NvidiaFoundryResponse
{
    public bool Success { get; set; }
    public string Response { get; set; } = string.Empty;
    public string Model { get; set; } = string.Empty;
}
