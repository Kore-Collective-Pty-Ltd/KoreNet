using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace KoreLedger.Module.Services;

/// <summary>
/// PRODUCTION KoreLedger Service
/// Implements real ledger operations with Fabric.Data API and blockchain integration.
/// All data persisted via Fabric.Data HTTP API - no in-memory ConcurrentDictionary storage.
/// </summary>
public class KoreLedgerService : IKoreLedgerService
{
    private readonly ILogger<KoreLedgerService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly string _fabricDataEndpoint;

    public KoreLedgerService(
        ILogger<KoreLedgerService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
        _fabricDataEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT")
            ?? "https://fabric-data.korenet.cloud/api/v1";
    }

    private HttpClient GetFabricClient()
    {
        var client = _httpClientFactory.CreateClient("FabricData");
        if (client.BaseAddress == null)
            client.BaseAddress = new Uri(_fabricDataEndpoint);
        return client;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Processing shadow ledger request {Operation}", request.Operation);

        var metadata = request.Parameters.ToDictionary(pair => pair.Key, pair => (object?)pair.Value);
        var expectedCorrelationId = RequiredMetadata(metadata, "correlationId");
        var payload = new { operation = request.Operation, parameters = request.Parameters };
        var response = await SendShadowWriteAsync(
            "/ledger/process",
            payload,
            metadata,
            cancellationToken);
        response.EnsureSuccessStatusCode();
        using var document = JsonDocument.Parse(await response.Content.ReadAsStringAsync(cancellationToken));
        var root = document.RootElement;
        RequireShadowMode(root);
        var operation = RequireString(root, "operation");
        if (!operation.Equals(request.Operation, StringComparison.Ordinal))
        {
            throw new InvalidDataException("Fabric ledger process response operation does not match the request.");
        }

        var status = RequireString(root, "status");
        if (!status.Equals("SHADOW_RECORDED", StringComparison.Ordinal))
        {
            throw new InvalidDataException($"Unexpected Fabric ledger process status '{status}'.");
        }

        var correlationId = RequireString(root, "correlationId");
        if (!correlationId.Equals(expectedCorrelationId, StringComparison.OrdinalIgnoreCase))
        {
            throw new InvalidDataException("Fabric ledger process response correlationId does not match the request.");
        }

        var timestamp = RequireDateTime(root, "timestampUtc");
        var replayed = RequireBoolean(root, "replayed");

        await _auditTrail.LogAsync("KoreLedger.Process", new { request.Operation, correlationId, timestamp, replayed });
        return new ServiceResult(true, "Shadow operation recorded", new Dictionary<string, object>
        {
            ["operation"] = operation,
            ["status"] = status,
            ["executionMode"] = "SHADOW",
            ["correlationId"] = correlationId,
            ["timestampUtc"] = timestamp,
            ["replayed"] = replayed,
        });
    }

    public async Task<HealthCheckResult> GetHealthAsync()
    {
        try
        {
            using var response = await GetFabricClient().GetAsync(
                $"{_fabricDataEndpoint}/ledger/health");
            if (!response.IsSuccessStatusCode)
            {
                return new HealthCheckResult(false, "unavailable", DateTime.UtcNow);
            }

            using var document = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
            var root = document.RootElement;
            var status = RequireString(root, "status");
            var executionMode = RequireString(root, "executionMode");
            var version = RequireString(root, "version");
            var timestamp = RequireDateTime(root, "timestamp");
            var isHealthy = status.Equals("healthy", StringComparison.OrdinalIgnoreCase)
                && executionMode.Equals("SHADOW", StringComparison.OrdinalIgnoreCase);
            return new HealthCheckResult(isHealthy, version, timestamp);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Fabric ledger health check failed");
            return new HealthCheckResult(false, "unavailable", DateTime.UtcNow);
        }
    }

