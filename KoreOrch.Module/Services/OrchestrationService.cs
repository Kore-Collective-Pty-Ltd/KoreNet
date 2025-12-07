using Microsoft.Extensions.Logging;
using System.Collections.Concurrent;

namespace KoreOrch.Module.Services;

public class OrchestrationService : IOrchestrationService
{
    private readonly ILogger<OrchestrationService> _logger;
    private readonly ConcurrentDictionary<string, WorkflowInstance> _workflows = new();
    private readonly ConcurrentDictionary<string, WorkflowDefinition> _definitions = new();
    private readonly ConcurrentDictionary<string, ScheduledWorkflow> _schedules = new();

    public OrchestrationService(ILogger<OrchestrationService> logger)
    {
        _logger = logger;
        InitializeDefaultDefinitions();
    }

    public Task<WorkflowInstance> StartWorkflowAsync(WorkflowStartRequest request)
    {
        _logger.LogInformation("Starting workflow {WorkflowType} for {InitiatorId}", request.WorkflowType, request.InitiatorId);
        
        var workflowId = $"WF-{Guid.NewGuid():N}".Substring(0, 16);
        var steps = GetStepsForWorkflowType(request.WorkflowType);

        var instance = new WorkflowInstance(
            workflowId,
            request.WorkflowType,
            "Running",
            DateTime.UtcNow,
            null,
            request.InitiatorId,
            steps.First().StepId,
            steps,
            request.Parameters,
            null
        );

        _workflows[workflowId] = instance;
        return Task.FromResult(instance);
    }

    public Task<WorkflowInstance> GetWorkflowStatusAsync(string workflowId)
    {
        _logger.LogInformation("Getting status for workflow {WorkflowId}", workflowId);
        
        if (_workflows.TryGetValue(workflowId, out var instance))
            return Task.FromResult(instance);
        
        throw new KeyNotFoundException($"Workflow {workflowId} not found");
    }

    public Task<bool> CancelWorkflowAsync(string workflowId, string reason)
    {
        _logger.LogInformation("Cancelling workflow {WorkflowId}: {Reason}", workflowId, reason);
        
        if (_workflows.TryGetValue(workflowId, out var instance))
        {
            _workflows[workflowId] = instance with { Status = "Cancelled", ErrorMessage = reason };
            return Task.FromResult(true);
        }

        return Task.FromResult(false);
    }

    public Task<bool> RetryWorkflowStepAsync(string workflowId, string stepId)
    {
        _logger.LogInformation("Retrying step {StepId} in workflow {WorkflowId}", stepId, workflowId);
        
        if (_workflows.TryGetValue(workflowId, out var instance))
        {
            var steps = instance.Steps.ToList();
            var stepIndex = steps.FindIndex(s => s.StepId == stepId);
            if (stepIndex >= 0)
            {
                steps[stepIndex] = steps[stepIndex] with { Status = "Pending", ErrorMessage = null };
                _workflows[workflowId] = instance with { Steps = steps, Status = "Running" };
                return Task.FromResult(true);
            }
        }

        return Task.FromResult(false);
    }

    public Task<IEnumerable<WorkflowDefinition>> GetWorkflowDefinitionsAsync()
    {
        _logger.LogInformation("Getting workflow definitions");
        return Task.FromResult<IEnumerable<WorkflowDefinition>>(_definitions.Values);
    }

    public Task<bool> CreateWorkflowDefinitionAsync(WorkflowDefinition definition)
    {
        _logger.LogInformation("Creating workflow definition {DefinitionId}", definition.DefinitionId);
        _definitions[definition.DefinitionId] = definition;
        return Task.FromResult(true);
    }

    public Task<bool> UpdateWorkflowDefinitionAsync(WorkflowDefinition definition)
    {
        _logger.LogInformation("Updating workflow definition {DefinitionId}", definition.DefinitionId);
        _definitions[definition.DefinitionId] = definition;
        return Task.FromResult(true);
    }

    public Task<IEnumerable<WorkflowInstance>> GetActiveWorkflowsAsync()
    {
        _logger.LogInformation("Getting active workflows");
        return Task.FromResult<IEnumerable<WorkflowInstance>>(
            _workflows.Values.Where(w => w.Status == "Running" || w.Status == "Paused")
        );
    }

    public Task<WorkflowHistory> GetWorkflowHistoryAsync(string workflowId)
    {
        _logger.LogInformation("Getting history for workflow {WorkflowId}", workflowId);
        
        var entries = new List<WorkflowHistoryEntry>
        {
            new(DateTime.UtcNow.AddMinutes(-10), "Started", "init", "Workflow started", null),
            new(DateTime.UtcNow.AddMinutes(-8), "StepCompleted", "step-1", "Validation completed", null),
            new(DateTime.UtcNow.AddMinutes(-5), "StepCompleted", "step-2", "Processing completed", null)
        };

        return Task.FromResult(new WorkflowHistory(workflowId, entries));
    }

    public Task<bool> PauseWorkflowAsync(string workflowId)
    {
        _logger.LogInformation("Pausing workflow {WorkflowId}", workflowId);
        
        if (_workflows.TryGetValue(workflowId, out var instance))
        {
            _workflows[workflowId] = instance with { Status = "Paused" };
            return Task.FromResult(true);
        }

        return Task.FromResult(false);
    }

    public Task<bool> ResumeWorkflowAsync(string workflowId)
    {
        _logger.LogInformation("Resuming workflow {WorkflowId}", workflowId);
        
        if (_workflows.TryGetValue(workflowId, out var instance))
        {
            _workflows[workflowId] = instance with { Status = "Running" };
            return Task.FromResult(true);
        }

        return Task.FromResult(false);
    }

