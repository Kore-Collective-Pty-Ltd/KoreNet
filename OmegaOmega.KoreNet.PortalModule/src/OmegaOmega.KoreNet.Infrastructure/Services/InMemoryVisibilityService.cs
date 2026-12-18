using System;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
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
    private readonly string _lickHmacKey = string.Empty;

    // KoreNet API configuration
    private const string DefaultApiUrl = "https://api.korenet.cloud/api/v1";

    public ApiVisibilityService(ILogger<ApiVisibilityService>? logger = null, HttpClient? httpClient = null)
    {
        _logger = logger;
        _httpClient = httpClient ?? new HttpClient { Timeout = TimeSpan.FromSeconds(30) };

        try
        {
            _apiBaseUrl = Environment.GetEnvironmentVariable("KORENET_API_URL")
                ?? Environment.GetEnvironmentVariable("KoreNet__Api__BaseUrl")
                ?? DefaultApiUrl;

            _lickHmacKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (string.IsNullOrEmpty(_lickHmacKey))
            {
                _logger?.LogWarning("KORE_LICK_HMAC_KEY not configured - visibility API calls will be unsigned and rejected by the API");
            }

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
            var response = await _httpClient.SendAsync(CreateSignedRequest(HttpMethod.Get, $"{_apiBaseUrl}/visibility/records"), cancellationToken);
            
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
            var response = await _httpClient.SendAsync(CreateSignedRequest(HttpMethod.Get, $"{_apiBaseUrl}/visibility/records?status={status}"), cancellationToken);
            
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
    private HttpRequestMessage CreateSignedRequest(HttpMethod method, string url)
    {
        var request = new HttpRequestMessage(method, url);
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        if (!string.IsNullOrEmpty(_lickHmacKey))
        {
            // Must match Common.Fabric.Security.LickHmac.ComputeHexHmac:
            // HMAC-SHA256 hex over (canonicalJson + "\n" + timestamp); GET bodies are empty.
            var dataToSign = "\n" + timestamp;
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(_lickHmacKey));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(dataToSign));
            request.Headers.Add("x-lick-ts", timestamp);
            request.Headers.Add("x-lick-sig", Convert.ToHexString(hash).ToLowerInvariant());
        }
        return request;
    }
}