    public async Task<CreateLedgerEntryResult> CreateLedgerEntryAsync(CreateLedgerEntryRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Recording shadow ledger entry for account {AccountId}", request.AccountId);

        var metadata = request.Metadata.ToDictionary(pair => pair.Key, pair => (object?)pair.Value);
        var entryId = GenerateId("LE", RequiredMetadata(metadata, "idempotencyKey"));
        var ledgerHash = ComputeSha256Hash(JsonSerializer.Serialize(new
        {
            entryId,
            request.EntryType,
            request.AccountId,
            request.Amount,
            request.Currency,
            request.DebitAccount,
            request.CreditAccount,
            request.Reference,
            request.Description,
        }));
        var payload = new
        {
            entryId,
            request.EntryType,
            request.AccountId,
            request.Amount,
            request.Currency,
            request.DebitAccount,
            request.CreditAccount,
            request.Reference,
            request.Description,
            ledgerHash,
            request.Metadata,
        };
        var response = await SendShadowWriteAsync(
            "/ledger/entries",
            payload,
            metadata,
            ct);
        response.EnsureSuccessStatusCode();
        using var document = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
        var root = document.RootElement;
        RequireShadowMode(root);
        var confirmedEntryId = RequireString(root, "entryId");
        var confirmedLedgerHash = RequireString(root, "ledgerHash");
        var createdAt = RequireDateTime(root, "createdAt");
        _ = RequireBoolean(root, "replayed");
        EnsureMatches(entryId, confirmedEntryId, "entryId");
        EnsureMatches(ledgerHash, confirmedLedgerHash, "ledgerHash");

        await _auditTrail.LogAsync("KoreLedger.CreateEntry", new { entryId, request.AccountId, request.EntryType, request.Amount, request.Currency, timestamp = createdAt });

        return new CreateLedgerEntryResult(true, confirmedEntryId, confirmedLedgerHash, createdAt, null);
    }

    public async Task<GetLedgerEntryResult> GetLedgerEntryAsync(string entryId, CancellationToken ct = default)
    {
        _logger.LogInformation("Getting shadow ledger entry {EntryId}", entryId);
        
        var client = GetFabricClient();
        var response = await client.GetAsync($"{_fabricDataEndpoint}/ledger/entries/{entryId}", ct);
        if (!response.IsSuccessStatusCode)
            return new GetLedgerEntryResult(false, entryId, "", "", 0m, "", "", "", "", "", "", DateTime.MinValue, "Entry not found");
        
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(json);
        var r = doc.RootElement;
        RequireShadowMode(r);
        var confirmedEntryId = RequireString(r, "entryId");
        EnsureMatches(entryId, confirmedEntryId, "entryId");
        return new GetLedgerEntryResult(true, confirmedEntryId,
            RequireString(r, "entryType"),
            RequireString(r, "accountId"),
            RequireDecimal(r, "amount"),
            RequireString(r, "currency"),
            RequireString(r, "debitAccount"),
            RequireString(r, "creditAccount"),
            RequireString(r, "reference"),
            RequireNullableString(r, "description") ?? string.Empty,
            RequireString(r, "ledgerHash"),
            RequireDateTime(r, "createdAt"),
            null);
    }

