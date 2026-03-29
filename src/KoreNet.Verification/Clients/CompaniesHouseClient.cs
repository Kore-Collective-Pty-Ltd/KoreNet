using System.Net.Http.Headers;
using System.Text.Json;
using KoreNet.Verification.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.Verification.Clients;

/// <summary>
/// HTTP client for the UK Companies House REST API.
/// API docs: https://developer.company-information.service.gov.uk/
/// Free API key required — register at https://developer.company-information.service.gov.uk/
/// </summary>
public class CompaniesHouseClient
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<CompaniesHouseClient> _logger;
    private readonly VerificationOptions _options;

    public CompaniesHouseClient(
        HttpClient httpClient,
        ILogger<CompaniesHouseClient> logger,
        IOptions<VerificationOptions> options)
    {
        _httpClient = httpClient;
        _logger = logger;
        _options = options.Value;

        _httpClient.BaseAddress = new Uri(_options.CompaniesHouseBaseUrl);

        if (!string.IsNullOrEmpty(_options.CompaniesHouseApiKey))
        {
            var authValue = Convert.ToBase64String(
                System.Text.Encoding.ASCII.GetBytes($"{_options.CompaniesHouseApiKey}:"));
            _httpClient.DefaultRequestHeaders.Authorization =
                new AuthenticationHeaderValue("Basic", authValue);
        }
    }

    /// <summary>
    /// Get a company by its Companies House number (e.g., "12345678").
    /// </summary>
    public async Task<CompanyRegistrationRecord?> GetCompanyAsync(
        string companyNumber, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Looking up Companies House company: {CompanyNumber}", companyNumber);

            var response = await _httpClient.GetAsync($"/company/{companyNumber}", ct);

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning(
                    "Companies House lookup failed for {CompanyNumber}: {StatusCode}",
                    companyNumber, response.StatusCode);

                // Distinguish 404 (company genuinely not found) from other errors
                if (response.StatusCode == System.Net.HttpStatusCode.NotFound)
                    return null;

                // For auth failures, rate limits, server errors — return a record
                // with error metadata so the caller can report Error instead of NotFound
                return new CompanyRegistrationRecord
                {
                    RegistrationNumber = companyNumber,
                    RawData =
                    {
                        ["error"] = "true",
                        ["status_code"] = ((int)response.StatusCode).ToString(),
                        ["error_message"] = $"Companies House API returned {(int)response.StatusCode} {response.StatusCode}"
                    }
                };
            }

            var json = await response.Content.ReadAsStringAsync(ct);
            using var doc = JsonDocument.Parse(json);
            var root = doc.RootElement;

            var record = new CompanyRegistrationRecord
            {
                RegistrationNumber = GetStringProperty(root, "company_number") ?? companyNumber,
                CompanyName = GetStringProperty(root, "company_name") ?? string.Empty,
                CompanyType = GetStringProperty(root, "type"),
                Status = GetStringProperty(root, "company_status"),
                RegistrationDate = GetStringProperty(root, "date_of_creation"),
                Country = "United Kingdom",
                Jurisdiction = GetStringProperty(root, "jurisdiction"),
                IsActive = GetStringProperty(root, "company_status") == "active"
            };

            if (root.TryGetProperty("registered_office_address", out var address))
            {
                var addressParts = new List<string>();
                foreach (var field in new[] { "address_line_1", "address_line_2", "locality", "region", "postal_code", "country" })
                {
                    var val = GetStringProperty(address, field);
                    if (!string.IsNullOrEmpty(val))
                        addressParts.Add(val);
                }
                record.RegisteredAddress = string.Join(", ", addressParts);
            }

            record.RawData["source"] = "Companies House API";
            record.RawData["api_url"] = $"{_options.CompaniesHouseBaseUrl}/company/{companyNumber}";

            return record;
        }
        catch (OperationCanceledException)
        {
            throw;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error looking up Companies House company: {CompanyNumber}", companyNumber);
            return new CompanyRegistrationRecord
            {
                RegistrationNumber = companyNumber,
                RawData =
                {
                    ["error"] = "true",
                    ["error_message"] = $"Companies House lookup failed: {ex.Message}"
                }
            };
        }
    }

    /// <summary>
    /// Search for companies by name.
    /// </summary>
    public async Task<List<CompanyRegistrationRecord>> SearchAsync(
        string query, int maxResults = 10, CancellationToken ct = default)
    {
        var results = new List<CompanyRegistrationRecord>();

        try
        {
            _logger.LogInformation("Searching Companies House for: {Query}", query);

            var response = await _httpClient.GetAsync(
                $"/search/companies?q={Uri.EscapeDataString(query)}&items_per_page={maxResults}", ct);

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning("Companies House search failed: {StatusCode}", response.StatusCode);
                return results;
            }

            var json = await response.Content.ReadAsStringAsync(ct);
            using var doc = JsonDocument.Parse(json);

            if (doc.RootElement.TryGetProperty("items", out var items))
            {
                foreach (var item in items.EnumerateArray())
                {
                    results.Add(new CompanyRegistrationRecord
                    {
                        RegistrationNumber = GetStringProperty(item, "company_number") ?? string.Empty,
                        CompanyName = GetStringProperty(item, "title") ?? string.Empty,
                        CompanyType = GetStringProperty(item, "company_type"),
                        Status = GetStringProperty(item, "company_status"),
                        RegistrationDate = GetStringProperty(item, "date_of_creation"),
                        Country = "United Kingdom",
                        IsActive = GetStringProperty(item, "company_status") == "active"
                    });
                }
            }
        }
        catch (OperationCanceledException)
        {
            throw;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error searching Companies House: {Query}", query);
        }

        return results;
    }

    /// <summary>
    /// Get directors/officers for a company.
    /// </summary>
    public async Task<List<CompanyDirector>> GetOfficersAsync(
        string companyNumber, CancellationToken ct = default)
    {
        var directors = new List<CompanyDirector>();

        try
        {
            var response = await _httpClient.GetAsync(
                $"/company/{companyNumber}/officers", ct);

            if (!response.IsSuccessStatusCode)
                return directors;

            var json = await response.Content.ReadAsStringAsync(ct);
            using var doc = JsonDocument.Parse(json);

            if (doc.RootElement.TryGetProperty("items", out var items))
            {
                foreach (var item in items.EnumerateArray())
                {
                    directors.Add(new CompanyDirector
                    {
                        Name = GetStringProperty(item, "name") ?? string.Empty,
                        Role = GetStringProperty(item, "officer_role"),
                        AppointedDate = GetStringProperty(item, "appointed_on"),
                        ResignedDate = GetStringProperty(item, "resigned_on"),
                        IsActive = string.IsNullOrEmpty(GetStringProperty(item, "resigned_on"))
                    });
                }
            }
        }
        catch (OperationCanceledException)
        {
            throw;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting officers for {CompanyNumber}", companyNumber);
        }

        return directors;
    }

    private static string? GetStringProperty(JsonElement element, string propertyName)
    {
        return element.TryGetProperty(propertyName, out var prop) && prop.ValueKind == JsonValueKind.String
            ? prop.GetString()
            : null;
    }
}
