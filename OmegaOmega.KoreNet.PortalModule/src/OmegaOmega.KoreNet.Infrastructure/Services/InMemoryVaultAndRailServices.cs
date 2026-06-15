using System;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using OmegaOmega.KoreNet.Core.Domain;
using OmegaOmega.KoreNet.Core.Services;

namespace OmegaOmega.KoreNet.Infrastructure.Services;

/// <summary>
/// In-memory vault summary service for testing and development.
/// </summary>
public sealed class InMemoryVaultSummaryService : IVaultSummaryService
{
    private readonly List<VaultSummary> _vaults = new()
    {
        new VaultSummary { Name = "Primary Treasury", Institution = "KoreVault", NominalValue = 1000000.00m, Currency = "USD", ActiveRails = 5, Jurisdictions = 3 },
        new VaultSummary { Name = "Settlement Pool", Institution = "KoreVault", NominalValue = 500000.00m, Currency = "EUR", ActiveRails = 3, Jurisdictions = 2 },
        new VaultSummary { Name = "Reserve Fund", Institution = "KoreVault", NominalValue = 250000.00m, Currency = "GBP", ActiveRails = 2, Jurisdictions = 1 }
    };

    public Task<IReadOnlyList<VaultSummary>> GetAllAsync(CancellationToken cancellationToken = default)
        => Task.FromResult<IReadOnlyList<VaultSummary>>(_vaults.AsReadOnly());
}

/// <summary>
/// In-memory rail summary service for testing and development.
/// </summary>
public sealed class InMemoryRailSummaryService : IRailSummaryService
{
    private readonly List<RailSummary> _rails = new()
    {
        new RailSummary { Name = "SWIFT", Type = "International", Institution = "SWIFT Network", Active = true },
        new RailSummary { Name = "SEPA", Type = "European", Institution = "EBA Clearing", Active = true },
        new RailSummary { Name = "ACH", Type = "Domestic", Institution = "Federal Reserve", Active = true }
    };

    public Task<IReadOnlyList<RailSummary>> GetAllAsync(CancellationToken cancellationToken = default)
        => Task.FromResult<IReadOnlyList<RailSummary>>(_rails.AsReadOnly());
}

/// <summary>
/// Production vault summary service that fetches data from KoreNet API.
/// </summary>
public sealed class ApiVaultSummaryService : IVaultSummaryService
{
    private readonly ILogger<ApiVaultSummaryService>? _logger;
    private readonly HttpClient _httpClient;
    private readonly string _apiBaseUrl;
    private readonly bool _isConfigured;

    // KoreNet API configuration
    private const string DefaultApiUrl = "https://api.korenet.cloud/api/v1";

    public ApiVaultSummaryService(ILogger<ApiVaultSummaryService>? logger = null, HttpClient? httpClient = null)
    {
        _logger = logger;
        _httpClient = httpClient ?? new HttpClient { Timeout = TimeSpan.FromSeconds(30) };

        try
        {
            _apiBaseUrl = Environment.GetEnvironmentVariable("KORENET_API_URL") ?? DefaultApiUrl;
            
            // Add authorization header if token is available
            var token = Environment.GetEnvironmentVariable("KORENET_API_TOKEN");
            if (!string.IsNullOrEmpty(token))
            {
                _httpClient.DefaultRequestHeaders.Authorization = 
                    new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", token);
            }

            _isConfigured = true;
            _logger?.LogInformation("ApiVaultSummaryService initialized with API {ApiUrl}", _apiBaseUrl);
        }
        catch (Exception ex)
        {
            _logger?.LogWarning(ex, "Failed to initialize API vault summary service");
            _isConfigured = false;
        }
    }

    public async Task<IReadOnlyList<VaultSummary>> GetAllAsync(CancellationToken cancellationToken = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("API vault summary service is not configured - returning empty list");
            return Array.Empty<VaultSummary>(); // Production: empty array return
        }

        try
        {
            var response = await _httpClient.GetAsync($"{_apiBaseUrl}/vaults/summary", cancellationToken);
            
            if (response.IsSuccessStatusCode)
            {
                var vaults = await response.Content.ReadFromJsonAsync<List<VaultSummary>>(cancellationToken: cancellationToken);
                _logger?.LogDebug("Retrieved {Count} vault summaries from API", vaults?.Count ?? 0);
                return vaults?.AsReadOnly() ?? (IReadOnlyList<VaultSummary>)Array.Empty<VaultSummary>();
            }
            else
            {
                _logger?.LogWarning("Failed to get vault summaries from API: {StatusCode} - {Reason}", 
                    response.StatusCode, response.ReasonPhrase);
                return Array.Empty<VaultSummary>(); // Production: empty array return
            }
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Error fetching vault summaries from API");
            return Array.Empty<VaultSummary>(); // Production: empty array return
        }
    }
}

/// <summary>
/// Production rail summary service that fetches data from KoreNet API.
/// </summary>
public sealed class ApiRailSummaryService : IRailSummaryService
{
    private readonly ILogger<ApiRailSummaryService>? _logger;
    private readonly HttpClient _httpClient;
    private readonly string _apiBaseUrl;
    private readonly bool _isConfigured;

    // KoreNet API configuration
    private const string DefaultApiUrl = "https://api.korenet.cloud/api/v1";

    public ApiRailSummaryService(ILogger<ApiRailSummaryService>? logger = null, HttpClient? httpClient = null)
    {
        _logger = logger;
        _httpClient = httpClient ?? new HttpClient { Timeout = TimeSpan.FromSeconds(30) };

        try
        {
            _apiBaseUrl = Environment.GetEnvironmentVariable("KORENET_API_URL") ?? DefaultApiUrl;
            
            // Add authorization header if token is available
            var token = Environment.GetEnvironmentVariable("KORENET_API_TOKEN");
            if (!string.IsNullOrEmpty(token))
            {
                _httpClient.DefaultRequestHeaders.Authorization = 
                    new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", token);
            }

            _isConfigured = true;
            _logger?.LogInformation("ApiRailSummaryService initialized with API {ApiUrl}", _apiBaseUrl);
        }
        catch (Exception ex)
        {
            _logger?.LogWarning(ex, "Failed to initialize API rail summary service");
            _isConfigured = false;
        }
    }

    public async Task<IReadOnlyList<RailSummary>> GetAllAsync(CancellationToken cancellationToken = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("API rail summary service is not configured - returning empty list");
            return Array.Empty<RailSummary>(); // Production: empty array return
        }

        try
        {
            var response = await _httpClient.GetAsync($"{_apiBaseUrl}/rails/summary", cancellationToken);
            
            if (response.IsSuccessStatusCode)
            {
                var rails = await response.Content.ReadFromJsonAsync<List<RailSummary>>(cancellationToken: cancellationToken);
                _logger?.LogDebug("Retrieved {Count} rail summaries from API", rails?.Count ?? 0);
                return rails?.AsReadOnly() ?? (IReadOnlyList<RailSummary>)Array.Empty<RailSummary>();
            }
            else
            {
                _logger?.LogWarning("Failed to get rail summaries from API: {StatusCode} - {Reason}", 
                    response.StatusCode, response.ReasonPhrase);
                return Array.Empty<RailSummary>(); // Production: empty array return
            }
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Error fetching rail summaries from API");
            return Array.Empty<RailSummary>(); // Production: empty array return
        }
    }
}
