using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.BankOnboarding;
using KoreNet.API.Services.Sovereign;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.BankOnboarding
{
    public interface IBankOnboardingOrchestrationService
    {
        Task<OrchestrationWorkflowResult> InitiateWorkflowAsync(string applicationId, string triggeredBy);
        Task<OrchestrationStepResult> ExecuteStepAsync(string applicationId, string workflowId, string stepName);
        Task<OrchestrationWorkflowResult> GetWorkflowStatusAsync(string applicationId);
        Task<OrchestrationWorkflowResult> AdvanceWorkflowAsync(string applicationId, string workflowId);
        Task<List<BankOnboardingOrchestrationStepEntity>> GetWorkflowStepsAsync(string applicationId, string workflowId);
    }

    public class OrchestrationWorkflowResult
    {
        public string WorkflowId { get; set; } = string.Empty;
        public string ApplicationId { get; set; } = string.Empty;
        public string CurrentStep { get; set; } = string.Empty;
        public string OverallStatus { get; set; } = "pending";
        public List<OrchestrationStepResult> Steps { get; set; } = new();
        public int TotalSteps { get; set; }
        public int CompletedSteps { get; set; }
        public decimal ProgressPercent { get; set; }
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public class OrchestrationStepResult
    {
        public string StepName { get; set; } = string.Empty;
        public int StepOrder { get; set; }
        public string Status { get; set; } = "pending";
        public string Details { get; set; } = string.Empty;
        public DateTime? StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public static class OnboardingWorkflowSteps
    {
        public const string UvVerification = "uv_verification";
        public const string LickSigning = "lick_signing";
        public const string CrossIntegration = "cross_integration";
        public const string RiskAssessment = "risk_assessment";
        public const string ComplianceReview = "compliance_review";
        public const string AdminApproval = "admin_approval";
        public const string CredentialProvisioning = "credential_provisioning";
        public const string TenantProvisioning = "tenant_provisioning";
        public const string RailsSync = "rails_sync";
        public const string ModuleDeployment = "module_deployment";
        public const string MonitoringSetup = "monitoring_setup";
        public const string ValidationGate = "validation_gate";
        public const string Activation = "activation";

        public static readonly (string Name, int Order)[] OrderedSteps = new[]
        {
            (UvVerification, 1),
            (LickSigning, 2),
            (CrossIntegration, 3),
            (RiskAssessment, 4),
            (ComplianceReview, 5),
            (AdminApproval, 6),
            (CredentialProvisioning, 7),
            (TenantProvisioning, 8),
            (RailsSync, 9),
            (ModuleDeployment, 10),
            (MonitoringSetup, 11),
            (ValidationGate, 12),
            (Activation, 13)
        };
    }

    public class BankOnboardingOrchestrationService : IBankOnboardingOrchestrationService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<BankOnboardingOrchestrationService> _logger;

        public BankOnboardingOrchestrationService(
            FabricDbContext db,
            ILogger<BankOnboardingOrchestrationService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<OrchestrationWorkflowResult> InitiateWorkflowAsync(
            string applicationId, string triggeredBy)
        {
            await EnsureApplicationExistsAsync(applicationId, triggeredBy);

            var workflowId = $"WF-{Guid.NewGuid():N}".Substring(0, 24);

            foreach (var (name, order) in OnboardingWorkflowSteps.OrderedSteps)
            {
                var step = new BankOnboardingOrchestrationStepEntity
                {
                    ApplicationId = applicationId,
                    WorkflowId = workflowId,
                    StepName = name,
                    StepOrder = order,
                    Status = order == 1 ? "ready" : "pending",
                    ExecutedBy = triggeredBy,
                    CreatedAt = DateTime.UtcNow
                };
                _db.Set<BankOnboardingOrchestrationStepEntity>().Add(step);
            }

            await _db.SaveChangesAsync();

            _logger.LogInformation(
                "Orchestration workflow initiated: wf={WorkflowId}, app={AppId}, steps={StepCount}",
                workflowId, applicationId, OnboardingWorkflowSteps.OrderedSteps.Length);

            return await GetWorkflowStatusAsync(applicationId);
        }

        public async Task<OrchestrationStepResult> ExecuteStepAsync(
            string applicationId, string workflowId, string stepName)
        {
            var step = await _db.Set<BankOnboardingOrchestrationStepEntity>()
                .FirstOrDefaultAsync(s =>
                    s.ApplicationId == applicationId &&
                    s.WorkflowId == workflowId &&
                    s.StepName == stepName);

            if (step == null)
            {
                return new OrchestrationStepResult
                {
                    StepName = stepName,
                    Status = "not_found",
                    Details = "Step not found in workflow"
                };
            }

            step.Status = "executing";
            step.StartedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            var evidenceVerified = false;
            var evidenceRefs = Array.Empty<string>();
            if (!string.IsNullOrWhiteSpace(step.StepData))
            {
                try
                {
                    using var evidence = JsonDocument.Parse(step.StepData);
                    evidenceVerified = evidence.RootElement.TryGetProperty("evidenceVerified", out var verified)
                        && verified.ValueKind == JsonValueKind.True;
                    if (evidence.RootElement.TryGetProperty("evidenceRefs", out var refs)
                        && refs.ValueKind == JsonValueKind.Array)
                    {
                        evidenceRefs = refs.EnumerateArray()
                            .Where(v => v.ValueKind == JsonValueKind.String)
                            .Select(v => v.GetString())
                            .Where(v => !string.IsNullOrWhiteSpace(v))
                            .Cast<string>()
                            .ToArray();
                    }
                }
                catch (JsonException)
                {
                    evidenceVerified = false;
                }
            }

            if (!evidenceVerified || evidenceRefs.Length == 0)
            {
                step.Status = "failed";
                step.CompletedAt = DateTime.UtcNow;
                step.StepData = JsonSerializer.Serialize(new
                {
                    executedAt = DateTime.UtcNow,
                    stepName,
                    result = "held",
                    reason = "authenticated evidence refs and evidenceVerified=true are required",
                });
                await _db.SaveChangesAsync();

                return new OrchestrationStepResult
                {
                    StepName = stepName,
                    StepOrder = step.StepOrder,
                    Status = "failed",
                    Details = "Step held: authenticated evidence is missing",
                    StartedAt = step.StartedAt,
                    CompletedAt = step.CompletedAt
                };
            }

            step.Status = "completed";
            step.CompletedAt = DateTime.UtcNow;
            step.StepData = JsonSerializer.Serialize(new
            {
                executedAt = DateTime.UtcNow,
                stepName,
                result = "success",
                evidenceVerified = true,
                evidenceRefs,
            });
            await _db.SaveChangesAsync();

            var nextStep = await _db.Set<BankOnboardingOrchestrationStepEntity>()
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
                "Orchestration step completed: step={Step}, wf={WorkflowId}, app={AppId}",
                stepName, workflowId, applicationId);

            return new OrchestrationStepResult
            {
                StepName = stepName,
                StepOrder = step.StepOrder,
                Status = "completed",
                Details = $"Step {stepName} completed successfully",
                StartedAt = step.StartedAt,
                CompletedAt = step.CompletedAt
            };
        }

        public async Task<OrchestrationWorkflowResult> GetWorkflowStatusAsync(string applicationId)
        {
            var steps = await _db.Set<BankOnboardingOrchestrationStepEntity>()
                .Where(s => s.ApplicationId == applicationId)
                .OrderBy(s => s.StepOrder)
                .ToListAsync();

            if (steps.Count == 0)
            {
                return new OrchestrationWorkflowResult
                {
                    ApplicationId = applicationId,
                    OverallStatus = "no_workflow"
                };
            }

            var result = new OrchestrationWorkflowResult
            {
                WorkflowId = steps.First().WorkflowId,
                ApplicationId = applicationId,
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

            result.Steps = steps.Select(s => new OrchestrationStepResult
            {
                StepName = s.StepName,
                StepOrder = s.StepOrder,
                Status = s.Status,
                StartedAt = s.StartedAt,
                CompletedAt = s.CompletedAt
            }).ToList();

            return result;
        }

        public async Task<OrchestrationWorkflowResult> AdvanceWorkflowAsync(
            string applicationId, string workflowId)
        {
            var nextReady = await _db.Set<BankOnboardingOrchestrationStepEntity>()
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

        public async Task<List<BankOnboardingOrchestrationStepEntity>> GetWorkflowStepsAsync(
            string applicationId, string workflowId)
        {
            return await _db.Set<BankOnboardingOrchestrationStepEntity>()
                .Where(s => s.ApplicationId == applicationId && s.WorkflowId == workflowId)
                .OrderBy(s => s.StepOrder)
                .ToListAsync();
        }

        private async Task EnsureApplicationExistsAsync(string applicationId, string triggeredBy)
        {
            var exists = await _db.BankApplications
                .AnyAsync(a => a.ApplicationId == applicationId);
            if (exists)
            {
                return;
            }
            throw new InvalidOperationException(
                $"Bank application {applicationId} does not exist. Submit a real application before initiating orchestration.");
        }
    }
}
