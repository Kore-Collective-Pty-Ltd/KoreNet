using System.Net.Http.Headers;

namespace FleetToolsClient.Security;

/// <summary>
/// Attaches the fleet API credential to every outbound request. The key is
/// resolved from <see cref="FleetToolsOptions.ApiKey"/> or the
/// KORENET_API_KEY environment variable — never inline. When no credential
/// is configured the handler throws before the request leaves the process:
/// fleet APIs reject unauthenticated callers anyway, so failing closed at
/// the client is the honest behaviour.
/// </summary>
internal sealed class FleetToolsAuthHandler : DelegatingHandler
{
    private readonly string? _apiKey;

    public FleetToolsAuthHandler(FleetToolsOptions options)
    {
        _apiKey = options.ApiKey
            ?? Environment.GetEnvironmentVariable("KORENET_API_KEY");
    }

    protected override Task<HttpResponseMessage> SendAsync(
        HttpRequestMessage request, CancellationToken cancellationToken)
    {
        if (string.IsNullOrEmpty(_apiKey))
        {
            throw new HttpRequestException(
                "FleetTools API credential not configured — refusing to send " +
                "unauthenticated request. Set FleetTools:ApiKey or " +
                "KORENET_API_KEY.");
        }

        request.Headers.Authorization =
            new AuthenticationHeaderValue("Bearer", _apiKey);
        return base.SendAsync(request, cancellationToken);
    }
}