    public async Task<QueryLedgerEntriesResult> QueryLedgerEntriesAsync(QueryLedgerEntriesRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Querying shadow ledger entries for account {AccountId}", request.AccountId);
        
        var client = GetFabricClient();
        var queryParams = new List<string>();
        if (!string.IsNullOrEmpty(request.AccountId)) queryParams.Add($"accountId={Uri.EscapeDataString(request.AccountId)}");
        if (!string.IsNullOrEmpty(request.EntryType)) queryParams.Add($"entryType={Uri.EscapeDataString(request.EntryType)}");
        if (request.StartDate.HasValue) queryParams.Add($"startDate={Uri.EscapeDataString(request.StartDate.Value.ToString("O"))}");
        if (request.EndDate.HasValue) queryParams.Add($"endDate={Uri.EscapeDataString(request.EndDate.Value.ToString("O"))}");
        queryParams.Add($"pageSize={(request.PageSize > 0 ? request.PageSize : 100)}");
        
        var response = await client.GetAsync($"{_fabricDataEndpoint}/ledger/entries?{string.Join("&", queryParams)}", ct);
        if (!response.IsSuccessStatusCode)
            return new QueryLedgerEntriesResult(false, new List<LedgerEntryDto>(), "Failed to query Fabric.Data", 0, null);
        
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(json);
        var root = doc.RootElement;
        var entries = new List<LedgerEntryDto>();
        foreach (var entry in RequireArray(root, "entries").EnumerateArray())
        {
            RequireShadowMode(entry);
            entries.Add(new LedgerEntryDto(
                RequireString(entry, "entryId"),
                RequireString(entry, "entryType"),
                RequireString(entry, "accountId"),
                RequireDecimal(entry, "amount"),
                RequireString(entry, "currency"),
                RequireString(entry, "debitAccount"),
                RequireString(entry, "creditAccount"),
                RequireString(entry, "reference"),
                RequireNullableString(entry, "description") ?? string.Empty,
                RequireString(entry, "ledgerHash"),
                RequireDateTime(entry, "createdAt")));
        }

        var totalCount = RequireInt32(root, "totalCount");
        var nextPageToken = RequireNullableString(root, "nextPageToken");
        return new QueryLedgerEntriesResult(true, entries, nextPageToken, totalCount, null);
    }

    public async Task<LogTransactionResult> LogTransactionAsync(LogTransactionRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Recording shadow transaction {TransactionId}", request.TransactionId);

        var metadata = request.Metadata.ToDictionary(pair => pair.Key, pair => (object?)pair.Value);
        var logId = GenerateId("TL", RequiredMetadata(metadata, "idempotencyKey"));
        var txHash = ComputeSha256Hash(JsonSerializer.Serialize(new
        {
            logId,
            request.TransactionId,
            request.TransactionType,
            request.SourceAccount,
            request.DestinationAccount,
            request.Amount,
            request.Currency,
            request.Status,
        }));
        var payload = new
        {
            logId,
            request.TransactionId,
            request.TransactionType,
            request.SourceAccount,
            request.DestinationAccount,
            request.Amount,
            request.Currency,
            request.Status,
            txHash,
            request.Metadata,
        };
        var response = await SendShadowWriteAsync(
            "/ledger/transactions",
            payload,
            metadata,
            ct);
        response.EnsureSuccessStatusCode();
        using var document = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
        var root = document.RootElement;
        RequireShadowMode(root);
        var confirmedLogId = RequireString(root, "logId");
        var confirmedHash = RequireString(root, "txHash");
        var createdAt = RequireDateTime(root, "createdAt");
        _ = RequireBoolean(root, "replayed");
        EnsureMatches(logId, confirmedLogId, "logId");
        EnsureMatches(txHash, confirmedHash, "txHash");

        await _auditTrail.LogAsync("KoreLedger.LogTransaction", new { logId, request.TransactionId, request.TransactionType, request.Amount, request.Currency, timestamp = createdAt });

        return new LogTransactionResult(true, confirmedLogId, confirmedHash, createdAt, null);
    }

    public async Task<GetTransactionLogResult> GetTransactionLogAsync(string transactionId, CancellationToken ct = default)
    {
        _logger.LogInformation("Getting shadow transaction log {TransactionId}", transactionId);
        
        var client = GetFabricClient();
        var response = await client.GetAsync($"{_fabricDataEndpoint}/ledger/transactions/{transactionId}", ct);
        if (!response.IsSuccessStatusCode)
            return new GetTransactionLogResult(false, new List<TransactionLogEntryDto>(), "Transaction not found");
        
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(json);
        var dtos = new List<TransactionLogEntryDto>();
        foreach (var log in RequireArray(doc.RootElement, "logs").EnumerateArray())
        {
            RequireShadowMode(log);
            var confirmedTransactionId = RequireString(log, "transactionId");
            EnsureMatches(transactionId, confirmedTransactionId, "transactionId");
            dtos.Add(new TransactionLogEntryDto(
                RequireString(log, "logId"),
                confirmedTransactionId,
                RequireString(log, "transactionType"),
                RequireString(log, "status"),
                RequireString(log, "txHash"),
                RequireDateTime(log, "createdAt")));
        }

        if (dtos.Count == 0)
            return new GetTransactionLogResult(false, dtos, "Transaction not found");

        return new GetTransactionLogResult(true, dtos, null);
    }

