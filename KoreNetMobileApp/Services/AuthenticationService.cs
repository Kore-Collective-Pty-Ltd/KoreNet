using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using KoreNetMobileApp.Models;
using Microsoft.IdentityModel.JsonWebTokens;

namespace KoreNetMobileApp.Services;

public class AuthenticationService : IAuthenticationService
{
    private readonly HttpClient _httpClient;
    private readonly string _baseUrl;
    private readonly JsonSerializerOptions _jsonOptions;
    private string? _currentToken;
    private string? _refreshToken;
    private UserProfile? _currentUser;
    private readonly SecretClient? _secretClient;

    public AuthenticationService(HttpClient httpClient)
    {
        _httpClient = httpClient;
        _baseUrl = Environment.GetEnvironmentVariable("KORENET_API_URL") ?? "https://api.korenet.cloud/api";
        _jsonOptions = new JsonSerializerOptions
        {
            PropertyNameCaseInsensitive = true
        };

        try
        {
            var keyVaultUrl = Environment.GetEnvironmentVariable("KEYVAULT_URL") ?? "https://koreconfigsa.vault.azure.net/";
            var credential = new DefaultAzureCredential();
            _secretClient = new SecretClient(new Uri(keyVaultUrl), credential);
        }
        catch
        {
            _secretClient = null;
        }
    }

    public async Task<AuthenticationResponse?> LoginAsync(string email, string password)
    {
        try
        {
            var request = new AuthenticationRequest
            {
                Email = email,
                Password = password
            };

            var response = await _httpClient.PostAsJsonAsync($"{_baseUrl}/auth/login", request, _jsonOptions);
            
            if (response.IsSuccessStatusCode)
            {
                var authResponse = await response.Content.ReadFromJsonAsync<AuthenticationResponse>(_jsonOptions);
                if (authResponse != null)
                {
                    _currentToken = authResponse.Token;
                    _refreshToken = authResponse.RefreshToken;
                    _currentUser = authResponse.User;
                    
                    await SecureStorage.SetAsync("auth_token", authResponse.Token);
                    if (!string.IsNullOrEmpty(authResponse.RefreshToken))
                    {
                        await SecureStorage.SetAsync("refresh_token", authResponse.RefreshToken);
                    }
                    
                    return authResponse;
                }
            }
            
            return null;
        }
        catch (Exception ex)
        {
            throw new InvalidOperationException($"Login failed: {ex.Message}");
        }
    }

    public async Task<bool> LogoutAsync()
    {
        try
        {
            _currentToken = null;
            _refreshToken = null;
            _currentUser = null;
            
            SecureStorage.Remove("auth_token");
            SecureStorage.Remove("refresh_token");
            
            return await Task.FromResult(true);
        }
        catch
        {
            return false;
        }
    }

    public async Task<string?> GetTokenAsync()
    {
        if (!string.IsNullOrEmpty(_currentToken))
        {
            return _currentToken;
        }

        try
        {
            _currentToken = await SecureStorage.GetAsync("auth_token");
            return _currentToken;
        }
        catch
        {
            return null;
        }
    }

    public async Task<bool> IsAuthenticatedAsync()
    {
        var token = await GetTokenAsync();
        if (string.IsNullOrEmpty(token))
        {
            return false;
        }

        try
        {
            var handler = new JsonWebTokenHandler();
            var jwtToken = handler.ReadJsonWebToken(token);
            return jwtToken.ValidTo > DateTime.UtcNow;
        }
        catch
        {
            return false;
        }
    }

    public async Task<UserProfile?> GetCurrentUserAsync()
    {
        if (_currentUser != null)
        {
            return _currentUser;
        }

        var token = await GetTokenAsync();
        if (string.IsNullOrEmpty(token))
        {
            return null;
        }

        try
        {
            var handler = new JsonWebTokenHandler();
            var jwtToken = handler.ReadJsonWebToken(token);
            
            _currentUser = new UserProfile
            {
                Email = jwtToken.Claims.FirstOrDefault(c => c.Type == "email")?.Value ?? string.Empty,
                Name = jwtToken.Claims.FirstOrDefault(c => c.Type == "name")?.Value ?? string.Empty,
                Role = jwtToken.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "User",
                IsSuperAdmin = jwtToken.Claims.Any(c => c.Type == "role" && c.Value == "SuperAdmin")
            };
            
            return _currentUser;
        }
        catch
        {
            return null;
        }
    }

    public async Task<bool> RefreshTokenAsync()
    {
        try
        {
            var refreshToken = await SecureStorage.GetAsync("refresh_token");
            if (string.IsNullOrEmpty(refreshToken))
            {
                return false;
            }

            var response = await _httpClient.PostAsJsonAsync($"{_baseUrl}/auth/refresh", new { refreshToken }, _jsonOptions);
            
            if (response.IsSuccessStatusCode)
            {
                var authResponse = await response.Content.ReadFromJsonAsync<AuthenticationResponse>(_jsonOptions);
                if (authResponse != null)
                {
                    _currentToken = authResponse.Token;
                    await SecureStorage.SetAsync("auth_token", authResponse.Token);
                    return true;
                }
            }
            
            return false;
        }
        catch
        {
            return false;
        }
    }

    private string GenerateHmacSignature(string data, string key)
    {
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(key));
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(data));
        return Convert.ToBase64String(hash);
    }
}
