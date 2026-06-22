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
        _logger.LogInformation("PRODUCTION: Processing ledger request {Operation}", request.Operation);

        // Forward the operation to the real Fabric.Data ledger backend. Fail-closed on backend error
        // (EnsureSuccessStatusCode) - never fabricate success.
        var client = GetFabricClient();
        var payload = new { operation = request.Operation, parameters = request.Parameters };
        var response = await client.PostAsJsonAsync($"{_fabricDataEndpoint}/ledger/process", payload, cancellationToken);
        response.EnsureSuccessStatusCode();
        var body = await response.Content.ReadAsStringAsync(cancellationToken);

        await _auditTrail.LogAsync("KoreLedger.Process", new { request.Operation, timestamp = DateTime.UtcNow });
        return new ServiceResult(true, "Processed successfully", new Dictionary<string, object>
        {
            ["operation"] = request.Operation,
            ["response"] = body,
            ["timestamp"] = DateTime.UtcNow
        });
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow));
    }

    public async Task<CreateLedgerEntryResult> CreateLedgerEntryAsync(CreateLedgerEntryRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Creating ledger entry for account {AccountId}", request.AccountId);
        
        var entryId = GenerateId("LE");
        var ledgerHash = ComputeSha256Hash(entryId + request.AccountId + request.Amount + request.Currency);
        
        var client = GetFabricClient();
        var payload = new { entryId, request.EntryType, request.AccountId, request.Amount, request.Currency, request.DebitAccount, request.CreditAccount, request.Reference, request.Description, ledgerHash, createdAt = DateTime.UtcNow };
        var response = await client.PostAsJsonAsync($"{_fabricDataEndpoint}/ledger/entries", payload, ct);
        response.EnsureSuccessStatusCode();
        
        await _auditTrail.LogAsync("KoreLedger.CreateEntry", new { entryId, request.AccountId, request.EntryType, request.Amount, request.Currency, timestamp = DateTime.UtcNow });
        
        return new CreateLedgerEntryResult(true, entryId, ledgerHash, DateTime.UtcNow, null);
    }

    public async Task<GetLedgerEntryResult> GetLedgerEntryAsync(string entryId, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Getting ledger entry {EntryId}", entryId);
        
        var client = GetFabricClient();
        var response = await client.GetAsync($"{_fabricDataEndpoint}/ledger/entries/{entryId}", ct);
        if (!response.IsSuccessStatusCode)
            return new GetLedgerEntryResult(false, entryId, "", "", 0m, "", "", "", "", "", "", DateTime.MinValue, "Entry not found");
        
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(json);
        var r = doc.RootElement;
        return new GetLedgerEntryResult(true, entryId,
            r.TryGetProperty("entryType", out var et) ? et.GetString() ?? "" : "",
            r.TryGetProperty("accountId", out var ai) ? ai.GetString() ?? "" : "",
            r.TryGetProperty("amount", out var am) ? am.GetDecimal() : 0m,
            r.TryGetProperty("currency", out var cu) ? cu.GetString() ?? "" : "",
            r.TryGetProperty("debitAccount", out var da) ? da.GetString() ?? "" : "",
            r.TryGetProperty("creditAccount", out var ca) ? ca.GetString() ?? "" : "",
            r.TryGetProperty("reference", out var rf) ? rf.GetString() ?? "" : "",
            r.TryGetProperty("description", out var ds) ? ds.GetString() ?? "" : "",
            r.TryGetProperty("ledgerHash", out var lh) ? lh.GetString() ?? "" : "",
            r.TryGetProperty("createdAt", out var cr) ? cr.GetDateTime() : DateTime.MinValue,
            null);
    }

    public async Task<QueryLedgerEntriesResult> QueryLedgerEntriesAsync(QueryLedgerEntriesRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Querying ledger entries for account {AccountId}", request.AccountId);
        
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
        var entries = new List<LedgerEntryDto>();
        if (doc.RootElement.TryGetProperty("entries", out var arr))
        {
            foreach (var e in arr.EnumerateArray())
            {
                entries.Add(new LedgerEntryDto(
                    e.TryGetProperty("entryId", out var eid) ? eid.GetString() ?? "" : "",
                    e.TryGetProperty("entryType", out var ety) ? ety.GetString() ?? "" : "",
                    e.TryGetProperty("accountId", out var aid) ? aid.GetString() ?? "" : "",
                    e.TryGetProperty("amount", out var amt) ? amt.GetDecimal() : 0m,
                    e.TryGetProperty("currency", out var cur) ? cur.GetString() ?? "" : "",
                    e.TryGetProperty("debitAccount", out var dac) ? dac.GetString() ?? "" : "",
                    e.TryGetProperty("creditAccount", out var cac) ? cac.GetString() ?? "" : "",
                    e.TryGetProperty("reference", out var rfe) ? rfe.GetString() ?? "" : "",
                    e.TryGetProperty("description", out var dsc) ? dsc.GetString() ?? "" : "",
                    e.TryGetProperty("ledgerHash", out var lhs) ? lhs.GetString() ?? "" : "",
                    e.TryGetProperty("createdAt", out var cra) ? cra.GetDateTime() : DateTime.MinValue));
            }
        }
        
        return new QueryLedgerEntriesResult(true, entries, null, entries.Count, null);
    }

    public async Task<LogTransactionResult> LogTransactionAsync(LogTransactionRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Logging transaction {TransactionId}", request.TransactionId);
        
        var logId = GenerateId("TL");
        var txHash = ComputeSha256Hash(logId + request.TransactionId + request.Amount);
        
        var client = GetFabricClient();
        var payload = new { logId, request.TransactionId, request.TransactionType, request.SourceAccount, request.DestinationAccount, request.Amount, request.Currency, request.Status, txHash, createdAt = DateTime.UtcNow };
        var response = await client.PostAsJsonAsync($"{_fabricDataEndpoint}/ledger/transactions", payload, ct);
        response.EnsureSuccessStatusCode();
        
        await _auditTrail.LogAsync("KoreLedger.LogTransaction", new { logId, request.TransactionId, request.TransactionType, request.Amount, request.Currency, timestamp = DateTime.UtcNow });
        
        return new LogTransactionResult(true, logId, txHash, DateTime.UtcNow, null);
    }

    public async Task<GetTransactionLogResult> GetTransactionLogAsync(string transactionId, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Getting transaction log {TransactionId}", transactionId);
        
        var client = GetFabricClient();
        var response = await client.GetAsync($"{_fabricDataEndpoint}/ledger/transactions/{transactionId}", ct);
        if (!response.IsSuccessStatusCode)
            return new GetTransactionLogResult(false, new List<TransactionLogEntryDto>(), "Transaction not found");
        
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(json);
        var dtos = new List<TransactionLogEntryDto>();
        if (doc.RootElement.TryGetProperty("logs", out var arr))
        {
            foreach (var l in arr.EnumerateArray())
            {
                dtos.Add(new TransactionLogEntryDto(
                    l.TryGetProperty("logId", out var lid) ? lid.GetString() ?? "" : "",
                    l.TryGetProperty("transactionId", out var tid) ? tid.GetString() ?? "" : "",
                    l.TryGetProperty("transactionType", out var tty) ? tty.GetString() ?? "" : "",
                    l.TryGetProperty("status", out var sts) ? sts.GetString() ?? "" : "",
                    l.TryGetProperty("txHash", out var txh) ? txh.GetString() ?? "" : "",
                    l.TryGetProperty("createdAt", out var cra) ? cra.GetDateTime() : DateTime.MinValue));
            }
        }
        
        return new GetTransactionLogResult(true, dtos, null);
    }

    public async Task<SyncLedgerResult> SyncLedgerAsync(SyncLedgerRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Syncing ledger with target {TargetSystem}", request.TargetSystem);
        
        var client = GetFabricClient();
        var payload = new { request.TargetSystem, request.BatchSize, timestamp = DateTime.UtcNow };
        var response = await client.PostAsJsonAsync($"{_fabricDataEndpoint}/ledger/sync", payload, ct);
        response.EnsureSuccessStatusCode();
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(json);
        var r = doc.RootElement;
        var entriesSynced = r.TryGetProperty("entriesSynced", out var es) ? es.GetInt32() : 0;
        var syncHash = r.TryGetProperty("syncHash", out var sh) ? sh.GetString() ?? "" : ComputeSha256Hash(DateTime.UtcNow.ToString("O") + request.TargetSystem);
        var hasMore = r.TryGetProperty("hasMore", out var hm) && hm.GetBoolean();
        
        await _auditTrail.LogAsync("KoreLedger.Sync", new { request.TargetSystem, entriesSynced, syncHash, timestamp = DateTime.UtcNow });
        
        return new SyncLedgerResult(true, entriesSynced, syncHash, DateTime.UtcNow, hasMore, null);
    }

    public async Task<GetLedgerStateResult> GetLedgerStateAsync(string ledgerId, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Getting ledger state {LedgerId}", ledgerId);
        
        var client = GetFabricClient();
        var response = await client.GetAsync($"{_fabricDataEndpoint}/ledger/state/{ledgerId}", ct);
        if (!response.IsSuccessStatusCode)
            return new GetLedgerStateResult(false, ledgerId, "", 0, null, "UNKNOWN", "Failed to get ledger state");
        
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(json);
        var r = doc.RootElement;
        
        return new GetLedgerStateResult(true, ledgerId,
            r.TryGetProperty("currentHash", out var ch) ? ch.GetString() ?? "" : "",
            r.TryGetProperty("entryCount", out var ec) ? ec.GetInt32() : 0,
            r.TryGetProperty("lastEntryAt", out var le) ? le.GetDateTime() : (DateTime?)null,
            r.TryGetProperty("status", out var st) ? st.GetString() ?? "ACTIVE" : "ACTIVE",
            null);
    }

    public async Task<CreateAuditEntryResult> CreateAuditEntryAsync(CreateAuditEntryRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Creating audit entry for {ResourceType} {ResourceId}", request.ResourceType, request.ResourceId);
        
        var auditId = GenerateId("AUD");
        var auditHash = ComputeSha256Hash(auditId + request.Action + request.ActorId + request.ResourceId);
        
        var client = GetFabricClient();
        var payload = new { auditId, request.Action, request.ActorId, request.ResourceType, request.ResourceId, request.OldValue, request.NewValue, request.IpAddress, auditHash, createdAt = DateTime.UtcNow };
        var response = await client.PostAsJsonAsync($"{_fabricDataEndpoint}/audit/entries", payload, ct);
        response.EnsureSuccessStatusCode();
        
        await _auditTrail.LogAsync("KoreLedger.CreateAudit", new { auditId, request.ResourceType, request.ResourceId, request.Action, request.ActorId, timestamp = DateTime.UtcNow });
        
        return new CreateAuditEntryResult(true, auditId, auditHash, DateTime.UtcNow, null);
    }

    public async Task<QueryAuditTrailResult> QueryAuditTrailAsync(QueryAuditTrailRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Querying audit trail for {ResourceType} {ResourceId}", request.ResourceType, request.ResourceId);
        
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
        var entries = new List<AuditEntryDto>();
        if (doc.RootElement.TryGetProperty("entries", out var arr))
        {
            foreach (var e in arr.EnumerateArray())
            {
                entries.Add(new AuditEntryDto(
                    e.TryGetProperty("auditId", out var aid) ? aid.GetString() ?? "" : "",
                    e.TryGetProperty("action", out var act) ? act.GetString() ?? "" : "",
                    e.TryGetProperty("actorId", out var aci) ? aci.GetString() ?? "" : "",
                    e.TryGetProperty("resourceType", out var rty) ? rty.GetString() ?? "" : "",
                    e.TryGetProperty("resourceId", out var rid) ? rid.GetString() ?? "" : "",
                    e.TryGetProperty("oldValue", out var ov) ? ov.GetString() : null,
                    e.TryGetProperty("newValue", out var nv) ? nv.GetString() : null,
                    e.TryGetProperty("ipAddress", out var ip) ? ip.GetString() : null,
                    e.TryGetProperty("auditHash", out var ah) ? ah.GetString() ?? "" : "",
                    e.TryGetProperty("createdAt", out var cra) ? cra.GetDateTime() : DateTime.MinValue));
            }
        }
        
        return new QueryAuditTrailResult(true, entries, null, entries.Count, null);
    }

    public async Task<AnchorToBlockchainResult> AnchorToBlockchainAsync(AnchorToBlockchainRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Anchoring data to blockchain {Chain}", request.Chain);
        
        var anchorId = GenerateId("ANC");
        
        var client = GetFabricClient();
        var payload = new { anchorId, request.Chain, request.DataHash, timestamp = DateTime.UtcNow };
        var response = await client.PostAsJsonAsync($"{_fabricDataEndpoint}/blockchain/anchor", payload, ct);
        response.EnsureSuccessStatusCode();
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(json);
        var txHash = doc.RootElement.TryGetProperty("txHash", out var th) ? th.GetString() ?? "" : "";
        var blockNumber = doc.RootElement.TryGetProperty("blockNumber", out var bn) ? bn.GetString() ?? "" : "";
        
        await _auditTrail.LogAsync("KoreLedger.Anchor", new { anchorId, request.Chain, request.DataHash, txHash, blockNumber, timestamp = DateTime.UtcNow });
        
        return new AnchorToBlockchainResult(true, anchorId, txHash, blockNumber, DateTime.UtcNow, null);
    }

    public async Task<VerifyAnchorResult> VerifyAnchorAsync(string anchorId, string dataHash, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Verifying anchor {AnchorId}", anchorId);
        
        var client = GetFabricClient();
        var response = await client.GetAsync($"{_fabricDataEndpoint}/blockchain/anchor/{anchorId}", ct);
        if (!response.IsSuccessStatusCode)
            return new VerifyAnchorResult(false, false, anchorId, "", "", DateTime.MinValue, "Anchor not found");
        
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(json);
        var r = doc.RootElement;
        var storedHash = r.TryGetProperty("dataHash", out var dh) ? dh.GetString() ?? "" : "";
        var isValid = storedHash == dataHash;
        var txHash = r.TryGetProperty("txHash", out var th) ? th.GetString() ?? "" : "";
        var blockNumber = r.TryGetProperty("blockNumber", out var bn) ? bn.GetString() ?? "" : "";
        
        return new VerifyAnchorResult(true, isValid, anchorId, txHash, blockNumber, DateTime.UtcNow, null);
    }

    public async Task<ReconcileLedgerResult> ReconcileLedgerAsync(ReconcileLedgerRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Reconciling ledger {SourceLedger} with {TargetLedger}", request.SourceLedger, request.TargetLedger);
        
        var reconciliationId = GenerateId("REC");
        
        var client = GetFabricClient();
        var payload = new { reconciliationId, request.SourceLedger, request.TargetLedger, request.StartDate, request.EndDate, timestamp = DateTime.UtcNow };
        var response = await client.PostAsJsonAsync($"{_fabricDataEndpoint}/ledger/reconcile", payload, ct);
        response.EnsureSuccessStatusCode();
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(json);
        var r = doc.RootElement;
        var matchedEntries = r.TryGetProperty("matchedEntries", out var me) ? me.GetInt32() : 0;
        var unmatchedEntries = r.TryGetProperty("unmatchedEntries", out var ue) ? ue.GetInt32() : 0;
        var discrepancies = new List<string>();
        if (r.TryGetProperty("discrepancies", out var disc))
            foreach (var d in disc.EnumerateArray())
                discrepancies.Add(d.GetString() ?? "");
        
        await _auditTrail.LogAsync("KoreLedger.Reconcile", new { reconciliationId, request.SourceLedger, request.TargetLedger, matchedEntries, unmatchedEntries, timestamp = DateTime.UtcNow });
        
        return new ReconcileLedgerResult(true, reconciliationId, matchedEntries, unmatchedEntries, discrepancies, DateTime.UtcNow, null);
    }

    public async Task<GetReconciliationStatusResult> GetReconciliationStatusAsync(string reconciliationId, CancellationToken ct = default)
    {
        _logger.LogInformation("PRODUCTION: Getting reconciliation status {ReconciliationId}", reconciliationId);
        
        var client = GetFabricClient();
        var response = await client.GetAsync($"{_fabricDataEndpoint}/ledger/reconcile/{reconciliationId}", ct);
        if (!response.IsSuccessStatusCode)
            return new GetReconciliationStatusResult(false, reconciliationId, "NOT_FOUND", 0, 0, 0, DateTime.MinValue, null, "Reconciliation not found");
        
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = JsonDocument.Parse(json);
        var r = doc.RootElement;
        var status = r.TryGetProperty("status", out var st) ? st.GetString() ?? "UNKNOWN" : "UNKNOWN";
        var progressPercent = status == "COMPLETED" ? 100 : r.TryGetProperty("progressPercent", out var pp) ? pp.GetInt32() : 50;
        
        return new GetReconciliationStatusResult(true, reconciliationId, status, progressPercent,
            r.TryGetProperty("matchedEntries", out var me) ? me.GetInt32() : 0,
            r.TryGetProperty("unmatchedEntries", out var ue) ? ue.GetInt32() : 0,
            r.TryGetProperty("startedAt", out var sa) ? sa.GetDateTime() : DateTime.MinValue,
            r.TryGetProperty("completedAt", out var ca) ? ca.GetDateTime() : (DateTime?)null,
            null);
    }

    private static string GenerateId(string prefix)
    {
        return $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateSecureId(8)}";
    }

    private static string GenerateSecureId(int length)
    {
        var bytes = new byte[length / 2];
        RandomNumberGenerator.Fill(bytes);
        return Convert.ToHexString(bytes).ToUpperInvariant();
    }

    private static string ComputeSha256Hash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}
