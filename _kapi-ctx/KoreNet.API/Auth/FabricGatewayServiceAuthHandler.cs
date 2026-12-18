using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreNet.API.Auth;

/// <summary>
/// Attaches a self-minted HS256 service JWT to outbound FabricGateway calls.
///
/// The FabricGateway named client calls back into this API's own
/// /api/accounts/* routes, which are [Authorize]-gated. The orchestrator does
/// not forward the caller's token, so the service mints a short-lived token
/// from the same secret chain the JWT bearer validator uses. If no secret is
/// configured the request is sent unauthenticated and fails closed upstream.
/// </summary>
public sealed class FabricGatewayServiceAuthHandler : DelegatingHandler
{
    private static readonly string? Secret = ResolveSecret();

    private static string? ResolveSecret()
        => Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
           ?? Environment.GetEnvironmentVariable("JWT__SecretKey")
           ?? Environment.GetEnvironmentVariable("JwtValidation__SecretKey")
           ?? Environment.GetEnvironmentVariable("JWT_SECRET")
           ?? Environment.GetEnvironmentVariable("JWT_SECRET_KEY");

    protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
    {
        if (Secret is { Length: > 0 } secret && request.Headers.Authorization is null)
        {
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", MintToken(secret));
        }
        return base.SendAsync(request, cancellationToken);
    }

    private static string MintToken(string secret)
    {
        var keyBytes = global::Common.Fabric.Auth.JwtValidationOptions.GetKeyBytes(secret);
        var now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

        string B64u(string json) => Base64UrlEncode(Encoding.UTF8.GetBytes(json));
        var header = B64u(JsonSerializer.Serialize(new { alg = "HS256", typ = "JWT" }));
        var payload = B64u(JsonSerializer.Serialize(new
        {
            iss = "korenet.cloud",
            aud = "api.korenet.cloud",
            sub = "korenet-api-fabric-gateway",
            roles = new[] { "orchestration_operator" },
            iat = now,
            nbf = now,
            exp = now + 300
        }));
        var signingInput = $"{header}.{payload}";
        var signature = Base64UrlEncode(
            HMACSHA256.HashData(keyBytes, Encoding.ASCII.GetBytes(signingInput)));
        return $"{signingInput}.{signature}";
    }

    private static string Base64UrlEncode(byte[] data)
        => Convert.ToBase64String(data).TrimEnd('=').Replace('+', '-').Replace('/', '_');
}
