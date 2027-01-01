using System.Text;
using System.Net.Http.Headers;
using System.Text.Json;
using Azure.Core;
using Azure.Identity;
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
///   AzureAI__ProjectEndpoint              Foundry project endpoint. When set and the persona has a
///                                         Foundry agent (foundry-agents.json), the call goes to that
///                                         agent via agent_reference with an Entra token (workload
///                                         identity). Any agent failure falls back to the model path.
///                                         Without an API key the model path also uses this project
///                                         endpoint with the same Entra token.
/// </summary>
public sealed class GptResponsesFallbackService : IConversationalAIService
{
    private readonly ILogger<GptResponsesFallbackService> _logger;
    private readonly IConversationMemoryService _memory;
    private readonly HttpClient _http;
    private readonly string _endpoint;
    private readonly string _model;
    private readonly string _apiVersion;
    private readonly string _apiKey;
    private readonly bool _useApiKey;
    private readonly string _projectEndpoint;
    private readonly TokenCredential? _credential;

    private static readonly string[] FoundryScopes = { "https://ai.azure.com/.default" };

    private const int MaxTransientRetries = 2;

    public GptResponsesFallbackService(
        ILogger<GptResponsesFallbackService> logger,
        IConversationMemoryService memory,
        IConfiguration configuration,
        IHttpClientFactory httpClientFactory,
        TokenCredential? credential = null)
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

        _apiKey = configuration["AzureOpenAI__ApiKey"]
            ?? configuration["AzureOpenAI:ApiKey"]
            ?? Environment.GetEnvironmentVariable("AZURE_OPENAI_API_KEY")
            ?? "";

        _useApiKey = !string.IsNullOrEmpty(_endpoint) && !string.IsNullOrEmpty(_apiKey);

        _projectEndpoint = (configuration["AzureAI__ProjectEndpoint"]
            ?? configuration["AzureAI:ProjectEndpoint"]
            ?? Environment.GetEnvironmentVariable("FOUNDRY_PROJECT_ENDPOINT")
            ?? "").TrimEnd('/');
        if (!string.IsNullOrEmpty(_projectEndpoint))
        {
            _credential = credential ?? new DefaultAzureCredential();
            _logger.LogInformation("GptResponsesFallbackService Foundry agents enabled (project {Project})", _projectEndpoint);
        }

