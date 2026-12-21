using System.Diagnostics;
using System.Text.Json.Nodes;

namespace UmbrellaSnapshotter;

public sealed class OperationalProbeSource(IConfiguration configuration, IHttpClientFactory httpClientFactory)
{
    public async Task<JsonObject> AcquireAsync(CancellationToken cancellationToken)
    {
        var probes = ParseProbes().Take(12).ToArray();
        var entries = new JsonArray();
        var successCount = 0;
        foreach (var (name, uri) in probes)
        {
            var entry = new JsonObject
            {
                ["name"] = name,
                ["url"] = RedactUri(uri),
                ["capturedAtUtc"] = DateTimeOffset.UtcNow.ToString("O")
            };
            var stopwatch = Stopwatch.StartNew();
            try
            {
                using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
                timeout.CancelAfter(TimeSpan.FromSeconds(6));
                var client = httpClientFactory.CreateClient("snapshot-probes");
                using var response = await client.GetAsync(uri, HttpCompletionOption.ResponseHeadersRead, timeout.Token);
                stopwatch.Stop();
                entry["httpStatus"] = (int)response.StatusCode;
                entry["durationMs"] = stopwatch.ElapsedMilliseconds;
                entry["contentType"] = response.Content.Headers.ContentType?.MediaType;
                entry["healthy"] = response.IsSuccessStatusCode;
                entry["status"] = response.IsSuccessStatusCode ? "OK" : "UNHEALTHY";
                if (response.IsSuccessStatusCode) successCount++;
            }
            catch (Exception error) when (error is HttpRequestException or TaskCanceledException or OperationCanceledException or InvalidOperationException)
            {
                stopwatch.Stop();
                entry["durationMs"] = stopwatch.ElapsedMilliseconds;
                entry["healthy"] = false;
                entry["status"] = "UNREACHABLE";
                entry["errorType"] = error.GetType().Name;
            }
            entries.Add(entry);
        }

        return new JsonObject
        {
            ["configured"] = probes.Length,
            ["healthy"] = successCount,
            ["entries"] = entries
        };
    }

    private IEnumerable<(string Name, Uri Uri)> ParseProbes()
    {
        var configured = ConfigurationHelper.FirstNonEmpty(configuration, "SNAPSHOT_HEALTH_PROBES");
        if (!string.IsNullOrWhiteSpace(configured))
        {
            foreach (var part in configured.Split(';', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
            {
                var equals = part.IndexOf('=');
                if (equals <= 0 || equals == part.Length - 1) continue;
                var name = part[..equals].Trim();
                if (name.Length > 64 || name.Any(char.IsControl)) continue;
                if (Uri.TryCreate(part[(equals + 1)..].Trim(), UriKind.Absolute, out var uri) &&
                    (uri.Scheme == Uri.UriSchemeHttp || uri.Scheme == Uri.UriSchemeHttps) && string.IsNullOrEmpty(uri.UserInfo))
                    yield return (name, uri);
            }
            yield break;
        }

        var apiBase = ConfigurationHelper.FirstNonEmpty(configuration, "API_BASE_URL", "UMBRELLA_API_BASE_URL");
        if (Uri.TryCreate(apiBase, UriKind.Absolute, out var apiUri) &&
            (apiUri.Scheme == Uri.UriSchemeHttp || apiUri.Scheme == Uri.UriSchemeHttps))
            yield return ("umbrella-api", new Uri(apiUri, "/health/live"));
    }

    private static string RedactUri(Uri uri)
    {
        var builder = new UriBuilder(uri) { UserName = string.Empty, Password = string.Empty, Query = string.Empty, Fragment = string.Empty };
        return builder.Uri.ToString();
    }
}
