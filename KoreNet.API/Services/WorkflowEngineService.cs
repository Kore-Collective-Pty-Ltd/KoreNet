using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Caching.Distributed;
using global::Common.Fabric.Messaging;
using global::Common.Fabric.Audit;
using KoreNet.API.Services.Ecosystem;
using Prometheus;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IWorkflowEngineService
    {
        Task<string> StartWorkflowAsync(WorkflowEngineDefinition workflow);
        Task<WorkflowEngineExecution> GetWorkflowStatusAsync(string workflowId);
        Task<bool> CancelWorkflowAsync(string workflowId);
        Task ExecuteWorkflowStepAsync(string workflowId, string stepId);
        Task<List<WorkflowEngineExecution>> GetActiveWorkflowsAsync();
        Task<bool> RecordApprovalDecisionAsync(string workflowId, bool approved, string actor, string reason = null);
    }

    public class WorkflowEngineService : IWorkflowEngineService
    {
        private static readonly Counter WorkflowsExecuted = Metrics
            .CreateCounter("korenet_workflows_executed_total",
                "Total workflows executed",
                new CounterConfiguration { LabelNames = new[] { "workflow_type", "status" } });

        private static readonly Histogram WorkflowStepDuration = Metrics
            .CreateHistogram("korenet_workflow_step_duration_seconds",
                "Workflow step execution duration",
                new HistogramConfiguration { LabelNames = new[] { "workflow_type", "step_name" } });

        private static readonly Counter WorkflowFailures = Metrics
            .CreateCounter("korenet_workflow_failures_total",
                "Total workflow failures",
                new CounterConfiguration { LabelNames = new[] { "workflow_type", "failure_reason" } });

        private readonly ILogger<WorkflowEngineService> _logger;
        private readonly IMessageBus _messageBus;
        private readonly IAuditTrail _auditTrail;
        private readonly INotificationOrchestrationService _notificationService;
        private readonly IDistributedCache _cache;
        private readonly IEcosystemWorkflowPhaseHandler? _ecosystemPhaseHandler;

        private static readonly DistributedCacheEntryOptions WorkflowTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(24) };
        private static readonly DistributedCacheEntryOptions ActiveSetTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(24) };
        private static string WorkflowKey(string id) => $"wf:exec:{id}";
        private const string ActiveWorkflowsSetKey = "wf:active";

        private async Task AddToActiveSetAsync(string workflowId)
        {
            var raw = await _cache.GetStringAsync(ActiveWorkflowsSetKey);
            var ids = raw != null ? JsonSerializer.Deserialize<HashSet<string>>(raw) ?? new() : new HashSet<string>();
            ids.Add(workflowId);
            await _cache.SetStringAsync(ActiveWorkflowsSetKey, JsonSerializer.Serialize(ids), ActiveSetTtl);
        }

        private async Task RemoveFromActiveSetAsync(string workflowId)
        {
            var raw = await _cache.GetStringAsync(ActiveWorkflowsSetKey);
            if (raw == null) return;
            var ids = JsonSerializer.Deserialize<HashSet<string>>(raw) ?? new();
            if (ids.Remove(workflowId))
                await _cache.SetStringAsync(ActiveWorkflowsSetKey, JsonSerializer.Serialize(ids), ActiveSetTtl);
        }

        public WorkflowEngineService(
            ILogger<WorkflowEngineService> logger,
            IMessageBus messageBus,
            IAuditTrail auditTrail,
            INotificationOrchestrationService notificationService,
            IDistributedCache cache,
            IEcosystemWorkflowPhaseHandler? ecosystemPhaseHandler = null)
        {
            _logger = logger;
            _messageBus = messageBus;
            _auditTrail = auditTrail;
            _notificationService = notificationService;
            _cache = cache;
            _ecosystemPhaseHandler = ecosystemPhaseHandler;
        }

        private async Task<WorkflowEngineExecution?> GetExecutionAsync(string workflowId)
        {
            var raw = await _cache.GetStringAsync(WorkflowKey(workflowId));
            return raw != null ? JsonSerializer.Deserialize<WorkflowEngineExecution>(raw) : null;
        }

        private async Task SaveExecutionAsync(WorkflowEngineExecution exec)
            => await _cache.SetStringAsync(WorkflowKey(exec.WorkflowId), JsonSerializer.Serialize(exec), WorkflowTtl);

        public async Task<string> StartWorkflowAsync(WorkflowEngineDefinition workflow)
        {
            var workflowId = $"WF-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Starting workflow: {WorkflowType}", workflow.WorkflowType);

                var execution = new WorkflowEngineExecution
                {
                    WorkflowId = workflowId,
                    WorkflowType = workflow.WorkflowType,
                    Definition = workflow,
                    Status = "RUNNING",
                    StartedAt = DateTime.UtcNow,
                    CurrentStep = workflow.Steps.FirstOrDefault()?.StepId,
                    CompletedSteps = new List<string>(),
                    Context = new Dictionary<string, object>()
                };

                await SaveExecutionAsync(execution);
                await AddToActiveSetAsync(workflowId);

                await _auditTrail.LogAsync("Workflow:Started", new
                {
                    workflowId,
                    workflowType = workflow.WorkflowType,
                    stepCount = workflow.Steps.Count,
                    timestamp = DateTime.UtcNow
                });

                await _messageBus.PublishAsync("korenet.workflow.started", new
                {
                    WorkflowId = workflowId,
                    WorkflowType = workflow.WorkflowType,
                    Timestamp = DateTime.UtcNow
                });

                _ = Task.Run(async () => await ExecuteWorkflowAsync(workflowId));

                return workflowId;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to start workflow: {WorkflowType}", workflow.WorkflowType);
                WorkflowFailures.WithLabels(workflow.WorkflowType, "startup_error").Inc();
                throw;
            }
        }

        public async Task<WorkflowEngineExecution> GetWorkflowStatusAsync(string workflowId)
        {
            return await GetExecutionAsync(workflowId);
        }

        public async Task<bool> CancelWorkflowAsync(string workflowId)
        {
            try
            {
                var execution = await GetExecutionAsync(workflowId);
                if (execution != null)
                {
                    execution.Status = "CANCELLED";
                    execution.CompletedAt = DateTime.UtcNow;
                    await SaveExecutionAsync(execution);
                    await RemoveFromActiveSetAsync(workflowId);

                    await _auditTrail.LogAsync("Workflow:Cancelled", new
                    {
                        workflowId,
                        workflowType = execution.WorkflowType,
                        completedSteps = execution.CompletedSteps.Count,
                        totalSteps = execution.Definition.Steps.Count
                    });

                    await _notificationService.NotifyWorkflowStatusAsync(workflowId, "CANCELLED");
                    return true;
                }
                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to cancel workflow {WorkflowId}", workflowId);
                return false;
            }
        }

        public async Task<bool> RecordApprovalDecisionAsync(string workflowId, bool approved, string actor, string reason = null)
        {
            if (string.IsNullOrWhiteSpace(actor))
                throw new ArgumentException("An approval decision requires an identified actor.", nameof(actor));

            var execution = await GetExecutionAsync(workflowId);
            if (execution == null)
                return false;

            // Only a workflow parked on a WAIT step may be decided; this is what stops
            // a caller from "approving" work that already ran.
            if (!string.Equals(execution.Status, "WAITING_APPROVAL", StringComparison.Ordinal))
                throw new InvalidOperationException(
                    $"Workflow {workflowId} is '{execution.Status}', not WAITING_APPROVAL.");

            var pendingStepId = execution.CurrentStep;

            if (!approved)
            {
                execution.Status = "REJECTED";
                execution.CompletedAt = DateTime.UtcNow;
                execution.ErrorMessage = reason ?? "Rejected by approver.";
                await SaveExecutionAsync(execution);
                await RemoveFromActiveSetAsync(workflowId);

                await _auditTrail.LogAsync("Workflow:ApprovalRejected", new
                {
                    workflowId,
                    workflowType = execution.WorkflowType,
                    stepId = pendingStepId,
                    actor,
                    reason = execution.ErrorMessage
                });

                await _notificationService.NotifyWorkflowStatusAsync(workflowId, "REJECTED");
                return true;
            }

            var pendingStep = execution.Definition.Steps.FirstOrDefault(s => s.StepId == pendingStepId);
            if (pendingStep == null)
                throw new InvalidOperationException($"Pending step {pendingStepId} not found in workflow {workflowId}.");

            execution.CompletedSteps.Add(pendingStepId);
            execution.CurrentStep = GetNextStep(execution, pendingStep);
            execution.Status = execution.CurrentStep == null ? "COMPLETED" : "RUNNING";
            if (execution.Status == "COMPLETED")
                execution.CompletedAt = DateTime.UtcNow;

            await SaveExecutionAsync(execution);
            if (execution.Status == "COMPLETED")
                await RemoveFromActiveSetAsync(workflowId);

            await _auditTrail.LogAsync("Workflow:ApprovalGranted", new
            {
                workflowId,
                workflowType = execution.WorkflowType,
                stepId = pendingStepId,
                nextStep = execution.CurrentStep,
                actor,
                reason
            });

            await _notificationService.NotifyWorkflowStatusAsync(workflowId, execution.Status);
            return true;
        }

        public async Task ExecuteWorkflowStepAsync(string workflowId, string stepId)
        {
            try
            {
                var execution = await GetExecutionAsync(workflowId);
                if (execution == null)
                    throw new InvalidOperationException($"Workflow {workflowId} not found");

                var step = execution.Definition.Steps.FirstOrDefault(s => s.StepId == stepId);
                if (step == null)
                    throw new InvalidOperationException($"Step {stepId} not found in workflow");

                _logger.LogInformation("Executing workflow step: {WorkflowId}/{StepId}", workflowId, stepId);

                using (WorkflowStepDuration.WithLabels(execution.WorkflowType, step.StepName).NewTimer())
                {
                    var paused = await DispatchStepAsync(workflowId, execution, step);
                    if (paused)
                    {
                        return;
                    }

                    execution.CompletedSteps.Add(stepId);
                    execution.CurrentStep = GetNextStep(execution, step);
                    await SaveExecutionAsync(execution);

                    await _auditTrail.LogAsync("Workflow:StepCompleted", new
                    {
                        workflowId,
                        stepId,
                        stepName = step.StepName,
                        completedSteps = execution.CompletedSteps.Count,
                        totalSteps = execution.Definition.Steps.Count
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Workflow step execution failed: {WorkflowId}/{StepId}", workflowId, stepId);
                var exec = await GetExecutionAsync(workflowId);
                if (exec != null)
                    WorkflowFailures.WithLabels(exec.WorkflowType, "step_execution_error").Inc();
                throw;
            }
        }

        public async Task<List<WorkflowEngineExecution>> GetActiveWorkflowsAsync()
        {
            var raw = await _cache.GetStringAsync(ActiveWorkflowsSetKey);
            if (raw == null) return new List<WorkflowEngineExecution>();

            var ids = JsonSerializer.Deserialize<HashSet<string>>(raw) ?? new();
            var tasks = ids.Select(GetExecutionAsync);
            var results = await Task.WhenAll(tasks);

            // Filter to genuinely running workflows; purge stale IDs from the set
            var active = results.Where(e => e != null && e.Status == "RUNNING").ToList();
            var staleIds = ids.Except(active.Select(e => e.WorkflowId)).ToHashSet();
            if (staleIds.Count > 0)
            {
                var cleaned = ids.Except(staleIds).ToHashSet();
                await _cache.SetStringAsync(ActiveWorkflowsSetKey, JsonSerializer.Serialize(cleaned), ActiveSetTtl);
            }

            return active;
        }

        private async Task ExecuteWorkflowAsync(string workflowId)
        {
            try
            {
                var execution = await GetExecutionAsync(workflowId);
                if (execution == null) return;

                while (execution.Status == "RUNNING" && execution.CurrentStep != null)
                {
                    await ExecuteWorkflowStepAsync(workflowId, execution.CurrentStep);
                    execution = await GetExecutionAsync(workflowId);
                    if (execution == null) return;

                    if (execution.CurrentStep == null)
                    {
                        execution.Status = "COMPLETED";
                        execution.CompletedAt = DateTime.UtcNow;
                        await SaveExecutionAsync(execution);
                        await RemoveFromActiveSetAsync(workflowId);

                        WorkflowsExecuted.WithLabels(execution.WorkflowType, "success").Inc();

                        await _auditTrail.LogAsync("Workflow:Completed", new
                        {
                            workflowId,
                            workflowType = execution.WorkflowType,
                            duration = (execution.CompletedAt - execution.StartedAt)?.TotalMinutes,
                            stepsCompleted = execution.CompletedSteps.Count
                        });

                        await _notificationService.NotifyWorkflowStatusAsync(workflowId, "COMPLETED");
                        break;
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Workflow execution failed: {WorkflowId}", workflowId);

                var execution = await GetExecutionAsync(workflowId);
                if (execution != null)
                {
                    execution.Status = "FAILED";
                    execution.CompletedAt = DateTime.UtcNow;
                    execution.ErrorMessage = ex.Message;
                    await SaveExecutionAsync(execution);

                    WorkflowsExecuted.WithLabels(execution.WorkflowType, "failed").Inc();
                    await _notificationService.NotifyWorkflowStatusAsync(workflowId, "FAILED");
                }
            }
        }

        /// <summary>
        /// Dispatches a workflow step to the appropriate execution path based on its <see cref="WorkflowStepDefinition.StepType"/>.
        ///
        /// <list type="bullet">
        /// <item><term>NOTIFY</term><description>Sends a notification via the notification service.</description></item>
        /// <item><term>PUBLISH_EVENT</term><description>Publishes a domain event on the message bus.</description></item>
        /// <item><term>AUDIT</term><description>Writes an audit-trail entry.</description></item>
        /// <item><term>WAIT</term><description>Waits for an external signal via the message bus (fire-and-check pattern).</description></item>
        /// <item><term>(other)</term><description>Publishes a generic step-dispatch event for external handlers.</description></item>
        /// </list>
        /// </summary>
        private async Task<bool> DispatchStepAsync(
            string workflowId,
            WorkflowEngineExecution execution,
            WorkflowStepDefinition step)
        {
            var stepContext = new
            {
                workflowId,
                workflowType = execution.WorkflowType,
                stepId       = step.StepId,
                stepName     = step.StepName,
                stepType     = step.StepType,
                parameters   = step.Parameters ?? new System.Collections.Generic.Dictionary<string, object>(),
                context      = execution.Context,
                timestamp    = DateTime.UtcNow,
            };

            switch ((step.StepType ?? string.Empty).ToUpperInvariant())
            {
                case "NOTIFY":
                {
                    var statusMsg = step.Parameters?.TryGetValue("status", out var s) == true
                        ? s?.ToString() ?? "STEP_EXECUTING"
                        : "STEP_EXECUTING";
                    await _notificationService.NotifyWorkflowStatusAsync(workflowId, statusMsg);
                    break;
                }

                case "AUDIT":
                {
                    await _auditTrail.LogAsync($"Workflow:Step:{step.StepName}", stepContext);
                    break;
                }

                case "ECOSYSTEM_PHASE":
                {
                    if (_ecosystemPhaseHandler == null)
                    {
                        await _auditTrail.LogAsync("Workflow:Step:EcosystemPhaseSkipped", stepContext);
                        break;
                    }

                    var phase = step.Parameters?.TryGetValue("phase", out var ph) == true
                        ? ph?.ToString() ?? step.StepName
                        : step.StepName;
                    var ecosystemId = step.Parameters?.TryGetValue("ecosystemId", out var eid) == true
                        ? eid?.ToString() ?? "sovereign-ecosystem"
                        : "sovereign-ecosystem";
                    var correlationId = step.Parameters?.TryGetValue("correlationId", out var cid) == true
                        ? cid?.ToString() ?? workflowId
                        : workflowId;

                    var phaseResult = await _ecosystemPhaseHandler.ExecutePhaseAsync(
                        phase ?? step.StepName,
                        ecosystemId,
                        correlationId);

                    execution.Context ??= new Dictionary<string, object>();
                    execution.Context[$"phase:{phase}"] = phaseResult;

                    if (!phaseResult.Success && step.ContinueOnError != true)
                        throw new InvalidOperationException(
                            $"Ecosystem phase {phase} failed: {phaseResult.Error ?? "unknown"}");

                    await _auditTrail.LogAsync($"Workflow:Step:EcosystemPhase:{phase}", new
                    {
                        stepContext,
                        phaseResult.Success,
                        phaseResult.Error,
                    });
                    break;
                }

                case "PUBLISH_EVENT":
                {
                    var topic = step.Parameters?.TryGetValue("topic", out var t) == true
                        ? t?.ToString() ?? $"korenet.workflow.{execution.WorkflowType.ToLowerInvariant()}"
                        : $"korenet.workflow.{execution.WorkflowType.ToLowerInvariant()}";
                    await _messageBus.PublishAsync(topic, stepContext);
                    break;
                }

                case "WAIT":
                {
                    // A WAIT step must hold the workflow until an explicit decision arrives;
                    // advancing here would let an unapproved operation continue.
                    await _messageBus.PublishAsync("korenet.workflow.step.waiting", stepContext);
                    await _auditTrail.LogAsync("Workflow:Step:Waiting", stepContext);
                    execution.Status = "WAITING_APPROVAL";
                    await SaveExecutionAsync(execution);
                    return true;
                }

                default:
                {
                    // Generic dispatch: publish to the step-type-specific topic.
                    // External micro-services subscribed to this topic carry out the work.
                    var dispatchTopic = $"korenet.workflow.step.{(step.StepType ?? "generic").ToLowerInvariant()}";
                    await _messageBus.PublishAsync(dispatchTopic, stepContext);
                    // Audit every dispatched step for observability.
                    await _auditTrail.LogAsync("Workflow:Step:Dispatched", stepContext);
                    break;
                }
            }

            return false;
        }

        private string GetNextStep(WorkflowEngineExecution execution, WorkflowStepDefinition currentStep)
        {
            var currentIndex = execution.Definition.Steps.FindIndex(s => s.StepId == currentStep.StepId);

            if (currentIndex < 0 || currentIndex >= execution.Definition.Steps.Count - 1)
            {
                return null;
            }

            return execution.Definition.Steps[currentIndex + 1].StepId;
        }
    }

    public class WorkflowEngineDefinition
    {
        public string WorkflowType { get; set; }
        public string Name { get; set; }
        public List<WorkflowStepDefinition> Steps { get; set; }
        public Dictionary<string, object> Configuration { get; set; }
        public Dictionary<string, object> Parameters { get; set; }
    }

    public class WorkflowStepDefinition
    {
        public string StepId { get; set; }
        public string StepName { get; set; }
        public string StepType { get; set; }
        public int EstimatedDurationSeconds { get; set; }
        public Dictionary<string, object> Parameters { get; set; }
        public List<string> Dependencies { get; set; }
        public bool ContinueOnError { get; set; }
    }

    public class WorkflowEngineExecution
    {
        public string WorkflowId { get; set; }
        public string WorkflowType { get; set; }
        public WorkflowEngineDefinition Definition { get; set; }
        public string Status { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string CurrentStep { get; set; }
        public List<string> CompletedSteps { get; set; }
        public Dictionary<string, object> Context { get; set; }
        public string ErrorMessage { get; set; }
    }
}
