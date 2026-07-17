using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.UnifiedOnboarding;
using KoreNet.API.Onboarding.Plugins;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Onboarding.Engine
{
    public enum StepStatus
    {
        Pending,
        Running,
        Completed,
        Failed,
        Compensated,
        Skipped
    }

    public class StepResult
    {
        public bool Success { get; set; }
        public string StepName { get; set; } = string.Empty;
        public Dictionary<string, object> Output { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
        public bool RequiresCompensation { get; set; }
    }

    public interface IOnboardingStep
    {
        string StepName { get; }
        int Order { get; }
        bool IsCompensatable { get; }
        List<string> DependsOn { get; }
        Task<StepResult> ExecuteAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context);
        Task<StepResult> CompensateAsync(OnboardingCaseEntity caseEntity, Dictionary<string, object> context);
    }

    public interface IStepEngine
    {
        Task<PipelineResult> ExecutePipelineAsync(string caseId);
        Task<PipelineResult> ExecuteRollbackAsync(string caseId);
    }

    public class PipelineResult
    {
        public bool Success { get; set; }
        public List<StepResult> StepResults { get; set; } = new();
        public string FailedStep { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public sealed class StepEngine : IStepEngine
    {
        private readonly FabricDbContext _db;
        private readonly IEnumerable<IOnboardingStep> _allSteps;
        private readonly IEntityTypePluginResolver _pluginResolver;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<StepEngine> _logger;

        public StepEngine(
            FabricDbContext db,
            IEnumerable<IOnboardingStep> allSteps,
            IEntityTypePluginResolver pluginResolver,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<StepEngine> logger)
        {
            _db = db;
            _allSteps = allSteps;
            _pluginResolver = pluginResolver;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<PipelineResult> ExecutePipelineAsync(string caseId)
        {
            var caseEntity = await _db.OnboardingCases.FirstOrDefaultAsync(c => c.CaseId == caseId);
            if (caseEntity == null)
                return new PipelineResult { Success = false, ErrorMessage = "Case not found" };

            var plugin = _pluginResolver.Resolve(caseEntity.EntityType);
            var stepsToRun = GetOrderedSteps(plugin);
            var context = BuildContext(caseEntity);
            var result = new PipelineResult { Success = true };
            var completedSteps = new List<string>();

            foreach (var step in stepsToRun)
            {
                if (!AreDependenciesMet(step, completedSteps))
                {
                    result.StepResults.Add(new StepResult
                    {
                        StepName = step.StepName,
                        Success = false,
                        ErrorMessage = "Dependencies not met"
                    });
                    continue;
                }

                var taskEntity = await CreateOrGetTaskEntity(caseId, step);
                taskEntity.Status = "running";
                taskEntity.StartedAt = DateTime.UtcNow;
                await _db.SaveChangesAsync();

                var stepResult = await ExecuteStepWithRetry(step, caseEntity, context, taskEntity);
                result.StepResults.Add(stepResult);

                if (stepResult.Success)
                {
                    taskEntity.Status = "completed";
                    taskEntity.CompletedAt = DateTime.UtcNow;
                    taskEntity.OutputJson = JsonSerializer.Serialize(stepResult.Output);
                    completedSteps.Add(step.StepName);

                    foreach (var kv in stepResult.Output)
                        context[kv.Key] = kv.Value;
                }
                else
                {
                    taskEntity.Status = "failed";
                    taskEntity.ErrorJson = JsonSerializer.Serialize(new { error = stepResult.ErrorMessage });
                    result.Success = false;
                    result.FailedStep = step.StepName;
                    result.ErrorMessage = stepResult.ErrorMessage;
                    await _db.SaveChangesAsync();

                    await _auditTrail.LogAsync("onboarding_step_failed", new
                    {
                        caseId,
                        stepName = step.StepName,
                        error = stepResult.ErrorMessage,
                        retryCount = taskEntity.RetryCount
                    });

                    break;
                }

                await _db.SaveChangesAsync();
            }

            return result;
        }

        public async Task<PipelineResult> ExecuteRollbackAsync(string caseId)
        {
            var caseEntity = await _db.OnboardingCases.FirstOrDefaultAsync(c => c.CaseId == caseId);
            if (caseEntity == null)
                return new PipelineResult { Success = false, ErrorMessage = "Case not found" };

            var tasks = await _db.OnboardingTasks
                .Where(t => t.CaseId == caseId && t.Status == "completed" && t.IsCompensatable)
                .OrderByDescending(t => t.StepOrder)
                .ToListAsync();

            var context = BuildContext(caseEntity);
            var result = new PipelineResult { Success = true };

            foreach (var task in tasks)
            {
                var step = _allSteps.FirstOrDefault(s => s.StepName == task.StepName);
                if (step == null || !step.IsCompensatable) continue;

                task.CompensationStatus = "running";
                await _db.SaveChangesAsync();

                try
                {
                    var stepResult = await step.CompensateAsync(caseEntity, context);
                    result.StepResults.Add(stepResult);

                    task.CompensationStatus = stepResult.Success ? "compensated" : "compensation_failed";
                    if (!stepResult.Success)
                    {
                        result.Success = false;
                        result.FailedStep = step.StepName;
                        result.ErrorMessage = stepResult.ErrorMessage;
                    }
                }
                catch (Exception ex)
                {
                    task.CompensationStatus = "compensation_failed";
                    result.Success = false;
                    result.FailedStep = step.StepName;
                    result.ErrorMessage = ex.Message;

                    _logger.LogError(ex, "Compensation failed for step {StepName} on case {CaseId}",
                        step.StepName, caseId);
                }

                await _db.SaveChangesAsync();

                await _auditTrail.LogAsync("onboarding_step_compensated", new
                {
                    caseId,
                    stepName = step.StepName,
                    compensationStatus = task.CompensationStatus
                });
            }

            return result;
        }

        private List<IOnboardingStep> GetOrderedSteps(IEntityTypePlugin plugin)
        {
            var requiredSteps = plugin.GetRequiredSteps();
            return _allSteps
                .Where(s => requiredSteps.Contains(s.StepName))
                .OrderBy(s => s.Order)
                .ToList();
        }

        private static bool AreDependenciesMet(IOnboardingStep step, List<string> completedSteps)
        {
            return step.DependsOn.All(d => completedSteps.Contains(d));
        }

        private async Task<OnboardingTaskEntity> CreateOrGetTaskEntity(string caseId, IOnboardingStep step)
        {
            var existing = await _db.OnboardingTasks
                .FirstOrDefaultAsync(t => t.CaseId == caseId && t.StepName == step.StepName);

            if (existing != null) return existing;

            var task = new OnboardingTaskEntity
            {
                TaskId = _koreIdService.GenerateEntityKoreId(),
                CaseId = caseId,
                StepName = step.StepName,
                StepOrder = step.Order,
                Status = "pending",
                IsCompensatable = step.IsCompensatable,
                DependsOn = JsonSerializer.Serialize(step.DependsOn),
                CreatedAt = DateTime.UtcNow
            };

            _db.OnboardingTasks.Add(task);
            await _db.SaveChangesAsync();
            return task;
        }

        private async Task<StepResult> ExecuteStepWithRetry(
            IOnboardingStep step, OnboardingCaseEntity caseEntity,
            Dictionary<string, object> context, OnboardingTaskEntity taskEntity)
        {
            var maxRetries = taskEntity.MaxRetries;
            StepResult? lastResult = null;

            for (int attempt = 0; attempt <= maxRetries; attempt++)
            {
                try
                {
                    lastResult = await step.ExecuteAsync(caseEntity, context);
                    if (lastResult.Success) return lastResult;

                    taskEntity.RetryCount = attempt + 1;
                    await _db.SaveChangesAsync();

                    if (attempt < maxRetries)
                    {
                        var delay = TimeSpan.FromSeconds(Math.Pow(2, attempt));
                        await Task.Delay(delay);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Step {StepName} attempt {Attempt} failed for case {CaseId}",
                        step.StepName, attempt + 1, caseEntity.CaseId);

                    lastResult = new StepResult
                    {
                        StepName = step.StepName,
                        Success = false,
                        ErrorMessage = ex.Message,
                        RequiresCompensation = step.IsCompensatable
                    };

                    taskEntity.RetryCount = attempt + 1;
                    await _db.SaveChangesAsync();

                    if (attempt < maxRetries)
                    {
                        var delay = TimeSpan.FromSeconds(Math.Pow(2, attempt));
                        await Task.Delay(delay);
                    }
                }
            }

            return lastResult ?? new StepResult
            {
                StepName = step.StepName,
                Success = false,
                ErrorMessage = "All retry attempts exhausted"
            };
        }

        private static Dictionary<string, object> BuildContext(OnboardingCaseEntity caseEntity)
        {
            var context = new Dictionary<string, object>
            {
                ["case_id"] = caseEntity.CaseId,
                ["entity_type"] = caseEntity.EntityType.ToString(),
                ["entity_name"] = caseEntity.EntityName,
                ["entity_class"] = caseEntity.EntityClass,
                ["jurisdiction"] = caseEntity.JurisdictionCountry,
                ["domain_name"] = caseEntity.DomainName,
                ["contact_email"] = caseEntity.ContactEmail,
                ["risk_score"] = caseEntity.RiskScore,
                ["risk_tier"] = caseEntity.RiskTier.ToString()
            };

            try
            {
                var payload = JsonSerializer.Deserialize<Dictionary<string, object>>(caseEntity.PayloadJson);
                if (payload != null)
                {
                    foreach (var kv in payload)
                        context[$"payload.{kv.Key}"] = kv.Value;
                }
            }
            catch { }

            try
            {
                var platforms = JsonSerializer.Deserialize<List<string>>(caseEntity.TargetPlatforms);
                if (platforms != null)
                    context["target_platforms"] = platforms;
            }
            catch { }

            return context;
        }
    }
}
