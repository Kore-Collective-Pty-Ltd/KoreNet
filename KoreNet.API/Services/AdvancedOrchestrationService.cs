using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;
using KoreNet.API.Orchestration.Adapters;

namespace KoreNet.API.Services
{
    public interface IAdvancedOrchestrationService
    {
        Task<AdvancedOrchestrationResult> ExecuteComplexWorkflowAsync(AdvancedWorkflowDefinition workflow);
        Task<bool> ValidateWorkflowAsync(AdvancedWorkflowDefinition workflow);
        Task<AdvancedWorkflowStatus> GetWorkflowStatusAsync(string workflowId);
        Task<List<AdvancedWorkflowExecution>> GetWorkflowHistoryAsync(string workflowId, int limit = 100);
    }

    public class AdvancedOrchestrationService : IAdvancedOrchestrationService
    {
        private readonly ILogger<AdvancedOrchestrationService> _logger;
        private readonly IValidationMonitoringService _validationService;
        private readonly ICrossModuleIntegrationService _crossModuleService;
        private readonly IMLDataIntegrationAdapter _mlAdapter;
        private readonly INvidiaFoundryAdapter _nvidiaAdapter;
        private readonly IDistributedCache _cache;

        private static readonly DistributedCacheEntryOptions ExecTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(24) };
        private static string ExecKey(string id) => $"adv:exec:{id}";
        private static string WorkflowIndexKey(string workflowId) => $"adv:idx:wf:{workflowId}";

        private async Task<AdvancedWorkflowExecution> GetExecAsync(string id)
        {
            var raw = await _cache.GetStringAsync(ExecKey(id));
            return raw != null ? System.Text.Json.JsonSerializer.Deserialize<AdvancedWorkflowExecution>(raw) : null;
        }

        private async Task SaveExecAsync(AdvancedWorkflowExecution e)
            => await _cache.SetStringAsync(ExecKey(e.ExecutionId), System.Text.Json.JsonSerializer.Serialize(e), ExecTtl);

        private async Task IndexExecutionAsync(string workflowId, string executionId)
        {
            var raw = await _cache.GetStringAsync(WorkflowIndexKey(workflowId));
            var ids = raw != null ? System.Text.Json.JsonSerializer.Deserialize<List<string>>(raw) ?? new() : new List<string>();
            ids.Add(executionId);
            await _cache.SetStringAsync(WorkflowIndexKey(workflowId), System.Text.Json.JsonSerializer.Serialize(ids), ExecTtl);
        }

        public AdvancedOrchestrationService(
            ILogger<AdvancedOrchestrationService> logger,
            IValidationMonitoringService validationService,
            ICrossModuleIntegrationService crossModuleService,
            IMLDataIntegrationAdapter mlAdapter,
            INvidiaFoundryAdapter nvidiaAdapter,
            IDistributedCache cache)
        {
            _logger = logger;
            _validationService = validationService;
            _crossModuleService = crossModuleService;
            _mlAdapter = mlAdapter;
            _nvidiaAdapter = nvidiaAdapter;
            _cache = cache;
        }

        public async Task<AdvancedOrchestrationResult> ExecuteComplexWorkflowAsync(AdvancedWorkflowDefinition workflow)
        {
            var executionId = $"EXEC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation($"Starting workflow execution: {executionId}");

            var execution = new AdvancedWorkflowExecution
            {
                ExecutionId = executionId,
                WorkflowId = workflow.WorkflowId,
                StartTime = DateTime.UtcNow,
                Status = "running",
                Steps = new List<StepExecution>()
            };

            await SaveExecAsync(execution);
            await IndexExecutionAsync(workflow.WorkflowId, executionId);

            try
            {
                var isValid = await ValidateWorkflowAsync(workflow);
                if (!isValid)
                {
                    execution.Status = "failed";
                    execution.Error = "Workflow validation failed";
                    await SaveExecAsync(execution);
                    return new AdvancedOrchestrationResult { Success = false, ExecutionId = executionId, Error = "Validation failed" };
                }

                foreach (var step in workflow.Steps)
                {
                    var stepExecution = await ExecuteWorkflowStepAsync(step, execution);
                    execution.Steps.Add(stepExecution);

                    if (!stepExecution.Success && !step.ContinueOnError)
                    {
                        execution.Status = "failed";
                        execution.Error = $"Step {step.StepId} failed: {stepExecution.Error}";
                        await SaveExecAsync(execution);
                        break;
                    }
                }

                if (execution.Status != "failed")
                {
                    execution.Status = "completed";
                }

                execution.EndTime = DateTime.UtcNow;
                execution.Duration = (execution.EndTime.Value - execution.StartTime).TotalSeconds;
                await SaveExecAsync(execution);

                return new AdvancedOrchestrationResult
                {
                    Success = execution.Status == "completed",
                    ExecutionId = executionId,
                    CompletedSteps = execution.Steps.Count(s => s.Success),
                    TotalSteps = workflow.Steps.Count,
                    Duration = execution.Duration
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, $"Workflow execution failed: {executionId}");
                throw;
            }
        }

