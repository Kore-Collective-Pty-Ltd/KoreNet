using System.Text.Json;

namespace FastPass.Module.Services;

/// <summary>Thrown when the debtor/credit pair lacks an active treaty for the requested scope.</summary>
public sealed class TreatyAuthorizationException : Exception
{
    public TreatyAuthorizationException(string message) : base(message) { }
}

/// <summary>Thrown when the treaty authority (Eternal Gateway) cannot be reached — fail closed.</summary>
public sealed class TreatyAuthorityUnavailableException : Exception
{
    public TreatyAuthorityUnavailableException(string message, Exception inner) : base(message, inner) { }
}

public interface ITreatyAuthority
{
    Task<bool> IsAuthorizedAsync(
        string sovereignAId, string sovereignBId, string scope, CancellationToken ct);
}

/// <summary>
/// Eternal Gateway treaty-authority client. Fail-closed: an unreachable
/// registry or a denied answer both block settlement submission.
/// </summary>
public sealed class TreatyAuthorityClient : ITreatyAuthority
{
    private readonly HttpClient _http;
    private readonly ILogger<TreatyAuthorityClient> _logger;

    public TreatyAuthorityClient(HttpClient http, ILogger<TreatyAuthorityClient> logger)
    {
        _http = http;
        _logger = logger;
    }

    public async Task<bool> IsAuthorizedAsync(
        string sovereignAId, string sovereignBId, string scope, CancellationToken ct)
    {
        try
        {
            var path = "/api/v1/treaties/authorized" +
                $"?sovereignA={Uri.EscapeDataString(sovereignAId)}" +
                $"&sovereignB={Uri.EscapeDataString(sovereignBId)}" +
                $"&scope={Uri.EscapeDataString(scope)}";

            using var resp = await _http.GetAsync(path, ct);
            if (!resp.IsSuccessStatusCode)
            {
                _logger.LogWarning(
                    "Treaty authority returned {Status} for {A}<->{B} scope={Scope}",
                    (int)resp.StatusCode, sovereignAId, sovereignBId, scope);
                return false;
            }

            var doc = await resp.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            return doc.TryGetProperty("authorized", out var authorized) && authorized.GetBoolean();
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            _logger.LogError(ex,
                "Treaty authority unavailable for {A}<->{B} scope={Scope} — failing closed.",
                sovereignAId, sovereignBId, scope);
            throw new TreatyAuthorityUnavailableException(
                "Treaty authority is unreachable; settlement cannot proceed without verified treaty authority.", ex);
        }
    }
}
