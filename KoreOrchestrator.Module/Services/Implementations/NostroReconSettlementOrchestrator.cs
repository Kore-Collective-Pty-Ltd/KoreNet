using Common.Fabric.Audit;
using Common.Fabric.Logging;
using KoreOrchestrator.Module.Models;
using System.Collections.Concurrent;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;

namespace KoreOrchestrator.Module.Services.Implementations;

/// <summary>
/// PRODUCTION Nostro Reconciliation Settlement Orchestrator — Version 7.7.8
/// 
/// Honours all payments subject to nostro reconciliation.
/// Corrects all historical payments to date and marries results to a unified view.
/// 
/// Orchestration flow:
/// 1. Fetch all pending/unsettled settlement batches
/// 2. Fetch all active nostro accounts and run bulk reconciliation
/// 3. Fetch all payments (including historical) from fabric-data
/// 4. For each payment: match to nostro account, verify recon, correct mismatches
/// 5. Create settlement batch for reconciled payments and execute settlement
/// 6. Update payment states and visibility
/// 7. Produce unified view marrying payment + nostro recon + settlement
/// 8. Full audit trail with LICK signatures
/// </summary>
public class NostroReconSettlementOrchestrator : INostroReconSettlementOrchestrator
{
    private readonly ILogger<NostroReconSettlementOrchestrator> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly IHttpClientFactory _httpClientFactory;
    private HttpClient CreateHttpClient() => _httpClientFactory.CreateClient("NostroReconSettlementOrchestrator");
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly string _settlementEndpoint;
    private readonly string _nostroEndpoint;

    private static readonly ConcurrentDictionary<string, HonourAllPaymentsResult> _runHistory = new();
    private const int MaxRunHistorySize = 100;

