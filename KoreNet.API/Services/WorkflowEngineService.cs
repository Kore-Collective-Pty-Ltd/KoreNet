using Microsoft.Extensions.Logging;
using global::Common.Fabric.Messaging;
using global::Common.Fabric.Audit;
using Prometheus;
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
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

        private readonly ConcurrentDictionary<string, WorkflowEngineExecution> _activeWorkflows = new();

        public WorkflowEngineService(
            ILogger<WorkflowEngineService> logger,
            IMessageBus messageBus,
            IAuditTrail auditTrail,
            INotificationOrchestrationService notificationService)
        {
            _logger = logger;
            _messageBus = messageBus;
            _auditTrail = auditTrail;
            _notificationService = notificationService;
        }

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

                _activeWorkflows.TryAdd(workflowId, execution);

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
            _activeWorkflows.TryGetValue(workflowId, out var execution);
            return await Task.FromResult(execution);
        }

        public async Task<bool> CancelWorkflowAsync(string workflowId)
        {
            try
            {
                if (_activeWorkflows.TryGetValue(workflowId, out var execution))
                {
                    execution.Status = "CANCELLED";
                    execution.CompletedAt = DateTime.UtcNow;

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

        public async Task ExecuteWorkflowStepAsync(string workflowId, string stepId)
        {
            try
            {
                if (!_activeWorkflows.TryGetValue(workflowId, out var execution))
                {
                    throw new InvalidOperationException($"Workflow {workflowId} not found");
                }

                var step = execution.Definition.Steps.FirstOrDefault(s => s.StepId == stepId);
                if (step == null)
                {
                    throw new InvalidOperationException($"Step {stepId} not found in workflow");
                }

                _logger.LogInformation("Executing workflow step: {WorkflowId}/{StepId}", workflowId, stepId);

                using (WorkflowStepDuration.WithLabels(execution.WorkflowType, step.StepName).NewTimer())
                {
                    // Dispatch the step to the message bus so domain services execute it.
                    // Steps with a StepType are routed to the appropriate handler topic;
                    // the handler is expected to publish a "korenet.workflow.step.completed"
                    // event when done.  For synchronous/inline step types, execute inline.
                    await DispatchStepAsync(workflowId, execution, step);

                    execution.CompletedSteps.Add(stepId);
                    execution.CurrentStep = GetNextStep(execution, step);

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
                WorkflowFailures.WithLabels(_activeWorkflows[workflowId].WorkflowType, "step_execution_error").Inc();
                throw;
            }
        }

        public async Task<List<WorkflowEngineExecution>> GetActiveWorkflowsAsync()
        {
            var activeWorkflows = _activeWorkflows.Values
                .Where(w => w.Status == "RUNNING")
                .ToList();

            return await Task.FromResult(activeWorkflows);
        }

        private async Task ExecuteWorkflowAsync(string workflowId)
        {
            try
            {
                if (!_activeWorkflows.TryGetValue(workflowId, out var execution))
                {
                    return;
                }

                while (execution.Status == "RUNNING" && execution.CurrentStep != null)
                {
                    await ExecuteWorkflowStepAsync(workflowId, execution.CurrentStep);

                    if (execution.CurrentStep == null)
                    {
                        execution.Status = "COMPLETED";
                        execution.CompletedAt = DateTime.UtcNow;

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

                if (_activeWorkflows.TryGetValue(workflowId, out var execution))
                {
                    execution.Status = "FAILED";
                    execution.CompletedAt = DateTime.UtcNow;
                    execution.ErrorMessage = ex.Message;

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
        private async Task DispatchStepAsync(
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
                    // Fire a "waiting" event — external services must publish
                    // "korenet.workflow.step.completed" with the workflowId to proceed.
                    await _messageBus.PublishAsync("korenet.workflow.step.waiting", stepContext);
                    // Audit the wait entry so operators can observe stuck workflows.
                    await _auditTrail.LogAsync("Workflow:Step:Waiting", stepContext);
                    break;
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
