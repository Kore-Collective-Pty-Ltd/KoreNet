using System.Net.Http.Json;

namespace KoreNet.Companion.Core;

/// <summary>Typed, read-only client for the KoreNet Prime Agent OS control plane.</summary>
public sealed class AgentOsClient
{
    private readonly HttpClient _http;

    public AgentOsClient(HttpClient http) => _http = http;

    public Task<HealthDto?> GetHealthAsync(CancellationToken ct = default) =>
        _http.GetFromJsonAsync<HealthDto>("/health", ct);

    public Task<OverviewDto?> GetOverviewAsync(CancellationToken ct = default) =>
        _http.GetFromJsonAsync<OverviewDto>("/api/v1/gadget/overview", ct);

    public async Task<GraphSearchDto?> SearchAsync(
        string query, int limit = 10, CancellationToken ct = default)
    {
        using var resp = await _http.PostAsJsonAsync(
            "/api/v1/graph/search", new { query, limit }, ct);
        resp.EnsureSuccessStatusCode();
        return await resp.Content.ReadFromJsonAsync<GraphSearchDto>(cancellationToken: ct);
    }
}