    public async Task<SyncLedgerResult> SyncLedgerAsync(SyncLedgerRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Creating shadow ledger sync snapshot for target {TargetSystem}", request.TargetSystem);

        var metadata = (request.Metadata ?? []).ToDictionary(pair => pair.Key, pair => (object?)pair.Value);
        var payload = new { request.TargetSystem, request.LastSyncHash, request.BatchSize };
        var response = await SendShadowWriteAsync("/ledger/sync", payload, metadata, ct);
        response.EnsureSuccessStatusCode();
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(json);
        var r = doc.RootElement;
        RequireShadowMode(r);
        var entriesSynced = RequireInt32(r, "entriesSynced");
        var syncHash = RequireString(r, "syncHash");
        var hasMore = RequireBoolean(r, "hasMore");
        var targetSystem = RequireString(r, "targetSystem");
        var syncedAt = RequireDateTime(r, "syncedAt");
        _ = RequireBoolean(r, "replayed");
        EnsureMatches(request.TargetSystem, targetSystem, "targetSystem");

        await _auditTrail.LogAsync("KoreLedger.Sync", new { request.TargetSystem, entriesSynced, syncHash, timestamp = syncedAt });

        return new SyncLedgerResult(true, entriesSynced, syncHash, syncedAt, hasMore, null);
    }

