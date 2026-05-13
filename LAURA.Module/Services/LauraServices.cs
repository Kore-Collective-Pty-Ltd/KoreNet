using LAURA.Module.Models;
using System.Collections.Concurrent;

namespace LAURA.Module.Services;

public interface IWorkflowEngineService
{
    Task<WorkflowDefinition> RegisterWorkflowAsync(WorkflowDefinition definition, CancellationToken ct);
    Task<WorkflowExecutionResult> ExecuteAsync(WorkflowExecutionRequest request, CancellationToken ct);
    Task<WorkflowExecutionResult?> GetExecutionAsync(string executionId, CancellationToken ct);
    Task<IReadOnlyList<WorkflowDefinition>> GetWorkflowsAsync(CancellationToken ct);
}

public interface IAutomationService
{
    Task<AutomationRule> RegisterRuleAsync(AutomationRule rule, CancellationToken ct);
    Task TriggerRulesForEventAsync(string eventType, IDictionary<string, string> eventData, CancellationToken ct);
    Task<IReadOnlyList<AutomationRule>> GetActiveRulesAsync(CancellationToken ct);
}

public interface IInterfaceAdapterService
{
    Task<string> InvokeServiceAsync(string targetService, string endpoint, IDictionary<string, string> parameters, CancellationToken ct);
}

public interface INotificationService
{
    Task<NotificationEvent> DispatchAsync(NotificationEvent notification, CancellationToken ct);
    Task<IReadOnlyList<NotificationEvent>> GetRecentAsync(string recipientId, CancellationToken ct);
}

public sealed class WorkflowEngineService : IWorkflowEngineService
{
    private readonly ILogger<WorkflowEngineService> _logger;
    private readonly ConcurrentDictionary<string, WorkflowDefinition> _workflows = new();
    private readonly ConcurrentDictionary<string, WorkflowExecutionResult> _executions = new();

    public WorkflowEngineService(ILogger<WorkflowEngineService> logger) => _logger = logger;

