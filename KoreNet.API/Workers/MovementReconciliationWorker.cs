using Fabric.Data.Data.Models;
using KoreNet.API.Messaging;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using System;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Workers;

/// <summary>
/// Movement Reconciliation Worker — a background service that periodically polls DISPATCHED
/// transfers and checks their final settlement status against the originating payment provider.
///
/// On each cycle it:
///   1. Fetches DISPATCHED transfers whose CompletedAt is older than a minimum age (to avoid
///      racing the provider's own processing window).
///   2. Queries the appropriate provider for current status.
///   3. Marks the transfer COMPLETED (settled) or FAILED (timed-out or returned).
///   4. Publishes a TransferSettled or TransferSettlementFailed event to Service Bus.
///   5. Force-fails any transfer whose CompletedAt exceeds SettlementTimeoutHours.
///
/// This worker is intentionally separate from <see cref="MovementOrchestratorWorker"/> to keep
/// the two concerns (dispatch / settlement confirmation) independently scalable and testable.
/// </summary>
public sealed class MovementReconciliationWorker : BackgroundService
{
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly IEventPublisher _eventPublisher;
    private readonly MovementOrchestratorOptions _opts;
    private readonly ILogger<MovementReconciliationWorker> _logger;

    // Minimum age of a DISPATCHED transfer before we bother checking its status.
    // Most rails settle within a few seconds, so we wait at least this long before
    // the first status query.
    private static readonly TimeSpan MinReconciliationAge = TimeSpan.FromMinutes(2);

    public MovementReconciliationWorker(
        IServiceScopeFactory scopeFactory,
        IEventPublisher eventPublisher,
        IOptions<MovementOrchestratorOptions> opts,
        ILogger<MovementReconciliationWorker> logger)
    {
        _scopeFactory = scopeFactory;
        _eventPublisher = eventPublisher;
        _opts = opts.Value;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (!_opts.ReconciliationEnabled)
        {
            _logger.LogInformation("MovementReconciliationWorker is disabled via configuration.");
            return;
        }

        _logger.LogInformation(
            "MovementReconciliationWorker started. Interval={Interval}s, BatchSize={Batch}, SettlementTimeout={Timeout}h",
            _opts.ReconciliationIntervalSeconds, _opts.ReconciliationBatchSize, _opts.SettlementTimeoutHours);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await ReconcileBatchAsync(stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Unhandled error in MovementReconciliationWorker cycle");
            }

            await Task.Delay(TimeSpan.FromSeconds(_opts.ReconciliationIntervalSeconds), stoppingToken);
        }

