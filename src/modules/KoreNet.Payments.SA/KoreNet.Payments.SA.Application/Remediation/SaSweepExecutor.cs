using System.Collections.Concurrent;
using System.Text.Json;
using KoreNet.Payments.SA.Application.Remediation.Models;
using KoreNet.VisibilityEngine.SA.Core.Enums;
using Microsoft.Extensions.Logging;

namespace KoreNet.Payments.SA.Application.Remediation;

public interface ISaSweepExecutor
{
    Task<SweepResult> ExecuteAsync(SweepRequest request, CancellationToken ct = default);
}

public sealed class SaSweepExecutor : ISaSweepExecutor
{
    private readonly ISaRemediationPipeline _pipeline;
    private readonly ILogger<SaSweepExecutor> _logger;

    public SaSweepExecutor(ISaRemediationPipeline pipeline, ILogger<SaSweepExecutor> logger)
    {
        _pipeline = pipeline;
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
}
