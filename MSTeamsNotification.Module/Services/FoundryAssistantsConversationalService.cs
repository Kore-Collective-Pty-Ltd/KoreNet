using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Conversational AI service backed by Azure AI Foundry Assistants API.
/// History lives entirely server-side in Azure — only the threadId (36 chars) is cached in Redis.
/// This eliminates the fragile full-message-history Redis serialization used by ConversationalAIServiceWithMemory.
/// Each persona's Foundry assistant handles context, token limits, and multi-turn memory natively.
/// </summary>
public sealed class FoundryAssistantsConversationalService : IConversationalAIService
{
    private readonly ILogger<FoundryAssistantsConversationalService> _logger;
    private readonly IDistributedCache _cache;
    private readonly HttpClient _http;
    private readonly string _endpoint;
    private readonly string _apiVersion;

    // Thread IDs are cheap to hold — 30-day sliding expiry means active conversations never expire.
    private static readonly DistributedCacheEntryOptions ThreadCacheOptions = new()
    {
        SlidingExpiration = TimeSpan.FromDays(30)
    };

    private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(800);
    private const int MaxPollAttempts = 75; // ~60 seconds max wait
    private const int MaxTransientRetries = 2;

    private static readonly JsonSerializerOptions JsonOpts = new() { PropertyNameCaseInsensitive = true };

    public FoundryAssistantsConversationalService(
        ILogger<FoundryAssistantsConversationalService> logger,
        IDistributedCache cache,
        IConfiguration configuration,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _cache = cache;
        _http = httpClientFactory.CreateClient("foundry");

        _endpoint = (configuration["AzureOpenAI__Endpoint"]
            ?? configuration["AzureOpenAI:Endpoint"]
            ?? Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT")
            ?? "").TrimEnd('/');

        _apiVersion = configuration["AzureOpenAI__AssistantsApiVersion"]
            ?? configuration["AzureOpenAI:AssistantsApiVersion"]
            ?? "2024-05-01-preview";

        var apiKey = configuration["AzureOpenAI__ApiKey"]
            ?? configuration["AzureOpenAI:ApiKey"]
            ?? Environment.GetEnvironmentVariable("AZURE_OPENAI_API_KEY")
            ?? "";

        if (!string.IsNullOrEmpty(apiKey))
            _http.DefaultRequestHeaders.Add("api-key", apiKey);

        if (!string.IsNullOrEmpty(_endpoint))
            _logger.LogInformation("FoundryAssistantsConversationalService ready (endpoint: {Endpoint}, api-version: {ApiVersion})",
                _endpoint, _apiVersion);
        else
            _logger.LogWarning("FoundryAssistantsConversationalService: no endpoint configured — agents will use fallback responses");
    }

    /// <summary>Stateless one-shot call (no persistent thread). Creates an ephemeral thread per call.</summary>
    public Task<string> GetResponseAsync(
        AgentPersona persona, string userMessage, string userName,
        CancellationToken cancellationToken = default)
        => GetResponseAsync(persona, userMessage, userName, $"ephemeral:{Guid.NewGuid():N}", cancellationToken);

    /// <summary>Stateful call with a persistent thread keyed by <paramref name="conversationId"/>.</summary>
    public async Task<string> GetResponseAsync(
        AgentPersona persona, string userMessage, string userName,
        string conversationId, CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrEmpty(persona.AssistantId) || string.IsNullOrEmpty(_endpoint))
        {
            _logger.LogWarning("[{Persona}] No AssistantId or endpoint — Foundry not available for this persona", persona.Name);
            return BuildUnavailableMessage(persona);
        }

