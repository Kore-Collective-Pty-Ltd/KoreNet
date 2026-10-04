using System.Net.Http.Json;
using System.Text.Json;
using KoreNetMobileApp.Configuration;
using KoreNetMobileApp.Models;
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

        return authResponse;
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
