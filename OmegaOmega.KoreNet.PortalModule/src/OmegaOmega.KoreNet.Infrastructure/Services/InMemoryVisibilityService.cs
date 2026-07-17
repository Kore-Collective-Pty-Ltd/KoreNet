using System;
using System.Net.Http;
using System.Net.Http.Json;
using Microsoft.Extensions.Logging;
using OmegaOmega.KoreNet.Core.Domain;
using OmegaOmega.KoreNet.Core.Services;

namespace OmegaOmega.KoreNet.Infrastructure.Services;

/// <summary>
/// In-memory visibility service for testing and development.
/// </summary>
public sealed class InMemoryVisibilityService : IVisibilityService
{
    private readonly List<VisibilityRecord> _records = new()
    {
        new VisibilityRecord { BankName = "JPMorgan", RailName = "SWIFT", Channel = "MT103", Amount = 100000m, Currency = "USD", Status = VisibilityStatus.VisibleToCustomer, InitiatedAt = DateTimeOffset.UtcNow },
        new VisibilityRecord { BankName = "HSBC", RailName = "SEPA", Channel = "PACS.008", Amount = 50000m, Currency = "EUR", Status = VisibilityStatus.SyncPending, InitiatedAt = DateTimeOffset.UtcNow },
        new VisibilityRecord { BankName = "Barclays", RailName = "ACH", Channel = "NACHA", Amount = 25000m, Currency = "USD", Status = VisibilityStatus.VisibleToCustomer, InitiatedAt = DateTimeOffset.UtcNow }
    };

    public Task<IReadOnlyList<VisibilityRecord>> GetAllAsync(CancellationToken cancellationToken = default)
        => Task.FromResult<IReadOnlyList<VisibilityRecord>>(_records.AsReadOnly());

    public Task<IReadOnlyList<VisibilityRecord>> GetByStatusAsync(VisibilityStatus status, CancellationToken cancellationToken = default)
        => Task.FromResult<IReadOnlyList<VisibilityRecord>>(_records.Where(r => r.Status == status).ToList().AsReadOnly());
}

/// <summary>
/// Production visibility service that fetches data from KoreNet API.
/// </summary>
public sealed class ApiVisibilityService : IVisibilityService
{
    private readonly ILogger<ApiVisibilityService>? _logger;
    private readonly HttpClient _httpClient;
    private readonly string _apiBaseUrl;
    private readonly bool _isConfigured;

    // KoreNet API configuration
    private const string DefaultApiUrl = "https://api.korenet.cloud/api/v1";

    public ApiVisibilityService(ILogger<ApiVisibilityService>? logger = null, HttpClient? httpClient = null)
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
            _logger?.LogInformation("ApiVisibilityService initialized with API {ApiUrl}", _apiBaseUrl);
        }
        catch (Exception ex)
        {
            _logger?.LogWarning(ex, "Failed to initialize API visibility service");
            _isConfigured = false;
        }
    }

    public async Task<IReadOnlyList<VisibilityRecord>> GetAllAsync(CancellationToken cancellationToken = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("API visibility service is not configured - returning empty list");
            return Array.Empty<VisibilityRecord>(); // Production: empty array return
        }

        try
        {
            var response = await _httpClient.GetAsync($"{_apiBaseUrl}/visibility/records", cancellationToken);
            
            if (response.IsSuccessStatusCode)
            {
                var records = await response.Content.ReadFromJsonAsync<List<VisibilityRecord>>(cancellationToken: cancellationToken);
                _logger?.LogDebug("Retrieved {Count} visibility records from API", records?.Count ?? 0);
                return records?.AsReadOnly() ?? (IReadOnlyList<VisibilityRecord>)Array.Empty<VisibilityRecord>();
            }
            else
            {
                _logger?.LogWarning("Failed to get visibility records from API: {StatusCode} - {Reason}", 
                    response.StatusCode, response.ReasonPhrase);
                return Array.Empty<VisibilityRecord>(); // Production: empty array return
            }
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Error fetching visibility records from API");
            return Array.Empty<VisibilityRecord>(); // Production: empty array return
        }
    }

    public async Task<IReadOnlyList<VisibilityRecord>> GetByStatusAsync(VisibilityStatus status, CancellationToken cancellationToken = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("API visibility service is not configured - returning empty list");
            return Array.Empty<VisibilityRecord>(); // Production: empty array return
        }

        try
        {
            var response = await _httpClient.GetAsync($"{_apiBaseUrl}/visibility/records?status={status}", cancellationToken);
            
            if (response.IsSuccessStatusCode)
            {
                var records = await response.Content.ReadFromJsonAsync<List<VisibilityRecord>>(cancellationToken: cancellationToken);
                _logger?.LogDebug("Retrieved {Count} visibility records with status {Status} from API", records?.Count ?? 0, status);
                return records?.AsReadOnly() ?? (IReadOnlyList<VisibilityRecord>)Array.Empty<VisibilityRecord>();
            }
            else
            {
                _logger?.LogWarning("Failed to get visibility records by status from API: {StatusCode} - {Reason}", 
                    response.StatusCode, response.ReasonPhrase);
                return Array.Empty<VisibilityRecord>(); // Production: empty array return
            }
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Error fetching visibility records by status from API");
            return Array.Empty<VisibilityRecord>(); // Production: empty array return
        }
    }
}
