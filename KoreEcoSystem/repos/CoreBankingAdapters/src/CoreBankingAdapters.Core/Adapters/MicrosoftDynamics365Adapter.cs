using System.Net.Http.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace CoreBankingAdapters.Core.Adapters;

/// <summary>
/// Microsoft Dynamics 365 / KoreNet CRM adapter (HTTP API — no stubs).
/// </summary>
public sealed class MicrosoftDynamics365Adapter : ICoreAdapter
{
    private readonly ILogger<MicrosoftDynamics365Adapter> _logger;
    private readonly HttpClient _httpClient;
    private readonly string? _apiEndpoint;
    private readonly string? _apiKey;

    public string AdapterName => "Microsoft Dynamics 365";
    public bool IsConfigured => !string.IsNullOrWhiteSpace(_apiEndpoint);

    public MicrosoftDynamics365Adapter(
        ILogger<MicrosoftDynamics365Adapter> logger,
        IConfiguration configuration,
        HttpClient httpClient)
    {
        _logger = logger;
        _httpClient = httpClient;
        _apiEndpoint = configuration["CRM:ApiEndpoint"]
            ?? configuration["Escalation:Crm:CrmApiEndpoint"]
            ?? "https://crm.korenet.cloud/api/v1";
        _apiKey = FirstNonEmpty(
            configuration["Escalation:Crm:CrmApiKey"],
            configuration["CRM:ApiKey"],
            Environment.GetEnvironmentVariable("CRM_API_KEY"),
            Environment.GetEnvironmentVariable("SENTINEL_BEARER"),
            Environment.GetEnvironmentVariable("SENTINEL-BEARER"));
    }

    public async Task<AdapterHealthResult> HealthCheckAsync(CancellationToken ct = default)
    {
        if (!IsConfigured)
            return new AdapterHealthResult(false, AdapterName,
                "CRM API endpoint not configured.");

        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Get, $"{_apiEndpoint!.TrimEnd('/')}/health");
            ApplyAuth(request);
            var response = await _httpClient.SendAsync(request, ct);
            if (response.IsSuccessStatusCode)
                return new AdapterHealthResult(true, AdapterName, null);

            return new AdapterHealthResult(false, AdapterName,
                $"CRM health returned {(int)response.StatusCode}");
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "CRM health check failed for {Endpoint}", _apiEndpoint);
            return new AdapterHealthResult(false, AdapterName, ex.Message);
        }
    }

    public async Task<PostingResult> PostTransactionAsync(PostingRequest request, CancellationToken ct = default)
    {
        if (!IsConfigured)
            throw new InvalidOperationException($"{AdapterName} adapter not configured. Fail closed.");

        using var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_apiEndpoint!.TrimEnd('/')}/transactions")
        {
            Content = JsonContent.Create(new
            {
                request.AccountId,
                request.Amount,
                request.Currency,
                request.Reference,
                request.Narrative
            })
        };
        ApplyAuth(httpRequest);

        var response = await _httpClient.SendAsync(httpRequest, ct);
        if (!response.IsSuccessStatusCode)
        {
            var error = await response.Content.ReadAsStringAsync(ct);
            return new PostingResult(false, null, error);
        }

        var body = await response.Content.ReadFromJsonAsync<CrmTransactionResponse>(cancellationToken: ct);
        return new PostingResult(true, body?.TransactionId ?? request.Reference, null);
    }

    public Task<BalanceResult> GetBalanceAsync(string accountId, CancellationToken ct = default)
    {
        if (!IsConfigured)
            throw new InvalidOperationException($"{AdapterName} adapter not configured. Fail closed.");

        throw new AdapterFailGateException(AdapterName,
            "Balance query requires CRM account binding — use treasury booking post query service.");
    }

    public Task<GLEntryResult> GetGLEntryAsync(string transactionId, CancellationToken ct = default)
    {
        if (!IsConfigured)
            throw new InvalidOperationException($"{AdapterName} adapter not configured. Fail closed.");

        throw new AdapterFailGateException(AdapterName,
            "GL entry query requires Dynamics case id — use treasury booking post query service.");
    }

    private void ApplyAuth(HttpRequestMessage request)
    {
        if (!string.IsNullOrWhiteSpace(_apiKey))
            request.Headers.Add("X-API-Key", _apiKey);
    }

    private sealed class CrmTransactionResponse
    {
        public string? TransactionId { get; set; }
    }

    private static string? FirstNonEmpty(params string?[] values)
    {
        foreach (var value in values)
        {
            if (!string.IsNullOrWhiteSpace(value))
                return value.Trim();
        }

        return null;
    }
}
