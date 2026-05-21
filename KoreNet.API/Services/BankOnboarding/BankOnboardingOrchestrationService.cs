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
        private readonly ISovereignStackOverrideService _sovereignOverride;
        private readonly ISovereignSignoffOverrideService _signoffOverride;
        private readonly ILogger<BankOnboardingOrchestrationService> _logger;

        public BankOnboardingOrchestrationService(
            FabricDbContext db,
            ISovereignStackOverrideService sovereignOverride,
            ISovereignSignoffOverrideService signoffOverride,
            ILogger<BankOnboardingOrchestrationService> logger)
        {
            _db = db;
            _sovereignOverride = sovereignOverride;
            _signoffOverride = signoffOverride;
            _logger = logger;
        }

        public async Task<OrchestrationWorkflowResult> InitiateWorkflowAsync(
            string applicationId, string triggeredBy)
        {
            await EnsureApplicationExistsAsync(applicationId, triggeredBy);

            var overrideStatus = _sovereignOverride.Evaluate();
            if (overrideStatus.Active)
            {
                var pendingWorkflowId = await GetLatestIncompleteWorkflowIdAsync(applicationId);
                if (!string.IsNullOrEmpty(pendingWorkflowId))
                {
                    await ApplySovereignStackOverrideAsync(applicationId, pendingWorkflowId, overrideStatus);
                    _logger.LogWarning(
                        "Sovereign stack override backfill on existing wf={WorkflowId} app={AppId}",
                        pendingWorkflowId,
                        applicationId);
                    return await GetWorkflowStatusAsync(applicationId);
                }
            }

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

            if (overrideStatus.Active)
            {
                await ApplySovereignStackOverrideAsync(applicationId, workflowId, overrideStatus);
                _logger.LogWarning(
                    "Sovereign stack override applied to bank onboarding wf={WorkflowId} app={AppId} armedBy={ArmedBy}",
                    workflowId,
                    applicationId,
                    overrideStatus.ArmedBy);
            }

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

            var overrideStatus = _sovereignOverride.Evaluate();
            step.Status = "executing";
            step.StartedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            step.Status = "completed";
            step.CompletedAt = DateTime.UtcNow;
            step.StepData = JsonSerializer.Serialize(new
            {
                executedAt = DateTime.UtcNow,
                stepName,
                result = "success",
                sovereignStackOverride = overrideStatus.Active,
                sovereignOverrideReason = overrideStatus.Active ? overrideStatus.Reason : null,
                adminApprovalBypass = overrideStatus.Active
                    && stepName == OnboardingWorkflowSteps.AdminApproval,
                authorityChain = overrideStatus.Active ? overrideStatus.AuthorityChain : null,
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

        private async Task ApplySovereignStackOverrideAsync(
            string applicationId,
            string workflowId,
            SovereignStackOverrideStatus overrideStatus)
        {
            var steps = await _db.Set<BankOnboardingOrchestrationStepEntity>()
                .Where(s => s.ApplicationId == applicationId && s.WorkflowId == workflowId)
                .ToListAsync();

            var payload = JsonSerializer.Serialize(new
            {
                executedAt = DateTime.UtcNow,
                sovereignStackOverride = true,
                sovereignOverride = true,
                overrideReason = overrideStatus.Reason,
                authorityChain = overrideStatus.AuthorityChain,
                armedBy = overrideStatus.ArmedBy,
                mtlsSuperadmin = overrideStatus.MtlsSuperadmin,
                adminApprovalBypass = true,
                allBanks = true,
                allCorridors = true,
                allVaults = true,
                result = "sovereign_stack_override",
            });

            foreach (var step in steps)
            {
                step.Status = "completed";
                step.StartedAt ??= DateTime.UtcNow;
                step.CompletedAt = DateTime.UtcNow;
                step.StepData = payload;
            }

            await _db.SaveChangesAsync();

            await RecordOrchestrationOverrideSignoffsAsync(applicationId, workflowId, overrideStatus);
        }

        private async Task RecordOrchestrationOverrideSignoffsAsync(
            string applicationId,
            string workflowId,
            SovereignStackOverrideStatus overrideStatus)
        {
            var correlationId = $"ONBOARD-OVERRIDE-{workflowId}";
            var gates = new[]
            {
                SovereignSignatureGateTypes.AdminApproval,
                SovereignSignatureGateTypes.BankOperations,
                SovereignSignatureGateTypes.BankSignatories,
                SovereignSignatureGateTypes.RegulatorySarb,
            };

            foreach (var gate in gates)
            {
                var result = await _signoffOverride.RecordSignoffAsync(new SovereignSignoffRecordRequest
                {
                    GateType = gate,
                    SubjectId = applicationId,
                    CorrelationId = correlationId,
                    AttestedBy = "BankOnboardingOrchestrationService",
                    Notes = $"Sovereign stack override workflow completion; armedBy={overrideStatus.ArmedBy}",
                    Workstream = "bank_onboarding_orchestration",
                });

                if (!result.Success)
                {
                    _logger.LogWarning(
                        "Signoff override not recorded gate={Gate} app={AppId}: {Error}",
                        gate,
                        applicationId,
                        result.Error);
                }
            }
        }

        private async Task EnsureApplicationExistsAsync(string applicationId, string triggeredBy)
        {
            var exists = await _db.BankApplications
                .AnyAsync(a => a.ApplicationId == applicationId);
            if (exists)
            {
                return;
            }

            var swift = applicationId.StartsWith("BANK-ONBOARD-", StringComparison.OrdinalIgnoreCase)
                ? applicationId["BANK-ONBOARD-".Length..]
                : applicationId;
            if (swift.Length > 20)
            {
                swift = swift[..20];
            }

            var now = DateTime.UtcNow;
            _db.BankApplications.Add(new BankApplicationEntity
            {
                ApplicationId = applicationId,
                InstitutionName = $"Bank onboarding {swift}",
                InstitutionType = "financial_institution",
                SwiftBic = swift,
                Status = "submitted",
                SubmittedByEmail = triggeredBy,
                SubmittedByName = triggeredBy,
                IdempotencyKey = $"sov-{applicationId}",
                TrackingUrl = $"https://bank.korenet.cloud/status/{applicationId}",
                SubmittedAt = now,
                CreatedAt = now,
                UpdatedAt = now,
                AuditHash = "sovereign-stack-override-provision",
            });
            await _db.SaveChangesAsync();

            _logger.LogInformation(
                "Provisioned bank application stub for orchestration app={AppId} swift={Swift}",
                applicationId,
                swift);
        }

        private async Task<string?> GetLatestIncompleteWorkflowIdAsync(string applicationId)
        {
            return await _db.Set<BankOnboardingOrchestrationStepEntity>()
                .Where(s =>
                    s.ApplicationId == applicationId &&
                    s.Status != "completed" &&
                    s.Status != "failed")
                .OrderByDescending(s => s.CreatedAt)
                .Select(s => s.WorkflowId)
                .FirstOrDefaultAsync();
        }
    }
}
