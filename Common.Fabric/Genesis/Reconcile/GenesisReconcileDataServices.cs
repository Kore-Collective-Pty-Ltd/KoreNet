using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Common.Persistence;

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
        private readonly IServiceScopeFactory? _scopeFactory;

        private static readonly JsonSerializerOptions JsonOptions = new()
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            PropertyNameCaseInsensitive = true
        };

        public CoreLedgerDataService(
            ILogger<CoreLedgerDataService> logger,
            IHttpClientFactory httpClientFactory,
            IOptions<GenesisReconcileConfig> config,
            IServiceScopeFactory? scopeFactory = null)
        {
            _logger = logger;
            _httpClient = httpClientFactory.CreateClient("CoreLedger");
            _config = config.Value;
            _scopeFactory = scopeFactory;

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

                _logger.LogWarning("CoreLedger API returned no transactions, falling back to direct DB query");
                return await FallbackToDbAsync(scope, timeWindow, minAmount, currencyFilter, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching transactions from CoreLedger API, falling back to direct DB query");
                return await FallbackToDbAsync(scope, timeWindow, minAmount, currencyFilter, ct);
            }
        }

        private async Task<List<CoreLedgerTransaction>> FallbackToDbAsync(
            TargetScope scope,
            TimeWindow? timeWindow,
            decimal minAmount,
            List<string>? currencyFilter,
            CancellationToken ct)
        {
            if (_scopeFactory == null)
            {
                _logger.LogWarning("No service scope factory available for CoreLedger fallback");
                return new List<CoreLedgerTransaction>();
            }

            try
            {
                using var dbScope = _scopeFactory.CreateScope();
                var dbContext = dbScope.ServiceProvider.GetService<DbContext>();
                if (dbContext == null)
                {
                    _logger.LogWarning("No DbContext registered for CoreLedger fallback");
                    return new List<CoreLedgerTransaction>();
                }

                var sql = "SELECT kore_id, uetr, instruction_id, sender_institution, currency, amount, created_at, updated_at, current_state, visibility_state FROM settlement.payment WHERE UPPER(current_state) IN ('PENDING','POSTED','SETTLED','PROCESSING','SETTLED_INTERNAL','BANK_PLACED','ESCROWED_INTERNAL','INITIATED','AUTHORIZED')";
                var conditions = new List<string>();
                var parameters = new List<(string Name, object? Value)>();

                if (minAmount > 0)
                {
                    conditions.Add("amount >= @minAmount");
                    parameters.Add(("@minAmount", minAmount));
                }

                if (currencyFilter?.Count > 0)
                {
                    if (dbContext.Database.IsSqlServer())
                    {
                        conditions.Add("currency IN (" + string.Join(", ", currencyFilter.Select((_, i) => "@cc" + i)) + ")");
                        for (var i = 0; i < currencyFilter.Count; i++)
                            parameters.Add(("@cc" + i, currencyFilter[i]));
                    }
                    else
                    {
                        conditions.Add("currency = ANY(@currencies)");
                        parameters.Add(("@currencies", currencyFilter.ToArray()));
                    }
                }

                if (timeWindow?.Start.HasValue == true)
                {
                    conditions.Add("created_at >= @startDate");
                    parameters.Add(("@startDate", timeWindow.Start.Value));
                }

                if (timeWindow?.End.HasValue == true)
                {
                    conditions.Add("created_at <= @endDate");
                    parameters.Add(("@endDate", timeWindow.End.Value));
                }

                switch (scope.Type)
                {
                    case TargetScopeType.BANK:
                        if (!string.IsNullOrEmpty(scope.BankCode))
                        {
                            conditions.Add("sender_institution = @bankCode");
                            parameters.Add(("@bankCode", scope.BankCode));
                        }
                        break;
                    case TargetScopeType.RANGE:
                    case TargetScopeType.TAG:
                        _logger.LogError(
                            "CoreLedger DB fallback does not support {ScopeType} filtering and will fail closed",
                            scope.Type);
                        return new List<CoreLedgerTransaction>();
                }

                if (conditions.Count > 0)
                    sql += " AND " + string.Join(" AND ", conditions);

                sql += " ORDER BY created_at DESC LIMIT 10000";

                var transactions = new List<CoreLedgerTransaction>();
                using var command = dbContext.Database.GetDbConnection().CreateCommand();
                command.CommandText = KoreDb.Sql(sql, dbContext.Database.IsSqlServer() ? "sqlserver" : "postgres", "korenet_fabric");
                foreach (var (name, value) in parameters)
                    command.AddParam(name, value);

                await dbContext.Database.OpenConnectionAsync(ct);
                try
                {
                    using var reader = await command.ExecuteReaderAsync(ct);
                    while (await reader.ReadAsync(ct))
                    {
                        var status = reader.GetString(8);
                        transactions.Add(new CoreLedgerTransaction
                        {
                            TransactionId = reader.IsDBNull(0) ? "" : reader.GetGuid(0).ToString(),
                            UETR = reader.IsDBNull(1) ? null : reader.GetGuid(1).ToString(),
                            InternalRef = reader.IsDBNull(2) ? null : reader.GetString(2),
                            BankCode = reader.IsDBNull(3) ? string.Empty : reader.GetString(3),
                            Currency = reader.GetString(4),
                            Amount = reader.GetDecimal(5),
                            CreatedAt = reader.GetDateTime(6),
                            CompletedAt = reader.IsDBNull(7) ? null : reader.GetDateTime(7),
                            Status = status,
                            HasBankAck = status == "POSTED" || status == "SETTLED",
                            WorkflowStage = reader.IsDBNull(9) ? null : reader.GetString(9)
                        });
                    }
                }
                finally
                {
                    await dbContext.Database.CloseConnectionAsync();
                }

                _logger.LogInformation(
                    "CoreLedger DB fallback returned {Count} transactions",
                    transactions.Count);

                return transactions;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "CoreLedger DB fallback query failed");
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
        private readonly IServiceScopeFactory? _scopeFactory;

        private static readonly JsonSerializerOptions JsonOptions = new()
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            PropertyNameCaseInsensitive = true
        };

        public KoreLedgerDataService(
            ILogger<KoreLedgerDataService> logger,
            IHttpClientFactory httpClientFactory,
            IOptions<GenesisReconcileConfig> config,
            IServiceScopeFactory? scopeFactory = null)
        {
            _logger = logger;
            _httpClient = httpClientFactory.CreateClient("KoreLedger");
            _config = config.Value;
            _scopeFactory = scopeFactory;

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

                _logger.LogWarning("KoreLedger API returned no transactions, falling back to direct DB query");
                return await FallbackToDbAsync(scope, timeWindow, minAmount, currencyFilter, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching transactions from KoreLedger API, falling back to direct DB query");
                return await FallbackToDbAsync(scope, timeWindow, minAmount, currencyFilter, ct);
            }
        }

        private async Task<List<KoreLedgerTransaction>> FallbackToDbAsync(
            TargetScope scope,
            TimeWindow? timeWindow,
            decimal minAmount,
            List<string>? currencyFilter,
            CancellationToken ct)
        {
            if (_scopeFactory == null)
            {
                _logger.LogWarning("No service scope factory available for KoreLedger fallback");
                return new List<KoreLedgerTransaction>();
            }

            try
            {
                using var dbScope = _scopeFactory.CreateScope();
                var dbContext = dbScope.ServiceProvider.GetService<DbContext>();
                if (dbContext == null)
                {
                    _logger.LogWarning("No DbContext registered for KoreLedger fallback");
                    return new List<KoreLedgerTransaction>();
                }

                var sql = "SELECT id, uetr, settlement_reference, bank_swift, currency, amount, created_at, settled_at, status, gl_posted FROM settlement_transactions WHERE LOWER(status) IN ('settled','posted','pending','processing','submitted','in_progress','completed','final_settled','settled_confirmed','synced','anchored','verified')";
                var conditions = new List<string>();
                var parameters = new List<(string Name, object? Value)>();

                if (minAmount > 0)
                {
                    conditions.Add("amount >= @minAmount");
                    parameters.Add(("@minAmount", minAmount));
                }

                if (currencyFilter?.Count > 0)
                {
                    if (dbContext.Database.IsSqlServer())
                    {
                        conditions.Add("currency IN (" + string.Join(", ", currencyFilter.Select((_, i) => "@cc" + i)) + ")");
                        for (var i = 0; i < currencyFilter.Count; i++)
                            parameters.Add(("@cc" + i, currencyFilter[i]));
                    }
                    else
                    {
                        conditions.Add("currency = ANY(@currencies)");
                        parameters.Add(("@currencies", currencyFilter.ToArray()));
                    }
                }

                if (timeWindow?.Start.HasValue == true)
                {
                    conditions.Add("created_at >= @startDate");
                    parameters.Add(("@startDate", timeWindow.Start.Value));
                }

                if (timeWindow?.End.HasValue == true)
                {
                    conditions.Add("created_at <= @endDate");
                    parameters.Add(("@endDate", timeWindow.End.Value));
                }

                switch (scope.Type)
                {
                    case TargetScopeType.BANK:
                        if (!string.IsNullOrEmpty(scope.BankCode))
                        {
                            conditions.Add("bank_swift = @bankCode");
                            parameters.Add(("@bankCode", scope.BankCode));
                        }
                        break;
                    case TargetScopeType.RANGE:
                    case TargetScopeType.TAG:
                        _logger.LogError(
                            "KoreLedger DB fallback does not support {ScopeType} filtering and will fail closed",
                            scope.Type);
                        return new List<KoreLedgerTransaction>();
                }

                if (conditions.Count > 0)
                    sql += " AND " + string.Join(" AND ", conditions);

                sql += " ORDER BY created_at DESC LIMIT 10000";

                var transactions = new List<KoreLedgerTransaction>();
                using var command = dbContext.Database.GetDbConnection().CreateCommand();
                command.CommandText = KoreDb.Sql(sql, dbContext.Database.IsSqlServer() ? "sqlserver" : "postgres", "korenet_fabric");
                foreach (var (name, value) in parameters)
                    command.AddParam(name, value);

                await dbContext.Database.OpenConnectionAsync(ct);
                try
                {
                    using var reader = await command.ExecuteReaderAsync(ct);
                    while (await reader.ReadAsync(ct))
                    {
                        var status = reader.GetString(8);
                        transactions.Add(new KoreLedgerTransaction
                        {
                            TransactionId = reader.IsDBNull(0) ? "" : reader.GetGuid(0).ToString(),
                            UETR = reader.IsDBNull(1) ? null : reader.GetString(1),
                            InternalRef = reader.IsDBNull(2) ? null : reader.GetString(2),
                            BankCode = reader.IsDBNull(3) ? string.Empty : reader.GetString(3),
                            Currency = reader.GetString(4),
                            Amount = reader.GetDecimal(5),
                            CreatedAt = reader.GetDateTime(6),
                            CompletedAt = reader.IsDBNull(7) ? null : reader.GetDateTime(7),
                            Status = status,
                            HasOpsNotification = reader.GetBoolean(9),
                            WorkflowStage = status
                        });
                    }
                }
                finally
                {
                    await dbContext.Database.CloseConnectionAsync();
                }

                _logger.LogInformation(
                    "KoreLedger DB fallback returned {Count} transactions",
                    transactions.Count);

                return transactions;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "KoreLedger DB fallback query failed");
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