        _logger.LogInformation("MovementReconciliationWorker stopping.");
    }

    // ─── Reconciliation cycle ─────────────────────────────────────────────────

    private async Task ReconcileBatchAsync(CancellationToken ct)
    {
        using var scope = _scopeFactory.CreateScope();
        var transferService = scope.ServiceProvider.GetRequiredService<ITreasuryTransferService>();
        var wfService = scope.ServiceProvider.GetRequiredService<IWellsFargoAchService>();
        var payShapService = scope.ServiceProvider.GetRequiredService<IPayShapService>();
        var ledgerPostings = scope.ServiceProvider.GetRequiredService<ISettlementLedgerPostingService>();

        var dispatched = await transferService.GetDispatchedForReconciliationAsync(
            _opts.ReconciliationBatchSize, MinReconciliationAge, ct);

        if (dispatched.Count == 0)
        {
            _logger.LogDebug("MovementReconciliationWorker: no dispatched transfers to reconcile.");
        }
        else
        {
            _logger.LogInformation("MovementReconciliationWorker reconciling {Count} transfer(s).", dispatched.Count);

            var settlementTimeout = TimeSpan.FromHours(_opts.SettlementTimeoutHours);

            foreach (var transfer in dispatched)
            {
                if (ct.IsCancellationRequested) break;
                await ReconcileOneAsync(transfer, transferService, wfService, payShapService, ledgerPostings, settlementTimeout, ct);
            }
        }

        if (_opts.DlqTruthGuardSweepEnabled && !ct.IsCancellationRequested)
        {
            var sweep = await transferService.SweepTruthGuardConflictsAsync(
                scope.ServiceProvider.GetRequiredService<Microsoft.Extensions.Configuration.IConfiguration>(),
                _opts.DlqTruthGuardSweepBatchSize, ct);
            if (sweep.ReviewCandidates > 0)
            {
                _logger.LogWarning(
                    "DLQ truth-guard sweep flagged {Count} release-review candidate(s): {Ids}",
                    sweep.ReviewCandidates, string.Join(",", sweep.ReviewCandidateIds));
            }
        }
    }

    private async Task ReconcileOneAsync(
        TreasuryTransfer transfer,
        ITreasuryTransferService transferService,
        IWellsFargoAchService wfService,
        IPayShapService payShapService,
        ISettlementLedgerPostingService ledgerPostings,
        TimeSpan settlementTimeout,
        CancellationToken ct)
    {
        var tid = transfer.TransferId;

        // Hard timeout: if this transfer has been alive longer than the settlement window,
        // it will never settle — mark it failed immediately.
        //
        // The age basis is the immutable CreatedAt, NOT CompletedAt: CompletedAt is refreshed
        // by re-dispatch (RecordBankDispatchAsync) and by status updates (UpdateTransferStatusAsync),
        // which indefinitely deferred the timeout for transfers whose provider status query never
        // succeeds (missing credentials, persistent 4xx). CreatedAt can never move, so every
        // DISPATCHED transfer is guaranteed to converge to a terminal state within
        // SettlementTimeoutHours of creation regardless of what happens downstream.
        if (DateTime.UtcNow - transfer.CreatedAt > settlementTimeout)
        {
            _logger.LogWarning(
                "Transfer {TransferId} has exceeded settlement timeout ({Hours}h). Marking as settlement failure.",
                tid, _opts.SettlementTimeoutHours);

            await MarkSettlementFailedAsync(transfer, transferService,
                $"Settlement timeout after {_opts.SettlementTimeoutHours}h", ct);

            // DEFECT-20261027 fix — evidence never landed: roll back the
            // in-transit posting and restore the vault. No-op when the
            // transfer posted no dispatch legs (non-settlement rails).
            try
            {
                await ledgerPostings.PostReversalLegsAsync(
                    transfer, $"Settlement timeout after {_opts.SettlementTimeoutHours}h",
                    rejected: false, ct);
            }
            catch (Exception lpEx)
            {
                _logger.LogCritical(lpEx,
                    "Transfer {TransferId}: funding reversal failed after settlement timeout; manual reconciliation required.", tid);
            }
            return;
        }

        try
        {
            // Route status query to the correct provider based on rail metadata / currency
            var providerRef = transfer.ProviderReference;
            if (string.IsNullOrWhiteSpace(providerRef))
            {
                _logger.LogWarning(
                    "Transfer {TransferId}: no ProviderReference stored — cannot query provider status.", tid);
                return;
            }

            // Determine which provider to query from Provider/Method/Currency fields
            if (IsWiseTransfer(transfer))
            {
                // Wise does not expose a synchronous status poll API in the current adapter —
                // rely on the settlement timeout only. Log and skip.
                _logger.LogDebug("Transfer {TransferId} is a Wise transfer; skipping status poll (webhook-driven).", tid);
                return;
            }

            if (IsPayShapTransfer(transfer))
            {
                await ReconcilePayShapAsync(transfer, payShapService, transferService, ct);
                return;
            }

            // Default: WellsFargo ACH status query
            await ReconcileWellsFargoAsync(transfer, wfService, transferService, ct);
        }
        catch (Exception ex) when (!ct.IsCancellationRequested)
        {
            _logger.LogError(ex, "Error reconciling transfer {TransferId}", tid);
        }
    }

    private async Task ReconcileWellsFargoAsync(
        TreasuryTransfer transfer,
        IWellsFargoAchService wfService,
        ITreasuryTransferService transferService,
        CancellationToken ct)
    {
        var statusResult = await wfService.GetPaymentStatusAsync(new WellsFargoAchPaymentStatusRequest
        {
            PaymentId = transfer.ProviderReference!
        });

        if (!statusResult.Success)
        {
            _logger.LogWarning(
                "Transfer {TransferId}: WellsFargo status query failed: {Error}",
                transfer.TransferId, statusResult.Error);
            return;
        }

        _logger.LogDebug(
            "Transfer {TransferId}: WellsFargo status={Status}, settlementStatus={Settlement}",
            transfer.TransferId, statusResult.Status, statusResult.SettlementStatus);

        // Terminal success statuses
        if (statusResult.SettlementStatus is "SETTLED" or "COMPLETED" or "POSTED")
        {
            await MarkSettledAsync(transfer, transferService, statusResult.SettlementStatus, ct);
            return;
        }

        // Terminal failure: returned or rejected
        if (statusResult.SettlementStatus is "RETURNED" or "REJECTED" or "FAILED" ||
            !string.IsNullOrEmpty(statusResult.ReturnCode))
        {
            var reason = $"WellsFargo return code={statusResult.ReturnCode ?? "N/A"}: {statusResult.ReturnReason ?? statusResult.SettlementStatus}";
            await MarkSettlementFailedAsync(transfer, transferService, reason, ct);
        }

        // Otherwise still in flight — check again next cycle
    }

    private async Task ReconcilePayShapAsync(
        TreasuryTransfer transfer,
        IPayShapService payShapService,
        ITreasuryTransferService transferService,
        CancellationToken ct)
    {
        var statusResult = await payShapService.GetTransactionStatusAsync(transfer.ProviderReference!, ct);

        _logger.LogDebug(
            "Transfer {TransferId}: PayShap status={Status}, settlementStatus={Settlement}",
            transfer.TransferId, statusResult.Status, statusResult.SettlementStatus);

        if (statusResult.SettlementStatus is "SETTLED" or "COMPLETED")
        {
            await MarkSettledAsync(transfer, transferService, statusResult.SettlementStatus, ct);
            return;
        }

        if (statusResult.Status is "REJECTED" or "FAILED" or "RETURNED")
        {
            await MarkSettlementFailedAsync(transfer, transferService,
                $"PayShap status={statusResult.Status}, settlement={statusResult.SettlementStatus}", ct);
        }
    }

    // ─── State transitions ────────────────────────────────────────────────────

    private async Task MarkSettledAsync(
        TreasuryTransfer transfer,
        ITreasuryTransferService transferService,
        string providerStatus,
        CancellationToken ct)
    {
        _logger.LogInformation(
            "Transfer {TransferId} has settled (providerStatus={Status}).", transfer.TransferId, providerStatus);

        await transferService.MarkSettledAsync(transfer.TransferId, providerStatus, ct);

        await PublishEventAsync("TransferSettled", transfer, providerStatus, ct);
    }

    private async Task MarkSettlementFailedAsync(
        TreasuryTransfer transfer,
        ITreasuryTransferService transferService,
        string reason,
        CancellationToken ct)
    {
        _logger.LogWarning(
            "Transfer {TransferId} settlement failed: {Reason}", transfer.TransferId, reason);

        await transferService.MarkSettlementFailedAsync(transfer.TransferId, reason, ct);

        await PublishEventAsync("TransferSettlementFailed", transfer, reason, ct);
    }

    private async Task PublishEventAsync(
        string eventType,
        TreasuryTransfer transfer,
        string detail,
        CancellationToken ct)
    {
        try
        {
            await _eventPublisher.PublishAsync("korenet-transfers", new
            {
                EventType   = eventType,
                TransferId  = transfer.TransferId,
                Uetr        = transfer.Uetr,
                ProviderRef = transfer.ProviderReference,
                Amount      = transfer.Amount,
                Currency    = transfer.Currency,
                Detail      = detail,
                OccurredAt  = DateTimeOffset.UtcNow
            }, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to publish {EventType} event for transfer {TransferId}", eventType, transfer.TransferId);
        }
    }

    // ─── Provider routing helpers ─────────────────────────────────────────────

    private static bool IsPayShapTransfer(TreasuryTransfer t) =>
        string.Equals(t.Provider, "PayShap", StringComparison.OrdinalIgnoreCase) ||
        (t.Method != null && (t.Method.Contains("PAYSHAP", StringComparison.OrdinalIgnoreCase) ||
                              t.Method.Contains("RTP", StringComparison.OrdinalIgnoreCase))) ||
        string.Equals(t.Currency, "ZAR", StringComparison.OrdinalIgnoreCase);

    private static bool IsWiseTransfer(TreasuryTransfer t) =>
        string.Equals(t.Provider, "Wise", StringComparison.OrdinalIgnoreCase) ||
        (t.Method != null && (t.Method.Contains("WISE", StringComparison.OrdinalIgnoreCase) ||
                              t.Method.Contains("SEPA", StringComparison.OrdinalIgnoreCase) ||
                              t.Method.Contains("BACS", StringComparison.OrdinalIgnoreCase) ||
                              t.Method.Contains("FPS", StringComparison.OrdinalIgnoreCase))) ||
        string.Equals(t.Currency, "GBP", StringComparison.OrdinalIgnoreCase) ||
        string.Equals(t.Currency, "EUR", StringComparison.OrdinalIgnoreCase);
}
