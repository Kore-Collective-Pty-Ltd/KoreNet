using System.Net.Http.Json;
using Sentinel.OmniView.Console.Models;

namespace Sentinel.OmniView.Console.Services;

/// <summary>
/// HTTP client for fetching KRPT events from the Sentinel KRPT API.
/// </summary>
public sealed class KrptEventsClient
{
    private readonly HttpClient _http;

    public KrptEventsClient(HttpClient http)
    {
        _http = http;
    }

    /// <summary>
    /// Gets the most recent KRPT events from the Sentinel KRPT API.
    /// </summary>
    public async Task<IReadOnlyList<KrptEvent>> GetRecentAsync(int take = 100, CancellationToken ct = default)
    {
        try
        {
            var response = await _http.GetAsync($"/api/krpt/recent?take={take}", ct);
            response.EnsureSuccessStatusCode();
            var data = await response.Content.ReadFromJsonAsync<List<KrptEvent>>(cancellationToken: ct);
            return data ?? new List<KrptEvent>();
        }
        catch (HttpRequestException)
        {
            // Return empty list if KRPT API is unavailable
            return new List<KrptEvent>(); // Production: empty list return
        }
    }
}
