using System;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.Extensions.Logging;
using OmegaOmega.KoreNet.Core.Domain;
using OmegaOmega.KoreNet.Core.Services;

namespace OmegaOmega.KoreNet.Infrastructure.Services;

/// <summary>
/// Production QUEST Hyperledger Quantum service — fetches the spec-backed
/// registry from KoreNet.API (/api/v1/quest-hyperledger/*). When the backend
/// is unreachable the service reports Available=false with the real error —
/// the portal renders UNAVAILABLE rather than fabricated registry panels.
/// </summary>
public sealed class ApiQuestHyperledgerQuantumService : IQuestHyperledgerQuantumService
{
    private static readonly JsonSerializerOptions Json = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        PropertyNameCaseInsensitive = true,
    };

    private readonly ILogger<ApiQuestHyperledgerQuantumService>? _logger;
    private readonly HttpClient _httpClient;
    private readonly string _apiBaseUrl;
    private readonly bool _isConfigured;

    private const string DefaultApiUrl = "https://api.korenet.cloud/api/v1";

    public ApiQuestHyperledgerQuantumService(
        ILogger<ApiQuestHyperledgerQuantumService>? logger = null,
        HttpClient? httpClient = null)
    {
        _logger = logger;
        _httpClient = httpClient ?? new HttpClient { Timeout = TimeSpan.FromSeconds(30) };

        try
        {
            // The quest-hyperledger router mounts under /api/v1 on the unified
            // app; normalise the base so env values with or without the suffix
            // resolve to the same surface.
            var configured = (Environment.GetEnvironmentVariable("KORENET_API_URL") ?? DefaultApiUrl).TrimEnd('/');
            _apiBaseUrl = configured.EndsWith("/api/v1", StringComparison.OrdinalIgnoreCase)
                ? configured
                : $"{configured}/api/v1";
            var token = Environment.GetEnvironmentVariable("KORENET_API_TOKEN");
            if (!string.IsNullOrEmpty(token))
            {
                _httpClient.DefaultRequestHeaders.Authorization =
                    new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", token);
            }
            _isConfigured = true;
            _logger?.LogInformation("ApiQuestHyperledgerQuantumService initialized with API {ApiUrl}", _apiBaseUrl);
        }
        catch (Exception ex)
        {
            _logger?.LogWarning(ex, "Failed to initialize QUEST Hyperledger API client");
            _apiBaseUrl = DefaultApiUrl;
            _isConfigured = false;
        }
    }

    private async Task<T?> GetAsync<T>(string path, CancellationToken ct) where T : class
    {
        var response = await _httpClient.GetAsync($"{_apiBaseUrl}/quest-hyperledger/{path}", ct);
        if (!response.IsSuccessStatusCode)
        {
            throw new InvalidOperationException(
                $"quest-hyperledger/{path} returned HTTP {(int)response.StatusCode}");
        }
        return await response.Content.ReadFromJsonAsync<T>(Json, ct);
    }

    public async Task<QuestHyperledgerState> GetStateAsync(CancellationToken cancellationToken = default)
    {
        if (!_isConfigured)
        {
            return new QuestHyperledgerState { Available = false, Error = "QUEST Hyperledger API client not configured" };
        }

        try
        {
            return new QuestHyperledgerState
            {
                Available = true,
                LiquidityMap = await GetAsync<QuestLiquidityMap>("liquidity-map", cancellationToken),
                Rails = await GetAsync<QuestPaymentRails>("rails", cancellationToken),
                Insurance = await GetAsync<QuestInsuranceWrap>("insurance", cancellationToken),
                Compliance = await GetAsync<QuestCompliancePolicy>("compliance", cancellationToken),
                SmartContracts = await GetAsync<QuestSmartContractProfile>("smart-contracts", cancellationToken),
                Dashboard = await GetAsync<QuestDashboardContract>("dashboard-features", cancellationToken),
                Deployment = await GetAsync<QuestDeploymentRegistry>("deployment", cancellationToken),
            };
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to fetch QUEST Hyperledger state");
            return new QuestHyperledgerState { Available = false, Error = ex.Message };
        }
    }

    public async Task<QuestDiagnostics?> GetDiagnosticsAsync(CancellationToken cancellationToken = default)
    {
        if (!_isConfigured)
        {
            return new QuestDiagnostics
            {
                Overall = "FAIL",
                FailureCount = 1,
                Checks = [new QuestDiagnosticCheck { Check = "api_client", Result = "FAIL", Detail = "QUEST Hyperledger API client not configured" }],
            };
        }

        try
        {
            return await GetAsync<QuestDiagnostics>("diagnostics", cancellationToken);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to fetch QUEST Hyperledger diagnostics");
            return new QuestDiagnostics
            {
                Overall = "FAIL",
                FailureCount = 1,
                Checks = [new QuestDiagnosticCheck { Check = "api_client", Result = "FAIL", Detail = ex.Message }],
            };
        }
    }

    public async Task<QuestConversionQuote?> ConvertAsync(
        decimal amount, string from, string to, CancellationToken cancellationToken = default)
    {
        if (!_isConfigured)
        {
            return new QuestConversionQuote
            {
                Status = "REJECTED",
                From = from,
                To = to,
                Amount = amount,
                Reason = "QUEST Hyperledger API client not configured",
            };
        }

        var response = await _httpClient.PostAsJsonAsync(
            $"{_apiBaseUrl}/quest-hyperledger/convert",
            new { from, to, amount },
            cancellationToken);
        var quote = await response.Content.ReadFromJsonAsync<QuestConversionQuote>(Json, cancellationToken);
        return quote;
    }
}