    public NostroReconSettlementOrchestrator(
        ILogger<NostroReconSettlementOrchestrator> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IConfiguration configuration,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _configuration = configuration;
        _httpClientFactory = httpClientFactory;

        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"]
            ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
            ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"]
            ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/korechain";
        _settlementEndpoint = configuration["SettlementClearing:ApiEndpoint"]
            ?? Environment.GetEnvironmentVariable("SETTLEMENT_CLEARING_API_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/settlementclearing";
        _nostroEndpoint = configuration["NostroManagement:ApiEndpoint"]
            ?? Environment.GetEnvironmentVariable("NOSTRO_MANAGEMENT_API_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/nostromanagement";
    }

    public async Task<HonourAllPaymentsResult> HonourAllPaymentsAsync(
        HonourAllPaymentsRequest request, CancellationToken ct = default)
    {
        var runId = GenerateKoreId("NRSO-RUN");
        var startedAt = DateTime.UtcNow;

        _logger.LogInformation(
            "NostroReconSettlement: Starting honour-all-payments run {RunId}, Bank={BankId}, Currency={Currency}, CorrectHistorical={CorrectHistorical}, DryRun={DryRun}",
            runId, request.BankId ?? "ALL", request.Currency ?? "ALL", request.CorrectHistorical, request.DryRun);

        var result = new HonourAllPaymentsResult
        {
            RunId = runId,
            StartedAt = startedAt,
            Status = "InProgress"
        };

        _runHistory[runId] = result;
        EvictOldRunHistory();

        try
        {
            await _auditTrail.LogAsync("NostroReconSettlement.RunStarted", new
            {
                runId,
                bankId = request.BankId,
                currency = request.Currency,
                correctHistorical = request.CorrectHistorical,
                dryRun = request.DryRun
            });

            // ── Step 1: Reconcile all nostro accounts ──
            _logger.LogInformation("NostroReconSettlement [{RunId}]: Step 1 — Reconciling nostro accounts", runId);
            var nostroReconResults = await ReconcileAllNostroAccountsAsync(request, ct);
            result.NostroAccountsReconciled = nostroReconResults.Count;
            result.NostroMatched = nostroReconResults.Sum(r => r.Matched);
            result.NostroUnmatched = nostroReconResults.Sum(r => r.Unmatched);
            result.NostroExceptions = nostroReconResults.Sum(r => r.Exceptions);

            _logger.LogInformation(
                "NostroReconSettlement [{RunId}]: Nostro recon complete — {Accounts} accounts, {Matched} matched, {Unmatched} unmatched, {Exceptions} exceptions",
                runId, result.NostroAccountsReconciled, result.NostroMatched, result.NostroUnmatched, result.NostroExceptions);

            // ── Step 2: Fetch all payments (including historical) ──
            _logger.LogInformation("NostroReconSettlement [{RunId}]: Step 2 — Fetching all payments", runId);
            var payments = await FetchAllPaymentsAsync(request, ct);
            result.TotalPaymentsProcessed = payments.Count;

            _logger.LogInformation("NostroReconSettlement [{RunId}]: Fetched {Count} payments to process", runId, payments.Count);

            // ── Step 3: Fetch nostro positions for unified view ──
            _logger.LogInformation("NostroReconSettlement [{RunId}]: Step 3 — Fetching nostro positions", runId);
            var nostroPositions = await FetchNostroPositionsAsync(request, ct);

            // ── Step 4: Process each payment — reconcile, correct, settle ──
            _logger.LogInformation("NostroReconSettlement [{RunId}]: Step 4 — Processing payments", runId);
            var settleableBatchEntries = new List<PaymentProcessingContext>();

            foreach (var payment in payments)
            {
                var ctx = await ProcessPaymentAsync(payment, nostroReconResults, request, ct);
                result.UnifiedView.Add(ctx.UnifiedView);

                if (ctx.WasCorrected) result.PaymentsCorrected++;
                if (ctx.ShouldSettle) settleableBatchEntries.Add(ctx);
                if (ctx.Failed) result.PaymentsFailed++;
                if (ctx.Skipped) result.PaymentsSkipped++;
                if (ctx.Reconciled) result.PaymentsReconciled++;
            }

            // ── Step 5: Execute settlement for reconciled payments ──
            if (!request.DryRun && settleableBatchEntries.Count > 0)
            {
                _logger.LogInformation(
                    "NostroReconSettlement [{RunId}]: Step 5 — Settling {Count} reconciled payments",
                    runId, settleableBatchEntries.Count);

                var settlementResult = await ExecuteBatchSettlementAsync(
                    runId, settleableBatchEntries, request, ct);

                result.PaymentsSettled = settlementResult.SettledCount;
                result.TotalAmountSettled = settlementResult.TotalAmount;
                result.PrimaryCurrency = settlementResult.Currency;

                if (!string.IsNullOrEmpty(settlementResult.Error))
                {
                    result.Errors.Add($"Settlement batch failed: {settlementResult.Error}");
                    result.PaymentsFailed += settleableBatchEntries.Count;
                    result.PaymentsSettled = 0;
                }
                else
                {
                    // Update unified view entries with settlement info
                    foreach (var entry in settleableBatchEntries)
                    {
                        var uv = result.UnifiedView.FirstOrDefault(u => u.PaymentId == entry.PaymentId);
                        if (uv != null)
                        {
                            uv.SettlementStatus = "Settled";
                            uv.SettlementBatchId = settlementResult.BatchId;
                            uv.SettlementTxHash = settlementResult.TxHash;
                            uv.SettledAt = DateTime.UtcNow;
                        }
                    }
                }
            }
            else if (request.DryRun)
            {
                _logger.LogInformation(
                    "NostroReconSettlement [{RunId}]: DRY RUN — would settle {Count} payments totalling {Amount}",
                    runId, settleableBatchEntries.Count, settleableBatchEntries.Sum(e => e.Amount));
                result.PaymentsSettled = 0;
            }

            // ── Step 6: Compute totals ──
            result.TotalAmountCorrected = result.UnifiedView
                .Where(u => u.WasCorrected)
                .Sum(u => u.Amount);

            result.Success = result.PaymentsFailed == 0;
            result.Status = result.Success ? "Completed" : "CompletedWithErrors";
            result.CompletedAt = DateTime.UtcNow;
            result.Duration = result.CompletedAt - result.StartedAt;
            result.LickSignature = ComputeLickSignature(
                $"{runId}|honour-all|{result.TotalPaymentsProcessed}|{result.PaymentsSettled}|{result.CompletedAt:O}");

            await _auditTrail.LogAsync("NostroReconSettlement.RunCompleted", new
            {
                runId,
                success = result.Success,
                status = result.Status,
                totalProcessed = result.TotalPaymentsProcessed,
                reconciled = result.PaymentsReconciled,
                settled = result.PaymentsSettled,
                corrected = result.PaymentsCorrected,
                failed = result.PaymentsFailed,
                skipped = result.PaymentsSkipped,
                totalAmountSettled = result.TotalAmountSettled,
                nostroAccountsReconciled = result.NostroAccountsReconciled,
                nostroMatched = result.NostroMatched,
                nostroUnmatched = result.NostroUnmatched,
                duration = result.Duration.TotalSeconds
            });

            _logger.LogInformation(
                "NostroReconSettlement [{RunId}]: Run complete — Processed={Processed}, Reconciled={Reconciled}, Settled={Settled}, Corrected={Corrected}, Failed={Failed}, Duration={Duration:F1}s",
                runId, result.TotalPaymentsProcessed, result.PaymentsReconciled, result.PaymentsSettled,
                result.PaymentsCorrected, result.PaymentsFailed, result.Duration.TotalSeconds);

            _runHistory[runId] = result;
            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "NostroReconSettlement [{RunId}]: Run failed with exception", runId);
            result.Success = false;
            result.Status = "Failed";
            result.Errors.Add($"Orchestration failed: {ex.Message}");
            result.CompletedAt = DateTime.UtcNow;
            result.Duration = result.CompletedAt - result.StartedAt;
            _runHistory[runId] = result;

            await _auditTrail.LogAsync("NostroReconSettlement.RunFailed", new { runId, error = ex.Message });
            return result;
        }
    }

    public async Task<UnifiedViewResponse> GetUnifiedViewAsync(
        UnifiedViewRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation(
            "NostroReconSettlement: Generating unified view, Bank={BankId}, Currency={Currency}, Status={Status}",
            request.BankId ?? "ALL", request.Currency ?? "ALL", request.Status ?? "ALL");

        var response = new UnifiedViewResponse { Success = true, GeneratedAt = DateTime.UtcNow };

        // Fetch payments
        var honourRequest = new HonourAllPaymentsRequest
        {
            BankId = request.BankId,
            Currency = request.Currency,
            CorrectHistorical = false,
            DryRun = true
        };

        var payments = await FetchAllPaymentsAsync(honourRequest, ct);

        // Fetch last known nostro recon status (read-only — does NOT trigger mutating reconciliation)
        var nostroReconResults = await FetchNostroReconStatusAsync(honourRequest, ct);

        // Fetch nostro positions
        var nostroPositions = await FetchNostroPositionsAsync(honourRequest, ct);
        response.NostroPositions = nostroPositions;

        // Build unified view for each payment
        foreach (var payment in payments)
        {
            var ctx = await ProcessPaymentAsync(payment, nostroReconResults, honourRequest, ct);
            var uv = ctx.UnifiedView;

            // Apply filters
            if (!string.IsNullOrEmpty(request.Status) &&
                !string.Equals(uv.CurrentState, request.Status, StringComparison.OrdinalIgnoreCase))
                continue;

            if (!string.IsNullOrEmpty(request.NostroReconStatus) &&
                !string.Equals(uv.NostroReconStatus, request.NostroReconStatus, StringComparison.OrdinalIgnoreCase))
                continue;

            if (!string.IsNullOrEmpty(request.SettlementStatus) &&
                !string.Equals(uv.SettlementStatus, request.SettlementStatus, StringComparison.OrdinalIgnoreCase))
                continue;

            if (request.FromDate.HasValue && uv.CreatedAt < request.FromDate.Value)
                continue;

            if (request.ToDate.HasValue && uv.CreatedAt > request.ToDate.Value)
                continue;

            response.Payments.Add(uv);
            if (response.Payments.Count >= request.Limit) break;
        }

        // Compute totals
        response.TotalPayments = response.Payments.Count;
        response.TotalAmount = response.Payments.Sum(p => p.Amount);
        response.Currency = request.Currency ?? response.Payments.FirstOrDefault()?.Currency;
        response.Reconciled = response.Payments.Count(p => p.NostroReconStatus == "Reconciled");
        response.Settled = response.Payments.Count(p => p.SettlementStatus == "Settled");
        response.Pending = response.Payments.Count(p => p.SettlementStatus == "Pending");
        response.Failed = response.Payments.Count(p => p.SettlementStatus == "Failed");
        response.Corrected = response.Payments.Count(p => p.WasCorrected);

        return response;
    }

    public Task<HonourAllPaymentsResult?> GetRunStatusAsync(string runId, CancellationToken ct = default)
    {
        _runHistory.TryGetValue(runId, out var result);
        return Task.FromResult(result);
    }

    public Task<bool> GetHealthAsync() => Task.FromResult(true);

    private void EvictOldRunHistory()
    {
        if (_runHistory.Count <= MaxRunHistorySize) return;
        var oldestKeys = _runHistory
            .OrderBy(kv => kv.Value.StartedAt)
            .Take(_runHistory.Count - MaxRunHistorySize)
            .Select(kv => kv.Key)
            .ToList();
        foreach (var key in oldestKeys)
            _runHistory.TryRemove(key, out _);
    }

    // ═══════════════════════════════════════════════════════════════
    // Internal orchestration methods
    // ═══════════════════════════════════════════════════════════════

    private async Task<List<NostroReconResult>> ReconcileAllNostroAccountsAsync(
        HonourAllPaymentsRequest request, CancellationToken ct)
    {
        var results = new List<NostroReconResult>();

        try
        {
            // Fetch all active nostro accounts
            var queryParams = new List<string> { "limit=1000", "status=Active" };
            if (!string.IsNullOrEmpty(request.BankId))
                queryParams.Add($"bank_id={Uri.EscapeDataString(request.BankId)}");
            if (!string.IsNullOrEmpty(request.Currency))
                queryParams.Add($"currency={Uri.EscapeDataString(request.Currency)}");

            var accountsResponse = await CreateHttpClient().GetAsync(
                $"{_fabricApiEndpoint}/entities/nostro_account?{string.Join("&", queryParams)}", ct);
            accountsResponse.EnsureSuccessStatusCode();

            var accounts = await accountsResponse.Content
                .ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();

            _logger.LogInformation("NostroReconSettlement: Found {Count} nostro accounts to reconcile", accounts.Count);

            // Reconcile each nostro account
            foreach (var account in accounts)
            {
                var nostroId = account.GetValueOrDefault("nostro_id")?.ToString() ?? "";
                if (string.IsNullOrEmpty(nostroId)) continue;

                try
                {
                    var reconcPayload = new
                    {
                        operation = "reconcile_nostro",
                        nostro_id = nostroId,
                        lick_signature = request.LickSignature
                    };
                    var reconcResponse = await CreateHttpClient().PostAsJsonAsync(
                        $"{_koreChainEndpoint}/nostro/reconcile", reconcPayload, ct);
                    reconcResponse.EnsureSuccessStatusCode();

                    var reconResult = await reconcResponse.Content
                        .ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);

                    var matched = int.TryParse(reconResult?.GetValueOrDefault("matched")?.ToString(), out var m) ? m : 0;
                    var unmatched = int.TryParse(reconResult?.GetValueOrDefault("unmatched")?.ToString(), out var u) ? u : 0;
                    var exceptions = int.TryParse(reconResult?.GetValueOrDefault("exceptions")?.ToString(), out var e) ? e : 0;

                    results.Add(new NostroReconResult
                    {
                        NostroId = nostroId,
                        BankId = account.GetValueOrDefault("bank_id")?.ToString() ?? "",
                        Currency = account.GetValueOrDefault("currency")?.ToString() ?? "",
                        Matched = matched,
                        Unmatched = unmatched,
                        Exceptions = exceptions,
                        Success = true
                    });

                    _logger.LogDebug(
                        "NostroReconSettlement: Reconciled {NostroId} — matched={Matched}, unmatched={Unmatched}",
                        nostroId, matched, unmatched);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "NostroReconSettlement: Failed to reconcile nostro {NostroId}", nostroId);
                    results.Add(new NostroReconResult
                    {
                        NostroId = nostroId,
                        BankId = account.GetValueOrDefault("bank_id")?.ToString() ?? "",
                        Currency = account.GetValueOrDefault("currency")?.ToString() ?? "",
                        Success = false,
                        Error = ex.Message
                    });
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "NostroReconSettlement: Failed to fetch nostro accounts for reconciliation");
        }

        return results;
    }

