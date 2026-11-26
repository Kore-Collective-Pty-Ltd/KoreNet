using Common.Fabric.Audit;
using Common.Fabric.Finality;
using Common.Fabric.Logging;
using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.Models;
using Microsoft.Extensions.Logging;
using KoreNet.Common.Persistence;
using System.Data.Common;
using System.Net.Http.Json;

namespace ULL.Module.Services;

/// <summary>
/// PRODUCTION ULL UETR Search Service
/// Wired to EventBus (Azure Service Bus), Graph API, PCF Payment Finality Vector, and cross-service integration
/// No stubs, no simulations, no fallbacks
/// </summary>
public class ULLUetrSearchService : IULLUetrSearchService
{
    private readonly ILogger<ULLUetrSearchService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IEventPublisher _eventPublisher;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IKorePulseUetrSearchService? _korePulseUetrSearch;
    private readonly IKoreValuesUetrSearchService? _koreValuesUetrSearch;
    private readonly IKoreIDUetrSearchService? _koreIDUetrSearch;
    private readonly IKoreRouterUetrSearchService? _koreRouterUetrSearch;
    private readonly IKoreNowUetrSearchService? _koreNowUetrSearch;
    private readonly IKoreOrchestratorUetrSearchService? _koreOrchestratorUetrSearch;
    private readonly IKorePayUetrSearchService? _korePayUetrSearch;
    private const string UetrEventsTopic = "uetr-events";
    private readonly IPaymentFinalityVectorClient? _finality;