    public async Task<GetLedgerStateResult> GetLedgerStateAsync(string ledgerId, CancellationToken ct = default)
    {
        _logger.LogInformation("Getting shadow ledger state {LedgerId}", ledgerId);
        
        var client = GetFabricClient();
        var response = await client.GetAsync($"{_fabricDataEndpoint}/ledger/state/{ledgerId}", ct);
        if (!response.IsSuccessStatusCode)
            return new GetLedgerStateResult(false, ledgerId, "", 0, null, "UNKNOWN", "Failed to get ledger state");
        
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(json);
        var r = doc.RootElement;

        var confirmedLedgerId = RequireString(r, "ledgerId");
        EnsureMatches(ledgerId, confirmedLedgerId, "ledgerId");
        var status = RequireString(r, "status");
        if (!status.Equals("SHADOW", StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException($"Unexpected Fabric ledger state '{status}'.");
        return new GetLedgerStateResult(true, confirmedLedgerId,
            RequireString(r, "currentHash", allowEmpty: true),
            RequireInt64(r, "entryCount"),
            RequireNullableDateTime(r, "lastEntryAt"),
            status,
            null);
    }

    public async Task<CreateAuditEntryResult> CreateAuditEntryAsync(CreateAuditEntryRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Recording shadow audit entry for {ResourceType} {ResourceId}", request.ResourceType, request.ResourceId);

        var metadata = request.Context.ToDictionary(pair => pair.Key, pair => (object?)pair.Value);
        var auditId = GenerateId("AUD", RequiredMetadata(metadata, "idempotencyKey"));
        var auditHash = ComputeSha256Hash(JsonSerializer.Serialize(new
        {
            auditId,
            request.Action,
            request.ActorId,
            request.ResourceType,
            request.ResourceId,
            request.OldValue,
            request.NewValue,
            request.IpAddress,
        }));
        var payload = new
        {
            auditId,
            request.Action,
            request.ActorId,
            request.ResourceType,
            request.ResourceId,
            request.OldValue,
            request.NewValue,
            request.IpAddress,
            auditHash,
            context = request.Context,
        };
        var response = await SendShadowWriteAsync("/audit/entries", payload, metadata, ct);
        response.EnsureSuccessStatusCode();
        using var document = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
        var root = document.RootElement;
        RequireShadowMode(root);
        var confirmedAuditId = RequireString(root, "auditId");
        var confirmedAuditHash = RequireString(root, "auditHash");
        var createdAt = RequireDateTime(root, "createdAt");
        _ = RequireBoolean(root, "replayed");
        EnsureMatches(auditId, confirmedAuditId, "auditId");
        EnsureMatches(auditHash, confirmedAuditHash, "auditHash");

        await _auditTrail.LogAsync("KoreLedger.CreateAudit", new { auditId, request.ResourceType, request.ResourceId, request.Action, request.ActorId, timestamp = createdAt });

        return new CreateAuditEntryResult(true, confirmedAuditId, confirmedAuditHash, createdAt, null);
    }

    public async Task<QueryAuditTrailResult> QueryAuditTrailAsync(QueryAuditTrailRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Querying shadow audit trail for {ResourceType} {ResourceId}", request.ResourceType, request.ResourceId);
        
        var client = GetFabricClient();
        var queryParams = new List<string>();
        if (!string.IsNullOrEmpty(request.ResourceType)) queryParams.Add($"resourceType={Uri.EscapeDataString(request.ResourceType)}");
        if (!string.IsNullOrEmpty(request.ResourceId)) queryParams.Add($"resourceId={Uri.EscapeDataString(request.ResourceId)}");
        if (!string.IsNullOrEmpty(request.ActorId)) queryParams.Add($"actorId={Uri.EscapeDataString(request.ActorId)}");
        if (request.StartDate.HasValue) queryParams.Add($"startDate={Uri.EscapeDataString(request.StartDate.Value.ToString("O"))}");
        if (request.EndDate.HasValue) queryParams.Add($"endDate={Uri.EscapeDataString(request.EndDate.Value.ToString("O"))}");
        queryParams.Add($"pageSize={(request.PageSize > 0 ? request.PageSize : 100)}");
        
        var response = await client.GetAsync($"{_fabricDataEndpoint}/audit/entries?{string.Join("&", queryParams)}", ct);
        if (!response.IsSuccessStatusCode)
            return new QueryAuditTrailResult(false, new List<AuditEntryDto>(), "Failed to query audit trail", 0, null);
        
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(json);
        var root = doc.RootElement;
        var entries = new List<AuditEntryDto>();
        foreach (var entry in RequireArray(root, "entries").EnumerateArray())
        {
            RequireShadowMode(entry);
            entries.Add(new AuditEntryDto(
                RequireString(entry, "auditId"),
                RequireString(entry, "action"),
                RequireString(entry, "actorId"),
                RequireString(entry, "resourceType"),
                RequireString(entry, "resourceId"),
                RequireNullableString(entry, "oldValue"),
                RequireNullableString(entry, "newValue"),
                RequireNullableString(entry, "ipAddress"),
                RequireString(entry, "auditHash"),
                RequireDateTime(entry, "createdAt")));
        }

        var totalCount = RequireInt32(root, "totalCount");
        var nextPageToken = RequireNullableString(root, "nextPageToken");
        return new QueryAuditTrailResult(true, entries, nextPageToken, totalCount, null);
    }

    public async Task<AnchorToBlockchainResult> AnchorToBlockchainAsync(AnchorToBlockchainRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Requesting verified blockchain anchor for chain {Chain}", request.Chain);

        var metadata = request.Metadata.ToDictionary(pair => pair.Key, pair => (object?)pair.Value);
        var anchorId = GenerateId("ANC", RequiredMetadata(metadata, "idempotencyKey"));
        var payload = new { anchorId, request.Chain, request.DataHash };
        var response = await SendShadowWriteAsync("/blockchain/anchor", payload, metadata, ct);
        var json = await response.Content.ReadAsStringAsync(ct);
        if (!response.IsSuccessStatusCode)
        {
            using var failureDocument = JsonDocument.Parse(json);
            var error = RequireString(failureDocument.RootElement, "error");
            var message = RequireString(failureDocument.RootElement, "message");
            return new AnchorToBlockchainResult(
                false, anchorId, string.Empty, string.Empty, DateTime.MinValue, $"{error}: {message}");
        }

        using var doc = JsonDocument.Parse(json);
        var root = doc.RootElement;
        var confirmedAnchorId = RequireString(root, "anchorId");
        var txHash = RequireString(root, "txHash");
        var blockNumber = RequireString(root, "blockNumber");
        var anchoredAt = RequireDateTime(root, "anchoredAt");
        EnsureMatches(anchorId, confirmedAnchorId, "anchorId");

        await _auditTrail.LogAsync("KoreLedger.Anchor", new { anchorId, request.Chain, request.DataHash, txHash, blockNumber, timestamp = anchoredAt });

        return new AnchorToBlockchainResult(true, confirmedAnchorId, txHash, blockNumber, anchoredAt, null);
    }

    public async Task<VerifyAnchorResult> VerifyAnchorAsync(string anchorId, string dataHash, CancellationToken ct = default)
    {
        _logger.LogInformation("Verifying external blockchain anchor {AnchorId}", anchorId);
        
        var client = GetFabricClient();
        var response = await client.GetAsync($"{_fabricDataEndpoint}/blockchain/anchor/{anchorId}", ct);
        if (!response.IsSuccessStatusCode)
            return new VerifyAnchorResult(false, false, anchorId, "", "", DateTime.MinValue, "Anchor not found");
        
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(json);
        var r = doc.RootElement;
        var confirmedAnchorId = RequireString(r, "anchorId");
        EnsureMatches(anchorId, confirmedAnchorId, "anchorId");
        var storedHash = RequireString(r, "dataHash");
        var txHash = RequireString(r, "txHash");
        var blockNumber = RequireString(r, "blockNumber");
        var verifiedAt = RequireDateTime(r, "verifiedAt");
        var isValid = CryptographicOperations.FixedTimeEquals(
            Encoding.UTF8.GetBytes(storedHash),
            Encoding.UTF8.GetBytes(dataHash));

        return new VerifyAnchorResult(true, isValid, confirmedAnchorId, txHash, blockNumber, verifiedAt, null);
    }

    public async Task<ReconcileLedgerResult> ReconcileLedgerAsync(ReconcileLedgerRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Reconciling shadow ledger {SourceLedger} with {TargetLedger}", request.SourceLedger, request.TargetLedger);

        var metadata = (request.Metadata ?? []).ToDictionary(pair => pair.Key, pair => (object?)pair.Value);
        var reconciliationId = GenerateId("REC", RequiredMetadata(metadata, "idempotencyKey"));
        var payload = new { reconciliationId, request.SourceLedger, request.TargetLedger, request.StartDate, request.EndDate };
        var response = await SendShadowWriteAsync("/ledger/reconcile", payload, metadata, ct);
        response.EnsureSuccessStatusCode();
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(json);
        var r = doc.RootElement;
        RequireShadowMode(r);
        var confirmedReconciliationId = RequireString(r, "reconciliationId");
        var status = RequireString(r, "status");
        var progressPercent = RequireInt32(r, "progressPercent");
        var matchedEntries = RequireInt32(r, "matchedEntries");
        var unmatchedEntries = RequireInt32(r, "unmatchedEntries");
        var discrepancies = new List<string>();
        foreach (var discrepancy in RequireArray(r, "discrepancies").EnumerateArray())
        {
            if (discrepancy.ValueKind != JsonValueKind.String || string.IsNullOrWhiteSpace(discrepancy.GetString()))
                throw new InvalidDataException("Fabric ledger reconciliation contains an invalid discrepancy.");
            discrepancies.Add(discrepancy.GetString()!);
        }

        var startedAt = RequireDateTime(r, "startedAt");
        var completedAt = RequireDateTime(r, "completedAt");
        _ = RequireBoolean(r, "replayed");
        EnsureMatches(reconciliationId, confirmedReconciliationId, "reconciliationId");
        if (!status.Equals("COMPLETED", StringComparison.Ordinal) || progressPercent != 100)
            throw new InvalidDataException("Fabric ledger reconciliation did not return a completed result.");
        if (completedAt < startedAt)
            throw new InvalidDataException("Fabric ledger reconciliation completion precedes its start time.");

        await _auditTrail.LogAsync("KoreLedger.Reconcile", new { reconciliationId, request.SourceLedger, request.TargetLedger, matchedEntries, unmatchedEntries, timestamp = completedAt });

        return new ReconcileLedgerResult(true, confirmedReconciliationId, matchedEntries, unmatchedEntries, discrepancies, completedAt, null);
    }

    public async Task<GetReconciliationStatusResult> GetReconciliationStatusAsync(string reconciliationId, CancellationToken ct = default)
    {
        _logger.LogInformation("Getting shadow reconciliation status {ReconciliationId}", reconciliationId);
        
        var client = GetFabricClient();
        var response = await client.GetAsync($"{_fabricDataEndpoint}/ledger/reconcile/{reconciliationId}", ct);
        if (!response.IsSuccessStatusCode)
            return new GetReconciliationStatusResult(false, reconciliationId, "NOT_FOUND", 0, 0, 0, DateTime.MinValue, null, "Reconciliation not found");
        
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(json);
        var r = doc.RootElement;
        RequireShadowMode(r);
        var confirmedReconciliationId = RequireString(r, "reconciliationId");
        EnsureMatches(reconciliationId, confirmedReconciliationId, "reconciliationId");
        var status = RequireString(r, "status");
        var progressPercent = RequireInt32(r, "progressPercent");
        var completedAt = RequireNullableDateTime(r, "completedAt");
        if (status.Equals("COMPLETED", StringComparison.Ordinal)
            && (progressPercent != 100 || completedAt is null))
        {
            throw new InvalidDataException("Completed Fabric ledger reconciliation lacks completion evidence.");
        }

        return new GetReconciliationStatusResult(true, confirmedReconciliationId, status, progressPercent,
            RequireInt32(r, "matchedEntries"),
            RequireInt32(r, "unmatchedEntries"),
            RequireDateTime(r, "startedAt"),
            completedAt,
            null);
    }

    private static string GenerateId(string prefix, string idempotencyKey)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes($"{prefix}:{idempotencyKey}"));
        return $"{prefix}-{Convert.ToHexString(bytes.AsSpan(0, 12))}";
    }

