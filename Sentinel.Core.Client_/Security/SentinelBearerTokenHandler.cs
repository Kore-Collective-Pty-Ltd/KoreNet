using System.Net.Http.Headers;

namespace Sentinel.Core.Security;

/// <summary>
/// Attaches a bearer token to outbound Sentinel API calls. The token is
/// resolved through an injected provider delegate — WASM-safe (the host
/// supplies it from AuthenticationState/local session, never a baked-in
/// key). When the provider returns null the request proceeds anonymous;
/// the API enforces authorization server-side.
/// </summary>
public sealed class SentinelBearerTokenHandler : DelegatingHandler
{
    private readonly Func<CancellationToken, Task<string?>> _tokenProvider;

    public SentinelBearerTokenHandler(
        Func<CancellationToken, Task<string?>> tokenProvider)
    {
        _tokenProvider = tokenProvider;
    }

    protected override async Task<HttpResponseMessage> SendAsync(
        HttpRequestMessage request, CancellationToken cancellationToken)
    {
        var token = await _tokenProvider(cancellationToken).ConfigureAwait(false);
        if (!string.IsNullOrEmpty(token))
        {
            request.Headers.Authorization =
                new AuthenticationHeaderValue("Bearer", token);
        }
        return await base.SendAsync(request, cancellationToken);
    }
}