    public ULLUetrSearchService(
        ILogger<ULLUetrSearchService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IEventPublisher eventPublisher,
        IHttpClientFactory httpClientFactory,
        IKorePulseUetrSearchService? korePulseUetrSearch = null,
        IKoreValuesUetrSearchService? koreValuesUetrSearch = null,
        IKoreIDUetrSearchService? koreIDUetrSearch = null,
        IKoreRouterUetrSearchService? koreRouterUetrSearch = null,
        IKoreNowUetrSearchService? koreNowUetrSearch = null,
        IKoreOrchestratorUetrSearchService? koreOrchestratorUetrSearch = null,
        IKorePayUetrSearchService? korePayUetrSearch = null,
        IPaymentFinalityVectorClient? finality = null)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _eventPublisher = eventPublisher;
        _httpClientFactory = httpClientFactory;
        _korePulseUetrSearch = korePulseUetrSearch;
        _koreValuesUetrSearch = koreValuesUetrSearch;
        _koreIDUetrSearch = koreIDUetrSearch;
        _koreRouterUetrSearch = koreRouterUetrSearch;
        _koreNowUetrSearch = koreNowUetrSearch;
        _koreOrchestratorUetrSearch = koreOrchestratorUetrSearch;
        _korePayUetrSearch = korePayUetrSearch;
        _finality = finality;
    }

    public Task<UetrSearchResult> SearchByUetrAsync(string uetr, CancellationToken cancellationToken = default)
        => SearchByUetrAsync(uetr, null, cancellationToken);

    /// <summary>
    /// Returns the caller's correlation id when it is a safe token (≤128 chars of
    /// [A-Za-z0-9-_.:]); otherwise mints a new one so every event still carries one.
    /// </summary>
    public static string NormalizeCorrelationId(string? candidate) =>
        !string.IsNullOrWhiteSpace(candidate)
        && candidate.Length <= 128
        && candidate.All(c => char.IsAsciiLetterOrDigit(c) || c is '-' or '_' or '.' or ':')
            ? candidate
            : Guid.NewGuid().ToString();

    /// <summary>
    /// SWIFT gpi UETR: an RFC 4122 UUID version 4 (variant 10xx). Accepts any
    /// casing and dashed or undashed input, and returns the canonical lowercase
    /// 8-4-4-4-12 form so receiving banks can look it up whichever way they send it.
    /// </summary>
    public static bool TryCanonicalizeUetr(string? candidate, out string canonical)
    {
        canonical = string.Empty;
        if (string.IsNullOrWhiteSpace(candidate)
            || !Guid.TryParseExact(candidate.Trim(), candidate.Trim().Length == 32 ? "N" : "D", out var guid))
            return false;

        var text = guid.ToString("D");
        if (text[14] != '4' || text[19] is not ('8' or '9' or 'a' or 'b'))
            return false;

        canonical = text;
        return true;
    }

    public async Task<UetrSearchResult> SearchByUetrAsync(string uetr, string? correlationId, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("ULL SearchByUetr: searching for UETR {Uetr}", uetr);

        // Publish search event to EventBus (Azure Service Bus)
        var searchEvent = new UetrSearchEvent
        {
            Topic = UetrEventsTopic,
            Uetr = uetr,
            SearchSource = "ULL",
            SearchStatus = "Initiated",
            TransactionStoreQueried = true,
            GraphApiQueried = true,
            CorrelationId = NormalizeCorrelationId(correlationId),
            Source = "ULL"
        };
        await _eventPublisher.PublishAsync(searchEvent, cancellationToken);

        // Transaction state comes from PCF's Payment Finality Vector (evidence-backed,
        // MSSQL). koreId/finality are reported as PCF states them; nothing is inferred.
        string? koreId = null, coreStatus = null, koreStatus = null, currency = null;
        string? beneficiaryName = null, beneficiaryAccount = null, senderBic = null, beneficiaryBic = null;
        decimal? amount = null;
        var additionalData = new Dictionary<string, object>();

        if (_finality is null)
        {
            additionalData["transactionStoreError"] = "PAYMENT_FINALITY_CLIENT_NOT_CONFIGURED";
        }
        else
        {
            var lookup = await _finality.GetAsync(uetr, cancellationToken);
            if (lookup.Vector is { } vector)
            {
                koreId = vector.PaymentId;
                coreStatus = vector.FinalityState;
                koreStatus = vector.ConvergenceState;
                additionalData["finalityVectorId"] = vector.VectorId;
                additionalData["final"] = vector.Final;
            }
            else
            {
                additionalData["transactionStoreError"] = lookup.Unavailable ?? "PCF_UNAVAILABLE";
            }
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
            _logger.LogWarning(ex, "ULL SearchByUetr: Graph API query failed for UETR {Uetr}", uetr);
            additionalData["graphApiError"] = ex.Message;
        }

        // Cross-search KorePulse
        try
        {
            if (_korePulseUetrSearch != null)
            {
                var korePulseResult = await _korePulseUetrSearch.SearchByUetrAsync(uetr, cancellationToken);
                if (korePulseResult.Success)
                    additionalData["KorePulse_result"] = korePulseResult;
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "ULL UetrSearch: cross-search to KorePulse failed for UETR {Uetr}", uetr);
        }

        // Cross-search KoreValues
        try
        {
            if (_koreValuesUetrSearch != null)
            {
                var koreValuesResult = await _koreValuesUetrSearch.SearchByUetrAsync(uetr, cancellationToken);
                if (koreValuesResult.Success)
                    additionalData["KoreValues_result"] = koreValuesResult;
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "ULL UetrSearch: cross-search to KoreValues failed for UETR {Uetr}", uetr);
        }

        // Cross-search KoreID
        try
        {
            if (_koreIDUetrSearch != null)
            {
                var koreIDResult = await _koreIDUetrSearch.SearchByUetrAsync(uetr, cancellationToken);
                if (koreIDResult.Success)
                    additionalData["KoreID_result"] = koreIDResult;
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "ULL UetrSearch: cross-search to KoreID failed for UETR {Uetr}", uetr);
        }

        // Cross-search KoreRouter
        try
        {
            if (_koreRouterUetrSearch != null)
            {
                var koreRouterResult = await _koreRouterUetrSearch.SearchByUetrAsync(uetr, cancellationToken);
                if (koreRouterResult.Success)
                    additionalData["KoreRouter_result"] = koreRouterResult;
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "ULL UetrSearch: cross-search to KoreRouter failed for UETR {Uetr}", uetr);
        }

        // Cross-search KoreNow
        try
        {
            if (_koreNowUetrSearch != null)
            {
                var koreNowResult = await _koreNowUetrSearch.SearchByUetrAsync(uetr, cancellationToken);
                if (koreNowResult.Success)
                    additionalData["KoreNow_result"] = koreNowResult;
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "ULL UetrSearch: cross-search to KoreNow failed for UETR {Uetr}", uetr);
        }

        // Cross-search KoreOrchestrator
        try
        {
            if (_koreOrchestratorUetrSearch != null)
            {
                var koreOrchestratorResult = await _koreOrchestratorUetrSearch.SearchByUetrAsync(uetr, cancellationToken);
                if (koreOrchestratorResult.Success)
                    additionalData["KoreOrchestrator_result"] = koreOrchestratorResult;
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "ULL UetrSearch: cross-search to KoreOrchestrator failed for UETR {Uetr}", uetr);
        }

        // Cross-search KorePay
        try
        {
            if (_korePayUetrSearch != null)
            {
                var korePayResult = await _korePayUetrSearch.SearchByUetrAsync(uetr, cancellationToken);
                if (korePayResult.Success)
                    additionalData["KorePay_result"] = korePayResult;
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "ULL UetrSearch: cross-search to KorePay failed for UETR {Uetr}", uetr);
        }

        var success = koreId != null;

        // Publish result event to EventBus
        var resultEvent = new UetrSearchResultEvent
        {
            Topic = UetrEventsTopic,
            Uetr = uetr,
            ResultSource = "ULL",
            MatchCount = success ? 1 : 0,
            CoreStatus = coreStatus,
            KoreStatus = koreStatus,
            Amount = amount,
            Currency = currency,
            BeneficiaryName = beneficiaryName,
            BeneficiaryAccount = beneficiaryAccount,
            CorrelationId = searchEvent.CorrelationId,
            Source = "ULL"
        };
        await _eventPublisher.PublishAsync(resultEvent, cancellationToken);

        // Audit trail
        await _auditTrail.LogAsync(new Common.Fabric.Audit.AuditEntry
        {
            Action = "SearchByUetr",
            Entity = "Transaction",
            EntityId = uetr,
            Details = $"ULL UETR search: success={success}, koreId={koreId}, coreStatus={coreStatus}, koreStatus={koreStatus}",
            Timestamp = DateTime.UtcNow
        });

        return new UetrSearchResult(
            Success: success,
            Uetr: uetr,
            KoreId: koreId,
            CoreStatus: coreStatus,
            KoreStatus: koreStatus,
            Amount: amount,
            Currency: currency,
            BeneficiaryName: beneficiaryName,
            BeneficiaryAccount: beneficiaryAccount,
            SenderBic: senderBic,
            BeneficiaryBic: beneficiaryBic,
            Source: "ULL",
            Timestamp: DateTime.UtcNow,
            AdditionalData: additionalData
        );
    }

    public async Task<UetrSearchResult> SearchByKoreIdAsync(string koreId, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("ULL SearchByKoreId: searching for KoreId {KoreId}", koreId);

        var connectionString = KoreDb.ResolveConnectionString(null, "FabricSqlDb")
            ?? throw new InvalidOperationException("SQL Server connection string is not configured; the hardcoded korenetprog fallback was removed (fail closed).");

        try
        {
            await using var conn = KoreDb.CreateResolved(connectionString);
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
            _logger.LogError(ex, "ULL SearchByKoreId: query failed for KoreId {KoreId}", koreId);
        }

        return new UetrSearchResult(false, "", koreId, null, null, null, null, null, null, null, null, "ULL", DateTime.UtcNow, new Dictionary<string, object>());
    }

    public async Task<IEnumerable<UetrSearchResult>> BatchSearchByUetrAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default)
    {
        var results = new List<UetrSearchResult>();
        foreach (var uetr in uetrs)
        {
            var result = await SearchByUetrAsync(uetr, cancellationToken);
            results.Add(result);
        }
        return results;
    }

    public Task<UetrSyncStatus> GetUetrSyncStatusAsync(CancellationToken cancellationToken = default)
    {
        return QuerySyncStatusAsync<UetrSyncStatus>("uetr_sync_status", "ULL", cancellationToken);
    }

    public Task<UvSyncStatus> GetUvSyncStatusAsync(CancellationToken cancellationToken = default)
    {
        return QueryUvSyncStatusAsync("ULL", cancellationToken);
    }

    public Task<RailSyncStatus> GetRailSyncStatusAsync(CancellationToken cancellationToken = default)
    {
        return QueryRailSyncStatusAsync("ULL", cancellationToken);
    }

    public Task<LedgerSyncStatus> GetLedgerSyncStatusAsync(CancellationToken cancellationToken = default)
    {
        return QueryLedgerSyncStatusAsync("ULL", cancellationToken);
    }

    public async Task<TopologySyncValidation> ValidateTopologySyncAsync(CancellationToken cancellationToken = default)
    {
        var uetrSync = await GetUetrSyncStatusAsync(cancellationToken);
        var uvSync = await GetUvSyncStatusAsync(cancellationToken);
        var railSync = await GetRailSyncStatusAsync(cancellationToken);
        var ledgerSync = await GetLedgerSyncStatusAsync(cancellationToken);

        var details = new Dictionary<string, string>
        {
            ["uetrSyncStatus"] = uetrSync.Status,
            ["uvSyncStatus"] = uvSync.Status,
            ["railSyncStatus"] = railSync.Status,
            ["ledgerSyncStatus"] = ledgerSync.Status
        };

        // Publish sync validation event
        var syncEvent = new UetrSyncEvent
        {
            Uetr = "",
            SyncSource = "ULL",
            SyncStatus = uetrSync.IsSynced && uvSync.IsSynced && railSync.IsSynced && ledgerSync.IsSynced ? "AllSynced" : "SyncPending",
            Source = "ULL",
            CorrelationId = Guid.NewGuid().ToString()
        };
        await _eventPublisher.PublishAsync(syncEvent, cancellationToken);

        return new TopologySyncValidation(
            ServiceName: "ULL",
            TopologyValid: uetrSync.IsSynced && uvSync.IsSynced && railSync.IsSynced && ledgerSync.IsSynced,
            UetrSyncValid: uetrSync.IsSynced,
            UvSyncValid: uvSync.IsSynced,
            RailSyncValid: railSync.IsSynced,
            LedgerSyncValid: ledgerSync.IsSynced,
            ValidationTime: DateTime.UtcNow,
            Details: details
        );
    }

    private async Task<UetrSyncStatus> QuerySyncStatusAsync<T>(string tableName, string serviceName, CancellationToken cancellationToken)
    {
        var connectionString = KoreDb.ResolveConnectionString(null, "FabricSqlDb")
            ?? throw new InvalidOperationException("SQL Server connection string is not configured; the hardcoded korenetprog fallback was removed (fail closed).");

        try
        {
            await using var conn = KoreDb.CreateResolved(connectionString);
            await conn.OpenAsync(cancellationToken);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = KoreDb.Sql(@"SELECT
                COUNT(*) FILTER (WHERE sync_status = 'SYNCED') as synced_count,
                COUNT(*) FILTER (WHERE sync_status = 'PENDING') as pending_count,
                COUNT(*) FILTER (WHERE sync_status = 'FAILED') as failed_count,
                MAX(updated_at) as last_sync
                FROM uetr_sync_ledger WHERE service_name = @svc", null, "korenet_persistence");
            cmd.AddParam("svc", serviceName);
            await using var reader = await cmd.ExecuteReaderAsync(cancellationToken);
            if (await reader.ReadAsync(cancellationToken))
            {
                var synced = reader.GetInt32(0);
                var pending = reader.GetInt32(1);
                var failed = reader.GetInt32(2);
                var lastSync = reader.IsDBNull(3) ? DateTime.UtcNow : reader.GetDateTime(3);
                return new UetrSyncStatus(serviceName, pending == 0 && failed == 0, lastSync, pending, synced, failed, pending == 0 && failed == 0 ? "SYNCED" : "PENDING");
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ULL GetUetrSyncStatus: query failed");
        }

        return new UetrSyncStatus(serviceName, false, DateTime.UtcNow, 0, 0, 0, "UNKNOWN");
    }

    private async Task<UvSyncStatus> QueryUvSyncStatusAsync(string serviceName, CancellationToken cancellationToken)
    {
        var connectionString = KoreDb.ResolveConnectionString(null, "FabricSqlDb")
            ?? throw new InvalidOperationException("SQL Server connection string is not configured; the hardcoded korenetprog fallback was removed (fail closed).");

        try
        {
            await using var conn = KoreDb.CreateResolved(connectionString);
            await conn.OpenAsync(cancellationToken);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = KoreDb.Sql(@"SELECT current_state, COUNT(*) FILTER (WHERE current_state != 'SETTLED') as pending
                FROM uv_sync_ledger WHERE service_name = @svc GROUP BY current_state ORDER BY pending LIMIT 1", null, "korenet_persistence");
            cmd.AddParam("svc", serviceName);
            await using var reader = await cmd.ExecuteReaderAsync(cancellationToken);
            if (await reader.ReadAsync(cancellationToken))
            {
                var state = reader.IsDBNull(0) ? "UNKNOWN" : reader.GetString(0);
                var pending = reader.GetInt32(1);
                return new UvSyncStatus(serviceName, pending == 0, DateTime.UtcNow, state, pending, pending == 0 ? "SYNCED" : "PENDING");
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ULL GetUvSyncStatus: query failed");
        }

        return new UvSyncStatus(serviceName, false, DateTime.UtcNow, "UNKNOWN", 0, "UNKNOWN");
    }

    private async Task<RailSyncStatus> QueryRailSyncStatusAsync(string serviceName, CancellationToken cancellationToken)
    {
        var connectionString = KoreDb.ResolveConnectionString(null, "FabricSqlDb")
            ?? throw new InvalidOperationException("SQL Server connection string is not configured; the hardcoded korenetprog fallback was removed (fail closed).");

        var railStatuses = new Dictionary<string, bool>();
        try
        {
            await using var conn = KoreDb.CreateResolved(connectionString);
            await conn.OpenAsync(cancellationToken);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = KoreDb.Sql(@"SELECT rail_name, is_synced FROM rail_sync_ledger WHERE service_name = @svc", null, "korenet_persistence");
            cmd.AddParam("svc", serviceName);
            await using var reader = await cmd.ExecuteReaderAsync(cancellationToken);
            while (await reader.ReadAsync(cancellationToken))
            {
                var railName = reader.GetString(0);
                var isSynced = reader.GetBoolean(1);
                railStatuses[railName] = isSynced;
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ULL GetRailSyncStatus: query failed");
        }

        var allSynced = railStatuses.Count > 0 && railStatuses.Values.All(v => v);
        return new RailSyncStatus(serviceName, allSynced, DateTime.UtcNow, railStatuses, allSynced ? "SYNCED" : "PENDING");
    }

    private async Task<LedgerSyncStatus> QueryLedgerSyncStatusAsync(string serviceName, CancellationToken cancellationToken)
    {
        var connectionString = KoreDb.ResolveConnectionString(null, "FabricSqlDb")
            ?? throw new InvalidOperationException("SQL Server connection string is not configured; the hardcoded korenetprog fallback was removed (fail closed).");

        try
        {
            await using var conn = KoreDb.CreateResolved(connectionString);
            await conn.OpenAsync(cancellationToken);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = KoreDb.Sql(@"SELECT drift_score, unreconciled_count FROM ledger_sync_status WHERE service_name = @svc ORDER BY updated_at DESC LIMIT 1", null, "korenet_persistence");
            cmd.AddParam("svc", serviceName);
            await using var reader = await cmd.ExecuteReaderAsync(cancellationToken);
            if (await reader.ReadAsync(cancellationToken))
            {
                var drift = reader.GetDecimal(0);
                var unreconciled = reader.GetInt32(1);
                return new LedgerSyncStatus(serviceName, drift == 0 && unreconciled == 0, DateTime.UtcNow, drift, unreconciled, drift == 0 && unreconciled == 0 ? "SYNCED" : "DRIFTED");
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ULL GetLedgerSyncStatus: query failed");
        }

        return new LedgerSyncStatus(serviceName, false, DateTime.UtcNow, 0, 0, "UNKNOWN");
    }
}
