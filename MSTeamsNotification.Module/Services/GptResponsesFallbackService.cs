using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using OpenAI.Chat;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Fallback conversational path used when the primary Opus (Anthropic) model is unavailable.
/// Calls gpt-5.4-pro on Azure AI Foundry via the Responses API (POST {endpoint}/openai/responses),
/// the only surface this reasoning-tier model supports — it rejects both Chat Completions and the
/// Assistants API. Shares the same Redis-backed <see cref="IConversationMemoryService"/> history as
/// <see cref="AnthropicConversationalService"/> so a mid-conversation fallback stays coherent.
///
/// Config (never inline — Key Vault / k8s secret injected):
///   AzureOpenAI__Endpoint                 e.g. https://korehubservices.cognitiveservices.azure.com
///   AzureOpenAI__ApiKey                   data-plane key (api-key header)
///   AzureOpenAI__FallbackResponsesModel   deployment name (default: gpt-5.4-pro)
///   AzureOpenAI__ResponsesApiVersion      api-version (default: 2025-03-01-preview; Responses API
///                                         requires 2025-03-01-preview or later)
/// </summary>
public sealed class GptResponsesFallbackService : IConversationalAIService
{
    private readonly ILogger<GptResponsesFallbackService> _logger;
    private readonly IConversationMemoryService _memory;
    private readonly HttpClient _http;
    private readonly string _endpoint;
    private readonly string _model;
    private readonly string _apiVersion;
    private readonly bool _configured;

    private const int MaxTransientRetries = 2;

