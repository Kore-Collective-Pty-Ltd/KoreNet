using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace DevinAI.Integration.Module.Services;

/// <summary>
/// Resolved configuration for the upstream Devin (Cognition) agent API.
/// Mirrors the resolution order used by KoreNet.API AgentPostureController:
/// DEVIN_API_KEY -&gt; DEVIN_TOKEN -&gt; Devin:ApiKey, and
/// Devin:BaseUrl -&gt; DEVIN_API_URL -&gt; https://api.devin.ai.
/// </summary>
public sealed class DevinOptions
{
    public string? ApiKey { get; init; }
    public string BaseUrl { get; init; } = "https://api.devin.ai";
    public string HealthUrl { get; init; } = "https://devin.korenet.cloud/health";

    public bool Configured => !string.IsNullOrWhiteSpace(ApiKey);

    public static DevinOptions FromConfiguration(IConfiguration config)
    {
        var apiKey = Environment.GetEnvironmentVariable("DEVIN_API_KEY")
            ?? Environment.GetEnvironmentVariable("DEVIN_TOKEN")
            ?? config["Devin:ApiKey"];

        var baseUrl = (config["Devin:BaseUrl"]
            ?? Environment.GetEnvironmentVariable("DEVIN_API_URL")
            ?? "https://api.devin.ai").TrimEnd('/');

        var healthUrl = (config["Devin:HealthUrl"]
            ?? "https://devin.korenet.cloud/health").TrimEnd('/');

        return new DevinOptions { ApiKey = apiKey, BaseUrl = baseUrl, HealthUrl = healthUrl };
    }
}

/// <summary>Outcome of a Devin API call: success flag, parsed JSON body (if any), and error detail.</summary>
public readonly record struct DevinApiResult(bool Success, JsonElement Body, string? Error, int StatusCode);

/// <summary>Thin typed client over the upstream Devin agent REST API. Fail-closed: never fabricates data.</summary>
public interface IDevinApiClient
{
    bool Configured { get; }
    Task<(bool Reachable, string Status)> HealthAsync(CancellationToken ct = default);
    Task<DevinApiResult> CreateSessionAsync(string prompt, string? snapshotId, CancellationToken ct = default);
    Task<DevinApiResult> GetSessionAsync(string sessionId, CancellationToken ct = default);
    Task<DevinApiResult> ListSessionsAsync(int limit, CancellationToken ct = default);
    Task<DevinApiResult> SendMessageAsync(string sessionId, string message, CancellationToken ct = default);
}

/// <inheritdoc />
public sealed class DevinApiClient : IDevinApiClient
{
    public const string HttpClientName = "Devin";

    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ILogger<DevinApiClient> _logger;
    private readonly DevinOptions _options;

    private static readonly JsonElement EmptyJson = JsonDocument.Parse("{}").RootElement.Clone();

    public DevinApiClient(
        IHttpClientFactory httpClientFactory,
        IConfiguration config,
        ILogger<DevinApiClient> logger)
    {
        _httpClientFactory = httpClientFactory;
        _logger = logger;
        _options = DevinOptions.FromConfiguration(config);
    }

    public bool Configured => _options.Configured;

    private HttpClient CreateClient()
    {
        var client = _httpClientFactory.CreateClient(HttpClientName);
        client.Timeout = TimeSpan.FromSeconds(30);
        if (_options.Configured)
        {
            client.DefaultRequestHeaders.Authorization =
                new AuthenticationHeaderValue("Bearer", _options.ApiKey);
        }
        return client;
    }

    public async Task<(bool Reachable, string Status)> HealthAsync(CancellationToken ct = default)
    {
        if (!_options.Configured)
        {
            return (false, "not-configured");
        }

        try
        {
            var client = CreateClient();
            client.Timeout = TimeSpan.FromSeconds(10);
            var response = await client.GetAsync($"{_options.BaseUrl}/v1/health", ct);
            if (!response.IsSuccessStatusCode)
            {
                response = await client.GetAsync(_options.HealthUrl, ct);
            }
            return (response.IsSuccessStatusCode, response.StatusCode.ToString());
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Devin health probe failed");
            return (false, ex.Message);
        }
    }

    public Task<DevinApiResult> CreateSessionAsync(string prompt, string? snapshotId, CancellationToken ct = default)
    {
        object payload = snapshotId is null
            ? new { prompt }
            : new { prompt, snapshot_id = snapshotId };
        return SendAsync(HttpMethod.Post, "/v1/sessions", payload, ct);
    }

    public Task<DevinApiResult> GetSessionAsync(string sessionId, CancellationToken ct = default)
        => SendAsync(HttpMethod.Get, $"/v1/session/{Uri.EscapeDataString(sessionId)}", null, ct);

    public Task<DevinApiResult> ListSessionsAsync(int limit, CancellationToken ct = default)
        => SendAsync(HttpMethod.Get, $"/v1/sessions?limit={limit}", null, ct);

    public Task<DevinApiResult> SendMessageAsync(string sessionId, string message, CancellationToken ct = default)
        => SendAsync(HttpMethod.Post, $"/v1/session/{Uri.EscapeDataString(sessionId)}/message", new { message }, ct);

    private async Task<DevinApiResult> SendAsync(
        HttpMethod method, string path, object? body, CancellationToken ct)
    {
        if (!_options.Configured)
        {
            return new DevinApiResult(false, EmptyJson, "DEVIN_API_KEY is not configured", 0);
        }

        try
        {
            var client = CreateClient();
            using var request = new HttpRequestMessage(method, $"{_options.BaseUrl}{path}");
            if (body is not null)
            {
                request.Content = JsonContent.Create(body);
            }

            using var response = await client.SendAsync(request, ct);
            var raw = await response.Content.ReadAsStringAsync(ct);

            JsonElement parsed = EmptyJson;
            if (!string.IsNullOrWhiteSpace(raw))
            {
                try
                {
                    parsed = JsonDocument.Parse(raw).RootElement.Clone();
                }
                catch (JsonException)
                {
                    // Non-JSON body (e.g. plain 204/error text); keep empty object, surface raw in error on failure.
                }
            }

            if (!response.IsSuccessStatusCode)
            {
                var detail = string.IsNullOrWhiteSpace(raw) ? response.ReasonPhrase : raw;
                return new DevinApiResult(false, parsed, $"Devin API {(int)response.StatusCode}: {detail}", (int)response.StatusCode);
            }

            return new DevinApiResult(true, parsed, null, (int)response.StatusCode);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Devin API call failed: {Method} {Path}", method, path);
            return new DevinApiResult(false, EmptyJson, ex.Message, 0);
        }
    }
}
