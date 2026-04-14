using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Services;
using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.Models;
using KoreNet.Messaging.Topics;
using Microsoft.Extensions.Logging;
using Npgsql;

namespace KoreOracle.Module.Services;

/// <summary>
/// PRODUCTION KoreOracle Service
/// All methods require real oracle provider integration - no hardcoded prices allowed
/// </summary>
public class KoreOracleService : IKoreOracleService
{
    private readonly ILogger<KoreOracleService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IUniversalVisibilityService _visibilityService;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IEventPublisher _eventPublisher;

    public KoreOracleService(
        ILogger<KoreOracleService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IUniversalVisibilityService visibilityService,
        IHttpClientFactory httpClientFactory,
        IEventPublisher eventPublisher)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _visibilityService = visibilityService;
        _httpClientFactory = httpClientFactory;
        _eventPublisher = eventPublisher;
    }

    public async Task<PriceFeedResult> GetPriceFeedAsync(string assetPair, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Getting price feed for {AssetPair}", assetPair);
        var client = _httpClientFactory.CreateClient();
        var oracleEndpoint = Environment.GetEnvironmentVariable("KOREORACLE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/oracle";
        var response = await client.GetAsync($"{oracleEndpoint}/price/{assetPair}", cancellationToken);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<PriceFeedResult>(cancellationToken: cancellationToken);
            if (result != null)
            {
                await _auditTrail.LogAsync("PriceFeedRetrieved", new { assetPair, result.Price });
                return result;
            }
        }
        return new PriceFeedResult(false, assetPair, 0m, 0m, 0m, 0.0, "KoreOracle", DateTime.UtcNow, new Dictionary<string, decimal>());
    }

    public async Task<PriceFeedResult> GetMultiplePriceFeedsAsync(string[] assetPairs, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Getting multiple price feeds for {Count} pairs", assetPairs.Length);
        var client = _httpClientFactory.CreateClient();
        var oracleEndpoint = Environment.GetEnvironmentVariable("KOREORACLE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/oracle";
        var response = await client.PostAsJsonAsync($"{oracleEndpoint}/prices/batch", new { assetPairs }, cancellationToken);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<PriceFeedResult>(cancellationToken: cancellationToken);
            if (result != null)
            {
                await _auditTrail.LogAsync("MultiplePriceFeedsRetrieved", new { count = assetPairs.Length });
                return result;
            }
        }
        var additionalPrices = assetPairs.ToDictionary(p => p, p => 0m);
        return new PriceFeedResult(false, string.Join(",", assetPairs), 0m, 0m, 0m, 0.0, "KoreOracle", DateTime.UtcNow, additionalPrices);
    }

    public async Task<PriceFeedResult> GetHistoricalPriceAsync(string assetPair, DateTime timestamp, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Getting historical price for {AssetPair} at {Timestamp}", assetPair, timestamp);
        var client = _httpClientFactory.CreateClient();
        var oracleEndpoint = Environment.GetEnvironmentVariable("KOREORACLE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/oracle";
        var response = await client.GetAsync($"{oracleEndpoint}/price/{assetPair}/historical?timestamp={timestamp:O}", cancellationToken);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<PriceFeedResult>(cancellationToken: cancellationToken);
            if (result != null)
            {
                await _auditTrail.LogAsync("HistoricalPriceRetrieved", new { assetPair, timestamp, result.Price });
                return result;
            }
        }
        return new PriceFeedResult(false, assetPair, 0m, 0m, 0m, 0.0, "KoreOracle", timestamp, new Dictionary<string, decimal>());
    }

    public async Task<ExchangeRateResult> GetExchangeRateAsync(string fromCurrency, string toCurrency, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Getting exchange rate from {From} to {To}", fromCurrency, toCurrency);
        var client = _httpClientFactory.CreateClient();
        var oracleEndpoint = Environment.GetEnvironmentVariable("KOREORACLE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/oracle";
        var response = await client.GetAsync($"{oracleEndpoint}/fx/{fromCurrency}/{toCurrency}", cancellationToken);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<ExchangeRateResult>(cancellationToken: cancellationToken);
            if (result != null)
            {
                await _auditTrail.LogAsync("ExchangeRateRetrieved", new { fromCurrency, toCurrency, result.Rate });
                return result;
            }
        }
        return new ExchangeRateResult(false, fromCurrency, toCurrency, 0m, 0m, "KoreOracle", DateTime.UtcNow, new Dictionary<string, decimal>());
    }

    public async Task<ExchangeRateResult> GetCrossRateAsync(string baseCurrency, string[] targetCurrencies, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Getting cross rates from {Base} to {Count} currencies", baseCurrency, targetCurrencies.Length);
        var client = _httpClientFactory.CreateClient();
        var oracleEndpoint = Environment.GetEnvironmentVariable("KOREORACLE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/oracle";
        var response = await client.PostAsJsonAsync($"{oracleEndpoint}/fx/cross", new { baseCurrency, targetCurrencies }, cancellationToken);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<ExchangeRateResult>(cancellationToken: cancellationToken);
            if (result != null)
            {
                await _auditTrail.LogAsync("CrossRatesRetrieved", new { baseCurrency, targetCount = targetCurrencies.Length });
                return result;
            }
        }
        var crossRates = targetCurrencies.ToDictionary(c => c, c => 0m);
        return new ExchangeRateResult(false, baseCurrency, string.Join(",", targetCurrencies), 0m, 0m, "KoreOracle", DateTime.UtcNow, crossRates);
    }

    public async Task<MarketDataResult> GetMarketDataAsync(string symbol, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Getting market data for {Symbol}", symbol);
        var client = _httpClientFactory.CreateClient();
        var oracleEndpoint = Environment.GetEnvironmentVariable("KOREORACLE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/oracle";
        var response = await client.GetAsync($"{oracleEndpoint}/market/{symbol}", cancellationToken);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<MarketDataResult>(cancellationToken: cancellationToken);
            if (result != null)
            {
                await _auditTrail.LogAsync("MarketDataRetrieved", new { symbol, result.Close });
                return result;
            }
        }
        return new MarketDataResult(false, symbol, 0m, 0m, 0m, 0m, 0m, 0m, 0m, "KoreOracle", DateTime.UtcNow);
    }

    public async Task<MarketDataResult> GetMarketSummaryAsync(string[] symbols, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Getting market summary for {Count} symbols", symbols.Length);
        var client = _httpClientFactory.CreateClient();
        var oracleEndpoint = Environment.GetEnvironmentVariable("KOREORACLE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/oracle";
        var response = await client.PostAsJsonAsync($"{oracleEndpoint}/market/summary", new { symbols }, cancellationToken);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<MarketDataResult>(cancellationToken: cancellationToken);
            if (result != null)
            {
                await _auditTrail.LogAsync("MarketSummaryRetrieved", new { symbolCount = symbols.Length });
                return result;
            }
        }
        return new MarketDataResult(false, string.Join(",", symbols), 0m, 0m, 0m, 0m, 0m, 0m, 0m, "KoreOracle", DateTime.UtcNow);
    }

    public async Task<BlockchainDataResult> GetBlockchainDataAsync(string network, string dataType, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Getting blockchain data for {Network} - {DataType}", network, dataType);
        var client = _httpClientFactory.CreateClient();
        var oracleEndpoint = Environment.GetEnvironmentVariable("KOREORACLE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/oracle";
        var response = await client.GetAsync($"{oracleEndpoint}/blockchain/{network}/{dataType}", cancellationToken);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<BlockchainDataResult>(cancellationToken: cancellationToken);
            if (result != null)
            {
                await _auditTrail.LogAsync("BlockchainDataRetrieved", new { network, dataType, result.Value });
                return result;
            }
        }
        return new BlockchainDataResult(false, network, dataType, 0m, "", 0, "KoreOracle", DateTime.UtcNow, new Dictionary<string, object>());
    }

    public async Task<BlockchainDataResult> GetGasPriceAsync(string network, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Getting gas price for {Network}", network);
        var client = _httpClientFactory.CreateClient();
        var oracleEndpoint = Environment.GetEnvironmentVariable("KOREORACLE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/oracle";
        var response = await client.GetAsync($"{oracleEndpoint}/blockchain/{network}/gas", cancellationToken);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<BlockchainDataResult>(cancellationToken: cancellationToken);
            if (result != null)
            {
                await _auditTrail.LogAsync("GasPriceRetrieved", new { network, result.Value });
                return result;
            }
        }
        return new BlockchainDataResult(false, network, "gas", 0m, "gwei", 0, "KoreOracle", DateTime.UtcNow, new Dictionary<string, object>());
    }

    public async Task<VerificationResult> VerifyDataIntegrityAsync(string dataId, string expectedHash, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Verifying data integrity for {DataId}", dataId);
        var client = _httpClientFactory.CreateClient();
        var oracleEndpoint = Environment.GetEnvironmentVariable("KOREORACLE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/oracle";
        var response = await client.PostAsJsonAsync($"{oracleEndpoint}/verify", new { dataId, expectedHash }, cancellationToken);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<VerificationResult>(cancellationToken: cancellationToken);
            if (result != null)
            {
                await _auditTrail.LogAsync("DataIntegrityVerified", new { dataId, result.IsValid });
                return result;
            }
        }
        return new VerificationResult(false, dataId, false, "", expectedHash, Array.Empty<string>(), DateTime.UtcNow, new Dictionary<string, object>());
    }

    public async Task<VerificationResult> GetDataProvenanceAsync(string dataId, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Getting data provenance for {DataId}", dataId);
        var client = _httpClientFactory.CreateClient();
        var oracleEndpoint = Environment.GetEnvironmentVariable("KOREORACLE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/oracle";
        var response = await client.GetAsync($"{oracleEndpoint}/provenance/{dataId}", cancellationToken);
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<VerificationResult>(cancellationToken: cancellationToken);
            if (result != null)
            {
                await _auditTrail.LogAsync("DataProvenanceRetrieved", new { dataId });
                return result;
            }
        }
        return new VerificationResult(false, dataId, false, "", "", Array.Empty<string>(), DateTime.UtcNow, new Dictionary<string, object>());
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow));
    }

    public async Task<UetrSearchResult> SearchByUetrAsync(string uetr, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("KoreOracle SearchByUetr: searching for UETR {Uetr}", uetr);

        // Publish search event to EventBus
        var searchEvent = new UetrSearchEvent
        {
            Uetr = uetr,
            SearchSource = "KoreOracle",
            SearchStatus = "Initiated",
            TransactionStoreQueried = true,
            GraphApiQueried = true,
            CorrelationId = Guid.NewGuid().ToString(),
            Source = "KoreOracle"
        };
        await _eventPublisher.PublishAsync(searchEvent, cancellationToken);

        // Query transaction store via Fabric (Azure PostgreSQL)
        var connectionString = Environment.GetEnvironmentVariable("KORENET_PG_CONNECTION_STRING")
            ?? "Host=korenetprog.postgres.database.azure.com;Database=korenet_persistence;Username=bryanadmin;SSL Mode=Require;Trust Server Certificate=true";

        string? koreId = null, coreStatus = null, koreStatus = null, currency = null, beneficiaryName = null, beneficiaryAccount = null, senderBic = null, beneficiaryBic = null;
        decimal? amount = null;
        var additionalData = new Dictionary<string, object>();

        try
        {
            await using var conn = new NpgsqlConnection(connectionString);
            await conn.OpenAsync(cancellationToken);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = @"SELECT kore_id, core_status, kore_status, amount, currency,
                                       beneficiary_name, beneficiary_account, sender_bic, beneficiary_bic
                                FROM transactions
                                WHERE uetr = @uetr
                                  AND core_status IN ('POSTED','SETTLED')
                                  AND kore_status IN ('SYNCED','ANCHORED','VERIFIED')
                                LIMIT 1";
            cmd.Parameters.AddWithValue("uetr", uetr);
            await using var reader = await cmd.ExecuteReaderAsync(cancellationToken);
            if (await reader.ReadAsync(cancellationToken))
            {
                koreId = reader.IsDBNull(0) ? null : reader.GetString(0);
                coreStatus = reader.IsDBNull(1) ? null : reader.GetString(1);
                koreStatus = reader.IsDBNull(2) ? null : reader.GetString(2);
                amount = reader.IsDBNull(3) ? null : reader.GetDecimal(3);
                currency = reader.IsDBNull(4) ? null : reader.GetString(4);
                beneficiaryName = reader.IsDBNull(5) ? null : reader.GetString(5);
                beneficiaryAccount = reader.IsDBNull(6) ? null : reader.GetString(6);
                senderBic = reader.IsDBNull(7) ? null : reader.GetString(7);
                beneficiaryBic = reader.IsDBNull(8) ? null : reader.GetString(8);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreOracle SearchByUetr: transaction store query failed for UETR {Uetr}", uetr);
            additionalData["transactionStoreError"] = ex.Message;
        }

        // Query Graph API (KORS.GoLive correlation graph)
        try
        {
            var client = _httpClientFactory.CreateClient();
            var graphApiEndpoint = Environment.GetEnvironmentVariable("KORS_GRAPH_API_ENDPOINT")
                ?? "https://api.korenet.cloud/api/v1/graph";
            var graphResponse = await client.GetAsync($"{graphApiEndpoint}/correlations/uetr/{uetr}", cancellationToken);
            if (graphResponse.IsSuccessStatusCode)
            {
                var graphData = await graphResponse.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: cancellationToken);
                if (graphData != null)
                {
                    foreach (var kvp in graphData)
                        additionalData[$"graph_{kvp.Key}"] = kvp.Value ?? "";
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "KoreOracle SearchByUetr: Graph API query failed for UETR {Uetr}", uetr);
            additionalData["graphApiError"] = ex.Message;
        }

        var found = koreId != null;

        // Publish result event
        var resultEvent = new UetrSearchResultEvent
        {
            Uetr = uetr,
            ResultSource = "KoreOracle",
            MatchCount = found ? 1 : 0,
            CoreStatus = coreStatus,
            KoreStatus = koreStatus,
            Amount = amount,
            Currency = currency,
            BeneficiaryName = beneficiaryName,
            BeneficiaryAccount = beneficiaryAccount,
            CorrelationId = searchEvent.CorrelationId,
            Source = "KoreOracle"
        };
        await _eventPublisher.PublishAsync(resultEvent, cancellationToken);

        await _auditTrail.LogAsync("KoreOracle.SearchByUetr", new { uetr, found, coreStatus, koreStatus });

        return new UetrSearchResult(found, uetr, koreId, coreStatus, koreStatus, amount, currency,
            beneficiaryName, beneficiaryAccount, senderBic, beneficiaryBic, "KoreOracle", DateTime.UtcNow, additionalData);
    }
}
