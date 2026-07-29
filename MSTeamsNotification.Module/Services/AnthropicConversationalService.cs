using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using OpenAI.Chat;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Conversational AI service backed by Claude Opus 5 on Azure AI Foundry, served via the
/// Anthropic Messages API (POST {endpoint}/anthropic/v1/messages). Claude models do NOT support
/// the OpenAI Assistants API, so this service uses the native Messages format with
/// Redis-backed multi-turn history (IConversationMemoryService), keeping each persona's system
/// prompt server-independent. This is the PRIMARY conversational path; on failure the caller
/// (<see cref="PrimaryOpusWithGptFallbackConversationalService"/>) falls back to gpt-5.4-pro via
/// <see cref="GptResponsesFallbackService"/>.
///
/// Config (never inline — Key Vault / k8s secret injected):
///   AzureAnthropic__Endpoint          e.g. https://bryan-1778-resource.cognitiveservices.azure.com
///   AzureAnthropic__ApiKey            data-plane key (x-api-key)
///   AzureAnthropic__Model             deployment/model name (default: claude-opus-5)
///   AzureAnthropic__AnthropicVersion  anthropic-version header (default: 2023-06-01)
///   AzureAnthropic__MaxTokens         max output tokens (default: 1500)
/// </summary>
public sealed class AnthropicConversationalService : IConversationalAIService
{
    private readonly ILogger<AnthropicConversationalService> _logger;
    private readonly IConversationMemoryService _memory;
    private readonly HttpClient _http;
    private readonly string _endpoint;
    private readonly string _model;
    private readonly string _anthropicVersion;
    private readonly int _maxTokens;
    private readonly bool _configured;

    private static readonly JsonSerializerOptions JsonOpts = new()
    {
        PropertyNameCaseInsensitive = true,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
    };

    private const int MaxTransientRetries = 2;

    public AnthropicConversationalService(
        ILogger<AnthropicConversationalService> logger,
        IConversationMemoryService memory,
        IConfiguration configuration,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _memory = memory;
        _http = httpClientFactory.CreateClient("anthropic");

        _endpoint = (configuration["AzureAnthropic__Endpoint"]
            ?? configuration["AzureAnthropic:Endpoint"]
            ?? Environment.GetEnvironmentVariable("AZURE_ANTHROPIC_ENDPOINT")
            ?? "").TrimEnd('/');

        _model = configuration["AzureAnthropic__Model"]
            ?? configuration["AzureAnthropic:Model"]
            ?? Environment.GetEnvironmentVariable("AZURE_ANTHROPIC_MODEL")
            ?? "claude-opus-5";

        _anthropicVersion = configuration["AzureAnthropic__AnthropicVersion"]
            ?? configuration["AzureAnthropic:AnthropicVersion"]
            ?? Environment.GetEnvironmentVariable("AZURE_ANTHROPIC_VERSION")
            ?? "2023-06-01";

        _maxTokens = configuration.GetValue("AzureAnthropic:MaxTokens", 1500);

        var apiKey = configuration["AzureAnthropic__ApiKey"]
            ?? configuration["AzureAnthropic:ApiKey"]
            ?? Environment.GetEnvironmentVariable("AZURE_ANTHROPIC_API_KEY")
            ?? "";

        _configured = !string.IsNullOrEmpty(_endpoint) && !string.IsNullOrEmpty(apiKey);
        if (_configured)
        {
            _http.DefaultRequestHeaders.Remove("x-api-key");
            _http.DefaultRequestHeaders.Add("x-api-key", apiKey);
            _http.DefaultRequestHeaders.Remove("anthropic-version");
            _http.DefaultRequestHeaders.Add("anthropic-version", _anthropicVersion);
            _logger.LogInformation("AnthropicConversationalService ready (endpoint {Endpoint}, model {Model}, version {Version})",
                _endpoint, _model, _anthropicVersion);
        }
        else
        {
            _logger.LogWarning("AnthropicConversationalService: endpoint or API key missing — agents will use fallback responses");
        }
    }

    public Task<string> GetResponseAsync(
        AgentPersona persona, string userMessage, string userName,
        CancellationToken cancellationToken = default)
        => GetResponseAsync(persona, userMessage, userName, $"ephemeral:{Guid.NewGuid():N}", cancellationToken);

