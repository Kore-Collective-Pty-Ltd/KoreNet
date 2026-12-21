using System.Security.Cryptography;
using System.Text;

namespace KoreNetMobileApp.Services.Api;

/// <summary>
/// Microsoft 365 (Entra ID) authorization-code + PKCE request material for a
/// public client. Platform-free so the protocol details are unit-testable.
/// </summary>
public sealed record EntraPkceRequest(string CodeVerifier, string CodeChallenge, string State, string Nonce)
{
    /// <summary>Scopes requested: an ID token for the KoreNet exchange plus a refresh token for silent renewal.</summary>
    public const string Scopes = "openid profile email offline_access";

    public static EntraPkceRequest Create()
    {
        var verifier = RandomUrlSafe(64);
        return new EntraPkceRequest(verifier, ComputeChallenge(verifier), RandomUrlSafe(32), RandomUrlSafe(32));
    }

    /// <summary>RFC 7636 S256: BASE64URL(SHA256(ASCII(code_verifier))).</summary>
    public static string ComputeChallenge(string codeVerifier) =>
        Base64Url(SHA256.HashData(Encoding.ASCII.GetBytes(codeVerifier)));

    public static string AuthorityFor(string tenantId) =>
        $"https://login.microsoftonline.com/{Uri.EscapeDataString(tenantId)}/oauth2/v2.0";

    public Uri BuildAuthorizeUri(string tenantId, string clientId, string redirectUri) =>
        new($"{AuthorityFor(tenantId)}/authorize?" + string.Join("&",
            Pair("client_id", clientId),
            Pair("response_type", "code"),
            Pair("response_mode", "query"),
            Pair("redirect_uri", redirectUri),
            Pair("scope", Scopes),
            Pair("code_challenge", CodeChallenge),
            Pair("code_challenge_method", "S256"),
            Pair("state", State),
            Pair("nonce", Nonce),
            Pair("prompt", "select_account")));

    public Dictionary<string, string> BuildCodeRedemptionForm(string clientId, string redirectUri, string code) => new()
    {
        ["client_id"] = clientId,
        ["grant_type"] = "authorization_code",
        ["code"] = code,
        ["redirect_uri"] = redirectUri,
        ["code_verifier"] = CodeVerifier,
        ["scope"] = Scopes,
    };

    public static Dictionary<string, string> BuildRefreshForm(string clientId, string refreshToken) => new()
    {
        ["client_id"] = clientId,
        ["grant_type"] = "refresh_token",
        ["refresh_token"] = refreshToken,
        ["scope"] = Scopes,
    };

    /// <summary>
    /// Validates the browser callback. Returns the authorization code, or null when
    /// the state does not match (CSRF / injected response) or Entra reported an error.
    /// </summary>
    public string? ValidateCallback(IReadOnlyDictionary<string, string> callbackProperties)
    {
        if (callbackProperties.ContainsKey("error")) return null;
        if (!callbackProperties.TryGetValue("state", out var state)
            || !CryptographicOperations.FixedTimeEquals(Encoding.UTF8.GetBytes(state), Encoding.UTF8.GetBytes(State)))
            return null;
        return callbackProperties.TryGetValue("code", out var code) && !string.IsNullOrWhiteSpace(code) ? code : null;
    }

    private static string Pair(string key, string value) => $"{key}={Uri.EscapeDataString(value)}";

    private static string RandomUrlSafe(int byteCount) => Base64Url(RandomNumberGenerator.GetBytes(byteCount));

    private static string Base64Url(byte[] bytes) =>
        Convert.ToBase64String(bytes).TrimEnd('=').Replace('+', '-').Replace('/', '_');
}
