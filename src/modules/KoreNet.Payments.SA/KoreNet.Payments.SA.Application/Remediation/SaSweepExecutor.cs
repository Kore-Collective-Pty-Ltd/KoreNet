using System.Collections.Concurrent;
using System.Text.Json;
using KoreNet.Bankserv.SA.Core.Interfaces;
using KoreNet.Payments.SA.Application.Remediation.Models;
using KoreNet.Payments.SA.Core.Entities;
using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Payments.SA.Core.Interfaces;
using KoreNet.VisibilityEngine.SA.Core.Enums;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.Payments.SA.Application.Remediation;

public interface ISaSweepExecutor
{
    Task<SweepResult> ExecuteAsync(SweepRequest request, CancellationToken ct = default);
}

public sealed class SaSweepExecutor : ISaSweepExecutor
{
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly IBankservSettlementRepository _settlementRepo;
    private readonly ILogger<SaSweepExecutor> _logger;

    private static readonly VisibilityState[] VisibilityPipeline =
    [
        VisibilityState.Visible,
        VisibilityState.Dependable,
        VisibilityState.Available,
        VisibilityState.Spendable
    ];

    public SaSweepExecutor(
        IServiceScopeFactory scopeFactory,
        IBankservSettlementRepository settlementRepo,
        ILogger<SaSweepExecutor> logger)
    {
        _scopeFactory = scopeFactory;
        _settlementRepo = settlementRepo;
        _logger = logger;
    }

    public async Task<SweepResult> ExecuteAsync(SweepRequest request, CancellationToken ct = default)
    {
        var runId = Guid.CreateVersion7();
        var startedAt = DateTime.UtcNow;
        _logger.LogInformation("Starting SA sweep run {RunId}, scope={Scope}, mode={Mode}",
            runId, request.Scope, request.Mode);

        var totalProcessed = 0;
        var madeSpendable = 0;
        var blockersFound = 0;
        var casesOpened = 0;
        var errors = 0;
        var blockerBreakdown = new ConcurrentDictionary<string, int>();
        var bankBreakdown = new ConcurrentDictionary<string, int>();

        var transactionIds = await FetchTransactionIdsForSweep(request, ct);
        _logger.LogInformation("Sweep {RunId}: found {Count} transactions to process", runId, transactionIds.Count);

        using var semaphore = new SemaphoreSlim(request.MaxParallelism);
        var tasks = new List<Task>();

        foreach (var batch in Batch(transactionIds, request.BatchSize))
        {
            foreach (var txnId in batch)
            {
                await semaphore.WaitAsync(ct);
                tasks.Add(Task.Run(async () =>
                {
                    using var scope = _scopeFactory.CreateScope();
                    var pipeline = scope.ServiceProvider.GetRequiredService<ISaRemediationPipeline>();
                    try
                    {
                        var result = await pipeline.RunAsync(new RemediationRequest
                        {
                            TransactionId = txnId,
                            Actor = "sweep-executor",
                            Reason = $"Sweep run {runId}"
                        }, ct);

                        Interlocked.Increment(ref totalProcessed);

                        if (result.IsSpendable)
                        {
                            await PersistSpendableState(scope.ServiceProvider, txnId, runId, ct);
                            Interlocked.Increment(ref madeSpendable);
                        }
                        else if (result.Classification.HasValue)
                        {
                            Interlocked.Increment(ref blockersFound);
                            blockerBreakdown.AddOrUpdate(result.Classification.Value.ToString(), 1, (_, v) => v + 1);
                        }
                    }
                    catch (Exception ex)
                    {
                        Interlocked.Increment(ref errors);
                        _logger.LogError(ex, "Sweep {RunId}: error processing txn {TxnId}", runId, txnId);
                    }
                    finally
                    {
                        semaphore.Release();
                    }
                }, ct));
            }

            if (ct.IsCancellationRequested) break;
        }

        await Task.WhenAll(tasks);

        _logger.LogInformation("Sweep {RunId} completed: processed={Processed}, spendable={Spendable}, blockers={Blockers}, errors={Errors}",
            runId, totalProcessed, madeSpendable, blockersFound, errors);

        return new SweepResult
        {
            RunId = runId,
            StartedAt = startedAt,
            EndedAt = DateTime.UtcNow,
            TotalProcessed = totalProcessed,
            MadeSpendable = madeSpendable,
            BlockersFound = blockersFound,
            CasesOpened = casesOpened,
            Errors = errors,
            BlockerBreakdown = blockerBreakdown.ToDictionary(x => x.Key, x => x.Value),
            BankBreakdown = bankBreakdown.ToDictionary(x => x.Key, x => x.Value)
        };
    }