        for (var attempt = 1; attempt <= MaxTransientRetries; attempt++)
        {
            try
            {
                var threadId = await GetOrCreateThreadAsync(conversationId, persona.AssistantId, cancellationToken);

                await AddMessageAsync(threadId, "user", $"[{userName}]: {userMessage}", cancellationToken);

                var response = await CreateAndPollRunAsync(threadId, persona.AssistantId, cancellationToken);

                _logger.LogInformation("[{Persona}] Foundry response: {Chars} chars | thread {ThreadPrefix}…",
                    persona.Name, response.Length, threadId[..Math.Min(12, threadId.Length)]);

                return response;
            }
            catch (Exception ex)
            {
                if (attempt < MaxTransientRetries && IsTransientFoundryFailure(ex))
                {
                    _logger.LogWarning(ex,
                        "[{Persona}] Foundry transient failure (attempt {Attempt}/{MaxAttempts}) for conversation {ConversationId}; retrying",
                        persona.Name,
                        attempt,
                        MaxTransientRetries,
                        conversationId[..Math.Min(20, conversationId.Length)]);

                    await Task.Delay(TimeSpan.FromMilliseconds(500 * attempt), cancellationToken);
                    continue;
                }

                _logger.LogError(ex, "[{Persona}] Foundry Assistants call failed for conversation {ConversationId}",
                    persona.Name, conversationId[..Math.Min(20, conversationId.Length)]);
                return BuildErrorMessage(persona);
            }
        }

