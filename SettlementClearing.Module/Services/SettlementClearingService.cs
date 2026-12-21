using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.SettlementTruth;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;

namespace SettlementClearing.Module.Services;

/// <summary>
/// PRODUCTION Settlement & Clearing Service — Version 7.7.7
/// Settlement cycles, clearing house integration, netting, batch settlement, RTGS finality, T+0 flash settlement
/// </summary>
public class SettlementClearingService : ISettlementClearingService, IDisposable
{
    private readonly ILogger<SettlementClearingService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly GrpcChannel? _grpcChannel;
    public SettlementClearingService(ILogger<SettlementClearingService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("SettlementClearingService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true, PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5) }, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    public async Task<SettlementResult> CreateSettlementBatchAsync(CreateSettlementBatchRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Settlement: Creating batch {Name} type={Type} currency={Currency}", request.Name, request.Type, request.Currency);
        var batchId = GenerateKoreId("SETL");
        var payload = new { entity_type = "settlement_batch", entity_id = batchId, data = new { batch_id = batchId, name = request.Name, type = request.Type, currency = request.Currency, clearing_house = request.ClearingHouse, participant_ids = request.ParticipantIds, metadata = request.Metadata, status = "Open", entry_count = 0, total_amount = 0m, created_at = DateTime.UtcNow.ToString("O") } };
        var response = await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", payload, ct);
        response.EnsureSuccessStatusCode();
        await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/settlement/create-batch", new { operation = "create_batch", batch_id = batchId, lick_signature = request.LickSignature }, ct);
        await _auditTrail.LogAsync("Settlement.Batch.Created", new { batchId, request.Name, request.Type });
        var lick = ComputeLickSignature($"{batchId}|create|{DateTime.UtcNow:O}");
        return new SettlementResult(true, batchId, "Open", null, lick, DateTime.UtcNow, null);
    }