    private static string ComputeSha256Hash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    private static string RequireString(JsonElement element, string propertyName, bool allowEmpty = false)
    {
        if (!element.TryGetProperty(propertyName, out var property)
            || property.ValueKind != JsonValueKind.String
            || (!allowEmpty && string.IsNullOrWhiteSpace(property.GetString())))
        {
            throw new InvalidDataException($"Fabric ledger response is missing required string '{propertyName}'.");
        }

        return property.GetString()!;
    }

    private static DateTime RequireDateTime(JsonElement element, string propertyName)
    {
        if (!element.TryGetProperty(propertyName, out var property)
            || property.ValueKind != JsonValueKind.String
            || !property.TryGetDateTime(out var value))
        {
            throw new InvalidDataException($"Fabric ledger response is missing required timestamp '{propertyName}'.");
        }

        return value;
    }

    private static DateTime? RequireNullableDateTime(JsonElement element, string propertyName)
    {
        if (!element.TryGetProperty(propertyName, out var property))
            throw new InvalidDataException($"Fabric ledger response is missing required timestamp '{propertyName}'.");
        if (property.ValueKind == JsonValueKind.Null)
            return null;
        if (property.ValueKind == JsonValueKind.String && property.TryGetDateTime(out var value))
            return value;
        throw new InvalidDataException($"Fabric ledger response contains invalid timestamp '{propertyName}'.");
    }

