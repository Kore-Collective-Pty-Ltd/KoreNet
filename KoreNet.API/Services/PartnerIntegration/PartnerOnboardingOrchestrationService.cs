using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.PartnerIntegration;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.PartnerIntegration
{
    public interface IPartnerOnboardingOrchestrationService
    {
        Task<PartnerOrchestrationWorkflowResult> InitiateWorkflowAsync(string applicationId, string triggeredBy, string platform);
        Task<PartnerOrchestrationStepResult> ExecuteStepAsync(string applicationId, string workflowId, string stepName);
        Task<PartnerOrchestrationWorkflowResult> GetWorkflowStatusAsync(string applicationId);
        Task<PartnerOrchestrationWorkflowResult> AdvanceWorkflowAsync(string applicationId, string workflowId);
        Task<List<PartnerOrchestrationStepEntity>> GetWorkflowStepsAsync(string applicationId, string workflowId);
    }

    public class PartnerOrchestrationWorkflowResult
    {
        public string WorkflowId { get; set; } = string.Empty;
        public string ApplicationId { get; set; } = string.Empty;
        public string CurrentStep { get; set; } = string.Empty;
        public string OverallStatus { get; set; } = "pending";
        public List<PartnerOrchestrationStepResult> Steps { get; set; } = new();
        public int TotalSteps { get; set; }
        public int CompletedSteps { get; set; }
        public decimal ProgressPercent { get; set; }
        public string Platform { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public class PartnerOrchestrationStepResult
    {
        public string StepName { get; set; } = string.Empty;
        public int StepOrder { get; set; }
        public string Status { get; set; } = "pending";
        public string Details { get; set; } = string.Empty;
        public DateTime? StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public static class PartnerWorkflowSteps
    {
        public const string UvVerification = "partner_uv_verification";
        public const string LickSigning = "partner_lick_signing";
        public const string CrossIntegration = "partner_cross_integration";
        public const string RiskAssessment = "partner_risk_assessment";
        public const string ComplianceReview = "partner_compliance_review";
        public const string PlatformValidation = "partner_platform_validation";
        public const string AdminApproval = "partner_admin_approval";
        public const string CredentialProvisioning = "partner_credential_provisioning";
        public const string IntegrationSetup = "partner_integration_setup";
        public const string EndpointRouting = "partner_endpoint_routing";
        public const string ModuleDeployment = "partner_module_deployment";
        public const string MonitoringSetup = "partner_monitoring_setup";
        public const string ValidationGate = "partner_validation_gate";
        public const string Activation = "partner_activation";

        public static readonly (string Name, int Order)[] OrderedSteps = new[]
        {
            (UvVerification, 1),
            (LickSigning, 2),
            (CrossIntegration, 3),
            (RiskAssessment, 4),
            (ComplianceReview, 5),
            (PlatformValidation, 6),
            (AdminApproval, 7),
            (CredentialProvisioning, 8),
            (IntegrationSetup, 9),
            (EndpointRouting, 10),
            (ModuleDeployment, 11),
            (MonitoringSetup, 12),
            (ValidationGate, 13),
            (Activation, 14)
        };
    }

    public class PartnerOnboardingOrchestrationService : IPartnerOnboardingOrchestrationService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<PartnerOnboardingOrchestrationService> _logger;

        public PartnerOnboardingOrchestrationService(
            FabricDbContext db,
            ILogger<PartnerOnboardingOrchestrationService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<PartnerOrchestrationWorkflowResult> InitiateWorkflowAsync(
            string applicationId, string triggeredBy, string platform)
        {
            var workflowId = $"PWF-{Guid.NewGuid():N}"[..24];

            foreach (var (name, order) in PartnerWorkflowSteps.OrderedSteps)
            {
                var step = new PartnerOrchestrationStepEntity
                {
                    ApplicationId = applicationId,
                    WorkflowId = workflowId,
                    StepName = name,
                    StepOrder = order,
                    Status = order == 1 ? "ready" : "pending",
                    ExecutedBy = triggeredBy,
                    Platform = platform,
                    CreatedAt = DateTime.UtcNow
                };
                _db.Set<PartnerOrchestrationStepEntity>().Add(step);
            }

            await _db.SaveChangesAsync();

            _logger.LogInformation(
                "Partner orchestration workflow initiated: wf={WorkflowId}, app={AppId}, platform={Platform}, steps={StepCount}",
                workflowId, applicationId, platform, PartnerWorkflowSteps.OrderedSteps.Length);

            return await GetWorkflowStatusAsync(applicationId);
        }

        public async Task<PartnerOrchestrationStepResult> ExecuteStepAsync(
            string applicationId, string workflowId, string stepName)
        {
            var step = await _db.Set<PartnerOrchestrationStepEntity>()
                .FirstOrDefaultAsync(s =>
                    s.ApplicationId == applicationId &&
                    s.WorkflowId == workflowId &&
                    s.StepName == stepName);

            if (step == null)
            {
                return new PartnerOrchestrationStepResult
                {
                    StepName = stepName,
                    Status = "not_found",
                    Details = "Step not found in partner workflow"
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
                result = "success"
            });
            await _db.SaveChangesAsync();

            var nextStep = await _db.Set<PartnerOrchestrationStepEntity>()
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
                "Partner orchestration step completed: step={Step}, wf={WorkflowId}, app={AppId}",
                stepName, workflowId, applicationId);

            return new PartnerOrchestrationStepResult
            {
                StepName = stepName,
                StepOrder = step.StepOrder,
                Status = "completed",
                Details = $"Partner step {stepName} completed successfully",
                StartedAt = step.StartedAt,
                CompletedAt = step.CompletedAt
            };
        }

        public async Task<PartnerOrchestrationWorkflowResult> GetWorkflowStatusAsync(string applicationId)
        {
            var steps = await _db.Set<PartnerOrchestrationStepEntity>()
                .Where(s => s.ApplicationId == applicationId)
                .OrderBy(s => s.StepOrder)
                .ToListAsync();

            if (steps.Count == 0)
            {
                return new PartnerOrchestrationWorkflowResult
                {
                    ApplicationId = applicationId,
                    OverallStatus = "no_workflow"
                };
            }

            var result = new PartnerOrchestrationWorkflowResult
            {
                WorkflowId = steps.First().WorkflowId,
                ApplicationId = applicationId,
                TotalSteps = steps.Count,
                CompletedSteps = steps.Count(s => s.Status == "completed"),
                Platform = steps.First().Platform,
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

            result.Steps = steps.Select(s => new PartnerOrchestrationStepResult
            {
                StepName = s.StepName,
                StepOrder = s.StepOrder,
                Status = s.Status,
                StartedAt = s.StartedAt,
                CompletedAt = s.CompletedAt
            }).ToList();

            return result;
        }

        public async Task<PartnerOrchestrationWorkflowResult> AdvanceWorkflowAsync(
            string applicationId, string workflowId)
        {
            var nextReady = await _db.Set<PartnerOrchestrationStepEntity>()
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

        public async Task<List<PartnerOrchestrationStepEntity>> GetWorkflowStepsAsync(
            string applicationId, string workflowId)
        {
            return await _db.Set<PartnerOrchestrationStepEntity>()
                .Where(s => s.ApplicationId == applicationId && s.WorkflowId == workflowId)
                .OrderBy(s => s.StepOrder)
                .ToListAsync();
        }
    }
}