    private async Task PersistSpendableState(IServiceProvider sp, Guid txnId, Guid runId, CancellationToken ct)
    {
        var txnRepo = sp.GetRequiredService<ITransactionRepository>();
        var logRepo = sp.GetRequiredService<IVisibilityStateLogRepository>();

        var txn = await txnRepo.GetByIdAsync(txnId, ct);
        if (txn is null) return;

        var currentState = txn.VisibilityState;
        var correlationId = runId.ToString();

        foreach (var targetState in VisibilityPipeline)
        {
            if (currentState >= targetState) continue;

            var previousState = currentState;
            txn.AdvanceVisibility(targetState, $"Sweep run {runId}: advancing to {targetState}", "sweep-executor");
            currentState = targetState;

            var log = VisibilityStateLog.Record(
                txn.TenantId, txn.Id, previousState, targetState,
                $"Sweep run {runId}: advanced from {previousState} to {targetState}",
                "sweep-executor", correlationId, "sa-remediation-sweep");
            await logRepo.AddAsync(log, ct);
        }

        txnRepo.Update(txn);
        await txnRepo.SaveChangesAsync(ct);
    }

    private async Task<IReadOnlyList<Guid>> FetchTransactionIdsForSweep(SweepRequest request, CancellationToken ct)
    {
        _logger.LogInformation("Fetching transaction IDs for sweep scope={Scope}", request.Scope);

        using var scope = _scopeFactory.CreateScope();
        var txnRepo = scope.ServiceProvider.GetRequiredService<ITransactionRepository>();

        DateTime? fromDate = request.FromDate;
        DateTime? toDate = request.ToDate;

        if (string.Equals(request.Scope, "last_7_days", StringComparison.OrdinalIgnoreCase))
        {
            fromDate ??= DateTime.UtcNow.AddDays(-7);
        }
        else if (string.Equals(request.Scope, "last_30_days", StringComparison.OrdinalIgnoreCase))
        {
            fromDate ??= DateTime.UtcNow.AddDays(-30);
        }

        ClearingRail? railFilter = null;
        if (!string.IsNullOrWhiteSpace(request.RailFilter) &&
            Enum.TryParse<ClearingRail>(request.RailFilter, ignoreCase: true, out var parsed))
        {
            railFilter = parsed;
        }

        VisibilityState? excludeState = string.Equals(request.Mode, "backlog_prioritized", StringComparison.OrdinalIgnoreCase)
            ? VisibilityState.Spendable
            : null;

        var ids = await txnRepo.GetIdsForSweepAsync(
            fromDate,
            toDate,
            request.BankFilter,
            railFilter,
            request.TenantFilter,
            excludeState,
            ct);

        _logger.LogInformation("Fetched {Count} transaction IDs for sweep scope={Scope}", ids.Count, request.Scope);
        return ids;
    }

    private static IEnumerable<IReadOnlyList<T>> Batch<T>(IReadOnlyList<T> source, int batchSize)
    {
        for (var i = 0; i < source.Count; i += batchSize)
        {
            yield return source.Skip(i).Take(batchSize).ToList();
        }
    }
}
