using System.Collections.Concurrent;
using KoreNet.Payments.SA.Application.Remediation.Models;
using KoreNet.Payments.SA.Core.Entities;
using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Payments.SA.Core.Interfaces;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.Payments.SA.Application.Remediation;

public interface IGlobalRepairPlaybookExecutor
{
    Task<GlobalRepairResult> ExecuteAsync(GlobalRepairRequest request, CancellationToken ct = default);
}

public sealed class GlobalRepairPlaybookExecutor : IGlobalRepairPlaybookExecutor
{
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly ISaSweepExecutor _sweepExecutor;
    private readonly ILogger<GlobalRepairPlaybookExecutor> _logger;

    private static readonly VisibilityState[] VisibilityPipeline =
    [
        VisibilityState.Visible,
        VisibilityState.Dependable,
        VisibilityState.Available,
        VisibilityState.Spendable
    ];

    public GlobalRepairPlaybookExecutor(
        IServiceScopeFactory scopeFactory,
        ISaSweepExecutor sweepExecutor,
        ILogger<GlobalRepairPlaybookExecutor> logger)
    {
        _scopeFactory = scopeFactory;
        _sweepExecutor = sweepExecutor;
        _logger = logger;
    }

    public async Task<GlobalRepairResult> ExecuteAsync(GlobalRepairRequest request, CancellationToken ct = default)
    {
        var runId = Guid.CreateVersion7();
        var startedAt = DateTime.UtcNow;
        _logger.LogInformation("Starting global repair playbook {RunId}, actor={Actor}", runId, request.Actor);

        var uetrNormalized = 0;
        var uipGenerated = 0;
        var madeVisible = 0;
        var madeSpendable = 0;
        var errors = 0;
        var stateBreakdown = new ConcurrentDictionary<string, int>();
        var beneficiaryBreakdown = new ConcurrentDictionary<string, int>();

        using var scope = _scopeFactory.CreateScope();
        var txnRepo = scope.ServiceProvider.GetRequiredService<ITransactionRepository>();
        var logRepo = scope.ServiceProvider.GetRequiredService<IVisibilityStateLogRepository>();

        var allTransactions = await txnRepo.GetAllAsync(ct);
        var totalTransactions = allTransactions.Count;
        _logger.LogInformation("Global repair {RunId}: found {Count} transactions to process", runId, totalTransactions);

        using var semaphore = new SemaphoreSlim(request.MaxParallelism);
        var tasks = new List<Task>();

        foreach (var batch in Batch(allTransactions, request.BatchSize))
        {
            foreach (var txn in batch)
            {
                await semaphore.WaitAsync(ct);
                tasks.Add(Task.Run(async () =>
                {
                    try
                    {
                        using var innerScope = _scopeFactory.CreateScope();
                        var innerTxnRepo = innerScope.ServiceProvider.GetRequiredService<ITransactionRepository>();
                        var innerLogRepo = innerScope.ServiceProvider.GetRequiredService<IVisibilityStateLogRepository>();

                        var transaction = await innerTxnRepo.GetByIdAsync(txn.Id, ct);
                        if (transaction is null) return;

                        var originalState = transaction.VisibilityState;
                        var modified = false;

                        if (request.NormalizeUetr && transaction.Uetr is not null)
                        {
                            var before = transaction.Uetr;
                            transaction.NormalizeUetrFormat(request.Actor);
                            if (transaction.Uetr != before)
                            {
                                Interlocked.Increment(ref uetrNormalized);
                                modified = true;
                            }
                        }

                        if (request.EnsureUip)
                        {
                            var hadUip = transaction.Uip is not null;
                            transaction.EnsureUip(request.Actor);
                            if (!hadUip && transaction.Uip is not null)
                            {
                                Interlocked.Increment(ref uipGenerated);
                                modified = true;
                            }
                        }

                        if (request.EnsureVisibility && transaction.VisibilityState < VisibilityState.Spendable)
                        {
                            var correlationId = runId.ToString();
                            foreach (var targetState in VisibilityPipeline)
                            {
                                if (transaction.VisibilityState >= targetState) continue;
                                if (transaction.HoldState != HoldState.None && targetState >= VisibilityState.Available) break;

                                var previousState = transaction.VisibilityState;
                                transaction.AdvanceVisibility(targetState,
                                    $"Global repair {runId}: advancing to {targetState}",
                                    request.Actor);

                                var log = VisibilityStateLog.Record(
                                    transaction.TenantId, transaction.Id, previousState, targetState,
                                    $"Global repair {runId}: advanced from {previousState} to {targetState}",
                                    request.Actor, correlationId, "global-repair-playbook");
                                await innerLogRepo.AddAsync(log, ct);
                                modified = true;
                            }

                            if (transaction.VisibilityState > originalState)
                                Interlocked.Increment(ref madeVisible);
                        }

                        if (originalState != VisibilityState.Spendable && transaction.VisibilityState == VisibilityState.Spendable)
                            Interlocked.Increment(ref madeSpendable);

                        stateBreakdown.AddOrUpdate(transaction.VisibilityState.ToString(), 1, (_, v) => v + 1);

                        var beneficiary = transaction.CreditorAccountHolder ?? "Unknown";
                        beneficiaryBreakdown.AddOrUpdate(beneficiary, 1, (_, v) => v + 1);

                        if (modified)
                        {
                            innerTxnRepo.Update(transaction);
                            await innerTxnRepo.SaveChangesAsync(ct);
                        }
                    }
                    catch (Exception ex)
                    {
                        Interlocked.Increment(ref errors);
                        _logger.LogError(ex, "Global repair {RunId}: error processing txn {TxnId}", runId, txn.Id);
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

        if (request.RunRemediation)
        {
            _logger.LogInformation("Global repair {RunId}: running full remediation sweep", runId);
            var sweepResult = await _sweepExecutor.ExecuteAsync(new SweepRequest
            {
                Scope = "all_time",
                Mode = "standard",
                BatchSize = request.BatchSize,
                MaxParallelism = request.MaxParallelism
            }, ct);

            madeSpendable = sweepResult.MadeSpendable + madeSpendable;
            _logger.LogInformation("Global repair {RunId}: sweep completed, spendable={Spendable}", runId, sweepResult.MadeSpendable);
        }

        using var finalScope = _scopeFactory.CreateScope();
        var finalTxnRepo = finalScope.ServiceProvider.GetRequiredService<ITransactionRepository>();
        var finalTransactions = await finalTxnRepo.GetAllAsync(ct);
        var finalStateBreakdown = new Dictionary<string, int>();
        var finalBeneficiaryBreakdown = new Dictionary<string, int>();
        foreach (var t in finalTransactions)
        {
            var state = t.VisibilityState.ToString();
            finalStateBreakdown[state] = finalStateBreakdown.GetValueOrDefault(state, 0) + 1;
            var ben = t.CreditorAccountHolder ?? "Unknown";
            finalBeneficiaryBreakdown[ben] = finalBeneficiaryBreakdown.GetValueOrDefault(ben, 0) + 1;
        }
        var spendableCount = finalStateBreakdown.GetValueOrDefault("Spendable", 0);
        var healthPct = totalTransactions > 0 ? (double)spendableCount / totalTransactions * 100 : 100;

        _logger.LogInformation(
            "Global repair {RunId} completed: total={Total}, uetrFixed={UetrFixed}, uipGenerated={UipGen}, visible={Visible}, spendable={Spendable}, errors={Errors}",
            runId, totalTransactions, uetrNormalized, uipGenerated, madeVisible, madeSpendable, errors);

        return new GlobalRepairResult
        {
            RunId = runId,
            StartedAt = startedAt,
            EndedAt = DateTime.UtcNow,
            TotalTransactions = totalTransactions,
            UetrNormalized = uetrNormalized,
            UipGenerated = uipGenerated,
            MadeVisible = madeVisible,
            MadeSpendable = madeSpendable,
            Errors = errors,
            StateBreakdown = finalStateBreakdown,
            BeneficiaryBreakdown = finalBeneficiaryBreakdown,
            HealthScore = $"{healthPct:F1}%"
        };
    }

    private static IEnumerable<IReadOnlyList<T>> Batch<T>(IReadOnlyList<T> source, int batchSize)
    {
        for (var i = 0; i < source.Count; i += batchSize)
        {
            yield return source.Skip(i).Take(batchSize).ToList();
        }
    }
}
