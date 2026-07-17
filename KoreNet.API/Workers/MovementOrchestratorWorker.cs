using Fabric.Data.Data.Models;
using KoreNet.API.Messaging;
using KoreNet.API.Services;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Workers;

/// <summary>
/// Movement Orchestrator — safety-poller-based background worker that claims PENDING transfers,
/// dispatches them to the correct payment rail via registered <see cref="IMovementRailProvider"/>
/// implementations (WellsFargo/SWIFT, PayShap/RTP, Wise/SEPA, etc.), handles retries with
/// exponential backoff, and DLQs transfers that exceed max-attempt thresholds.
///
/// Dispatch within each batch is parallel (up to <see cref="MovementOrchestratorOptions.MaxConcurrentDispatches"/>).
/// Rail selection: the first <see cref="IMovementRailProvider"/> whose CanHandle() returns true is used.
/// Registration order in DI determines priority.
/// </summary>
public sealed class MovementOrchestratorWorker : BackgroundService
{
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly IEventPublisher _eventPublisher;
    private readonly MovementOrchestratorOptions _opts;
    private readonly ILogger<MovementOrchestratorWorker> _logger;

    public MovementOrchestratorWorker(
        IServiceScopeFactory scopeFactory,
        IEventPublisher eventPublisher,
        IOptions<MovementOrchestratorOptions> opts,
        ILogger<MovementOrchestratorWorker> logger)
    {
        _scopeFactory = scopeFactory;
        _eventPublisher = eventPublisher;
        _opts = opts.Value;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (!_opts.Enabled)
        {
            _logger.LogInformation("MovementOrchestrator is disabled via configuration.");
            return;
        }

        _logger.LogInformation(
            "MovementOrchestratorWorker started. Poller interval={Interval}s, Lease={Lease}s, MaxAttempts={Max}, " +
            "MaxConcurrent={Concurrent}",
            _opts.PollerIntervalSeconds, _opts.LeaseTimeoutSeconds, _opts.MaxAttempts,
            _opts.MaxConcurrentDispatches);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await PollAndDispatchAsync(stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Unhandled error in MovementOrchestratorWorker poll cycle");
            }

            await Task.Delay(TimeSpan.FromSeconds(_opts.PollerIntervalSeconds), stoppingToken);
        }

