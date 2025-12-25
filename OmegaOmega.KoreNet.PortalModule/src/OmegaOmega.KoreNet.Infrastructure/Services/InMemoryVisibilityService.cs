using System;
using System.Net.Http;
using System.Net.Http.Json;
using Microsoft.Extensions.Logging;
using OmegaOmega.KoreNet.Core.Domain;
using OmegaOmega.KoreNet.Core.Services;

namespace OmegaOmega.KoreNet.Infrastructure.Services;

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
            return Array.Empty<VisibilityRecord>();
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
                return Array.Empty<VisibilityRecord>();
            }
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Error fetching visibility records from API");
            return Array.Empty<VisibilityRecord>();
        }
    }

    public async Task<IReadOnlyList<VisibilityRecord>> GetByStatusAsync(VisibilityStatus status, CancellationToken cancellationToken = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("API visibility service is not configured - returning empty list");
            return Array.Empty<VisibilityRecord>();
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
                return Array.Empty<VisibilityRecord>();
            }
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Error fetching visibility records by status from API");
            return Array.Empty<VisibilityRecord>();
        }
    }
}
