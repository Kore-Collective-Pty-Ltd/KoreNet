using Microsoft.Extensions.Logging;

namespace Common.Fabric.Health;

/// <summary>
/// Module health = reachability of the Fabric.Data API the module depends on
/// (<c>GET {root}/health/ready</c>). Any failure, timeout or non-2xx is unhealthy.
/// </summary>
public static class FabricDataReadinessProbe
{
    public static string ReadinessUrl(string fabricApiEndpoint)
    {
        var root = (fabricApiEndpoint ?? string.Empty).TrimEnd('/');
        if (root.EndsWith("/api/v1", StringComparison.OrdinalIgnoreCase)) root = root[..^"/api/v1".Length];
        return root + "/health/ready";
    }

    public static async Task<bool> ProbeAsync(
        HttpClient http, string fabricApiEndpoint, ILogger logger, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(fabricApiEndpoint)) return false;
        try
        {
            using var cts = CancellationTokenSource.CreateLinkedTokenSource(ct);
            cts.CancelAfter(TimeSpan.FromSeconds(5));
            using var probe = new HttpRequestMessage(HttpMethod.Get, ReadinessUrl(fabricApiEndpoint));
            using var response = await http.SendAsync(probe, cts.Token);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or InvalidOperationException or UriFormatException)
        {
            logger.LogWarning(ex, "Fabric.Data readiness probe failed");
            return false;
        }
    }
}