    public Task<OrchestrationMetrics> GetOrchestrationMetricsAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting orchestration metrics from {From} to {To}", from, to);
        
        var periodWorkflows = _workflows.Values
            .Where(w => w.StartedAt >= from && w.StartedAt <= to)
            .ToList();

        return Task.FromResult(new OrchestrationMetrics(
            from, to,
            periodWorkflows.Count,
            periodWorkflows.Count(w => w.Status == "Completed"),
            periodWorkflows.Count(w => w.Status == "Failed"),
            periodWorkflows.Count(w => w.Status == "Running"),
            periodWorkflows.Where(w => w.CompletedAt.HasValue)
                .Select(w => (w.CompletedAt!.Value - w.StartedAt).TotalSeconds)
                .DefaultIfEmpty(0)
                .Average(),
            periodWorkflows.GroupBy(w => w.WorkflowType).ToDictionary(g => g.Key, g => g.Count()),
            periodWorkflows.GroupBy(w => w.WorkflowType)
                .ToDictionary(g => g.Key, g => g.Where(w => w.CompletedAt.HasValue)
                    .Select(w => (w.CompletedAt!.Value - w.StartedAt).TotalSeconds)
                    .DefaultIfEmpty(0)
                    .Average())
        ));
    }

    public Task<IEnumerable<ScheduledWorkflow>> GetScheduledWorkflowsAsync()
    {
        _logger.LogInformation("Getting scheduled workflows");
        return Task.FromResult<IEnumerable<ScheduledWorkflow>>(_schedules.Values);
    }

    public Task<bool> ScheduleWorkflowAsync(ScheduledWorkflowRequest request)
    {
        _logger.LogInformation("Scheduling workflow {WorkflowType} with cron {CronExpression}", request.WorkflowType, request.CronExpression);
        
        var scheduleId = $"SCH-{Guid.NewGuid():N}".Substring(0, 16);
        var schedule = new ScheduledWorkflow(
            scheduleId,
            request.WorkflowType,
            request.CronExpression,
            DateTime.UtcNow.AddHours(1),
            null,
            request.IsEnabled,
            request.Parameters
        );

        _schedules[scheduleId] = schedule;
        return Task.FromResult(true);
    }

    public Task<bool> CancelScheduledWorkflowAsync(string scheduleId)
    {
        _logger.LogInformation("Cancelling scheduled workflow {ScheduleId}", scheduleId);
        return Task.FromResult(_schedules.TryRemove(scheduleId, out _));
    }

    private void InitializeDefaultDefinitions()
    {
        var definitions = new[]
        {
            new WorkflowDefinition("WF-PAYMENT", "Payment Processing", "End-to-end payment workflow", "1.0.0",
                new[] {
                    new StepDefinition("validate", "Validation", "Validation", new Dictionary<string, object>(), Array.Empty<string>(), 30, 3),
                    new StepDefinition("compliance", "Compliance Check", "Compliance", new Dictionary<string, object>(), new[] { "validate" }, 60, 2),
                    new StepDefinition("process", "Process Payment", "Payment", new Dictionary<string, object>(), new[] { "compliance" }, 120, 3),
                    new StepDefinition("notify", "Notification", "Notification", new Dictionary<string, object>(), new[] { "process" }, 30, 3)
                },
                new Dictionary<string, string> { ["amount"] = "decimal", ["currency"] = "string" }, true),
            new WorkflowDefinition("WF-SETTLEMENT", "Settlement Processing", "Settlement workflow", "1.0.0",
                new[] {
                    new StepDefinition("reconcile", "Reconciliation", "Reconciliation", new Dictionary<string, object>(), Array.Empty<string>(), 60, 3),
                    new StepDefinition("settle", "Settlement", "Settlement", new Dictionary<string, object>(), new[] { "reconcile" }, 120, 2),
                    new StepDefinition("anchor", "Blockchain Anchor", "Blockchain", new Dictionary<string, object>(), new[] { "settle" }, 60, 3)
                },
                new Dictionary<string, string> { ["batchId"] = "string" }, true),
            new WorkflowDefinition("WF-KYC", "KYC Verification", "Customer verification workflow", "1.0.0",
                new[] {
                    new StepDefinition("collect", "Document Collection", "Collection", new Dictionary<string, object>(), Array.Empty<string>(), 300, 1),
                    new StepDefinition("verify", "Document Verification", "Verification", new Dictionary<string, object>(), new[] { "collect" }, 120, 2),
                    new StepDefinition("screen", "Sanctions Screening", "Screening", new Dictionary<string, object>(), new[] { "verify" }, 60, 3),
                    new StepDefinition("approve", "Approval", "Approval", new Dictionary<string, object>(), new[] { "screen" }, 30, 1)
                },
                new Dictionary<string, string> { ["customerId"] = "string" }, true)
        };

        foreach (var def in definitions)
            _definitions[def.DefinitionId] = def;
    }

    private IEnumerable<WorkflowStep> GetStepsForWorkflowType(string workflowType)
    {
        if (_definitions.TryGetValue($"WF-{workflowType.ToUpperInvariant()}", out var definition))
        {
            return definition.Steps.Select(s => new WorkflowStep(
                s.StepId, s.Name, "Pending", null, null, null, null
            ));
        }

        return new[]
        {
            new WorkflowStep("init", "Initialize", "Pending", null, null, null, null),
            new WorkflowStep("process", "Process", "Pending", null, null, null, null),
            new WorkflowStep("complete", "Complete", "Pending", null, null, null, null)
        };
    }
}
