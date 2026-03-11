using KoreNet.Payments.SA.Core.Entities;
using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Payments.SA.Core.Interfaces;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.Payments.SA.Infrastructure.Workers;

public sealed class VisibilityPipelineWorker : BackgroundService
{
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly ILogger<VisibilityPipelineWorker> _logger;
    private readonly int _pollingIntervalSeconds;

    public VisibilityPipelineWorker(
        IServiceScopeFactory scopeFactory,
        ILogger<VisibilityPipelineWorker> logger)
    {
        _scopeFactory = scopeFactory;
        _logger = logger;
        _pollingIntervalSeconds = 30;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("VisibilityPipelineWorker started. Polling interval: {Interval}s", _pollingIntervalSeconds);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await ProcessVisibilityTransitionsAsync(stoppingToken);
                await Task.Delay(TimeSpan.FromSeconds(_pollingIntervalSeconds), stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "VisibilityPipelineWorker: Error processing visibility transitions");
                await Task.Delay(TimeSpan.FromSeconds(60), stoppingToken);
            }
        }

        _logger.LogInformation("VisibilityPipelineWorker stopped.");
    }

    private async Task ProcessVisibilityTransitionsAsync(CancellationToken ct)
    {
        using var scope = _scopeFactory.CreateScope();
        var unitOfWork = scope.ServiceProvider.GetRequiredService<IPaymentsUnitOfWork>();
        var complianceRepo = unitOfWork.ComplianceEvents;
        var escalationService = scope.ServiceProvider.GetService<IPostingEscalationService>();

        var tenantIds = await GetActiveTenantIdsAsync(unitOfWork, ct);

        foreach (var tenantId in tenantIds)
        {
            await ProcessTenantVisibilityAsync(tenantId, unitOfWork, complianceRepo, escalationService, ct);
        }
    }

    private async Task ProcessTenantVisibilityAsync(
        Guid tenantId,
        IPaymentsUnitOfWork unitOfWork,
        IComplianceEventRepository complianceRepo,
        IPostingEscalationService? escalationService,
        CancellationToken ct)
    {
        var notVisibleTxns = await unitOfWork.Transactions.GetByVisibilityStateAsync(tenantId, VisibilityState.NotVisible, ct);
        foreach (var txn in notVisibleTxns)
        {
            if (txn.Status >= TransactionStatus.Pending)
            {
                await AdvanceWithLog(unitOfWork, txn, VisibilityState.Visible, "Transaction submitted for processing", ct);
            }
        }

        var visibleTxns = await unitOfWork.Transactions.GetByVisibilityStateAsync(tenantId, VisibilityState.Visible, ct);
        foreach (var txn in visibleTxns)
        {
            var compliancePassed = await complianceRepo.HasPassedAllChecksAsync(txn.Id, ct);
            if (compliancePassed && txn.HoldState == HoldState.None)
            {
                await AdvanceWithLog(unitOfWork, txn, VisibilityState.Dependable, "Compliance checks passed", ct);
            }
        }

        var dependableTxns = await unitOfWork.Transactions.GetByVisibilityStateAsync(tenantId, VisibilityState.Dependable, ct);
        foreach (var txn in dependableTxns)
        {
            if (txn.Status == TransactionStatus.Settled && txn.HoldState == HoldState.None)
            {
                await AdvanceWithLog(unitOfWork, txn, VisibilityState.Available, "Settlement confirmed", ct);
            }
        }

        var availableTxns = await unitOfWork.Transactions.GetByVisibilityStateAsync(tenantId, VisibilityState.Available, ct);
        foreach (var txn in availableTxns)
        {
            var elapsed = DateTime.UtcNow - (txn.SettlementDate ?? txn.CreatedAt);
            if (elapsed >= TimeSpan.FromMinutes(15) && txn.HoldState == HoldState.None)
            {
                // PASA Rail Gate: Funds MUST NOT advance to SPENDABLE until PASA rails
                // have crossed node desk. Verify via ClearingConfirmation that a successful
                // clearing confirmation exists for this transaction before allowing progression.
                var clearingConfirmations = await unitOfWork.ClearingConfirmations
                    .GetByTransactionIdAsync(txn.Id, ct);
                var hasSuccessfulClearing = clearingConfirmations
                    .Any(c => c.IsSuccessful);

                if (!hasSuccessfulClearing)
                {
                    _logger.LogWarning(
                        "PASA_RAIL_GATE: Blocking {TransactionId} from SPENDABLE — " +
                        "no successful ClearingConfirmation (PASA rail has not crossed node desk). " +
                        "KoreId: {KoreId}",
                        txn.Id, txn.KoreId);

                    // Trigger Sentinel escalation if POSTED but not spendable and no legal hold
                    if (txn.Status >= TransactionStatus.Settled
                        && txn.HoldState == HoldState.None
                        && escalationService is not null)
                    {
                        await escalationService.EvaluateAndEscalateAsync(txn, ct);
                    }

                    continue;
                }

                await AdvanceWithLog(unitOfWork, txn, VisibilityState.Spendable,
                    "Settlement cooling period elapsed and PASA rail crossing confirmed", ct);
            }
        }

        var pendingSettlement = await unitOfWork.Transactions.GetPendingSettlementAsync(tenantId, ct);
        if (escalationService is not null)
        {
            foreach (var txn in pendingSettlement)
            {
                var elapsed = DateTime.UtcNow - txn.CreatedAt;
                if (elapsed > TimeSpan.FromHours(24))
                {
                    await escalationService.EvaluateAndEscalateAsync(txn, ct);
                }
            }
        }
    }

    private async Task AdvanceWithLog(
        IPaymentsUnitOfWork unitOfWork,
        Transaction transaction,
        VisibilityState targetState,
        string reason,
        CancellationToken ct)
    {
        var previousState = transaction.VisibilityState;

        try
        {
            transaction.AdvanceVisibility(targetState, reason, "visibility-pipeline-worker");
            unitOfWork.Transactions.Update(transaction);

            var log = VisibilityStateLog.Record(
                tenantId: transaction.TenantId,
                transactionId: transaction.Id,
                previousState: previousState,
                newState: targetState,
                reason: reason,
                actor: "visibility-pipeline-worker",
                triggerSource: "VisibilityPipelineWorker");

            await unitOfWork.VisibilityStateLogs.AddAsync(log, ct);
            await unitOfWork.SaveChangesAsync(ct);

            _logger.LogInformation(
                "Visibility advanced: {TransactionId} {Previous} -> {New}",
                transaction.Id, previousState, targetState);
        }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning(ex,
                "Cannot advance visibility for {TransactionId}: {Message}",
                transaction.Id, ex.Message);
        }
    }

    private static async Task<IReadOnlyList<Guid>> GetActiveTenantIdsAsync(
        IPaymentsUnitOfWork unitOfWork, CancellationToken ct)
    {
        var notVisible = await unitOfWork.Transactions.GetByVisibilityStateAsync(Guid.Empty, VisibilityState.NotVisible, ct);
        return notVisible.Select(t => t.TenantId).Distinct().ToList();
    }
}