    public GptResponsesFallbackService(
        ILogger<GptResponsesFallbackService> logger,
        IConversationMemoryService memory,
        IConfiguration configuration,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _memory = memory;
        _http = httpClientFactory.CreateClient("foundry");

        _endpoint = (configuration["AzureOpenAI__Endpoint"]
            ?? configuration["AzureOpenAI:Endpoint"]
            ?? Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT")
            ?? "").TrimEnd('/');

        _model = configuration["AzureOpenAI__FallbackResponsesModel"]
            ?? configuration["AzureOpenAI:FallbackResponsesModel"]
            ?? "gpt-5.4-pro";

        _apiVersion = configuration["AzureOpenAI__ResponsesApiVersion"]
            ?? configuration["AzureOpenAI:ResponsesApiVersion"]
            ?? "2025-03-01-preview";

        var apiKey = configuration["AzureOpenAI__ApiKey"]
            ?? configuration["AzureOpenAI:ApiKey"]
            ?? Environment.GetEnvironmentVariable("AZURE_OPENAI_API_KEY")
            ?? "";

        _configured = !string.IsNullOrEmpty(_endpoint) && !string.IsNullOrEmpty(apiKey);
        if (_configured)
        {
            _http.DefaultRequestHeaders.Remove("api-key");
            _http.DefaultRequestHeaders.Add("api-key", apiKey);
            _logger.LogInformation("GptResponsesFallbackService ready (endpoint {Endpoint}, model {Model})", _endpoint, _model);
        }
        else
        {
            _logger.LogWarning("GptResponsesFallbackService: endpoint or API key missing — fallback path unavailable");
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
        if (!_configured)
        {
            _logger.LogWarning("[{Persona}] gpt-5.4-pro fallback not configured", persona.Name);
            return BuildErrorMessage(persona);
=======
        var (success, text, _) = await TryGetFallbackResponseAsync(persona, userMessage, userName, conversationId, cancellationToken);
        return success ? text : BuildErrorMessage(persona);
    }

    /// <summary>
    /// Same call as <see cref="GetResponseAsync(AgentPersona,string,string,string,CancellationToken)"/> but
    /// reports success/failure plus a classified <see cref="ModelFailure"/>, so the primary/fallback
    /// composite can publish an accurate both-models-failed event to the EventBus.
    /// </summary>
    public async Task<(bool Success, string Text, ModelFailure? Failure)> TryGetFallbackResponseAsync(
        AgentPersona persona, string userMessage, string userName,
        string conversationId, CancellationToken cancellationToken = default)
    {
        if (!_configured)
        {
            _logger.LogWarning("[{Persona}] gpt-5.4-pro fallback not configured", persona.Name);
            return (false, string.Empty, new ModelFailure(
                ModelFailureCategory.NotConfigured, _model,
                "AzureOpenAI__Endpoint or AzureOpenAI__ApiKey missing"));
>>>>>>> origin/main
        }

        for (var attempt = 1; attempt <= MaxTransientRetries; attempt++)
        {
            try
            {
                var history = await _memory.GetConversationHistoryAsync(conversationId, persona.Name);
                var input = new List<object> { new { role = "system", content = BuildSystemPrompt(persona) } };
                foreach (var m in history)
                {
                    var (role, msgText) = MapMessage(m);
                    if (role is null || string.IsNullOrWhiteSpace(msgText)) continue;
                    input.Add(new { role, content = msgText });
                }
                input.Add(new { role = "user", content = $"[{userName}]: {userMessage}" });

                var payload = new { model = _model, input };

                using var req = new HttpRequestMessage(HttpMethod.Post,
                    $"{_endpoint}/openai/responses?api-version={_apiVersion}")
                {
                    Content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
                };

                using var resp = await _http.SendAsync(req, cancellationToken);
                var raw = await resp.Content.ReadAsStringAsync(cancellationToken);

                if (!resp.IsSuccessStatusCode)
                {
                    if (attempt < MaxTransientRetries && IsTransient((int)resp.StatusCode))
                    {
                        _logger.LogWarning("[{Persona}] gpt-5.4-pro transient {Status} (attempt {Attempt}) — retrying",
                            persona.Name, (int)resp.StatusCode, attempt);
                        await Task.Delay(TimeSpan.FromMilliseconds(500 * attempt), cancellationToken);
                        continue;
                    }
                    _logger.LogError("[{Persona}] gpt-5.4-pro call failed {Status}: {Body}",
                        persona.Name, (int)resp.StatusCode, Truncate(raw, 400));
<<<<<<< HEAD
                    return BuildErrorMessage(persona);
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
                    _logger.LogError("[{Persona}] gpt-5.4-pro returned empty content: {Body}", persona.Name, Truncate(raw, 300));
<<<<<<< HEAD
                    return BuildErrorMessage(persona);
=======
                    return (false, string.Empty, new ModelFailure(
                        ModelFailureCategory.EmptyContent, _model, Truncate(raw, 300), (int)resp.StatusCode));
>>>>>>> origin/main
                }

                await _memory.AddMessageAsync(conversationId, persona.Name, "user", $"[{userName}]: {userMessage}");
                await _memory.AddMessageAsync(conversationId, persona.Name, "assistant", text);

                _logger.LogInformation("[{Persona}] gpt-5.4-pro fallback response: {Chars} chars", persona.Name, text.Length);
<<<<<<< HEAD
                return text;
=======
                return (true, text, null);
>>>>>>> origin/main
            }
            catch (Exception ex)
            {
                if (attempt < MaxTransientRetries && ex is HttpRequestException or TaskCanceledException)
                {
                    _logger.LogWarning(ex, "[{Persona}] gpt-5.4-pro transient failure (attempt {Attempt}) — retrying", persona.Name, attempt);
                    await Task.Delay(TimeSpan.FromMilliseconds(500 * attempt), cancellationToken);
                    continue;
                }
                _logger.LogError(ex, "[{Persona}] gpt-5.4-pro call failed", persona.Name);
<<<<<<< HEAD
                return BuildErrorMessage(persona);
            }
        }

        return BuildErrorMessage(persona);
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
            _ => (null, text)
        };
    }

    // Responses API output shape: output[] contains "reasoning" + "message" entries;
    // the message entry's content[] contains an "output_text" block with the actual reply.
    private static string ExtractText(string raw)
    {
        using var doc = JsonDocument.Parse(raw);
        if (!doc.RootElement.TryGetProperty("output", out var output) || output.ValueKind != JsonValueKind.Array)
            return string.Empty;

        var sb = new StringBuilder();
        foreach (var item in output.EnumerateArray())
        {
            if (!item.TryGetProperty("type", out var t) || t.GetString() != "message") continue;
            if (!item.TryGetProperty("content", out var content) || content.ValueKind != JsonValueKind.Array) continue;
            foreach (var block in content.EnumerateArray())
            {
                if (block.TryGetProperty("type", out var bt) && bt.GetString() == "output_text"
                    && block.TryGetProperty("text", out var txt))
                    sb.Append(txt.GetString());
            }
        }
        return sb.ToString().Trim();
    }

    private static string BuildSystemPrompt(AgentPersona persona)
    {
        var commandList = string.Join("\n", persona.Commands
            .Where(c => c.Name != "help" && c.Name != "status")
            .Select(c => $"- {c.Name}: {c.Description}"));

        return $"""
            You are {persona.Name}, {persona.Title}, a sovereign KoreNet fleet agent (fallback path, gpt-5.4-pro).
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

    private static string BuildErrorMessage(AgentPersona persona) =>
        $"{persona.Name} hit a temporary issue reaching both the primary and fallback models. Please try again in a moment.";
}