        return BuildErrorMessage(persona);
    }

    /// <summary>Removes the cached thread ID so the next message starts a new Foundry thread.</summary>
    public async Task ResetConversationAsync(
        string conversationId, AgentPersona persona, CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrEmpty(persona.AssistantId)) return;

        var key = ThreadKey(conversationId, persona.AssistantId);
        await _cache.RemoveAsync(key, cancellationToken);

        _logger.LogInformation("[{Persona}] Foundry thread reset for conversation {ConversationId}",
            persona.Name, conversationId[..Math.Min(20, conversationId.Length)]);
    }

    // ──────────────────────────────────────────────────────────────────────────────
    // Assistants REST API helpers
    // ──────────────────────────────────────────────────────────────────────────────

    private async Task<string> GetOrCreateThreadAsync(
        string conversationId, string assistantId, CancellationToken ct)
    {
        var key = ThreadKey(conversationId, assistantId);
        var cached = await _cache.GetStringAsync(key, ct);
        if (!string.IsNullOrEmpty(cached))
            return cached;

        var req = new HttpRequestMessage(HttpMethod.Post, $"{_endpoint}/openai/threads?api-version={_apiVersion}");
        req.Content = new StringContent("{}", Encoding.UTF8, "application/json");

        var resp = await _http.SendAsync(req, ct);
        resp.EnsureSuccessStatusCode();

        var body = await resp.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(body);
        var threadId = doc.RootElement.GetProperty("id").GetString()
            ?? throw new InvalidOperationException("Foundry returned no thread ID");

        await _cache.SetStringAsync(key, threadId, ThreadCacheOptions, ct);

        _logger.LogInformation("Created Foundry thread {ThreadId} for conversation {ConversationId}",
            threadId, conversationId[..Math.Min(20, conversationId.Length)]);

        return threadId;
    }

    private async Task AddMessageAsync(string threadId, string role, string content, CancellationToken ct)
    {
        var payload = JsonSerializer.Serialize(new { role, content });
        var req = new HttpRequestMessage(HttpMethod.Post,
            $"{_endpoint}/openai/threads/{threadId}/messages?api-version={_apiVersion}");
        req.Content = new StringContent(payload, Encoding.UTF8, "application/json");

        var resp = await _http.SendAsync(req, ct);
        resp.EnsureSuccessStatusCode();
    }

    private async Task<string> CreateAndPollRunAsync(string threadId, string assistantId, CancellationToken ct)
    {
        // Create the run
        var payload = JsonSerializer.Serialize(new { assistant_id = assistantId });
        var req = new HttpRequestMessage(HttpMethod.Post,
            $"{_endpoint}/openai/threads/{threadId}/runs?api-version={_apiVersion}");
        req.Content = new StringContent(payload, Encoding.UTF8, "application/json");

        var resp = await _http.SendAsync(req, ct);
        resp.EnsureSuccessStatusCode();

        var runBody = await resp.Content.ReadAsStringAsync(ct);
        using var runDoc = JsonDocument.Parse(runBody);
        var runId = runDoc.RootElement.GetProperty("id").GetString()
            ?? throw new InvalidOperationException("Foundry returned no run ID");

        // Poll until terminal status
        for (var i = 0; i < MaxPollAttempts; i++)
        {
            await Task.Delay(PollInterval, ct);

            var pollReq = new HttpRequestMessage(HttpMethod.Get,
                $"{_endpoint}/openai/threads/{threadId}/runs/{runId}?api-version={_apiVersion}");
            var pollResp = await _http.SendAsync(pollReq, ct);
            pollResp.EnsureSuccessStatusCode();

            var pollBody = await pollResp.Content.ReadAsStringAsync(ct);
            using var pollDoc = JsonDocument.Parse(pollBody);
            var status = pollDoc.RootElement.GetProperty("status").GetString();

            _logger.LogDebug("Run {RunPrefix}… status: {Status} (poll {Attempt}/{Max})",
                runId[..Math.Min(12, runId.Length)], status, i + 1, MaxPollAttempts);

            if (status == "completed")
                break;

            if (status is "failed" or "cancelled" or "expired")
            {
                var detail = pollDoc.RootElement.TryGetProperty("last_error", out var errEl)
                    ? errEl.TryGetProperty("message", out var msgEl) ? msgEl.GetString() : status
                    : status;
                throw new InvalidOperationException($"Foundry run ended with status '{status}': {detail}");
            }
        }

        // Retrieve the last assistant message
        var msgReq = new HttpRequestMessage(HttpMethod.Get,
            $"{_endpoint}/openai/threads/{threadId}/messages?api-version={_apiVersion}&limit=1&order=desc");
        var msgResp = await _http.SendAsync(msgReq, ct);
        msgResp.EnsureSuccessStatusCode();

        var msgBody = await msgResp.Content.ReadAsStringAsync(ct);
        using var msgDoc = JsonDocument.Parse(msgBody);
        var data = msgDoc.RootElement.GetProperty("data");

        if (data.GetArrayLength() == 0)
            return "I processed your request but produced no output.";

        var contentArray = data[0].GetProperty("content");
        var sb = new StringBuilder();

        foreach (var part in contentArray.EnumerateArray())
        {
            if (part.TryGetProperty("type", out var typeEl) && typeEl.GetString() == "text"
                && part.TryGetProperty("text", out var textEl)
                && textEl.TryGetProperty("value", out var valueEl))
            {
                sb.AppendLine(valueEl.GetString());
            }
        }

        return sb.ToString().Trim();
    }

    private static string ThreadKey(string conversationId, string assistantId)
        => $"foundry_thread:{conversationId}:{assistantId[..Math.Min(8, assistantId.Length)]}";

    private static string BuildUnavailableMessage(AgentPersona persona)
        => $"**{persona.Name}** is temporarily operating in limited mode — the Azure AI Foundry connection is being configured.\n\n" +
           $"Try `help` or `status` while I come back online.";

    private static string BuildErrorMessage(AgentPersona persona)
        => $"**{persona.Name}** encountered an issue reaching Azure AI Foundry. Please try again in a moment.";

    private static bool IsTransientFoundryFailure(Exception ex)
    {
        var message = ex.Message?.ToLowerInvariant() ?? string.Empty;

        return message.Contains("cancel") ||
               message.Contains("expired") ||
               message.Contains("timeout") ||
               message.Contains("temporar") ||
               message.Contains("throttle") ||
               message.Contains("429") ||
               message.Contains("503") ||
               message.Contains("502") ||
               message.Contains("504");
    }
}