    private static string? RequireNullableString(JsonElement element, string propertyName)
    {
        if (!element.TryGetProperty(propertyName, out var property))
            throw new InvalidDataException($"Fabric ledger response is missing required property '{propertyName}'.");
        if (property.ValueKind == JsonValueKind.Null)
            return null;
        if (property.ValueKind == JsonValueKind.String)
            return property.GetString();
        throw new InvalidDataException($"Fabric ledger response contains invalid string '{propertyName}'.");
    }

    private static decimal RequireDecimal(JsonElement element, string propertyName)
    {
        if (!element.TryGetProperty(propertyName, out var property)
            || property.ValueKind != JsonValueKind.Number
            || !property.TryGetDecimal(out var value))
        {
            throw new InvalidDataException($"Fabric ledger response is missing required decimal '{propertyName}'.");
        }

        return value;
    }

    private static long RequireInt64(JsonElement element, string propertyName)
    {
        if (!element.TryGetProperty(propertyName, out var property)
            || property.ValueKind != JsonValueKind.Number
            || !property.TryGetInt64(out var value))
        {
            throw new InvalidDataException($"Fabric ledger response is missing required integer '{propertyName}'.");
        }

        return value;
    }

    private static int RequireInt32(JsonElement element, string propertyName)
    {
        if (!element.TryGetProperty(propertyName, out var property)
            || property.ValueKind != JsonValueKind.Number
            || !property.TryGetInt32(out var value))
        {
            throw new InvalidDataException($"Fabric ledger response is missing required integer '{propertyName}'.");
        }

        return value;
    }

