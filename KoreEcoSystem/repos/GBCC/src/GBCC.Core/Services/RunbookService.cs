using System.Collections.Concurrent;
using GBCC.Core.Models;
using Microsoft.Extensions.Logging;

namespace GBCC.Core.Services;

/// <summary>Runbook execution engine: freeze corridor, request bank artifact, generate regulator pack, escalation.</summary>
public sealed class RunbookService : IDisposable
{
    private readonly ConcurrentDictionary<string, RunbookExecution> _executions = new();
    private readonly ConcurrentDictionary<string, SemaphoreSlim> _executionLocks = new();
    private readonly ILogger<RunbookService> _logger;

    public RunbookService(ILogger<RunbookService> logger) => _logger = logger;

    public RunbookExecution Execute(string runbookName, string triggeredBy, IReadOnlyList<string> stepNames)
    {
        var steps = stepNames.Select(s => new RunbookStep { StepName = s, Status = "Pending" }).ToList();
        var execution = new RunbookExecution
        {
            ExecutionId = Guid.NewGuid().ToString("N"),
            RunbookName = runbookName,
            TriggeredBy = triggeredBy,
            Steps = steps,
            Status = "Running"
        };
        _executions[execution.ExecutionId] = execution;
        _logger.LogInformation("Runbook {RunbookName} started by {TriggeredBy}, execution {ExecutionId}",
            runbookName, triggeredBy, execution.ExecutionId);
        return execution;
    }

    public RunbookExecution? CompleteStep(string executionId, string stepName, string output)
    {
        var sem = _executionLocks.GetOrAdd(executionId, _ => new SemaphoreSlim(1, 1));
        sem.Wait();
        try
        {
            if (!_executions.TryGetValue(executionId, out var execution)) return null;
            var updatedSteps = execution.Steps.Select(s =>
                s.StepName == stepName ? s with { Status = "Completed", Output = output, ExecutedAt = DateTimeOffset.UtcNow } : s
            ).ToList();
            var allDone = updatedSteps.All(s => s.Status == "Completed");
            var updated = execution with
            {
                Steps = updatedSteps,
                Status = allDone ? "Completed" : "Running",
                CompletedAt = allDone ? DateTimeOffset.UtcNow : null
            };
            _executions[executionId] = updated;
            return updated;
        }
        finally
        {
            sem.Release();
        }
    }

    public RunbookExecution? Get(string executionId) { _executions.TryGetValue(executionId, out var e); return e; }
    public IReadOnlyList<RunbookExecution> GetAll() => _executions.Values.ToList();

    public void Dispose()
    {
        foreach (var sem in _executionLocks.Values)
            sem.Dispose();
        _executionLocks.Clear();
    }
}