        _logger.LogInformation("MovementOrchestratorWorker stopping.");
    }

    // ─── Core poll + dispatch ─────────────────────────────────────────────────

    private async Task PollAndDispatchAsync(CancellationToken ct)
    {
        using var scope = _scopeFactory.CreateScope();
        var transferService = scope.ServiceProvider.GetRequiredService<ITreasuryTransferService>();
        var recipientService = scope.ServiceProvider.GetRequiredService<ITreasuryRecipientService>();

        var leaseTimeout = TimeSpan.FromSeconds(_opts.LeaseTimeoutSeconds);
        var pending = await transferService.ClaimPendingTransfersAsync(_opts.PollerBatchSize, leaseTimeout, ct);

        if (pending.Count == 0)
        {
            _logger.LogDebug("MovementOrchestrator: no pending transfers.");
            return;
        }

        _logger.LogInformation("MovementOrchestrator claimed {Count} transfer(s) for dispatch.", pending.Count);

        // Parallel dispatch bounded by MaxConcurrentDispatches
        using var semaphore = new SemaphoreSlim(_opts.MaxConcurrentDispatches, _opts.MaxConcurrentDispatches);

        var tasks = pending.Select(async transfer =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                // Each concurrent dispatch needs its own scope (EF DbContext is not thread-safe)
                using var dispatchScope = _scopeFactory.CreateScope();
                var dispatchTransferService = dispatchScope.ServiceProvider.GetRequiredService<ITreasuryTransferService>();
                var dispatchRecipientService = dispatchScope.ServiceProvider.GetRequiredService<ITreasuryRecipientService>();
                var dispatchRails = dispatchScope.ServiceProvider.GetServices<IMovementRailProvider>().ToList();

                await DispatchOneAsync(
                    transfer, dispatchTransferService, dispatchRecipientService, dispatchRails, leaseTimeout, ct);
            }
            finally
            {
                semaphore.Release();
            }
        }).ToList();

        await Task.WhenAll(tasks);
    }

    private async Task DispatchOneAsync(
        TreasuryTransfer transfer,
        ITreasuryTransferService transferService,
        ITreasuryRecipientService recipientService,
        IReadOnlyList<IMovementRailProvider> rails,
        TimeSpan leaseTimeout,
        CancellationToken ct)
    {
        var tid = transfer.TransferId;

        try
        {
            _logger.LogInformation(
                "Dispatching transfer {TransferId} (attempt {Attempt}) Currency={Currency} Provider={Provider} Method={Method}",
                tid, transfer.AttemptCount + 1, transfer.Currency, transfer.Provider, transfer.Method);

            // Resolve beneficiary
            var recipient = await recipientService.GetRecipientByCodeAsync(transfer.ToRecipientCode);
            if (recipient == null)
            {
                _logger.LogError(
                    "Transfer {TransferId}: recipient {Code} not found — sending to DLQ immediately.",
                    tid, transfer.ToRecipientCode);
                await DlqTransferAsync(transfer, transferService, $"Recipient {transfer.ToRecipientCode} not found", leaseTimeout, ct);
                return;
            }

            // Select rail
            var rail = rails.FirstOrDefault(r => r.CanHandle(transfer));
            if (rail == null)
            {
                _logger.LogError(
                    "Transfer {TransferId}: no rail provider matched (Currency={Currency}, Provider={Provider}, Method={Method}) — DLQ.",
                    tid, transfer.Currency, transfer.Provider, transfer.Method);
                await DlqTransferAsync(transfer, transferService,
                    $"No rail provider matched Currency={transfer.Currency}, Provider={transfer.Provider}, Method={transfer.Method}",
                    leaseTimeout, ct);
                return;
            }

            _logger.LogDebug("Transfer {TransferId}: selected rail {Rail}.", tid, rail.ProviderKey);

            var result = await rail.DispatchAsync(transfer, recipient, ct);

            if (result.RequiresApproval)
            {
                var approvalReference = result.ApprovalReference
                    ?? $"BTC-APPROVAL-{tid}";
                await transferService.MarkPendingApprovalAsync(tid, approvalReference, ct);
                await _eventPublisher.PublishAsync("korenet-transfers", new
                {
                    eventType = "transfer.approval.required",
                    correlationId = tid,
                    causationId = $"movement-dispatch:{tid}",
                    timestampUtc = DateTimeOffset.UtcNow,
                    TransferId = tid,
                    ApprovalReference = approvalReference,
                    Provider = result.Provider,
                    Rail = result.Rail,
                    Amount = transfer.Amount,
                    Currency = transfer.Currency,
                    NextAction = "Approve and execute through an authorized Bitcoin ONCHAIN runbook"
                }, ct);
                _logger.LogWarning(
                    "Transfer {TransferId} matched {Provider}/{Rail} and is pending gated approval {ApprovalReference}.",
                    tid, result.Provider, result.Rail, approvalReference);
                return;
            }

            if (!result.Success)
            {
                _logger.LogWarning("Transfer {TransferId} dispatch failed via {Rail}: {Error}", tid, result.Rail, result.Error);
                await RecordFailureAsync(transfer, transferService, result, leaseTimeout, ct);
                return;
            }

            // FAIL-CLOSED: a "success" with no UETR cannot be confirmed as dispatched. Do not
            // fabricate a UETR; record the dispatch as failed so it is retried/DLQ'd, not marked sent.
            if (string.IsNullOrWhiteSpace(result.Uetr))
            {
                _logger.LogError(
                    "Transfer {TransferId} reported success via {Rail} but returned no UETR — treating as dispatch failure (fail-closed).",
                    tid, result.Rail);
                await RecordFailureAsync(
                    transfer, transferService,
                    new RailDispatchResult
                    {
                        Success  = false,
                        Rail     = result.Rail,
                        Provider = result.Provider,
                        Error    = "Rail reported success but returned no UETR; cannot confirm dispatch."
                    },
                    leaseTimeout, ct);
                return;
            }

            var finalUetr = result.Uetr;

            await transferService.MarkDispatchedAsync(tid, finalUetr, ct);

            _logger.LogInformation(
                "Transfer {TransferId} dispatched successfully via {Provider}/{Rail}. UETR={Uetr} ProviderRef={Ref}",
                tid, result.Provider, result.Rail, finalUetr, result.ProviderRef);

            await _eventPublisher.PublishAsync("korenet-transfers", new
            {
                EventType    = "TransferDispatched",
                TransferId   = tid,
                Uetr         = finalUetr,
                ProviderRef  = result.ProviderRef,
                Provider     = result.Provider,
                Rail         = result.Rail,
                Amount       = transfer.Amount,
                Currency     = transfer.Currency,
                DispatchedAt = DateTimeOffset.UtcNow
            }, ct);
        }
        catch (Exception ex) when (!ct.IsCancellationRequested)
        {
            _logger.LogError(ex, "Transfer {TransferId} dispatch threw exception", tid);
            await RecordFailureAsync(
                transfer, transferService,
                new RailDispatchResult
                {
                    Success  = false,
                    Rail     = "UNKNOWN",
                    Provider = "UNKNOWN",
                    Error    = $"{ex.GetType().Name}: {ex.Message}\n{ex.StackTrace}"
                },
                leaseTimeout, ct);
        }
    }

    // ─── Failure handling ─────────────────────────────────────────────────────

    private async Task RecordFailureAsync(
        TreasuryTransfer transfer,
        ITreasuryTransferService transferService,
        RailDispatchResult result,
        TimeSpan leaseTimeout,
        CancellationToken ct)
    {
        var errorDetail = result.Error ?? "dispatch failed";
        var updated = await transferService.RecordDispatchFailureAsync(
            transfer.TransferId, errorDetail, _opts.MaxAttempts, leaseTimeout, ct);

        await PublishPaymentErrorAsync(transfer, result.Rail, result.Provider, errorDetail, updated.AttemptCount, ct);

        if (updated.MovementStatus == "DLQ")
        {
            _logger.LogCritical(
                "Transfer {TransferId} has been DLQ'd after {Attempts} attempts via {Rail}/{Provider}. LastError: {Error}",
                transfer.TransferId, updated.AttemptCount, result.Rail, result.Provider, errorDetail);
        }
    }

    private async Task DlqTransferAsync(
        TreasuryTransfer transfer,
        ITreasuryTransferService transferService,
        string reason,
        TimeSpan leaseTimeout,
        CancellationToken ct)
    {
        // Force it to max attempts so RecordDispatchFailure will DLQ immediately
        for (int i = transfer.AttemptCount; i < _opts.MaxAttempts; i++)
        {
            await transferService.RecordDispatchFailureAsync(
                transfer.TransferId, reason, _opts.MaxAttempts, leaseTimeout, ct);
        }

        await PublishPaymentErrorAsync(transfer, "UNKNOWN", "UNKNOWN", reason, _opts.MaxAttempts, ct);
    }

    private async Task PublishPaymentErrorAsync(
        TreasuryTransfer transfer,
        string rail,
        string provider,
        string errorDetail,
        int attemptCount,
        CancellationToken ct)
    {
        try
        {
            await _eventPublisher.PublishAsync(_opts.ErrorTopic, new
            {
                EventType    = "TransferDispatchFailed",
                TransferId   = transfer.TransferId,
                Provider     = provider,
                Rail         = rail,
                ErrorMessage = errorDetail,
                AttemptCount = attemptCount,
                MaxAttempts  = _opts.MaxAttempts,
                Currency     = transfer.Currency,
                Amount       = transfer.Amount,
                OccurredAt   = DateTimeOffset.UtcNow
            }, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to publish error event for transfer {TransferId}", transfer.TransferId);
        }
    }
}