    private static bool RequireBoolean(JsonElement element, string propertyName)
    {
        if (!element.TryGetProperty(propertyName, out var property)
            || property.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
        {
            throw new InvalidDataException($"Fabric ledger response is missing required boolean '{propertyName}'.");
        }

        return property.GetBoolean();
    }

    private static JsonElement RequireArray(JsonElement element, string propertyName)
    {
        if (!element.TryGetProperty(propertyName, out var property)
            || property.ValueKind != JsonValueKind.Array)
        {
            throw new InvalidDataException($"Fabric ledger response is missing required array '{propertyName}'.");
        }

        return property;
    }

    private static void RequireShadowMode(JsonElement element)
    {
        var executionMode = RequireString(element, "executionMode");
        if (!executionMode.Equals("SHADOW", StringComparison.OrdinalIgnoreCase))
        {
            throw new InvalidDataException($"Unexpected Fabric ledger execution mode '{executionMode}'.");
        }
    }

    private static void EnsureMatches(string expected, string actual, string propertyName)
    {
        if (!actual.Equals(expected, StringComparison.Ordinal))
        {
            throw new InvalidDataException($"Fabric ledger response {propertyName} does not match the request.");
        }
    }

    private async Task<HttpResponseMessage> SendShadowWriteAsync(
        string path,
        object payload,
        IReadOnlyDictionary<string, object?> metadata,
        CancellationToken ct)
    {
        var correlationId = RequiredMetadata(metadata, "correlationId");
        if (!Guid.TryParse(correlationId, out _))
        {
            throw new InvalidOperationException("Ledger metadata correlationId must be a UUID.");
        }

        var idempotencyKey = RequiredMetadata(metadata, "idempotencyKey");
        var executionMode = RequiredMetadata(metadata, "executionMode");
        if (!executionMode.Equals("SHADOW", StringComparison.OrdinalIgnoreCase))
        {
            throw new InvalidOperationException(
                "Fabric ledger writes are shadow-only; metadata executionMode must be SHADOW.");
        }

        using var message = new HttpRequestMessage(HttpMethod.Post, $"{_fabricDataEndpoint}{path}")
        {
            Content = JsonContent.Create(payload),
        };
        message.Headers.Add("X-Correlation-ID", correlationId);
        message.Headers.Add("X-Idempotency-Key", idempotencyKey);
        message.Headers.Add("X-KoreNet-Ledger-Mode", "SHADOW");
        return await GetFabricClient().SendAsync(message, ct);
    }

    private static string RequiredMetadata(
        IReadOnlyDictionary<string, object?> metadata,
        string key)
    {
        var match = metadata.FirstOrDefault(pair => pair.Key.Equals(key, StringComparison.OrdinalIgnoreCase));
        var value = match.Value switch
        {
            JsonElement element when element.ValueKind == JsonValueKind.String => element.GetString(),
            JsonElement element => element.ToString(),
            null => null,
            _ => match.Value.ToString(),
        };
        if (string.IsNullOrWhiteSpace(value))
        {
            throw new InvalidOperationException($"Ledger metadata {key} is required.");
        }

        return value.Trim();
    }
}
