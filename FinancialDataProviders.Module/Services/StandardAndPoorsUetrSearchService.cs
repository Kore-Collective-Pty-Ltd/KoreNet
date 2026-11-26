using Common.Fabric.Audit;
using Common.Fabric.Logging;
using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.Models;
using Microsoft.Extensions.Logging;
using KoreNet.Common.Persistence;
using System.Data.Common;
using System.Net.Http.Json;

namespace FinancialDataProviders.Module.Services;

/// <summary>
/// PRODUCTION S&P Global credit ratings and market analytics UETR Search Service
/// Wired to EventBus (Azure Service Bus), Graph API, Transaction Store (PostgreSQL)
/// </summary>
public class StandardAndPoorsUetrSearchService : IStandardAndPoorsUetrSearchService
{
    private readonly ILogger<StandardAndPoorsUetrSearchService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IEventPublisher _eventPublisher;
    private readonly IHttpClientFactory _httpClientFactory;

    public StandardAndPoorsUetrSearchService(
        ILogger<StandardAndPoorsUetrSearchService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IEventPublisher eventPublisher,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _eventPublisher = eventPublisher;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<StandardAndPoorsUetrSearchResult> SearchByUetrAsync(string uetr, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("StandardAndPoors SearchByUetr: searching for UETR {Uetr}", uetr);

        // Publish search event to EventBus
        var searchEvent = new UetrSearchEvent
        {
            Uetr = uetr,
            SearchSource = "StandardAndPoors",
            SearchStatus = "Initiated",
            TransactionStoreQueried = true,
            GraphApiQueried = true,
            CorrelationId = Guid.NewGuid().ToString(),
            Source = "StandardAndPoors"
        };
        await _eventPublisher.PublishAsync(searchEvent, cancellationToken);

        // Query transaction store via Fabric (Azure SQL)
        var connectionString = KoreDb.ResolveConnectionString(null, "FabricSqlDb");

        string? koreId = null, coreStatus = null, koreStatus = null, currency = null;
        string? beneficiaryName = null, beneficiaryAccount = null, senderBic = null, beneficiaryBic = null;
        decimal? amount = null;
        string? providerReference = null, providerStatus = null;
        var providerData = new Dictionary<string, object>();

        try
        {
            await using var conn = KoreDb.CreateResolved(connectionString ?? throw new InvalidOperationException("SQL Server connection string is not configured; the hardcoded korenetprog fallback was removed (fail closed)."));
            await conn.OpenAsync(cancellationToken);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = KoreDb.Sql(@"SELECT kore_id, core_status, kore_status, amount, currency,
                                       beneficiary_name, beneficiary_account, sender_bic, beneficiary_bic
                                FROM transactions
                                WHERE uetr = @uetr
                                  AND core_status IN ('POSTED','SETTLED')
                                  AND kore_status IN ('SYNCED','ANCHORED','VERIFIED')
                                LIMIT 1", null, "korenet_persistence");
            cmd.AddParam("uetr", uetr);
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
            _logger.LogError(ex, "StandardAndPoors SearchByUetr: transaction store query failed for UETR {Uetr}", uetr);
            providerData["transactionStoreError"] = ex.Message;
        }

        // Query StandardAndPoors provider API
        try
        {
            var client = _httpClientFactory.CreateClient();
            var providerEndpoint = Environment.GetEnvironmentVariable("STANDARDANDPOORS_API_ENDPOINT")
                ?? "https://api.korenet.cloud/api/v1/providers/standardandpoors";
            var response = await client.GetAsync($"{providerEndpoint}/search/uetr/{uetr}", cancellationToken);
            if (response.IsSuccessStatusCode)
            {
                var data = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: cancellationToken);
                if (data != null)
                {
                    providerReference = data.TryGetValue("reference", out var refVal) ? refVal?.ToString() : null;
                    providerStatus = data.TryGetValue("status", out var statusVal) ? statusVal?.ToString() : null;
                    foreach (var kvp in data)
                        providerData[$"provider_{kvp.Key}"] = kvp.Value ?? "";
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "StandardAndPoors SearchByUetr: provider API query failed for UETR {Uetr}", uetr);
            providerData["providerApiError"] = ex.Message;
        }

        // Query Graph API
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
                    foreach (var kvp in graphData)
                        providerData[$"graph_{kvp.Key}"] = kvp.Value ?? "";
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "StandardAndPoors SearchByUetr: Graph API query failed for UETR {Uetr}", uetr);
        }

        var success = koreId != null;

        // Publish result event
        var resultEvent = new UetrSearchResultEvent
        {
            Uetr = uetr,
            ResultSource = "StandardAndPoors",
            MatchCount = success ? 1 : 0,
            CoreStatus = coreStatus,
            KoreStatus = koreStatus,
            Amount = amount,
            Currency = currency,
            BeneficiaryName = beneficiaryName,
            BeneficiaryAccount = beneficiaryAccount,
            CorrelationId = searchEvent.CorrelationId,
            Source = "StandardAndPoors"
        };
        await _eventPublisher.PublishAsync(resultEvent, cancellationToken);

        await _auditTrail.LogAsync(new AuditEntry
        {
            Action = "SearchByUetr",
            Entity = "Transaction",
            EntityId = uetr,
            Details = $"StandardAndPoors UETR search: success={success}, koreId={koreId}",
            Timestamp = DateTime.UtcNow
        });

        // W6 settlement-truth reporting: annotate with the canonical evidence-class
        // projection (internal/transport status is never beneficiary credit).
        var truthReport = await PaymentTruthReporting.ForPaymentsAsync(new[] { uetr, koreId }, cancellationToken);
        PaymentTruthReporting.Annotate(providerData, truthReport);

        return new StandardAndPoorsUetrSearchResult(
            success, uetr, koreId, coreStatus, koreStatus, amount, currency,
            beneficiaryName, beneficiaryAccount, senderBic, beneficiaryBic,
            "StandardAndPoors", DateTime.UtcNow, providerReference, providerStatus, providerData
        );
    }

    public async Task<StandardAndPoorsUetrSearchResult> SearchByKoreIdAsync(string koreId, CancellationToken cancellationToken = default)
    {
        var connectionString = KoreDb.ResolveConnectionString(null, "FabricSqlDb");

        try
        {
            await using var conn = KoreDb.CreateResolved(connectionString ?? throw new InvalidOperationException("SQL Server connection string is not configured; the hardcoded korenetprog fallback was removed (fail closed)."));
            await conn.OpenAsync(cancellationToken);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = KoreDb.Sql(@"SELECT uetr FROM transactions WHERE kore_id = @koreId LIMIT 1", null, "korenet_persistence");
            cmd.AddParam("koreId", koreId);
            var uetr = await cmd.ExecuteScalarAsync(cancellationToken) as string;
            if (!string.IsNullOrEmpty(uetr))
                return await SearchByUetrAsync(uetr, cancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "StandardAndPoors SearchByKoreId: query failed for KoreId {KoreId}", koreId);
        }

        return new StandardAndPoorsUetrSearchResult(false, "", koreId, null, null, null, null, null, null, null, null, "StandardAndPoors", DateTime.UtcNow, null, null, new Dictionary<string, object>());
    }

    public async Task<IEnumerable<StandardAndPoorsUetrSearchResult>> BatchSearchByUetrAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default)
    {
        var results = new List<StandardAndPoorsUetrSearchResult>();
        foreach (var uetr in uetrs)
            results.Add(await SearchByUetrAsync(uetr, cancellationToken));
        return results;
    }
}
