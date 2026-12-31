using System.Net.Http.Json;
using System.Text.Json;
using KoreNetMobileApp.Configuration;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services.Api;
using Microsoft.IdentityModel.JsonWebTokens;

namespace KoreNetMobileApp.Services;

/// <summary>
/// KoreID session service for mobile.
///
/// Tokens live in platform secure storage only. There is deliberately no
/// client-side Key Vault / DefaultAzureCredential here: a mobile device has no
/// workload identity and that client could never authenticate — it was dead
/// code that also suggested secrets could be fetched at runtime. Any secret the
/// app needs is provisioned through enrolment into secure storage.
/// </summary>
public class AuthenticationService : IAuthenticationService
{
    private const string TokenKey = "korenet.auth.access";
    private const string RefreshKey = "korenet.auth.refresh";
    private const string SourceKey = "korenet.auth.source";
    private const string M365RefreshKey = "korenet.auth.m365.refresh";
    private const string M365Source = "m365";

    private readonly HttpClient _httpClient;
    private readonly MobileEnvironmentConfig _config;
    private readonly JsonSerializerOptions _jsonOptions = new() { PropertyNameCaseInsensitive = true };
    private readonly SemaphoreSlim _refreshLock = new(1, 1);

    private string? _currentToken;
    private string? _refreshToken;
    private UserProfile? _currentUser;

    public AuthenticationService(HttpClient httpClient, MobileEnvironmentConfig config)
    {
        _httpClient = httpClient;
        _config = config;
    }

    /// <summary>
    /// Verified contract (probe 2026-10-03): POST {identity}/auth/login with
    /// JSON {username, password}; response carries access_token or token plus
    /// optional refresh_token. The identity host is separate from the API host.
    /// </summary>
    public async Task<AuthenticationResponse?> LoginAsync(string email, string password)
    {
        var response = await _httpClient.PostAsJsonAsync(
            $"{_config.IdentityBaseUrl}/auth/login",
            new AuthenticationRequest { Username = email, Password = password },
            _jsonOptions);

        if (!response.IsSuccessStatusCode) return null;

        var authResponse = await response.Content.ReadFromJsonAsync<AuthenticationResponse>(_jsonOptions);
        if (authResponse is null || string.IsNullOrEmpty(authResponse.EffectiveToken)) return null;

        _currentToken = authResponse.EffectiveToken;
        _refreshToken = authResponse.RefreshToken;
        _currentUser = authResponse.User;

        await SecureStorage.SetAsync(TokenKey, authResponse.EffectiveToken);
        if (!string.IsNullOrEmpty(authResponse.RefreshToken))
            await SecureStorage.SetAsync(RefreshKey, authResponse.RefreshToken);
        SecureStorage.Remove(SourceKey);
        SecureStorage.Remove(M365RefreshKey);

        return authResponse;
    }

    public bool IsMicrosoftSignInAvailable => _config.M365Enabled;

    /// <summary>
    /// Microsoft 365 sign-in: Entra authorization code + PKCE in the system browser
    /// (no client secret, no embedded web view), then the ID token is exchanged at
    /// KoreNet.API — which verifies signature, issuer, audience and tenant — for the
    /// standard KoreNet session token. Returns null when the user cancels or any step
    /// fails validation; the caller never receives a session it cannot trust.
    /// </summary>
    public async Task<AuthenticationResponse?> LoginWithMicrosoftAsync(CancellationToken cancellationToken = default)
    {
        if (!_config.M365Enabled)
            throw new InvalidOperationException("Microsoft 365 sign-in is not configured for this build.");

        var request = EntraPkceRequest.Create();
        WebAuthenticatorResult callback;
        try
        {
            callback = await WebAuthenticator.Default.AuthenticateAsync(new WebAuthenticatorOptions
            {
                Url = request.BuildAuthorizeUri(_config.M365TenantId!, _config.M365ClientId!, _config.M365RedirectUri),
                CallbackUrl = new Uri(_config.M365RedirectUri),
                PrefersEphemeralWebBrowserSession = true
            });
        }
        catch (TaskCanceledException)
        {
            return null;
        }

        var code = request.ValidateCallback(callback.Properties);
        if (code is null) return null;

        var tokens = await RedeemAtEntraAsync(
            request.BuildCodeRedemptionForm(_config.M365ClientId!, _config.M365RedirectUri, code), cancellationToken);
        if (tokens?.IdToken is null || !NonceMatches(tokens.IdToken, request.Nonce)) return null;

        return await ExchangeForKoreNetSessionAsync(tokens, cancellationToken);
    }