        private async Task<StepExecution> ExecuteWorkflowStepAsync(AdvancedWorkflowStep step, AdvancedWorkflowExecution execution)
        {
            var stepExecution = new StepExecution
            {
                StepId = step.StepId,
                StepName = step.StepName,
                StartTime = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation($"Executing step: {step.StepName}");

                switch (step.StepType)
                {
                    case "validation":
                        await _validationService.ValidateEntityAsync(step.Parameters);
                        break;
                    case "integration":
                        await _crossModuleService.ExecuteModuleOperationAsync(
                            step.Parameters["module"]?.ToString(),
                            step.Parameters["operation"]?.ToString(),
                            step.Parameters);
                        break;
                    case "orchestration":
                        var nestedWorkflow = step.Parameters["workflow"] as AdvancedWorkflowDefinition;
                        if (nestedWorkflow != null)
                        {
                            await ExecuteComplexWorkflowAsync(nestedWorkflow);
                        }
                        break;
                    case "ml":
                        await ExecuteMLStepAsync(step);
                        break;
                    case "ai":
                        await ExecuteAIStepAsync(step);
                        break;
                }

                stepExecution.Success = true;
                stepExecution.EndTime = DateTime.UtcNow;
                stepExecution.Duration = (stepExecution.EndTime.Value - stepExecution.StartTime).TotalSeconds;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, $"Step execution failed: {step.StepName}");
                stepExecution.Success = false;
                stepExecution.Error = ex.Message;
                stepExecution.EndTime = DateTime.UtcNow;
            }