    public async Task<string> GetResponseAsync(
        AgentPersona persona, string userMessage, string userName,
        string conversationId, CancellationToken cancellationToken = default)
    {
<<<<<<< HEAD
        var (success, text) = await TryGetOpusResponseAsync(persona, userMessage, userName, conversationId, cancellationToken);
=======
        var (success, text, _) = await TryGetOpusResponseAsync(persona, userMessage, userName, conversationId, cancellationToken);
>>>>>>> origin/main
        if (success) return text;
        return _configured ? BuildErrorMessage(persona) : BuildUnavailableMessage(persona);
    }

    /// <summary>
    /// Same call as <see cref="GetResponseAsync(AgentPersona,string,string,string,CancellationToken)"/> but
<<<<<<< HEAD
    /// reports success/failure instead of collapsing failure into a user-facing message, so a caller
    /// (e.g. a primary/fallback composite service) can decide what to do next.
    /// </summary>
    public async Task<(bool Success, string Text)> TryGetOpusResponseAsync(
=======
    /// reports success/failure plus a classified <see cref="ModelFailure"/> instead of collapsing failure
    /// into a user-facing message, so a caller (e.g. a primary/fallback composite service) can decide what
    /// to do next and route the error to the correct EventBus topic.
    /// </summary>
    public async Task<(bool Success, string Text, ModelFailure? Failure)> TryGetOpusResponseAsync(
>>>>>>> origin/main
        AgentPersona persona, string userMessage, string userName,
        string conversationId, CancellationToken cancellationToken = default)
    {
        if (!_configured)
        {
            _logger.LogWarning("[{Persona}] Anthropic (Opus) not configured", persona.Name);
<<<<<<< HEAD
            return (false, string.Empty);
=======
            return (false, string.Empty, new ModelFailure(
                ModelFailureCategory.NotConfigured, _model,
                "AzureAnthropic__Endpoint or AzureAnthropic__ApiKey missing"));
>>>>>>> origin/main
        }

        for (var attempt = 1; attempt <= MaxTransientRetries; attempt++)
        {
            try
            {
                var history = await _memory.GetConversationHistoryAsync(conversationId, persona.Name);
                var messages = new List<object>();
                foreach (var m in history)
                {
                    var (role, msgText) = MapMessage(m);
                    if (role is null || string.IsNullOrWhiteSpace(msgText)) continue;
                    messages.Add(new { role, content = msgText });
                }
                messages.Add(new { role = "user", content = $"[{userName}]: {userMessage}" });

                var payload = new
                {
                    model = _model,
                    max_tokens = _maxTokens,
                    system = BuildSystemPrompt(persona),
                    messages
                };

                using var req = new HttpRequestMessage(HttpMethod.Post, $"{_endpoint}/anthropic/v1/messages")
                {
                    Content = new StringContent(JsonSerializer.Serialize(payload, JsonOpts), Encoding.UTF8, "application/json")
                };

                using var resp = await _http.SendAsync(req, cancellationToken);
                var raw = await resp.Content.ReadAsStringAsync(cancellationToken);

                if (!resp.IsSuccessStatusCode)
                {
                    if (attempt < MaxTransientRetries && IsTransient((int)resp.StatusCode))
                    {
                        _logger.LogWarning("[{Persona}] Opus transient {Status} (attempt {Attempt}) — retrying",
                            persona.Name, (int)resp.StatusCode, attempt);
                        await Task.Delay(TimeSpan.FromMilliseconds(500 * attempt), cancellationToken);
                        continue;
                    }
                    _logger.LogError("[{Persona}] Opus call failed {Status}: {Body}",
                        persona.Name, (int)resp.StatusCode, Truncate(raw, 400));
<<<<<<< HEAD
                    return (false, string.Empty);
=======
                    var status = (int)resp.StatusCode;
                    var category = status is 401 or 403
                        ? ModelFailureCategory.Auth
                        : IsTransient(status) ? ModelFailureCategory.Transient : ModelFailureCategory.Request;
                    return (false, string.Empty, new ModelFailure(category, _model, Truncate(raw, 400), status));
>>>>>>> origin/main
                }

                var text = ExtractText(raw);
                if (string.IsNullOrWhiteSpace(text))
                {
                    _logger.LogError("[{Persona}] Opus returned empty content: {Body}", persona.Name, Truncate(raw, 300));
<<<<<<< HEAD
                    return (false, string.Empty);
=======
                    return (false, string.Empty, new ModelFailure(
                        ModelFailureCategory.EmptyContent, _model, Truncate(raw, 300), (int)resp.StatusCode));
>>>>>>> origin/main
                }

                await _memory.AddMessageAsync(conversationId, persona.Name, "user", $"[{userName}]: {userMessage}");
                await _memory.AddMessageAsync(conversationId, persona.Name, "assistant", text);

                _logger.LogInformation("[{Persona}] Opus response: {Chars} chars", persona.Name, text.Length);
<<<<<<< HEAD
                return (true, text);
=======
                return (true, text, null);
>>>>>>> origin/main
            }
            catch (Exception ex)
            {
                if (attempt < MaxTransientRetries && ex is HttpRequestException or TaskCanceledException)
                {
                    _logger.LogWarning(ex, "[{Persona}] Opus transient failure (attempt {Attempt}) — retrying", persona.Name, attempt);
                    await Task.Delay(TimeSpan.FromMilliseconds(500 * attempt), cancellationToken);
                    continue;
                }
                _logger.LogError(ex, "[{Persona}] Opus call failed", persona.Name);
<<<<<<< HEAD
                return (false, string.Empty);
            }
        }

        return (false, string.Empty);
=======
                return (false, string.Empty, new ModelFailure(
                    ModelFailureCategory.Transient, _model, $"{ex.GetType().Name}: {ex.Message}"));
            }
        }