    public Task<WorkflowDefinition> RegisterWorkflowAsync(WorkflowDefinition definition, CancellationToken ct)
    {
        _workflows[definition.WorkflowId] = definition;
        _logger.LogInformation("{\"event\":\"laura.workflow.registered\",\"workflowId\":\"{WorkflowId}\",\"steps\":{Steps},\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            definition.WorkflowId, definition.Steps.Count, DateTimeOffset.UtcNow);
        return Task.FromResult(definition);
    }

    public async Task<WorkflowExecutionResult> ExecuteAsync(WorkflowExecutionRequest request, CancellationToken ct)
    {
        var correlationId = Guid.NewGuid().ToString("N");

        if (!_workflows.TryGetValue(request.WorkflowId, out var workflow))
            throw new KeyNotFoundException($"LAURA-WF-001: Workflow '{request.WorkflowId}' not found.");

        var stepResults = new List<StepResult>();
        var status = "RUNNING";
        string? errorMsg = null;

        _logger.LogInformation("{\"event\":\"laura.workflow.started\",\"correlationId\":\"{CorrelationId}\",\"executionId\":\"{ExecutionId}\",\"workflowId\":\"{WorkflowId}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            correlationId, request.ExecutionId, request.WorkflowId, DateTimeOffset.UtcNow);

        foreach (var step in workflow.Steps.OrderBy(s => s.StepOrder))
        {
            try
            {
                // Simulate step execution — in production this calls the target service
                var stepResult = new StepResult
                {
                    StepId = step.StepId,
                    StepOrder = step.StepOrder,
                    Status = "COMPLETED",
                    Output = $"Step {step.StepId} completed via {step.ActionType}",
                    ExecutedAt = DateTimeOffset.UtcNow
                };
                stepResults.Add(stepResult);
            }
            catch (Exception ex) when (step.ContinueOnError)
            {
                stepResults.Add(new StepResult { StepId = step.StepId, StepOrder = step.StepOrder, Status = "FAILED", Error = ex.Message, ExecutedAt = DateTimeOffset.UtcNow });
                _logger.LogWarning(ex, "Step {StepId} failed but ContinueOnError=true", step.StepId);
            }
            catch (Exception ex)
            {
                status = "FAILED";
                errorMsg = ex.Message;
                _logger.LogError(ex, "Step {StepId} failed and workflow aborted", step.StepId);
                break;
            }
        }

        if (status == "RUNNING") status = "COMPLETED";

        var result = new WorkflowExecutionResult
        {
            ExecutionId = request.ExecutionId,
            WorkflowId = request.WorkflowId,
            Status = status,
            StepResults = stepResults,
            ErrorMessage = errorMsg,
            CorrelationId = correlationId,
            StartedAt = DateTimeOffset.UtcNow.AddMilliseconds(-stepResults.Count * 5),
            CompletedAt = DateTimeOffset.UtcNow
        };

        _executions[request.ExecutionId] = result;
        return result;
    }

    public Task<WorkflowExecutionResult?> GetExecutionAsync(string executionId, CancellationToken ct) =>
        Task.FromResult(_executions.TryGetValue(executionId, out var r) ? r : null);

    public Task<IReadOnlyList<WorkflowDefinition>> GetWorkflowsAsync(CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<WorkflowDefinition>>(_workflows.Values.ToList());
}

public sealed class AutomationService : IAutomationService
{
    private readonly ILogger<AutomationService> _logger;
    private readonly IWorkflowEngineService _engine;
    private readonly ConcurrentBag<AutomationRule> _rules = new();

    public AutomationService(ILogger<AutomationService> logger, IWorkflowEngineService engine)
    {
        _logger = logger;
        _engine = engine;
    }

    public Task<AutomationRule> RegisterRuleAsync(AutomationRule rule, CancellationToken ct)
    {
        _rules.Add(rule);
        _logger.LogInformation("{\"event\":\"laura.automation.rule.registered\",\"ruleId\":\"{RuleId}\",\"eventType\":\"{EventType}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            rule.RuleId, rule.EventType, DateTimeOffset.UtcNow);
        return Task.FromResult(rule);
    }

    public async Task TriggerRulesForEventAsync(string eventType, IDictionary<string, string> eventData, CancellationToken ct)
    {
        var matching = _rules.Where(r => r.IsActive && r.EventType.Equals(eventType, StringComparison.OrdinalIgnoreCase));
        foreach (var rule in matching)
        {
            var req = new WorkflowExecutionRequest
            {
                ExecutionId = $"AUTO-{Guid.NewGuid():N8}",
                WorkflowId = rule.WorkflowId,
                InitiatorId = "LAURA-AUTOMATION",
                InputData = new Dictionary<string, string>(eventData)
            };
            try { await _engine.ExecuteAsync(req, ct); }
            catch (Exception ex) { _logger.LogError(ex, "Automation rule {RuleId} execution failed", rule.RuleId); throw; }
        }
    }

    public Task<IReadOnlyList<AutomationRule>> GetActiveRulesAsync(CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<AutomationRule>>(_rules.Where(r => r.IsActive).ToList());
}

public sealed class InterfaceAdapterService : IInterfaceAdapterService
{
    private readonly ILogger<InterfaceAdapterService> _logger;

    public InterfaceAdapterService(ILogger<InterfaceAdapterService> logger) => _logger = logger;

    public Task<string> InvokeServiceAsync(string targetService, string endpoint, IDictionary<string, string> parameters, CancellationToken ct)
    {
        _logger.LogInformation("{\"event\":\"laura.interface.invoke\",\"targetService\":\"{Service}\",\"endpoint\":\"{Endpoint}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            targetService, endpoint, DateTimeOffset.UtcNow);
        // HTTP call to target service — implemented via HttpClientFactory in production
        return Task.FromResult($"ADAPTER_INVOKED:{targetService}:{endpoint}");
    }
}

public sealed class NotificationService : INotificationService
{
    private readonly ILogger<NotificationService> _logger;
    private readonly ConcurrentBag<NotificationEvent> _log = new();

    public NotificationService(ILogger<NotificationService> logger) => _logger = logger;

    public Task<NotificationEvent> DispatchAsync(NotificationEvent notification, CancellationToken ct)
    {
        var stamped = notification with { CorrelationId = Guid.NewGuid().ToString("N"), DispatchedAt = DateTimeOffset.UtcNow };
        _log.Add(stamped);

        _logger.LogInformation("{\"event\":\"laura.notification.dispatched\",\"correlationId\":\"{CorrelationId}\",\"recipient\":\"{Recipient}\",\"channel\":\"{Channel}\",\"subject\":\"{Subject}\",\"priority\":\"{Priority}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            stamped.CorrelationId, stamped.RecipientId, stamped.Channel, stamped.Subject, stamped.Priority, DateTimeOffset.UtcNow);

        return Task.FromResult(stamped);
    }

    public Task<IReadOnlyList<NotificationEvent>> GetRecentAsync(string recipientId, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<NotificationEvent>>(
            _log.Where(n => n.RecipientId == recipientId).OrderByDescending(n => n.DispatchedAt).Take(50).ToList());
}
