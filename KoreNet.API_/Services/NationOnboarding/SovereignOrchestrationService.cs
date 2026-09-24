using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.NationOnboarding;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.NationOnboarding
{
    public interface ISovereignOrchestrationService
    {
        Task<SovereignOrchestrationWorkflowResult> InitiateWorkflowAsync(string applicationId, string entityType, string triggeredBy);
        Task<SovereignOrchestrationStepResult> ExecuteStepAsync(string applicationId, string workflowId, string stepName);
        Task<SovereignOrchestrationWorkflowResult> GetWorkflowStatusAsync(string applicationId);
        Task<SovereignOrchestrationWorkflowResult> AdvanceWorkflowAsync(string applicationId, string workflowId);
        Task<List<NationOnboardingOrchestrationStepEntity>> GetWorkflowStepsAsync(string applicationId, string workflowId);
    }

    public class SovereignOrchestrationWorkflowResult
    {
        public string WorkflowId { get; set; } = string.Empty;
        public string ApplicationId { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public string CurrentStep { get; set; } = string.Empty;
        public string OverallStatus { get; set; } = "pending";
        public List<SovereignOrchestrationStepResult> Steps { get; set; } = new();
        public int TotalSteps { get; set; }
        public int CompletedSteps { get; set; }
        public decimal ProgressPercent { get; set; }
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public class SovereignOrchestrationStepResult
    {
        public string StepName { get; set; } = string.Empty;
        public int StepOrder { get; set; }
        public string Status { get; set; } = "pending";
        public string Details { get; set; } = string.Empty;
        public DateTime? StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public static class SovereignWorkflowSteps
    {
        public const string Intake = "sovereign_intake";
        public const string UvVerification = "sovereign_uv_verification";
        public const string LickSigning = "sovereign_lick_signing";
        public const string CrossIntegration = "sovereign_cross_integration";
        public const string RiskAssessment = "sovereign_risk_assessment";
        public const string ComplianceReview = "sovereign_compliance_review";
        public const string GovernmentApproval = "government_approval";
        public const string RoyalApproval = "royal_approval";
        public const string DualControlGate = "dual_control_gate";
        public const string CredentialProvisioning = "sovereign_credential_provisioning";
        public const string TenantProvisioning = "sovereign_tenant_provisioning";
        public const string ModuleDeployment = "sovereign_module_deployment";
        public const string MonitoringSetup = "sovereign_monitoring_setup";
        public const string PolicyEnforcement = "sovereign_policy_enforcement";
        public const string ValidationGate = "sovereign_validation_gate";
        public const string Activation = "sovereign_activation";

        public static (string Name, int Order)[] GetStepsForEntityType(string entityType)
        {
            var baseSteps = new List<(string Name, int Order)>
            {
                (Intake, 1),
                (UvVerification, 2),
                (LickSigning, 3),
                (CrossIntegration, 4),
                (RiskAssessment, 5),
                (ComplianceReview, 6),
                (GovernmentApproval, 7)
            };

            int nextOrder = 8;

            if (entityType.Equals("kingdom", StringComparison.OrdinalIgnoreCase))
            {
                baseSteps.Add((RoyalApproval, nextOrder++));
                baseSteps.Add((DualControlGate, nextOrder++));
            }

            baseSteps.Add((CredentialProvisioning, nextOrder++));
            baseSteps.Add((TenantProvisioning, nextOrder++));
            baseSteps.Add((ModuleDeployment, nextOrder++));
            baseSteps.Add((MonitoringSetup, nextOrder++));
            baseSteps.Add((PolicyEnforcement, nextOrder++));
            baseSteps.Add((ValidationGate, nextOrder++));
            baseSteps.Add((Activation, nextOrder));

            return baseSteps.ToArray();
        }
    }

    public class SovereignOrchestrationService : ISovereignOrchestrationService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<SovereignOrchestrationService> _logger;

        public SovereignOrchestrationService(
            FabricDbContext db,
            ILogger<SovereignOrchestrationService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<SovereignOrchestrationWorkflowResult> InitiateWorkflowAsync(
            string applicationId, string entityType, string triggeredBy)
        {
            var workflowId = $"SOV-WF-{Guid.NewGuid():N}"[..24];
            var steps = SovereignWorkflowSteps.GetStepsForEntityType(entityType);

            foreach (var (name, order) in steps)
            {
                var step = new NationOnboardingOrchestrationStepEntity
                {
                    ApplicationId = applicationId,
                    EntityType = entityType,
                    WorkflowId = workflowId,
                    StepName = name,
                    StepOrder = order,
                    Status = order == 1 ? "ready" : "pending",
                    ExecutedBy = triggeredBy,
                    CreatedAt = DateTime.UtcNow
                };
                _db.Set<NationOnboardingOrchestrationStepEntity>().Add(step);
            }

            await _db.SaveChangesAsync();

            _logger.LogInformation(
                "Sovereign orchestration workflow initiated: wf={WorkflowId}, entity={EntityType}, app={AppId}, steps={StepCount}",
                workflowId, entityType, applicationId, steps.Length);

            return await GetWorkflowStatusAsync(applicationId);
        }

        public async Task<SovereignOrchestrationStepResult> ExecuteStepAsync(
            string applicationId, string workflowId, string stepName)
        {
            var step = await _db.Set<NationOnboardingOrchestrationStepEntity>()
                .FirstOrDefaultAsync(s =>
                    s.ApplicationId == applicationId &&
                    s.WorkflowId == workflowId &&
                    s.StepName == stepName);

            if (step == null)
            {
                return new SovereignOrchestrationStepResult
                {
                    StepName = stepName,
                    Status = "not_found",
                    Details = "Sovereign workflow step not found"
                };
            }

            step.Status = "executing";
            step.StartedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            step.Status = "completed";
            step.CompletedAt = DateTime.UtcNow;
            step.StepData = JsonSerializer.Serialize(new
            {
                executedAt = DateTime.UtcNow,
                stepName,
                entityType = step.EntityType,
                result = "success"
            });
            await _db.SaveChangesAsync();

            var nextStep = await _db.Set<NationOnboardingOrchestrationStepEntity>()
                .Where(s =>
                    s.ApplicationId == applicationId &&
                    s.WorkflowId == workflowId &&
                    s.StepOrder == step.StepOrder + 1)
                .FirstOrDefaultAsync();

            if (nextStep != null)
            {
                nextStep.Status = "ready";
                await _db.SaveChangesAsync();
            }

            _logger.LogInformation(
                "Sovereign orchestration step completed: step={Step}, entity={EntityType}, wf={WorkflowId}, app={AppId}",
                stepName, step.EntityType, workflowId, applicationId);

            return new SovereignOrchestrationStepResult
            {
                StepName = stepName,
                StepOrder = step.StepOrder,
                Status = "completed",
                Details = $"Sovereign step {stepName} completed successfully",
                StartedAt = step.StartedAt,
                CompletedAt = step.CompletedAt
            };
        }

        public async Task<SovereignOrchestrationWorkflowResult> GetWorkflowStatusAsync(string applicationId)
        {
            var steps = await _db.Set<NationOnboardingOrchestrationStepEntity>()
                .Where(s => s.ApplicationId == applicationId)
                .OrderBy(s => s.StepOrder)
                .ToListAsync();

            if (steps.Count == 0)
            {
                return new SovereignOrchestrationWorkflowResult
                {
                    ApplicationId = applicationId,
                    OverallStatus = "no_workflow"
                };
            }

            var result = new SovereignOrchestrationWorkflowResult
            {
                WorkflowId = steps[0].WorkflowId,
                ApplicationId = applicationId,
                EntityType = steps[0].EntityType,
                TotalSteps = steps.Count,
                CompletedSteps = steps.Count(s => s.Status == "completed"),
                InitiatedAt = steps.Min(s => s.CreatedAt)
            };

            result.ProgressPercent = result.TotalSteps > 0
                ? Math.Round((decimal)result.CompletedSteps / result.TotalSteps * 100, 1)
                : 0;

            var currentStep = steps.FirstOrDefault(s => s.Status == "executing" || s.Status == "ready");
            result.CurrentStep = currentStep?.StepName ?? (result.CompletedSteps == result.TotalSteps ? "completed" : "pending");

            if (steps.All(s => s.Status == "completed"))
            {
                result.OverallStatus = "completed";
                result.CompletedAt = steps.Max(s => s.CompletedAt);
            }
            else if (steps.Any(s => s.Status == "failed"))
                result.OverallStatus = "failed";
            else if (steps.Any(s => s.Status == "executing"))
                result.OverallStatus = "in_progress";
            else
                result.OverallStatus = "pending";

            result.Steps = steps.Select(s => new SovereignOrchestrationStepResult
            {
                StepName = s.StepName,
                StepOrder = s.StepOrder,
                Status = s.Status,
                StartedAt = s.StartedAt,
                CompletedAt = s.CompletedAt
            }).ToList();

            return result;
        }

        public async Task<SovereignOrchestrationWorkflowResult> AdvanceWorkflowAsync(
            string applicationId, string workflowId)
        {
            var nextReady = await _db.Set<NationOnboardingOrchestrationStepEntity>()
                .Where(s =>
                    s.ApplicationId == applicationId &&
                    s.WorkflowId == workflowId &&
                    s.Status == "ready")
                .OrderBy(s => s.StepOrder)
                .FirstOrDefaultAsync();

            if (nextReady != null)
            {
                await ExecuteStepAsync(applicationId, workflowId, nextReady.StepName);
            }

            return await GetWorkflowStatusAsync(applicationId);
        }

        public async Task<List<NationOnboardingOrchestrationStepEntity>> GetWorkflowStepsAsync(
            string applicationId, string workflowId)
        {
            return await _db.Set<NationOnboardingOrchestrationStepEntity>()
                .Where(s => s.ApplicationId == applicationId && s.WorkflowId == workflowId)
                .OrderBy(s => s.StepOrder)
                .ToListAsync();
        }
    }
}