    private async Task<EntraTokenResponse?> RedeemAtEntraAsync(Dictionary<string, string> form, CancellationToken cancellationToken)
    {
        using var content = new FormUrlEncodedContent(form);
        using var response = await _httpClient.PostAsync(
            $"{EntraPkceRequest.AuthorityFor(_config.M365TenantId!)}/token", content, cancellationToken);
        if (!response.IsSuccessStatusCode) return null;
        return await response.Content.ReadFromJsonAsync<EntraTokenResponse>(_jsonOptions, cancellationToken);
    }

    private static bool NonceMatches(string idToken, string expectedNonce)
    {
        try
        {
            var nonce = new JsonWebTokenHandler().ReadJsonWebToken(idToken)
                .Claims.FirstOrDefault(c => c.Type == "nonce")?.Value;
            return string.Equals(nonce, expectedNonce, StringComparison.Ordinal);
        }
        catch { return false; }
    }

    private async Task<AuthenticationResponse?> ExchangeForKoreNetSessionAsync(
        EntraTokenResponse tokens, CancellationToken cancellationToken)
    {
        using var response = await _httpClient.PostAsJsonAsync(
            _config.M365ExchangeUrl, new { azureToken = tokens.IdToken }, _jsonOptions, cancellationToken);
        if (!response.IsSuccessStatusCode) return null;

        var session = await response.Content.ReadFromJsonAsync<AuthenticationResponse>(_jsonOptions, cancellationToken);
        if (session is null || string.IsNullOrEmpty(session.EffectiveToken)) return null;

        _currentToken = session.EffectiveToken;
        _refreshToken = null;
        // The exchange returns identity only. The authenticated profile is
        // authoritative for the role displayed by all mobile screens.
        _currentUser = null;
        if (string.IsNullOrEmpty(tokens.RefreshToken))
            SecureStorage.Remove(M365RefreshKey);

        await SecureStorage.SetAsync(TokenKey, session.EffectiveToken);
        SecureStorage.Remove(RefreshKey);
        await SecureStorage.SetAsync(SourceKey, M365Source);
        if (!string.IsNullOrEmpty(tokens.RefreshToken))
            await SecureStorage.SetAsync(M365RefreshKey, tokens.RefreshToken);

        session.User = await GetCurrentUserAsync() ?? session.User;
        return session;
    }

    /// <summary>Silent M365 renewal: Entra refresh token → fresh ID token → KoreNet session.</summary>
    private async Task<bool> RefreshM365SessionAsync()
    {
        if (!_config.M365Enabled) return false;
        string? entraRefresh;
        try { entraRefresh = await SecureStorage.GetAsync(M365RefreshKey); }
        catch { return false; }
        if (string.IsNullOrEmpty(entraRefresh)) return false;

        var tokens = await RedeemAtEntraAsync(EntraPkceRequest.BuildRefreshForm(_config.M365ClientId!, entraRefresh), CancellationToken.None);
        if (tokens?.IdToken is null) return false;
        tokens.RefreshToken ??= entraRefresh;
        return await ExchangeForKoreNetSessionAsync(tokens, CancellationToken.None) is not null;
    }

    private sealed class EntraTokenResponse
    {
        [System.Text.Json.Serialization.JsonPropertyName("id_token")]
        public string? IdToken { get; set; }

        [System.Text.Json.Serialization.JsonPropertyName("refresh_token")]
        public string? RefreshToken { get; set; }
    }

    public async Task<bool> LogoutAsync()
    {
        try
        {
            // Best-effort server-side revocation; local sign-out always succeeds.
            var token = await GetTokenAsync();
            if (!string.IsNullOrEmpty(token))
            {
                // Logout lives on the identity host (id.* / korenet-infrastructure-fastapi).
                // POST {identity}/auth/logout with the bearer token + refresh_token body;
                // both jtis are revoked and the revocation persists across workers/replicas.
                var refreshToken = _refreshToken ?? await SecureStorage.GetAsync(RefreshKey);
                using var request = new HttpRequestMessage(HttpMethod.Post, $"{_config.IdentityBaseUrl}/auth/logout")
                {
                    Content = JsonContent.Create(new { refresh_token = refreshToken ?? "" })
                };
                request.Headers.Authorization = new("Bearer", token);
                await _httpClient.SendAsync(request);
            }
        }
        catch { /* server revocation is best-effort */ }
        finally
        {
            _currentToken = null;
            _refreshToken = null;
            _currentUser = null;
            SecureStorage.Remove(TokenKey);
            SecureStorage.Remove(RefreshKey);
            SecureStorage.Remove(SourceKey);
            SecureStorage.Remove(M365RefreshKey);
        }

        return true;
    }

