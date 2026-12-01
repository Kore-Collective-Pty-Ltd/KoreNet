using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Fabric.Data.Gates;
using KoreNet.API.Messaging;
using KoreNet.API.Services;
using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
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

        // Checked before claiming, not after: a claim followed by a refusal would leave
        // transfers leased to a cycle that never dispatches them.
        var latchContext = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        try
        {
            await AutonomyLatch.RequireAutonomyAsync(
                latchContext, "movement_orchestrator_dispatch", ct);
        }
        catch (AutonomyHaltedException halted)
        {
            _logger.LogWarning(
                "MovementOrchestrator paused: autonomy latch is {State}. No transfers claimed or dispatched.",
                halted.State);
            return;
        }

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
                var releaseGate = dispatchScope.ServiceProvider.GetRequiredService<ISettlementReleaseGate>();
                var ledgerPostings = dispatchScope.ServiceProvider.GetRequiredService<ISettlementLedgerPostingService>();

                await DispatchOneAsync(
                    transfer, dispatchTransferService, dispatchRecipientService, dispatchRails, releaseGate, ledgerPostings, leaseTimeout, ct);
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
        ISettlementReleaseGate releaseGate,
        ISettlementLedgerPostingService ledgerPostings,
        TimeSpan leaseTimeout,
        CancellationToken ct)
    {
        var tid = transfer.TransferId;
        var dispatchAttempted = false;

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
                await DlqTransferAsync(transfer, transferService, ledgerPostings, $"Recipient {transfer.ToRecipientCode} not found", leaseTimeout, ct);
                return;
            }

            // Select rail
            var rail = rails.FirstOrDefault(r => r.CanHandle(transfer));
            if (rail == null)
            {
                _logger.LogError(
                    "Transfer {TransferId}: no rail provider matched (Currency={Currency}, Provider={Provider}, Method={Method}) — DLQ.",
                    tid, transfer.Currency, transfer.Provider, transfer.Method);
                await DlqTransferAsync(transfer, transferService, ledgerPostings,
                    $"No rail provider matched Currency={transfer.Currency}, Provider={transfer.Provider}, Method={transfer.Method}",
                    leaseTimeout, ct);
                return;
            }

            _logger.LogDebug("Transfer {TransferId}: selected rail {Rail}.", tid, rail.ProviderKey);

            var gateContext = new TransactionContext
            {
                TransactionId = tid, CorrelationId = tid, IdempotencyKey = tid,
                OperationType = "BankDispatch", SourceVaultId = transfer.FromVaultId,
                DestinationAccountId = recipient.AccountIdentifier, CounterpartyId = transfer.ToRecipientCode,
                PaymentRail = transfer.Method, Amount = transfer.Amount, Currency = transfer.Currency,
                ActorUserId = transfer.InitiatedBy, ActorServiceId = nameof(MovementOrchestratorWorker),
                Channel = "treasury-dispatch", SourceSystem = "KoreNet.API", IsRevalidation = true,
                InitiatedAtUtc = transfer.CreatedAt, ContextBuiltAtUtc = DateTimeOffset.UtcNow
            };
            var revalidationStartedAt = DateTimeOffset.UtcNow;
            var verdict = await releaseGate.RevalidateBeforeReleaseAsync(gateContext, ct);
            if (verdict is null || !verdict.Allowed || !verdict.IsRevalidation
                || verdict.Decision != GovernanceDecision.Allow || verdict.Conditions is null || verdict.Conditions.Count != 0
                || verdict.EvaluatedAtUtc < revalidationStartedAt || verdict.EvaluatedAtUtc > DateTimeOffset.UtcNow
                || verdict.TransactionId != tid || verdict.CorrelationId != tid)
                throw new InvalidOperationException("Bank dispatch release gate refused or returned a mismatched verdict");

            if (!await transferService.TryBeginBankDispatchAsync(tid, ct))
            {
                _logger.LogWarning("Transfer {TransferId} was already claimed for submission or its lease expired; no bank call made", tid);
                return;
            }
            dispatchAttempted = true;
            var result = await rail.DispatchAsync(transfer, recipient, ct);

            if (result.OutcomeUnknown || (!result.Success && !result.RequiresApproval && !result.SafeToRetry))
            {
                await transferService.MarkDispatchUnknownAsync(tid, ct);
                await PublishPaymentErrorAsync(transfer, result.Rail, result.Provider,
                    "Bank submission outcome unknown; reconcile before retry", transfer.AttemptCount, ct);
                return;
            }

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
                await RecordFailureAsync(transfer, transferService, ledgerPostings, result, leaseTimeout, ct);
                return;
            }

            // Missing acknowledgement must not trigger a duplicate bank submission.
            if (string.IsNullOrWhiteSpace(result.Uetr))
            {
                _logger.LogError(
                    "Transfer {TransferId} reported success via {Rail} but returned no UETR; reconciliation required.",
                    tid, result.Rail);
                await transferService.MarkDispatchUnknownAsync(tid, ct);
                await PublishPaymentErrorAsync(transfer, result.Rail, result.Provider,
                    "Bank reported success without a UETR; reconcile before retry", transfer.AttemptCount, ct);
                return;
            }

            var finalUetr = result.Uetr;

            await transferService.RecordBankDispatchAsync(tid, finalUetr, result.ProviderRef, result.Provider, result.Rail, ct);

            _logger.LogInformation(
                "Transfer {TransferId} dispatched successfully via {Provider}/{Rail}. UETR={Uetr} ProviderRef={Ref}",
                tid, result.Provider, result.Rail, finalUetr, result.ProviderRef);

            await _eventPublisher.PublishAsync("korenet-transfers", new
            {
                EventType    = "TransferDispatched",
                correlationId = tid,
                causationId = $"movement-dispatch:{tid}",
                timestampUtc = DateTimeOffset.UtcNow,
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
        catch (Exception ex)
        {
            _logger.LogError(ex, "Transfer {TransferId} dispatch threw exception", tid);
            if (dispatchAttempted)
            {
                using var recoveryTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(15));
                await transferService.MarkDispatchUnknownAsync(tid, recoveryTimeout.Token);
                await PublishPaymentErrorAsync(transfer, "UNKNOWN", transfer.Provider ?? "UNKNOWN",
                    "Dispatch or persistence response unavailable; reconciliation required", transfer.AttemptCount, recoveryTimeout.Token);
                return;
            }
            ct.ThrowIfCancellationRequested();
            await RecordFailureAsync(
                transfer, transferService, ledgerPostings,
                new RailDispatchResult
                {
                    Success  = false,
                    Rail     = "UNKNOWN",
                    Provider = "UNKNOWN",
                    Error    = "Transfer preparation failed; inspect correlated service logs"
                },
                leaseTimeout, ct);
        }
    }

    // ─── Failure handling ─────────────────────────────────────────────────────

    private async Task RecordFailureAsync(
        TreasuryTransfer transfer,
        ITreasuryTransferService transferService,
        ISettlementLedgerPostingService ledgerPostings,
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

            // DEFECT-20261027 fix — a dead-lettered dispatch can never deliver;
            // reverse any funding/legs it posted. No-op when nothing was posted
            // (non-settlement rails, pre-funding failures). Fail-soft: the DLQ
            // itself is already durable; reversal gaps surface via audit.
            try
            {
                await ledgerPostings.PostReversalLegsAsync(transfer, $"DLQ: {errorDetail}", rejected: false, ct);
            }
            catch (Exception lpEx)
            {
                _logger.LogCritical(lpEx,
                    "Transfer {TransferId}: funding reversal failed after DLQ; manual reconciliation required.",
                    transfer.TransferId);
            }
        }
    }

    private async Task DlqTransferAsync(
        TreasuryTransfer transfer,
        ITreasuryTransferService transferService,
        ISettlementLedgerPostingService ledgerPostings,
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

        try
        {
            await ledgerPostings.PostReversalLegsAsync(transfer, $"DLQ: {reason}", rejected: false, ct);
        }
        catch (Exception lpEx)
        {
            _logger.LogCritical(lpEx,
                "Transfer {TransferId}: funding reversal failed after forced DLQ; manual reconciliation required.",
                transfer.TransferId);
        }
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
                correlationId = transfer.TransferId,
                causationId = $"movement-dispatch:{transfer.TransferId}",
                timestampUtc = DateTimeOffset.UtcNow,
                severity = "HIGH",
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
            throw;
        }
    }
}