            return stepExecution;
        }

        public async Task<bool> ValidateWorkflowAsync(AdvancedWorkflowDefinition workflow)
        {
            if (string.IsNullOrEmpty(workflow.WorkflowId))
                return false;

            if (workflow.Steps == null || !workflow.Steps.Any())
                return false;

            foreach (var step in workflow.Steps)
            {
                if (string.IsNullOrEmpty(step.StepId) || string.IsNullOrEmpty(step.StepType))
                    return false;
            }

            return await Task.FromResult(true);
        }

        private async Task ExecuteMLStepAsync(AdvancedWorkflowStep step)
        {
            step.Parameters.TryGetValue("operation", out var operationObj);
            var operation = operationObj?.ToString() ?? "predict";

            switch (operation.ToLowerInvariant())
            {
                case "train":
                    step.Parameters.TryGetValue("modelName", out var modelNameObj);
                    step.Parameters.TryGetValue("dataSource", out var dataSourceObj);
                    var modelName = modelNameObj?.ToString() ?? string.Empty;
                    var trainResult = await _mlAdapter.TrainModelAsync(new MLTrainRequest
                    {
                        ModelName = modelName,
                        DataSource = dataSourceObj?.ToString() ?? string.Empty,
                        Parameters = step.Parameters
                    });
                    if (!trainResult.Success)
                        throw new InvalidOperationException($"ML training failed for model '{modelName}': {trainResult.Message}");
                    break;

                case "integrate":
                    step.Parameters.TryGetValue("dataSources", out var dataSourcesObj);
                    step.Parameters.TryGetValue("purpose", out var purposeObj);
                    var sources = dataSourcesObj?.ToString()?.Split(',') ?? Array.Empty<string>();
                    var purpose = purposeObj?.ToString() ?? "system-integration";
                    var integrateResult = await _mlAdapter.IntegrateSystemDataAsync(new SystemDataRequest
                    {
                        DataSources = sources,
                        Purpose = purpose
                    });
                    if (!integrateResult.Success)
                        throw new InvalidOperationException($"ML data integration failed for sources '{string.Join(",", sources)}' with purpose '{purpose}': {integrateResult.Message}");
                    break;

                default:
                    step.Parameters.TryGetValue("modelId", out var modelIdObj);
                    var modelId = modelIdObj?.ToString() ?? string.Empty;
                    var predictResult = await _mlAdapter.PredictAsync(new MLPredictRequest
                    {
                        ModelId = modelId,
                        Input = step.Parameters
                    });
                    if (!predictResult.Success)
                        throw new InvalidOperationException($"ML prediction failed for model '{modelId}': {predictResult.Message}");
                    break;
            }
        }

        private async Task ExecuteAIStepAsync(AdvancedWorkflowStep step)
        {
            step.Parameters.TryGetValue("modelName", out var modelNameObj);
            var modelName = modelNameObj?.ToString() ?? "default";
            var aiResult = await _nvidiaAdapter.ProcessAsync(new NvidiaRequest
            {
                ModelName = modelName,
                Input = step.Parameters
            });
            if (!aiResult.Success)
                throw new InvalidOperationException($"AI processing failed for model '{modelName}': {aiResult.Message}");
        }

        public async Task<AdvancedWorkflowStatus> GetWorkflowStatusAsync(string workflowId)
        {
            var raw = await _cache.GetStringAsync(WorkflowIndexKey(workflowId));
            if (raw == null) return new AdvancedWorkflowStatus { Found = false };

            var ids = System.Text.Json.JsonSerializer.Deserialize<List<string>>(raw) ?? new();
            var latestId = ids.LastOrDefault();
            if (latestId == null) return new AdvancedWorkflowStatus { Found = false };

            var exec = await GetExecAsync(latestId);
            if (exec == null) return new AdvancedWorkflowStatus { Found = false };

            return new AdvancedWorkflowStatus
            {
                Found = true,
                ExecutionId = exec.ExecutionId,
                WorkflowId = exec.WorkflowId,
                Status = exec.Status,
                StartTime = exec.StartTime,
                EndTime = exec.EndTime,
                Duration = exec.Duration,
                CompletedSteps = exec.Steps?.Count(s => s.Success) ?? 0,
                TotalSteps = exec.Steps?.Count ?? 0,
                Error = exec.Error
            };
        }

        public async Task<List<AdvancedWorkflowExecution>> GetWorkflowHistoryAsync(string workflowId, int limit = 100)
        {
            var raw = await _cache.GetStringAsync(WorkflowIndexKey(workflowId));
            if (raw == null) return new List<AdvancedWorkflowExecution>();

            var ids = System.Text.Json.JsonSerializer.Deserialize<List<string>>(raw) ?? new();
            var tasks = ids.TakeLast(limit).Select(GetExecAsync);
            var results = await System.Threading.Tasks.Task.WhenAll(tasks);
            return results.Where(e => e != null).OrderByDescending(e => e.StartTime).ToList();
        }
    }

    public class AdvancedWorkflowDefinition
    {
        public string WorkflowId { get; set; }
        public string WorkflowName { get; set; }
        public List<AdvancedWorkflowStep> Steps { get; set; }
        public Dictionary<string, object> GlobalParameters { get; set; }
    }

    public class AdvancedWorkflowStep
    {
        public string StepId { get; set; }
        public string StepName { get; set; }
        public string StepType { get; set; } // validation, integration, orchestration, monitoring, ai, ml
        public Dictionary<string, object> Parameters { get; set; }
        public bool ContinueOnError { get; set; }
        public int RetryCount { get; set; }
        public TimeSpan Timeout { get; set; }
        public List<string> Dependencies { get; set; } = new();
    }

    public class AdvancedWorkflowExecution
    {
        public string ExecutionId { get; set; }
        public string WorkflowId { get; set; }
        public DateTime StartTime { get; set; }
        public DateTime? EndTime { get; set; }
        public string Status { get; set; }
        public string Error { get; set; }
        public double Duration { get; set; }
        public List<StepExecution> Steps { get; set; }
    }

    public class StepExecution
    {
        public string StepId { get; set; }
        public string StepName { get; set; }
        public DateTime StartTime { get; set; }
        public DateTime? EndTime { get; set; }
        public bool Success { get; set; }
        public string Error { get; set; }
        public double Duration { get; set; }
        public Dictionary<string, object> Output { get; set; }
    }

    public class AdvancedOrchestrationResult
    {
        public bool Success { get; set; }
        public string ExecutionId { get; set; }
        public string Error { get; set; }
        public int CompletedSteps { get; set; }
        public int TotalSteps { get; set; }
        public double Duration { get; set; }
    }

    public class AdvancedWorkflowStatus
    {
        public bool Found { get; set; }
        public string ExecutionId { get; set; }
        public string WorkflowId { get; set; }
        public string Status { get; set; }
        public int CompletedSteps { get; set; }
        public int TotalSteps { get; set; }
        public double Duration { get; set; }
        public DateTime StartTime { get; set; }
        public DateTime? EndTime { get; set; }
        public string Error { get; set; }
    }
}