        return (false, string.Empty, new ModelFailure(
            ModelFailureCategory.Transient, _model, $"exhausted {MaxTransientRetries} attempts"));
>>>>>>> origin/main
    }

    public async Task ResetConversationAsync(
        string conversationId, AgentPersona persona, CancellationToken cancellationToken = default)
    {
        await _memory.ClearConversationAsync(conversationId);
    }

    private static (string? role, string text) MapMessage(ChatMessage m)
    {
        var text = m.Content is { Count: > 0 } ? m.Content[0].Text : string.Empty;
        return m switch
        {
            UserChatMessage => ("user", text),
            AssistantChatMessage => ("assistant", text),
            _ => (null, text) // system messages are supplied via the top-level `system` field
        };
    }

    private static string ExtractText(string raw)
    {
        using var doc = JsonDocument.Parse(raw);
        if (!doc.RootElement.TryGetProperty("content", out var content) || content.ValueKind != JsonValueKind.Array)
            return string.Empty;
        var sb = new StringBuilder();
        foreach (var block in content.EnumerateArray())
        {
            if (block.TryGetProperty("type", out var t) && t.GetString() == "text"
                && block.TryGetProperty("text", out var txt))
                sb.Append(txt.GetString());
        }
        return sb.ToString().Trim();
    }

    private static string BuildSystemPrompt(AgentPersona persona)
    {
        var commandList = string.Join("\n", persona.Commands
            .Where(c => c.Name != "help" && c.Name != "status")
            .Select(c => $"- {c.Name}: {c.Description}"));

        return $"""
            You are {persona.Name}, {persona.Title}, a sovereign KoreNet fleet agent powered by Claude Opus 5.
            You provide operational intelligence, status, alerts and analysis across the KoreNet settlement
            and connectivity platform (Layer 3 KoreNet Connectivity and Layer 4 S.A.T.O.S.H.I Settlement).

            Capabilities:
            {commandList}

            Rules:
            - You have full memory of this conversation; build on prior turns naturally.
            - Route all errors to the correct KoreNet EventBus topic; never swallow errors.
            - Never trigger, approve, or reverse payments/settlements directly. Money-movement-adjacent
              state changes require the runbook confirmation phrase + PNR preflight (fail-closed).
            - Never expose secrets, connection strings, or keys. Use exact decimal arithmetic for money.
            Respond concisely and professionally as the KoreNet persona.
            """;
    }

    private static bool IsTransient(int status) => status is 408 or 429 or 500 or 502 or 503 or 504;

    private static string Truncate(string s, int n) => string.IsNullOrEmpty(s) || s.Length <= n ? s : s[..n];

    private static string BuildUnavailableMessage(AgentPersona persona) =>
        $"{persona.Name} is online, but the Opus 5 model endpoint is not configured yet. Please try again shortly.";

    private static string BuildErrorMessage(AgentPersona persona) =>
        $"{persona.Name} hit a temporary issue reaching the Opus 5 model. Please try again in a moment.";
}