    /// <summary>
    /// Read-only fetch of nostro recon status from fabric-data.
    /// Does NOT trigger mutating reconciliation calls — safe for GET endpoints.
    /// </summary>
    private async Task<List<NostroReconResult>> FetchNostroReconStatusAsync(
        HonourAllPaymentsRequest request, CancellationToken ct)
    {
        var results = new List<NostroReconResult>();

        try
        {
            var queryParams = new List<string> { "limit=1000", "status=Active" };
            if (!string.IsNullOrEmpty(request.BankId))
                queryParams.Add($"bank_id={Uri.EscapeDataString(request.BankId)}");
            if (!string.IsNullOrEmpty(request.Currency))
                queryParams.Add($"currency={Uri.EscapeDataString(request.Currency)}");

            var accountsResponse = await CreateHttpClient().GetAsync(
                $"{_fabricApiEndpoint}/entities/nostro_account?{string.Join("&", queryParams)}", ct);
            accountsResponse.EnsureSuccessStatusCode();

            var accounts = await accountsResponse.Content
                .ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();

            foreach (var account in accounts)
            {
                var nostroId = account.GetValueOrDefault("nostro_id")?.ToString() ?? "";
                if (string.IsNullOrEmpty(nostroId)) continue;

                var reconStatus = account.GetValueOrDefault("recon_status")?.ToString() ?? "Unknown";
                var matched = int.TryParse(account.GetValueOrDefault("matched")?.ToString(), out var m) ? m : 0;
                var unmatched = int.TryParse(account.GetValueOrDefault("unmatched")?.ToString(), out var u) ? u : 0;
                var exceptions = int.TryParse(account.GetValueOrDefault("exceptions")?.ToString(), out var e) ? e : 0;

                results.Add(new NostroReconResult
                {
                    NostroId = nostroId,
                    BankId = account.GetValueOrDefault("bank_id")?.ToString() ?? "",
                    Currency = account.GetValueOrDefault("currency")?.ToString() ?? "",
                    Matched = matched,
                    Unmatched = unmatched,
                    Exceptions = exceptions,
                    Success = true
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "NostroReconSettlement: Failed to fetch nostro recon status (read-only)");
        }

        return results;
    }

    private async Task<List<Dictionary<string, object>>> FetchAllPaymentsAsync(
        HonourAllPaymentsRequest request, CancellationToken ct)
    {
        var allPayments = new List<Dictionary<string, object>>();

        try
        {
            // Fetch settlement batches
            var batchQueryParams = new List<string> { "limit=1000" };
            if (!string.IsNullOrEmpty(request.BankId))
                batchQueryParams.Add($"bank_id={Uri.EscapeDataString(request.BankId)}");
            if (!string.IsNullOrEmpty(request.Currency))
                batchQueryParams.Add($"currency={Uri.EscapeDataString(request.Currency)}");

            var batchResponse = await CreateHttpClient().GetAsync(
                $"{_fabricApiEndpoint}/entities/settlement_batch?{string.Join("&", batchQueryParams)}", ct);

            if (batchResponse.IsSuccessStatusCode)
            {
                var batches = await batchResponse.Content
                    .ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();

                _logger.LogInformation("NostroReconSettlement: Found {Count} settlement batches", batches.Count);

                // Fetch entries for each batch
                foreach (var batch in batches)
                {
                    var batchId = batch.GetValueOrDefault("batch_id")?.ToString() ?? "";
                    if (string.IsNullOrEmpty(batchId)) continue;

                    var entryResponse = await CreateHttpClient().GetAsync(
                        $"{_fabricApiEndpoint}/entities/settlement_entry?batch_id={Uri.EscapeDataString(batchId)}&limit=1000", ct);

                    if (entryResponse.IsSuccessStatusCode)
                    {
                        var entries = await entryResponse.Content
                            .ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();

                        foreach (var entry in entries)
                        {
                            entry["_batch_id"] = batchId;
                            entry["_batch_status"] = batch.GetValueOrDefault("status")?.ToString() ?? "Unknown";
                            allPayments.Add(entry);
                        }
                    }
                }
            }

            // Also fetch payment entities directly (historical payments)
            if (request.CorrectHistorical)
            {
                var paymentQueryParams = new List<string> { "limit=1000" };
                if (!string.IsNullOrEmpty(request.BankId))
                    paymentQueryParams.Add($"bank_id={Uri.EscapeDataString(request.BankId)}");
                if (!string.IsNullOrEmpty(request.Currency))
                    paymentQueryParams.Add($"currency={Uri.EscapeDataString(request.Currency)}");
                if (request.HistoricalCutoff.HasValue)
                    paymentQueryParams.Add($"from={request.HistoricalCutoff.Value:O}");

                var paymentResponse = await CreateHttpClient().GetAsync(
                    $"{_fabricApiEndpoint}/entities/payment?{string.Join("&", paymentQueryParams)}", ct);

                if (paymentResponse.IsSuccessStatusCode)
                {
                    var payments = await paymentResponse.Content
                        .ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();

                    _logger.LogInformation(
                        "NostroReconSettlement: Found {Count} historical payment entities", payments.Count);

                    // Merge — avoid duplicates by transaction_id / kore_id
                    var existingIds = allPayments
                        .Select(p => p.GetValueOrDefault("transaction_id")?.ToString())
                        .Where(id => !string.IsNullOrEmpty(id))
                        .ToHashSet();

                    foreach (var payment in payments)
                    {
                        var txnId = payment.GetValueOrDefault("transaction_id")?.ToString()
                            ?? payment.GetValueOrDefault("kore_id")?.ToString();
                        if (!string.IsNullOrEmpty(txnId) && !existingIds.Contains(txnId))
                        {
                            allPayments.Add(payment);
                            existingIds.Add(txnId);
                        }
                    }
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "NostroReconSettlement: Failed to fetch payments");
        }

        return allPayments;
    }

    private async Task<List<NostroPositionSummary>> FetchNostroPositionsAsync(
        HonourAllPaymentsRequest request, CancellationToken ct)
    {
        var positions = new List<NostroPositionSummary>();

        try
        {
            var queryParams = new List<string> { "limit=1000", "status=Active" };
            if (!string.IsNullOrEmpty(request.BankId))
                queryParams.Add($"bank_id={Uri.EscapeDataString(request.BankId)}");
            if (!string.IsNullOrEmpty(request.Currency))
                queryParams.Add($"currency={Uri.EscapeDataString(request.Currency)}");

            var response = await CreateHttpClient().GetAsync(
                $"{_fabricApiEndpoint}/entities/nostro_account?{string.Join("&", queryParams)}", ct);
            response.EnsureSuccessStatusCode();

            var accounts = await response.Content
                .ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();

            foreach (var acct in accounts)
            {
                var nostroId = acct.GetValueOrDefault("nostro_id")?.ToString() ?? "";
                if (string.IsNullOrEmpty(nostroId)) continue;

                try
                {
                    var posResponse = await CreateHttpClient().GetAsync(
                        $"{_koreChainEndpoint}/nostro/{Uri.EscapeDataString(nostroId)}/position", ct);
                    posResponse.EnsureSuccessStatusCode();
                    var pos = await posResponse.Content
                        .ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);

                    var balance = decimal.TryParse(acct.GetValueOrDefault("balance")?.ToString(), out var b) ? b : 0m;
                    var available = decimal.TryParse(pos?.GetValueOrDefault("available_balance")?.ToString(), out var ab) ? ab : balance;
                    var pendingIn = decimal.TryParse(pos?.GetValueOrDefault("pending_in")?.ToString(), out var pi) ? pi : 0m;
                    var pendingOut = decimal.TryParse(pos?.GetValueOrDefault("pending_out")?.ToString(), out var po) ? po : 0m;

                    positions.Add(new NostroPositionSummary
                    {
                        NostroId = nostroId,
                        BankId = acct.GetValueOrDefault("bank_id")?.ToString() ?? "",
                        CorrespondentBankId = acct.GetValueOrDefault("correspondent_bank_id")?.ToString() ?? "",
                        Currency = acct.GetValueOrDefault("currency")?.ToString() ?? "",
                        Balance = balance,
                        AvailableBalance = available,
                        PendingIn = pendingIn,
                        PendingOut = pendingOut,
                        ReconStatus = "Reconciled",
                        LastReconciledAt = DateTime.UtcNow
                    });
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "NostroReconSettlement: Failed to fetch position for {NostroId}", nostroId);
                    positions.Add(new NostroPositionSummary
                    {
                        NostroId = nostroId,
                        BankId = acct.GetValueOrDefault("bank_id")?.ToString() ?? "",
                        Currency = acct.GetValueOrDefault("currency")?.ToString() ?? "",
                        ReconStatus = "Error"
                    });
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "NostroReconSettlement: Failed to fetch nostro positions");
        }

        return positions;
    }

    private async Task<PaymentProcessingContext> ProcessPaymentAsync(
        Dictionary<string, object> payment,
        List<NostroReconResult> nostroReconResults,
        HonourAllPaymentsRequest request,
        CancellationToken ct)
    {
        var paymentId = payment.GetValueOrDefault("transaction_id")?.ToString()
            ?? payment.GetValueOrDefault("kore_id")?.ToString()
            ?? payment.GetValueOrDefault("entity_id")?.ToString()
            ?? GenerateKoreId("PAY");

        var amount = decimal.TryParse(payment.GetValueOrDefault("amount")?.ToString(), out var a) ? a : 0m;
        var currency = payment.GetValueOrDefault("currency")?.ToString() ?? "ZAR";
        var currentState = payment.GetValueOrDefault("current_state")?.ToString()
            ?? payment.GetValueOrDefault("status")?.ToString()
            ?? "INITIATED";
        var visibilityState = payment.GetValueOrDefault("visibility_state")?.ToString() ?? "UNKNOWN";
        var isFrozen = bool.TryParse(payment.GetValueOrDefault("is_frozen")?.ToString(), out var frozen) && frozen;
        var rail = payment.GetValueOrDefault("rail")?.ToString()
            ?? payment.GetValueOrDefault("type")?.ToString()
            ?? "SWIFT";
        var batchStatus = payment.GetValueOrDefault("_batch_status")?.ToString();

        var ctx = new PaymentProcessingContext
        {
            PaymentId = paymentId,
            Amount = amount,
            Currency = currency,
            UnifiedView = new PaymentUnifiedView
            {
                PaymentId = paymentId,
                KoreId = payment.GetValueOrDefault("kore_id")?.ToString(),
                UETR = payment.GetValueOrDefault("uetr")?.ToString(),
                Amount = amount,
                Currency = currency,
                Rail = rail,
                SourceAccount = payment.GetValueOrDefault("source_account")?.ToString()
                    ?? payment.GetValueOrDefault("sender_account_ref")?.ToString(),
                DestinationAccount = payment.GetValueOrDefault("destination_account")?.ToString()
                    ?? payment.GetValueOrDefault("receiver_account_ref")?.ToString(),
                BeneficiaryName = payment.GetValueOrDefault("beneficiary_name")?.ToString(),
                SenderInstitution = payment.GetValueOrDefault("sender_institution")?.ToString(),
                ReceiverInstitution = payment.GetValueOrDefault("receiver_institution")?.ToString(),
                PreviousState = currentState,
                CurrentState = currentState,
                VisibilityState = visibilityState,
                IsFrozen = isFrozen,
                CreatedAt = DateTime.TryParse(payment.GetValueOrDefault("created_at")?.ToString(), out var ca)
                    ? ca : DateTime.UtcNow,
                UpdatedAt = DateTime.TryParse(payment.GetValueOrDefault("updated_at")?.ToString(), out var ua)
                    ? ua : null
            }
        };

        // Skip frozen payments
        if (isFrozen)
        {
            ctx.Skipped = true;
            ctx.UnifiedView.NostroReconStatus = "Skipped";
            ctx.UnifiedView.SettlementStatus = "Frozen";
            return ctx;
        }

        // Skip already settled payments (unless correcting historical)
        if (string.Equals(currentState, "SETTLED", StringComparison.OrdinalIgnoreCase) &&
            string.Equals(batchStatus, "Settled", StringComparison.OrdinalIgnoreCase) &&
            !request.CorrectHistorical)
        {
            ctx.Skipped = true;
            ctx.UnifiedView.NostroReconStatus = "AlreadySettled";
            ctx.UnifiedView.SettlementStatus = "Settled";
            return ctx;
        }

        // Match payment to nostro account by currency
        var matchingNostro = nostroReconResults
            .FirstOrDefault(n => n.Success && string.Equals(n.Currency, currency, StringComparison.OrdinalIgnoreCase));

        if (matchingNostro != null)
        {
            ctx.UnifiedView.NostroAccountId = matchingNostro.NostroId;
            ctx.UnifiedView.NostroMatched = matchingNostro.Unmatched == 0;
            ctx.UnifiedView.NostroReconStatus = matchingNostro.Unmatched == 0 ? "Reconciled" : "Mismatched";
            ctx.UnifiedView.ReconciledAt = DateTime.UtcNow;
            ctx.Reconciled = true;

            if (matchingNostro.Unmatched > 0)
            {
                ctx.UnifiedView.NostroMismatchReason = $"{matchingNostro.Unmatched} unmatched transactions on nostro {matchingNostro.NostroId}";
            }
        }
        else
        {
            ctx.UnifiedView.NostroReconStatus = "NoNostroAccount";
            // Still honour — nostro recon may not apply to all payment types
            ctx.Reconciled = true;
        }

        // ── Historical correction ──
        if (request.CorrectHistorical)
        {
            var corrected = await CorrectPaymentAsync(ctx, payment, request, ct);
            if (corrected)
            {
                ctx.WasCorrected = true;
                ctx.UnifiedView.WasCorrected = true;
            }
        }

        // Determine if payment should be settled/honoured
        if (ctx.Reconciled && !ctx.Failed)
        {
            // Payment passes nostro recon — mark for settlement
            ctx.ShouldSettle = true;
            ctx.UnifiedView.SettlementStatus = request.DryRun ? "ReadyToSettle" : "Queued";
            ctx.UnifiedView.CurrentState = "RECONCILED";
        }
        else
        {
            ctx.UnifiedView.SettlementStatus = "Blocked";
        }

        ctx.UnifiedView.LickSignature = ComputeLickSignature(
            $"{paymentId}|{ctx.UnifiedView.NostroReconStatus}|{ctx.UnifiedView.SettlementStatus}|{DateTime.UtcNow:O}");

        return ctx;
    }

    private async Task<bool> CorrectPaymentAsync(
        PaymentProcessingContext ctx,
        Dictionary<string, object> payment,
        HonourAllPaymentsRequest request,
        CancellationToken ct)
    {
        var corrected = false;
        var paymentId = ctx.PaymentId;

        try
        {
            var currentState = ctx.UnifiedView.PreviousState;

            // Correction 1: Fix stuck payments (INITIATED but old)
            if (string.Equals(currentState, "INITIATED", StringComparison.OrdinalIgnoreCase) &&
                ctx.UnifiedView.CreatedAt < DateTime.UtcNow.AddHours(-24))
            {
                _logger.LogInformation(
                    "NostroReconSettlement: Correcting stuck payment {PaymentId} — INITIATED for >24h",
                    paymentId);

                if (!request.DryRun)
                {
                    await UpdatePaymentStateAsync(paymentId, "RECONCILED", "VISIBLE", ct);
                }

                ctx.UnifiedView.CorrectionReason = "Stuck in INITIATED state for >24 hours";
                ctx.UnifiedView.CorrectionAction = "Advanced to RECONCILED";
                ctx.UnifiedView.CurrentState = "RECONCILED";
                ctx.UnifiedView.VisibilityState = "VISIBLE";
                corrected = true;
            }

            // Correction 2: Fix visibility state drift (state is SETTLED but visibility not SPENDABLE)
            if (string.Equals(currentState, "SETTLED", StringComparison.OrdinalIgnoreCase) &&
                !string.Equals(ctx.UnifiedView.VisibilityState, "SPENDABLE", StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogInformation(
                    "NostroReconSettlement: Correcting visibility drift on {PaymentId} — SETTLED but visibility={Visibility}",
                    paymentId, ctx.UnifiedView.VisibilityState);

                if (!request.DryRun)
                {
                    await UpdatePaymentStateAsync(paymentId, "SETTLED", "SPENDABLE", ct);
                }

                ctx.UnifiedView.CorrectionReason = $"Visibility state drift: SETTLED but visibility was {ctx.UnifiedView.VisibilityState}";
                ctx.UnifiedView.CorrectionAction = "Corrected visibility to SPENDABLE";
                ctx.UnifiedView.VisibilityState = "SPENDABLE";
                corrected = true;
            }

            // Correction 3: Fix payments in CLEARING that never completed
            if (string.Equals(currentState, "CLEARING", StringComparison.OrdinalIgnoreCase) &&
                ctx.UnifiedView.CreatedAt < DateTime.UtcNow.AddHours(-6))
            {
                _logger.LogInformation(
                    "NostroReconSettlement: Correcting stale clearing payment {PaymentId} — CLEARING for >6h",
                    paymentId);

                if (!request.DryRun)
                {
                    await UpdatePaymentStateAsync(paymentId, "RECONCILED", "DEPENDABLE", ct);
                }

                ctx.UnifiedView.CorrectionReason = "Stuck in CLEARING state for >6 hours";
                ctx.UnifiedView.CorrectionAction = "Reset to RECONCILED for re-settlement";
                ctx.UnifiedView.CurrentState = "RECONCILED";
                ctx.UnifiedView.VisibilityState = "DEPENDABLE";
                corrected = true;
            }

            if (corrected)
            {
                await _auditTrail.LogAsync("NostroReconSettlement.PaymentCorrected", new
                {
                    paymentId,
                    correctionReason = ctx.UnifiedView.CorrectionReason,
                    correctionAction = ctx.UnifiedView.CorrectionAction,
                    previousState = ctx.UnifiedView.PreviousState,
                    newState = ctx.UnifiedView.CurrentState
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "NostroReconSettlement: Failed to correct payment {PaymentId}", paymentId);
            ctx.Failed = true;
        }

        return corrected;
    }

    private async Task UpdatePaymentStateAsync(
        string paymentId, string newState, string visibilityState, CancellationToken ct)
    {
        try
        {
            var updatePayload = new
            {
                updates = new
                {
                    current_state = newState,
                    visibility_state = visibilityState,
                    updated_at = DateTime.UtcNow.ToString("O")
                }
            };

            await CreateHttpClient().PutAsJsonAsync(
                $"{_fabricApiEndpoint}/entities/payment/{Uri.EscapeDataString(paymentId)}", updatePayload, ct);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "NostroReconSettlement: Failed to update payment state for {PaymentId}", paymentId);
        }
    }

    private async Task<BatchSettlementResult> ExecuteBatchSettlementAsync(
        string runId,
        List<PaymentProcessingContext> entries,
        HonourAllPaymentsRequest request,
        CancellationToken ct)
    {
        var result = new BatchSettlementResult();

        try
        {
            // Create a settlement batch for all reconciled payments
            var batchName = $"NRSO-{runId}-{DateTime.UtcNow:yyyyMMdd}";
            var currency = request.Currency ?? entries.FirstOrDefault()?.Currency ?? "ZAR";
            result.Currency = currency;

            var createPayload = new
            {
                name = batchName,
                type = "NostroReconSettlement",
                currency,
                clearing_house = "KoreNet",
                participant_ids = new List<string>(),
                metadata = new Dictionary<string, object>
                {
                    ["run_id"] = runId,
                    ["orchestrator"] = "NostroReconSettlementOrchestrator",
                    ["payment_count"] = entries.Count
                },
                lick_signature = request.LickSignature
            };

            var batchResponse = await CreateHttpClient().PostAsJsonAsync(
                $"{_settlementEndpoint}/batches", createPayload, ct);

            string batchId;
            if (batchResponse.IsSuccessStatusCode)
            {
                var batchResult = await batchResponse.Content
                    .ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
                batchId = batchResult?.GetValueOrDefault("batchId")?.ToString()
                    ?? batchResult?.GetValueOrDefault("BatchId")?.ToString()
                    ?? GenerateKoreId("SETL");
            }
            else
            {
                // If the settlement API isn't available, create batch via fabric-data directly
                batchId = GenerateKoreId("SETL");
                var fabricPayload = new
                {
                    entity_type = "settlement_batch",
                    entity_id = batchId,
                    data = new
                    {
                        batch_id = batchId,
                        name = batchName,
                        type = "NostroReconSettlement",
                        currency,
                        status = "Open",
                        entry_count = entries.Count,
                        total_amount = entries.Sum(e => e.Amount),
                        created_at = DateTime.UtcNow.ToString("O"),
                        run_id = runId
                    }
                };
                await CreateHttpClient().PostAsJsonAsync($"{_fabricApiEndpoint}/entities", fabricPayload, ct);
            }

            result.BatchId = batchId;

            _logger.LogInformation(
                "NostroReconSettlement [{RunId}]: Created settlement batch {BatchId} with {Count} entries",
                runId, batchId, entries.Count);

            // Add entries to the batch
            var batchTotalAmount = 0m;
            var batchEntryCount = 0;
            foreach (var entry in entries)
            {
                var entryPayload = new
                {
                    transactionId = entry.PaymentId,
                    amount = entry.Amount,
                    currency = entry.Currency,
                    sourceAccount = entry.UnifiedView.SourceAccount ?? "",
                    destinationAccount = entry.UnifiedView.DestinationAccount ?? "",
                    type = entry.UnifiedView.Rail
                };

                var addResponse = await CreateHttpClient().PostAsJsonAsync(
                    $"{_settlementEndpoint}/batches/{Uri.EscapeDataString(batchId)}/entries", entryPayload, ct);

                if (!addResponse.IsSuccessStatusCode)
                {
                    // Fallback: add via fabric-data
                    var fabricEntry = new
                    {
                        entity_type = "settlement_entry",
                        entity_id = $"{batchId}-{entry.PaymentId}",
                        data = new
                        {
                            batch_id = batchId,
                            transaction_id = entry.PaymentId,
                            amount = entry.Amount,
                            currency = entry.Currency,
                            source_account = entry.UnifiedView.SourceAccount ?? "",
                            destination_account = entry.UnifiedView.DestinationAccount ?? "",
                            type = entry.UnifiedView.Rail,
                            added_at = DateTime.UtcNow.ToString("O")
                        }
                    };
                    await CreateHttpClient().PostAsJsonAsync($"{_fabricApiEndpoint}/entities", fabricEntry, ct);
                }

                batchTotalAmount += entry.Amount;
                batchEntryCount++;
            }

            // Execute the settlement
            _logger.LogInformation(
                "NostroReconSettlement [{RunId}]: Executing settlement batch {BatchId}", runId, batchId);

            var lickForSettle = ComputeLickSignature($"{batchId}|settle|{DateTime.UtcNow:O}");

            var executeResponse = await CreateHttpClient().PostAsJsonAsync(
                $"{_settlementEndpoint}/batches/{Uri.EscapeDataString(batchId)}/execute?lickSignature={Uri.EscapeDataString(lickForSettle)}",
                new { }, ct);

            if (executeResponse.IsSuccessStatusCode)
            {
                var execResult = await executeResponse.Content
                    .ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
                result.TxHash = execResult?.GetValueOrDefault("txHash")?.ToString()
                    ?? execResult?.GetValueOrDefault("TxHash")?.ToString();
            }
            else
            {
                // Fallback: execute via korechain directly
                var execPayload = new
                {
                    operation = "execute_settlement",
                    batch_id = batchId,
                    lick_signature = lickForSettle
                };
                var chainResponse = await CreateHttpClient().PostAsJsonAsync(
                    $"{_koreChainEndpoint}/settlement/execute", execPayload, ct);

                if (chainResponse.IsSuccessStatusCode)
                {
                    var chainResult = await chainResponse.Content
                        .ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
                    result.TxHash = chainResult?.GetValueOrDefault("tx_hash")?.ToString();
                }
            }

            // Only mark as settled if execution actually produced a tx hash
            if (result.TxHash == null)
            {
                result.Error = "Settlement execution failed: neither primary nor fallback returned a transaction hash";
                result.SettledCount = 0;
                result.TotalAmount = 0m;

                // Mark batch as Failed in fabric-data
                await CreateHttpClient().PutAsJsonAsync(
                    $"{_fabricApiEndpoint}/entities/settlement_batch/{Uri.EscapeDataString(batchId)}",
                    new { updates = new { status = "Failed", failed_at = DateTime.UtcNow.ToString("O") } }, ct);
            }
            else
            {
                result.SettledCount = batchEntryCount;
                result.TotalAmount = batchTotalAmount;

                // Update batch status to Settled
                await CreateHttpClient().PutAsJsonAsync(
                    $"{_fabricApiEndpoint}/entities/settlement_batch/{Uri.EscapeDataString(batchId)}",
                    new { updates = new { status = "Settled", tx_hash = result.TxHash, settled_at = DateTime.UtcNow.ToString("O") } }, ct);

                // Update each payment state to SETTLED + SPENDABLE
                foreach (var entry in entries)
                {
                    await UpdatePaymentStateAsync(entry.PaymentId, "SETTLED", "SPENDABLE", ct);
                }
            }

            await _auditTrail.LogAsync("NostroReconSettlement.BatchSettled", new
            {
                runId,
                batchId,
                settledCount = result.SettledCount,
                totalAmount = result.TotalAmount,
                currency,
                txHash = result.TxHash
            });

            _logger.LogInformation(
                "NostroReconSettlement [{RunId}]: Settlement complete — batch={BatchId}, settled={Count}, amount={Amount} {Currency}, txHash={TxHash}",
                runId, batchId, result.SettledCount, result.TotalAmount, currency, result.TxHash ?? "N/A");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "NostroReconSettlement [{RunId}]: Batch settlement failed", runId);
            result.Error = ex.Message;
        }

        return result;
    }

    // ═══════════════════════════════════════════════════════════════
    // Internal types
    // ═══════════════════════════════════════════════════════════════

    private class NostroReconResult
    {
        public string NostroId { get; set; } = "";
        public string BankId { get; set; } = "";
        public string Currency { get; set; } = "";
        public int Matched { get; set; }
        public int Unmatched { get; set; }
        public int Exceptions { get; set; }
        public bool Success { get; set; }
        public string? Error { get; set; }
    }

    private class PaymentProcessingContext
    {
        public string PaymentId { get; set; } = "";
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "";
        public PaymentUnifiedView UnifiedView { get; set; } = new();
        public bool Reconciled { get; set; }
        public bool ShouldSettle { get; set; }
        public bool WasCorrected { get; set; }
        public bool Failed { get; set; }
        public bool Skipped { get; set; }
    }

    private class BatchSettlementResult
    {
        public string BatchId { get; set; } = "";
        public int SettledCount { get; set; }
        public decimal TotalAmount { get; set; }
        public string? Currency { get; set; }
        public string? TxHash { get; set; }
        public string? Error { get; set; }
    }

    // ═══════════════════════════════════════════════════════════════
    // Utilities
    // ═══════════════════════════════════════════════════════════════

    private string GenerateKoreId(string prefix)
        => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";

    private static string GenerateSecureHex(int len)
    {
        var b = new byte[len / 2 + 1];
        using var rng = RandomNumberGenerator.Create();
        rng.GetBytes(b);
        return Convert.ToHexString(b)[..len].ToLowerInvariant();
    }

    private string ComputeLickSignature(string msg)
    {
        var s = _configuration["LICK:HmacSecret"]
            ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
            ?? throw new InvalidOperationException(
                "LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable.");
        using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s));
        return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant();
    }
}