    public async Task<string?> GetTokenAsync()
    {
        if (!string.IsNullOrEmpty(_currentToken)) return _currentToken;
        try
        {
            _currentToken = await SecureStorage.GetAsync(TokenKey);
            return _currentToken;
        }
        catch { return null; }
    }

    public async Task<bool> IsAuthenticatedAsync()
    {
        var token = await GetTokenAsync();
        if (string.IsNullOrEmpty(token)) return false;
        try
        {
            var jwt = new JsonWebTokenHandler().ReadJsonWebToken(token);
            return jwt.ValidTo > DateTime.UtcNow;
        }
        catch { return false; }
    }

    public async Task<UserProfile?> GetCurrentUserAsync()
    {
        if (_currentUser is not null) return _currentUser;

        var token = await GetTokenAsync();
        if (string.IsNullOrEmpty(token)) return null;

        try
        {
            if (await SecureStorage.GetAsync(SourceKey) == M365Source)
            {
                if (!_config.M365Enabled) return null;
                var profileUrl = new Uri(new Uri(_config.M365ExchangeUrl!), "profile");
                using var request = new HttpRequestMessage(HttpMethod.Get, profileUrl);
                request.Headers.Authorization = new("Bearer", token);
                using var response = await _httpClient.SendAsync(request);
                if (!response.IsSuccessStatusCode) return null;

                var profile = await response.Content.ReadFromJsonAsync<MobileSsoProfile>(_jsonOptions);
                if (profile is null || token != _currentToken) return null;
                return _currentUser = profile.ToUser();
            }

            var jwt = new JsonWebTokenHandler().ReadJsonWebToken(token);
            _currentUser = new UserProfile
            {
                Email = jwt.Claims.FirstOrDefault(c => c.Type == "email")?.Value ?? string.Empty,
                Name = jwt.Claims.FirstOrDefault(c => c.Type == "name")?.Value ?? string.Empty,
                Role = jwt.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "User",
                IsSuperAdmin = jwt.Claims.Any(c => c.Type == "role" && c.Value == "SuperAdmin")
            };
            return _currentUser;
        }
        catch { return null; }
    }

    /// <summary>Single-flight refresh — concurrent callers share one renewal.</summary>
    public async Task<bool> RefreshTokenAsync()
    {
        await _refreshLock.WaitAsync();
        try
        {
            string? source = null;
            try { source = await SecureStorage.GetAsync(SourceKey); }
            catch { /* treat as KoreID session */ }
            if (source == M365Source) return await RefreshM365SessionAsync();

            var refreshToken = _refreshToken;
            if (string.IsNullOrEmpty(refreshToken))
            {
                try { refreshToken = await SecureStorage.GetAsync(RefreshKey); }
                catch { return false; }
            }
            if (string.IsNullOrEmpty(refreshToken)) return false;

            // Verified contract: refresh_token travels as a query parameter.
            var response = await _httpClient.PostAsJsonAsync(
                $"{_config.IdentityBaseUrl}/auth/refresh?refresh_token={Uri.EscapeDataString(refreshToken)}",
                new { }, _jsonOptions);
            if (!response.IsSuccessStatusCode) return false;

            var authResponse = await response.Content.ReadFromJsonAsync<AuthenticationResponse>(_jsonOptions);
            if (authResponse is null || string.IsNullOrEmpty(authResponse.EffectiveToken)) return false;

            _currentToken = authResponse.EffectiveToken;
            _refreshToken = authResponse.RefreshToken ?? refreshToken;
            _currentUser = authResponse.User ?? _currentUser;

            await SecureStorage.SetAsync(TokenKey, authResponse.EffectiveToken);
            if (!string.IsNullOrEmpty(authResponse.RefreshToken))
                await SecureStorage.SetAsync(RefreshKey, authResponse.RefreshToken);

            return true;
        }
        catch { return false; }
        finally { _refreshLock.Release(); }
    }
}