    public async Task<SettlementResult> AddToSettlementAsync(string batchId, SettlementEntry entry, CancellationToken ct = default)
    {
        _logger.LogInformation("Settlement: Adding entry to batch {BatchId} txn={TxnId} amount={Amount}", batchId, entry.TransactionId, entry.Amount);
        var entryPayload = new { entity_type = "settlement_entry", entity_id = $"{batchId}-{entry.TransactionId}", data = new { batch_id = batchId, transaction_id = entry.TransactionId, amount = entry.Amount, currency = entry.Currency, source_account = entry.SourceAccount, destination_account = entry.DestinationAccount, type = entry.Type, added_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", entryPayload, ct);
        await _auditTrail.LogAsync("Settlement.Entry.Added", new { batchId, entry.TransactionId, entry.Amount });
        return new SettlementResult(true, batchId, "Open", null, null, DateTime.UtcNow, null);
    }

    public async Task<SettlementResult> ExecuteSettlementAsync(string batchId, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("Settlement: Executing settlement batch {BatchId}", batchId);
        // TRUTH-ADOPT: payment-identity dedupe — the same batch can never be
        // executed twice across retries, callbacks or failover. Fail closed.
        var execGate = await SettlementClearingTruthGuards.TryBeginAsync(
            batchId, "ExecuteSettlement", lickSignature, batchId, ct);
        if (!execGate.Granted)
        {
            return new SettlementResult(false, batchId, "DuplicateBlocked", null, null, DateTime.UtcNow,
                $"blocked: duplicate-execution — {execGate.Code}: {execGate.Detail}");
        }
        var execPayload = new { operation = "execute_settlement", batch_id = batchId, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/settlement/execute", execPayload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);

        // FAIL-CLOSED: never synthesize a transaction hash. Previously a random hash was
        // fabricated when KoreChain returned none, then the batch was written "Settled".
        var txHash = result?.GetValueOrDefault("tx_hash")?.ToString();
        if (string.IsNullOrWhiteSpace(txHash))
        {
            _logger.LogError("Settlement.Execute for {BatchId} returned no tx_hash from KoreChain; failing closed", batchId);
            await SettlementClearingTruthGuards.DuplicateExecutions.MarkFailedAsync(batchId, ct);
            await _auditTrail.LogAsync("Settlement.Execute.Unconfirmed", new { batchId, Reason = "blocked: korechain-tx-hash — execute response carried no transaction hash" });
            return new SettlementResult(false, batchId, "ExecutionUnconfirmed", null, null, DateTime.UtcNow,
                "blocked: korechain-tx-hash — KoreChain execute response did not include a transaction hash; settlement cannot be claimed.");
        }

        // TRUTH-ADOPT: KoreChain tx hash is a TransportAck fact at most; a
        // rail-reported terminal settled status is RailSettlement. Beneficiary
        // credit is never minted on the clearing path.
        await SettlementClearingTruthGuards.RecordEvidenceAsync(
            SettlementEvidenceClass.TransportAck, batchId, 0m, string.Empty,
            "KORECHAIN", txHash, batchId, ct);

        // A returned hash evidences broadcast/acceptance (a TransportAck/RailSettlement
        // fact at most). "Settled" additionally requires the rail to report a terminal
        // settled status; otherwise record the truthful partial outcome "Submitted".
        var railStatus = result?.GetValueOrDefault("status")?.ToString();
        var railSettled = !string.IsNullOrWhiteSpace(railStatus)
            && (railStatus.Equals("SETTLED", StringComparison.OrdinalIgnoreCase)
                || railStatus.Equals("COMPLETED", StringComparison.OrdinalIgnoreCase)
                || railStatus.Equals("FINALIZED", StringComparison.OrdinalIgnoreCase)
                || railStatus.Equals("FINALISED", StringComparison.OrdinalIgnoreCase));
        if (railSettled)
        {
            await SettlementClearingTruthGuards.RecordEvidenceAsync(
                SettlementEvidenceClass.RailSettlement, batchId, 0m, string.Empty,
                "KORECHAIN", txHash, batchId, ct);
        }

        // TRUTH-ADOPT: "Settled" may only be written under a durable
        // internal-outcome decision naming MARK_SETTLED. Absent, conflicting
        // or ambiguous authority fails closed to the truthful "Submitted"
        // partial outcome — reconciliation continues.
        var settledVerdict = railSettled
            ? await SettlementClearingTruthGuards.AuthorizeSettledWriteAsync(
                batchId, $"SettlementExecute:{batchId}", txHash,
                "SettlementClearing.Module.SettlementClearingService", ct)
            : null;
        var batchStatus = railSettled && settledVerdict!.Allowed ? "Settled" : "Submitted";
        if (railSettled && !settledVerdict!.Allowed)
        {
            _logger.LogWarning(
                "Settlement.Execute for {BatchId}: rail reported settled but outcome decision refused — writing truthful partial outcome Submitted ({Code})",
                batchId, settledVerdict.Code);
        }

        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/settlement_batch/{Uri.EscapeDataString(batchId)}", new { updates = new { status = batchStatus, tx_hash = txHash, submitted_at = DateTime.UtcNow.ToString("O"), settled_at = railSettled ? DateTime.UtcNow.ToString("O") : null } }, ct);
        await _auditTrail.LogAsync("Settlement.Executed", new { batchId, txHash, railStatus, railSettled, batchStatus });
        await SettlementClearingTruthGuards.DuplicateExecutions.MarkCompletedAsync(batchId, txHash, ct);
        var lick = ComputeLickSignature($"{batchId}|settle|{DateTime.UtcNow:O}");
        return new SettlementResult(true, batchId, batchStatus, txHash, lick, DateTime.UtcNow, null);
    }

    public async Task<ClearingResult> SubmitForClearingAsync(ClearingRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Settlement: Submitting batch {BatchId} for clearing at {House}", request.BatchId, request.ClearingHouse);
        var clearingId = GenerateKoreId("CLR");
        // TRUTH-ADOPT: dedupe on batch + clearing house + currency so the same
        // clearing submission can never execute twice. Fail closed.
        var clearGate = await SettlementClearingTruthGuards.TryBeginAsync(
            request.BatchId, "SubmitForClearing",
            $"{request.ClearingHouse}|{request.Currency}", clearingId, ct);
        if (!clearGate.Granted)
        {
            return new ClearingResult(false, clearingId, "DuplicateBlocked", null, DateTime.UtcNow,
                $"blocked: duplicate-execution — {clearGate.Code}: {clearGate.Detail}");
        }
        var clearPayload = new { operation = "submit_clearing", clearing_id = clearingId, batch_id = request.BatchId, clearing_house = request.ClearingHouse, currency = request.Currency, entry_count = request.Entries.Count, lick_signature = request.LickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/settlement/clearing", clearPayload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = result?.GetValueOrDefault("tx_hash")?.ToString();
        if (!string.IsNullOrWhiteSpace(txHash))
        {
            await SettlementClearingTruthGuards.RecordEvidenceAsync(
                SettlementEvidenceClass.TransportAck, clearingId, 0m, string.Empty,
                "KORECHAIN", txHash, clearingId, ct);
        }
        await SettlementClearingTruthGuards.DuplicateExecutions.MarkCompletedAsync(clearingId, txHash ?? clearingId, ct);
        await _auditTrail.LogAsync("Settlement.Clearing.Submitted", new { clearingId, request.BatchId, request.ClearingHouse });
        return new ClearingResult(true, clearingId, "Submitted", txHash, DateTime.UtcNow, null);
    }

    public async Task<ClearingResult> GetClearingStatusAsync(string clearingId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/settlement/clearing/{Uri.EscapeDataString(clearingId)}", ct);
        if (!response.IsSuccessStatusCode) return new ClearingResult(false, clearingId, "NotFound", null, DateTime.UtcNow, "Clearing not found");
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        return new ClearingResult(true, clearingId, result?.GetValueOrDefault("status")?.ToString() ?? "Pending", result?.GetValueOrDefault("tx_hash")?.ToString(), DateTime.UtcNow, null);
    }

    public async Task<NettingResult> CalculateNettingAsync(NettingRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Settlement: Calculating netting for cycle {CycleId} with {Count} participants", request.CycleId, request.ParticipantIds.Count);
        var nettingPayload = new { operation = "calculate_netting", participant_ids = request.ParticipantIds, currency = request.Currency, cycle_id = request.CycleId };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/settlement/netting", nettingPayload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var gross = decimal.TryParse(result?.GetValueOrDefault("gross_amount")?.ToString(), out var g) ? g : 0m;
        var net = decimal.TryParse(result?.GetValueOrDefault("net_amount")?.ToString(), out var n) ? n : 0m;
        await _auditTrail.LogAsync("Settlement.Netting.Calculated", new { request.CycleId, request.ParticipantIds.Count, gross, net });
        return new NettingResult(true, request.CycleId, request.ParticipantIds.Count, gross, net, null);
    }

    public async Task<SettlementEntity?> GetSettlementAsync(string settlementId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/settlement_batch/{Uri.EscapeDataString(settlementId)}", ct);
        if (!response.IsSuccessStatusCode) return null;
        var d = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        return d == null ? null : MapToEntity(d);
    }

    public async Task<List<SettlementEntity>> QuerySettlementsAsync(SettlementQuery query, CancellationToken ct = default)
    {
        var qp = new List<string> { $"limit={query.Limit}" };
        if (!string.IsNullOrEmpty(query.Type)) qp.Add($"type={Uri.EscapeDataString(query.Type)}");
        if (!string.IsNullOrEmpty(query.Status)) qp.Add($"status={Uri.EscapeDataString(query.Status)}");
        if (!string.IsNullOrEmpty(query.Currency)) qp.Add($"currency={Uri.EscapeDataString(query.Currency)}");
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/settlement_batch?{string.Join("&", qp)}", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(MapToEntity).ToList();
    }

    public async Task<ReconciliationResult> ReconcileSettlementAsync(string batchId, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("Settlement: Reconciling batch {BatchId}", batchId);
        // TRUTH-ADOPT: dedupe reconcile submissions per batch + signature.
        var reconGate = await SettlementClearingTruthGuards.TryBeginAsync(
            batchId, "ReconcileSettlement", lickSignature, $"recon-{batchId}", ct);
        if (!reconGate.Granted)
        {
            return new ReconciliationResult(false, batchId, "DuplicateBlocked", 0, 0, 0, DateTime.UtcNow,
                $"blocked: duplicate-execution — {reconGate.Code}: {reconGate.Detail}");
        }
        var reconcPayload = new { operation = "reconcile_settlement", batch_id = batchId, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/settlement/reconcile", reconcPayload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var matched = int.TryParse(result?.GetValueOrDefault("matched")?.ToString(), out var m) ? m : 0;
        var unmatched = int.TryParse(result?.GetValueOrDefault("unmatched")?.ToString(), out var u) ? u : 0;
        // FAIL-CLOSED: a 2xx acknowledges the reconcile request; "Reconciled" is claimed
        // only when the response reports it. Otherwise surface the honest status.
        var reportedStatus = result?.GetValueOrDefault("status")?.ToString();
        var outcomeStatus = !string.IsNullOrWhiteSpace(reportedStatus)
            ? reportedStatus
            : (unmatched == 0 && result != null && result.ContainsKey("matched") ? "Reconciled" : "ReconcileSubmitted");
        await _auditTrail.LogAsync("Settlement.Reconciled", new { batchId, matched, unmatched, outcomeStatus });
        await SettlementClearingTruthGuards.DuplicateExecutions.MarkCompletedAsync($"recon-{batchId}", outcomeStatus, ct);
        return new ReconciliationResult(true, batchId, outcomeStatus, matched, unmatched, 0, DateTime.UtcNow, null);
    }

    public async Task<FlashSettlementResult> ExecuteFlashSettlementAsync(FlashSettlementRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Settlement: FLASH T+0 settlement {Amount} {Currency} {Src}->{Dst}", request.Amount, request.Currency, request.SourceAccount, request.DestinationAccount);
        var settlementId = GenerateKoreId("FLASH");
        // TRUTH-ADOPT: payment-identity dedupe on source+destination+amount+
        // currency — the same flash settlement can never execute twice.
        var flashGate = await SettlementClearingTruthGuards.TryBeginAsync(
            settlementId, "ExecuteFlashSettlement",
            $"{request.SourceAccount}|{request.DestinationAccount}|{request.Amount}|{request.Currency}",
            settlementId, ct);
        if (!flashGate.Granted)
        {
            return new FlashSettlementResult(false, settlementId, "DuplicateBlocked", string.Empty, DateTime.UtcNow,
                $"blocked: duplicate-execution — {flashGate.Code}: {flashGate.Detail}");
        }
        var flashPayload = new { operation = "flash_settlement", settlement_id = settlementId, source_account = request.SourceAccount, destination_account = request.DestinationAccount, amount = request.Amount, currency = request.Currency, lick_signature = request.LickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/settlement/flash", flashPayload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);

        // FAIL-CLOSED: never synthesize a transaction hash (previously fabricated).
        var txHash = result?.GetValueOrDefault("tx_hash")?.ToString();
        if (string.IsNullOrWhiteSpace(txHash))
        {
            _logger.LogError("Flash settlement {SettlementId} returned no tx_hash from KoreChain; failing closed", settlementId);
            await SettlementClearingTruthGuards.DuplicateExecutions.MarkFailedAsync(settlementId, ct);
            return new FlashSettlementResult(false, settlementId, "ExecutionUnconfirmed", string.Empty, DateTime.UtcNow,
                "blocked: korechain-tx-hash — flash response did not include a transaction hash; settlement cannot be claimed.");
        }

        // TRUTH-ADOPT: KoreChain tx hash is TransportAck; rail-reported terminal
        // settled status is RailSettlement. Beneficiary credit never minted.
        await SettlementClearingTruthGuards.RecordEvidenceAsync(
            SettlementEvidenceClass.TransportAck, settlementId, request.Amount, request.Currency,
            "KORECHAIN", txHash, settlementId, ct);

        // "Settled" only when the rail reports a terminal settled state; otherwise the
        // truthful partial outcome is "Submitted" (rail final, credit outstanding).
        var railStatus = result?.GetValueOrDefault("status")?.ToString();
        var railSettled = !string.IsNullOrWhiteSpace(railStatus)
            && (railStatus.Equals("SETTLED", StringComparison.OrdinalIgnoreCase)
                || railStatus.Equals("COMPLETED", StringComparison.OrdinalIgnoreCase)
                || railStatus.Equals("FINALIZED", StringComparison.OrdinalIgnoreCase)
                || railStatus.Equals("FINALISED", StringComparison.OrdinalIgnoreCase));
        if (railSettled)
        {
            await SettlementClearingTruthGuards.RecordEvidenceAsync(
                SettlementEvidenceClass.RailSettlement, settlementId, request.Amount, request.Currency,
                "KORECHAIN", txHash, settlementId, ct);
        }

        // TRUTH-ADOPT: "Settled" only under a durable internal-outcome decision;
        // absent/ambiguous authority fails closed to "Submitted".
        var flashVerdict = railSettled
            ? await SettlementClearingTruthGuards.AuthorizeSettledWriteAsync(
                settlementId, $"FlashSettlement:{settlementId}", txHash,
                "SettlementClearing.Module.SettlementClearingService", ct)
            : null;
        var outcomeStatus = railSettled && flashVerdict!.Allowed ? "Settled" : "Submitted";
        if (railSettled && !flashVerdict!.Allowed)
        {
            _logger.LogWarning(
                "Flash settlement {SettlementId}: rail reported settled but outcome decision refused — writing truthful partial outcome Submitted ({Code})",
                settlementId, flashVerdict.Code);
        }

        await _auditTrail.LogAsync("Settlement.Flash.Executed", new { settlementId, request.Amount, request.Currency, txHash, railStatus, railSettled, outcomeStatus });
        await SettlementClearingTruthGuards.DuplicateExecutions.MarkCompletedAsync(settlementId, txHash, ct);
        return new FlashSettlementResult(true, settlementId, outcomeStatus, txHash, DateTime.UtcNow, null);
    }

    public async Task<SettlementCycleResult> GetSettlementCycleAsync(string cycleId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/settlement/cycles/{Uri.EscapeDataString(cycleId)}", ct);
        if (!response.IsSuccessStatusCode) return new SettlementCycleResult(false, cycleId, "NotFound", DateTime.UtcNow, null, 0, "Cycle not found");
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        return new SettlementCycleResult(true, cycleId, result?.GetValueOrDefault("status")?.ToString() ?? "Active", DateTime.UtcNow, null, int.TryParse(result?.GetValueOrDefault("batch_count")?.ToString(), out var bc) ? bc : 0, null);
    }

    public Task<bool> GetHealthAsync() => global::Common.Fabric.Health.FabricDataReadinessProbe.ProbeAsync(_httpClient, _fabricApiEndpoint, _logger);

    private SettlementEntity MapToEntity(Dictionary<string, object> d) => new(
        d.GetValueOrDefault("batch_id")?.ToString() ?? "", d.GetValueOrDefault("name")?.ToString() ?? "",
        d.GetValueOrDefault("type")?.ToString() ?? "", d.GetValueOrDefault("currency")?.ToString() ?? "",
        d.GetValueOrDefault("status")?.ToString() ?? "",
        int.TryParse(d.GetValueOrDefault("entry_count")?.ToString(), out var ec) ? ec : 0,
        decimal.TryParse(d.GetValueOrDefault("total_amount")?.ToString(), out var ta) ? ta : 0,
        DateTime.TryParse(d.GetValueOrDefault("created_at")?.ToString(), out var ca) ? ca : DateTime.UtcNow, null);

    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    public void Dispose() => _grpcChannel?.Dispose();
}