        if (_useApiKey)
            _logger.LogInformation("GptResponsesFallbackService model path ready (endpoint {Endpoint}, model {Model})", _endpoint, _model);
        else if (_credential is not null)
            _logger.LogInformation("GptResponsesFallbackService model path uses workload identity (model {Model})", _model);
        else
            _logger.LogWarning("GptResponsesFallbackService: no project endpoint and no API key — bot replies unavailable");
    }

    public Task<string> GetResponseAsync(
        AgentPersona persona, string userMessage, string userName,
        CancellationToken cancellationToken = default)
        => GetResponseAsync(persona, userMessage, userName, $"ephemeral:{Guid.NewGuid():N}", cancellationToken);

    public async Task<string> GetResponseAsync(
        AgentPersona persona, string userMessage, string userName,
        string conversationId, CancellationToken cancellationToken = default)
    {
        var agentText = await TryFoundryAgentAsync(persona, userMessage, userName, conversationId, cancellationToken);
        if (agentText is not null)
        {
            await _memory.AddMessageAsync(conversationId, persona.Name, "user", $"[{userName}]: {userMessage}");
            await _memory.AddMessageAsync(conversationId, persona.Name, "assistant", agentText);
            return agentText;
        }

        if (!_useApiKey && _credential is null)
        {
            _logger.LogWarning("[{Persona}] gpt-5.4-pro fallback not configured", persona.Name);
            return BuildErrorMessage(persona);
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

                using var req = new HttpRequestMessage(HttpMethod.Post, _useApiKey
                    ? $"{_endpoint}/openai/responses?api-version={_apiVersion}"
                    : $"{_projectEndpoint}/openai/v1/responses")
                {
                    Content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
                };
                if (_useApiKey)
                {
                    req.Headers.Add("api-key", _apiKey);
                }
                else
                {
                    var token = await _credential!.GetTokenAsync(new TokenRequestContext(FoundryScopes), cancellationToken);
                    req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token.Token);
                }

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
                    return BuildErrorMessage(persona);
                }

                var text = ExtractText(raw);
                if (string.IsNullOrWhiteSpace(text))
                {
                    _logger.LogError("[{Persona}] gpt-5.4-pro returned empty content: {Body}", persona.Name, Truncate(raw, 300));
                    return BuildErrorMessage(persona);
                }

                await _memory.AddMessageAsync(conversationId, persona.Name, "user", $"[{userName}]: {userMessage}");
                await _memory.AddMessageAsync(conversationId, persona.Name, "assistant", text);

                _logger.LogInformation("[{Persona}] gpt-5.4-pro fallback response: {Chars} chars", persona.Name, text.Length);
                return text;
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
                return BuildErrorMessage(persona);
            }
        }

        return BuildErrorMessage(persona);
    }

    /// <summary>
    /// Calls the persona's Foundry prompt agent. Returns null when no agent applies or the call
    /// fails, so the caller falls back to the plain Responses API path.
    /// </summary>
    private async Task<string?> TryFoundryAgentAsync(
        AgentPersona persona, string userMessage, string userName,
        string conversationId, CancellationToken cancellationToken)
    {
        if (_credential is null || string.IsNullOrWhiteSpace(persona.FoundryAgentName))
            return null;

        try
        {
            var history = await _memory.GetConversationHistoryAsync(conversationId, persona.Name);
            var input = new List<object>
            {
                new { type = "message", role = "developer", content = BuildAgentContext(persona) }
            };
            foreach (var m in history)
            {
                var (role, msgText) = MapMessage(m);
                if (role is null || string.IsNullOrWhiteSpace(msgText)) continue;
                input.Add(new { type = "message", role, content = msgText });
            }
            input.Add(new { type = "message", role = "user", content = $"[{userName}]: {userMessage}" });

            var payload = new
            {
                agent_reference = new { type = "agent_reference", name = persona.FoundryAgentName },
                input
            };

            var token = await _credential.GetTokenAsync(new TokenRequestContext(FoundryScopes), cancellationToken);
            using var req = new HttpRequestMessage(HttpMethod.Post, $"{_projectEndpoint}/openai/v1/responses")
            {
                Content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            };
            req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token.Token);

            using var resp = await _http.SendAsync(req, cancellationToken);
            var raw = await resp.Content.ReadAsStringAsync(cancellationToken);
            if (!resp.IsSuccessStatusCode)
            {
                _logger.LogWarning("[{Persona}] Foundry agent {Agent} failed {Status}: {Body} — using model path",
                    persona.Name, persona.FoundryAgentName, (int)resp.StatusCode, Truncate(raw, 300));
                return null;
            }

            var text = ExtractText(raw);
            if (string.IsNullOrWhiteSpace(text))
            {
                _logger.LogWarning("[{Persona}] Foundry agent {Agent} returned empty content — using model path",
                    persona.Name, persona.FoundryAgentName);
                return null;
            }

            _logger.LogInformation("[{Persona}] Foundry agent {Agent} response: {Chars} chars",
                persona.Name, persona.FoundryAgentName, text.Length);
            return text;
        }
        catch (Exception ex) when (ex is not OperationCanceledException || !cancellationToken.IsCancellationRequested)
        {
            _logger.LogWarning(ex, "[{Persona}] Foundry agent {Agent} call failed — using model path",
                persona.Name, persona.FoundryAgentName);
            return null;
        }
    }

    // Per-persona context the agent definition does not carry (its governance and rules do).
    private static string BuildAgentContext(AgentPersona persona)
    {
        var commandList = string.Join("\n", persona.Commands
            .Where(c => c.Name != "help" && c.Name != "status")
            .Select(c => $"- {c.Name}: {c.Description}"));
        var charter = persona.Charter is null ? string.Empty : $"\n\n{persona.Charter}";
        return $"You are {persona.Name}, {persona.Title}. You have full memory of this conversation; " +
               $"build on prior turns naturally.\n\nCapabilities:\n{commandList}{charter}";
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
            {persona.Charter}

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
