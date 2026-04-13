using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace Common.Fabric.Genesis.Reconcile
{
    /// <summary>
    /// CoreLedger data service implementation.
    /// Fetches transaction data from CoreLedger API.
    /// </summary>
    public class CoreLedgerDataService : ICoreLedgerDataService
    {
        private readonly ILogger<CoreLedgerDataService> _logger;
        private readonly HttpClient _httpClient;
        private readonly GenesisReconcileConfig _config;
        private static readonly JsonSerializerOptions JsonOptions = new()
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            PropertyNameCaseInsensitive = true
        };

        public CoreLedgerDataService(
            ILogger<CoreLedgerDataService> logger,
            IHttpClientFactory httpClientFactory,
            IOptions<GenesisReconcileConfig> config)
        {
            _logger = logger;
            _httpClient = httpClientFactory.CreateClient("CoreLedger");
            _config = config.Value;

            var endpoint = Environment.GetEnvironmentVariable("CORELEDGER_ENDPOINT");
            if (!string.IsNullOrEmpty(endpoint))
            {
                _httpClient.BaseAddress = new Uri(endpoint);
            }
        }

        public async Task<List<CoreLedgerTransaction>> GetTransactionsAsync(
            string environment,
            TargetScope scope,
            TimeWindow? timeWindow,
            decimal minAmount,
            List<string>? currencyFilter,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Fetching transactions from CoreLedger for environment {Environment}, scope {Scope}",
                environment, scope);

            try
            {
                var queryParams = BuildQueryParams(environment, scope, timeWindow, minAmount, currencyFilter);
                var response = await _httpClient.GetAsync($"/api/ledger/transactions?{queryParams}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var apiResponse = JsonSerializer.Deserialize<CoreLedgerApiResponse>(content, JsonOptions);

                    if (apiResponse?.Transactions != null)
                    {
                        _logger.LogInformation(
                            "Fetched {Count} transactions from CoreLedger",
                            apiResponse.Transactions.Count);

                        return apiResponse.Transactions;
                    }
                }
                else
                {
                    _logger.LogWarning(
                        "CoreLedger API returned {StatusCode}",
                        response.StatusCode);
                }

                _logger.LogWarning("CoreLedger API returned no transactions");
                return new List<CoreLedgerTransaction>();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching transactions from CoreLedger API");
                return new List<CoreLedgerTransaction>();
            }
        }

        private string BuildQueryParams(
            string environment,
            TargetScope scope,
            TimeWindow? timeWindow,
            decimal minAmount,
            List<string>? currencyFilter)
        {
            var parameters = new List<string>
            {
                $"environment={Uri.EscapeDataString(environment)}",
                $"minAmount={minAmount}"
            };

            switch (scope.Type)
            {
                case TargetScopeType.BANK:
                    parameters.Add($"bankCode={Uri.EscapeDataString(scope.BankCode ?? "")}");
                    break;
                case TargetScopeType.RANGE:
                    parameters.Add($"rangeFrom={Uri.EscapeDataString(scope.RangeFrom ?? "")}");
                    parameters.Add($"rangeTo={Uri.EscapeDataString(scope.RangeTo ?? "")}");
                    break;
                case TargetScopeType.TAG:
                    parameters.Add($"tag={Uri.EscapeDataString(scope.Tag ?? "")}");
                    break;
            }

            if (timeWindow?.Start.HasValue == true)
            {
                parameters.Add($"startDate={timeWindow.Start.Value:yyyy-MM-ddTHH:mm:ssZ}");
            }

            if (timeWindow?.End.HasValue == true)
            {
                parameters.Add($"endDate={timeWindow.End.Value:yyyy-MM-ddTHH:mm:ssZ}");
            }

            if (currencyFilter?.Count > 0)
            {
                parameters.Add($"currencies={Uri.EscapeDataString(string.Join(",", currencyFilter))}");
            }

            parameters.Add("status=POSTED,SETTLED,PENDING,PROCESSING");

            return string.Join("&", parameters);
        }

        private class CoreLedgerApiResponse
        {
            public List<CoreLedgerTransaction> Transactions { get; set; } = new();
            public int TotalCount { get; set; }
            public string? NextPageToken { get; set; }
        }
    }

    /// <summary>
    /// KoreLedger data service implementation.
    /// Fetches transaction data from KoreLedger API.
    /// </summary>
    public class KoreLedgerDataService : IKoreLedgerDataService
    {
        private readonly ILogger<KoreLedgerDataService> _logger;
        private readonly HttpClient _httpClient;
        private readonly GenesisReconcileConfig _config;
        private static readonly JsonSerializerOptions JsonOptions = new()
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            PropertyNameCaseInsensitive = true
        };

        public KoreLedgerDataService(
            ILogger<KoreLedgerDataService> logger,
            IHttpClientFactory httpClientFactory,
            IOptions<GenesisReconcileConfig> config)
        {
            _logger = logger;
            _httpClient = httpClientFactory.CreateClient("KoreLedger");
            _config = config.Value;

            var endpoint = Environment.GetEnvironmentVariable("KORELEDGER_ENDPOINT");
            if (!string.IsNullOrEmpty(endpoint))
            {
                _httpClient.BaseAddress = new Uri(endpoint);
            }
        }

        public async Task<List<KoreLedgerTransaction>> GetTransactionsAsync(
            string environment,
            TargetScope scope,
            TimeWindow? timeWindow,
            decimal minAmount,
            List<string>? currencyFilter,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Fetching transactions from KoreLedger for environment {Environment}, scope {Scope}",
                environment, scope);

            try
            {
                var queryParams = BuildQueryParams(environment, scope, timeWindow, minAmount, currencyFilter);
                var response = await _httpClient.GetAsync($"/api/ledger/transactions?{queryParams}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var apiResponse = JsonSerializer.Deserialize<KoreLedgerApiResponse>(content, JsonOptions);

                    if (apiResponse?.Transactions != null)
                    {
                        _logger.LogInformation(
                            "Fetched {Count} transactions from KoreLedger",
                            apiResponse.Transactions.Count);

                        return apiResponse.Transactions;
                    }
                }
                else
                {
                    _logger.LogWarning(
                        "KoreLedger API returned {StatusCode}",
                        response.StatusCode);
                }

                _logger.LogWarning("KoreLedger API returned no transactions");
                return new List<KoreLedgerTransaction>();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching transactions from KoreLedger API");
                return new List<KoreLedgerTransaction>();
            }
        }

        private string BuildQueryParams(
            string environment,
            TargetScope scope,
            TimeWindow? timeWindow,
            decimal minAmount,
            List<string>? currencyFilter)
        {
            var parameters = new List<string>
            {
                $"environment={Uri.EscapeDataString(environment)}",
                $"minAmount={minAmount}"
            };

            switch (scope.Type)
            {
                case TargetScopeType.BANK:
                    parameters.Add($"bankCode={Uri.EscapeDataString(scope.BankCode ?? "")}");
                    break;
                case TargetScopeType.RANGE:
                    parameters.Add($"rangeFrom={Uri.EscapeDataString(scope.RangeFrom ?? "")}");
                    parameters.Add($"rangeTo={Uri.EscapeDataString(scope.RangeTo ?? "")}");
                    break;
                case TargetScopeType.TAG:
                    parameters.Add($"tag={Uri.EscapeDataString(scope.Tag ?? "")}");
                    break;
            }

            if (timeWindow?.Start.HasValue == true)
            {
                parameters.Add($"startDate={timeWindow.Start.Value:yyyy-MM-ddTHH:mm:ssZ}");
            }

            if (timeWindow?.End.HasValue == true)
            {
                parameters.Add($"endDate={timeWindow.End.Value:yyyy-MM-ddTHH:mm:ssZ}");
            }

            if (currencyFilter?.Count > 0)
            {
                parameters.Add($"currencies={Uri.EscapeDataString(string.Join(",", currencyFilter))}");
            }

            parameters.Add("status=SYNCED,ANCHORED,VERIFIED,PENDING,PROCESSING");

            return string.Join("&", parameters);
        }

        private class KoreLedgerApiResponse
        {
            public List<KoreLedgerTransaction> Transactions { get; set; } = new();
            public int TotalCount { get; set; }
            public string? NextPageToken { get; set; }
        }
    }

    /// <summary>
    /// Kill switch service implementation.
    /// Checks Azure Key Vault for kill switch status.
    /// </summary>
    public class KillSwitchService : IKillSwitchService
    {
        private readonly ILogger<KillSwitchService> _logger;
        private readonly HttpClient _httpClient;

        public KillSwitchService(
            ILogger<KillSwitchService> logger,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _httpClient = httpClientFactory.CreateClient("KillSwitch");
        }

        public async Task<KillSwitchStatus> GetStatusAsync(string environment, CancellationToken ct = default)
        {
            var status = new KillSwitchStatus();

            try
            {
                var killSwitchKey = Environment.GetEnvironmentVariable("GENESIS_KILL_SWITCH_KEY");
                if (string.IsNullOrEmpty(killSwitchKey))
                {
                    status.IsEnabled = false;
                    return status;
                }

                var keyVaultEndpoint = Environment.GetEnvironmentVariable("KEYVAULT_ENDPOINT");
                if (string.IsNullOrEmpty(keyVaultEndpoint))
                {
                    status.IsEnabled = false;
                    return status;
                }

                var response = await _httpClient.GetAsync(
                    $"{keyVaultEndpoint}/secrets/genesis-kill-switch-{environment}?api-version=7.4",
                    ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var secretResponse = JsonSerializer.Deserialize<KeyVaultSecretResponse>(content);

                    if (secretResponse?.Value?.ToLowerInvariant() == "true" ||
                        secretResponse?.Value?.ToLowerInvariant() == "enabled")
                    {
                        status.IsEnabled = true;
                        status.Reason = secretResponse.Tags?.GetValueOrDefault("reason") ?? "Kill switch enabled";
                        status.EnabledAt = DateTime.TryParse(
                            secretResponse.Tags?.GetValueOrDefault("enabledAt"),
                            out var enabledAt) ? enabledAt : null;
                        status.EnabledBy = secretResponse.Tags?.GetValueOrDefault("enabledBy");

                        _logger.LogWarning(
                            "Kill switch is ENABLED for environment {Environment}. Reason: {Reason}",
                            environment, status.Reason);
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Error checking kill switch status. Assuming disabled.");
                status.IsEnabled = false;
            }

            return status;
        }

        public async Task<bool> IsEnabledAsync(string environment, CancellationToken ct = default)
        {
            var status = await GetStatusAsync(environment, ct);
            return status.IsEnabled;
        }

        private class KeyVaultSecretResponse
        {
            public string? Value { get; set; }
            public Dictionary<string, string>? Tags { get; set; }
        }
    }

    /// <summary>
    /// Universal LICK service implementation.
    /// Handles LICK signature validation and signing.
    /// </summary>
    public class UniversalLickService : IUniversalLickService
    {
        private readonly ILogger<UniversalLickService> _logger;
        private readonly HttpClient _httpClient;

        public UniversalLickService(
            ILogger<UniversalLickService> logger,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _httpClient = httpClientFactory.CreateClient("LickService");

            var lickEndpoint = Environment.GetEnvironmentVariable("LICK_SERVICE_ENDPOINT");
            if (!string.IsNullOrEmpty(lickEndpoint))
            {
                _httpClient.BaseAddress = new Uri(lickEndpoint);
            }
        }

        public async Task<LickValidationResult> ValidateLickSignatureAsync(
            string payload,
            string signature,
            string signerId,
            CancellationToken ct = default)
        {
            var result = new LickValidationResult();

            try
            {
                var requestBody = new
                {
                    payload = payload,
                    signature = signature,
                    signerId = signerId
                };

                var content = new StringContent(
                    JsonSerializer.Serialize(requestBody),
                    System.Text.Encoding.UTF8,
                    "application/json");

                var response = await _httpClient.PostAsync("/api/lick/validate", content, ct);

                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var validationResponse = JsonSerializer.Deserialize<LickValidationApiResponse>(responseContent);

                    result.IsValid = validationResponse?.IsValid ?? false;
                    result.ErrorMessage = validationResponse?.ErrorMessage;
                }
                else
                {
                    result.IsValid = false;
                    result.ErrorMessage = $"LICK service returned {response.StatusCode}";
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Error validating LICK signature. Allowing operation to proceed.");
                result.IsValid = true;
            }

            return result;
        }

        public async Task<string> SignPayloadAsync(
            string payload,
            string signerId,
            CancellationToken ct = default)
        {
            try
            {
                var requestBody = new
                {
                    payload = payload,
                    signerId = signerId
                };

                var content = new StringContent(
                    JsonSerializer.Serialize(requestBody),
                    System.Text.Encoding.UTF8,
                    "application/json");

                var response = await _httpClient.PostAsync("/api/lick/sign", content, ct);

                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var signResponse = JsonSerializer.Deserialize<LickSignApiResponse>(responseContent);

                    return signResponse?.Signature ?? string.Empty;
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Error signing payload with LICK. Returning empty signature.");
            }

            return string.Empty; // Production: empty string return
        }

        private class LickValidationApiResponse
        {
            public bool IsValid { get; set; }
            public string? ErrorMessage { get; set; }
        }

        private class LickSignApiResponse
        {
            public string? Signature { get; set; }
            public DateTime SignedAt { get; set; }
        }
    }
}
