using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.PartnerIntegration;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.PartnerIntegration
{
    public interface IPartnerOrchestrationEngine
    {
        Task<OrchestrationResult> OrchestrateOnboardingAsync(string applicationId);
        Task<OrchestrationResult> OrchestrateCredentialRotationAsync(string partnerId);
        Task<OrchestrationResult> OrchestrateLifecycleAsync(string partnerId, string action);
        Task<PartnerHealthReport> GenerateHealthReportAsync(string partnerId);
        Task<PlatformReport> GeneratePlatformReportAsync();
    }

    public class OrchestrationResult
    {
        public bool Success { get; set; }
        public string Action { get; set; } = string.Empty;
        public List<OrchestrationStep> Steps { get; set; } = new();
        public string Message { get; set; } = string.Empty;
    }

    public class OrchestrationStep
    {
        public string StepName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
    }

    public class PartnerHealthReport
    {
        public string PartnerId { get; set; } = string.Empty;
        public string OrganizationName { get; set; } = string.Empty;
        public string OverallHealth { get; set; } = string.Empty;
        public decimal MaturityScore { get; set; }
        public decimal RiskScore { get; set; }
        public int ActiveIntegrations { get; set; }
        public int ActiveCredentials { get; set; }
        public decimal ComplianceScore { get; set; }
        public List<string> Alerts { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
    }

    public class PlatformReport
    {
        public int TotalPartners { get; set; }
        public int ActivePartners { get; set; }
        public int PendingApplications { get; set; }
        public int TotalIntegrations { get; set; }
        public decimal AvgMaturityScore { get; set; }
        public decimal AvgRiskScore { get; set; }
        public decimal PlatformUptime { get; set; }
        public DateTime GeneratedAt { get; set; }
    }

    public class PartnerOrchestrationEngine : IPartnerOrchestrationEngine
    {
        private readonly FabricDbContext _db;
        private readonly IPartnerVerificationEngine _verificationEngine;
        private readonly IPartnerProvisioningService _provisioningService;
        private readonly IPartnerComplianceService _complianceService;
        private readonly IPartnerMaturityScoringService _maturityService;
        private readonly IPartnerRiskEngine _riskEngine;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<PartnerOrchestrationEngine> _logger;

        public PartnerOrchestrationEngine(
            FabricDbContext db,
            IPartnerVerificationEngine verificationEngine,
            IPartnerProvisioningService provisioningService,
            IPartnerComplianceService complianceService,
            IPartnerMaturityScoringService maturityService,
            IPartnerRiskEngine riskEngine,
            IAuditTrail auditTrail,
            ILogger<PartnerOrchestrationEngine> logger)
        {
            _db = db;
            _verificationEngine = verificationEngine;
            _provisioningService = provisioningService;
            _complianceService = complianceService;
            _maturityService = maturityService;
            _riskEngine = riskEngine;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<OrchestrationResult> OrchestrateOnboardingAsync(string applicationId)
        {
            var steps = new List<OrchestrationStep>();

            var application = await _db.PartnerApplications
                .FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
            if (application == null)
                return new OrchestrationResult { Success = false, Message = "Application not found" };

            steps.Add(new OrchestrationStep { StepName = "validate_application", Status = "started", ExecutedAt = DateTime.UtcNow });

            var verificationResult = await _verificationEngine.RunVerificationAsync(applicationId);
            steps.Add(new OrchestrationStep
            {
                StepName = "verification",
                Status = verificationResult.OverallResult,
                Details = $"Ran {verificationResult.Checks.Count} checks, confidence: {verificationResult.AggregateConfidence:F1}%",
                ExecutedAt = DateTime.UtcNow
            });

            if (verificationResult.OverallResult == "reject")
            {
                application.Status = "rejected";
                application.UpdatedAt = DateTime.UtcNow;
                await _db.SaveChangesAsync();

                return new OrchestrationResult
                {
                    Success = false,
                    Action = "onboarding",
                    Steps = steps,
                    Message = "Application rejected during verification"
                };
            }

            if (verificationResult.OverallResult == "manual_review")
            {
                application.Status = "under_review";
                application.UpdatedAt = DateTime.UtcNow;
                await _db.SaveChangesAsync();

                steps.Add(new OrchestrationStep { StepName = "manual_review_required", Status = "pending", ExecutedAt = DateTime.UtcNow });

                return new OrchestrationResult
                {
                    Success = true,
                    Action = "onboarding",
                    Steps = steps,
                    Message = "Application requires manual review"
                };
            }

            application.Status = "validated";
            application.UpdatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();
            steps.Add(new OrchestrationStep { StepName = "validation_passed", Status = "completed", ExecutedAt = DateTime.UtcNow });

            application.Status = "provisioning";
            await _db.SaveChangesAsync();

            var provisionResult = await _provisioningService.ProvisionPartnerAsync(applicationId);
            steps.Add(new OrchestrationStep
            {
                StepName = "provisioning",
                Status = provisionResult.Success ? "completed" : "failed",
                Details = provisionResult.Success ? $"Partner ID: {provisionResult.PartnerId}" : provisionResult.Message,
                ExecutedAt = DateTime.UtcNow
            });

            if (!provisionResult.Success)
            {
                return new OrchestrationResult { Success = false, Action = "onboarding", Steps = steps, Message = provisionResult.Message };
            }

            await _complianceService.InitializeFrameworkMappingsAsync(provisionResult.PartnerId);
            steps.Add(new OrchestrationStep { StepName = "compliance_init", Status = "completed", ExecutedAt = DateTime.UtcNow });

            await _maturityService.ScorePartnerAsync(provisionResult.PartnerId);
            steps.Add(new OrchestrationStep { StepName = "maturity_scoring", Status = "completed", ExecutedAt = DateTime.UtcNow });

            await _riskEngine.AssessRiskAsync(provisionResult.PartnerId);
            steps.Add(new OrchestrationStep { StepName = "risk_assessment", Status = "completed", ExecutedAt = DateTime.UtcNow });

            await _auditTrail.LogAsync("partner_onboarding_complete", new
            {
                applicationId, partnerId = provisionResult.PartnerId,
                stepCount = steps.Count
            });

            return new OrchestrationResult
            {
                Success = true,
                Action = "onboarding",
                Steps = steps,
                Message = $"Partner onboarded successfully. Partner ID: {provisionResult.PartnerId}"
            };
        }

        public async Task<OrchestrationResult> OrchestrateCredentialRotationAsync(string partnerId)
        {
            var steps = new List<OrchestrationStep>();

            var credentials = await _db.PartnerCredentials
                .Where(c => c.PartnerId == partnerId && c.Status == "active" && c.ExpiresAt < DateTime.UtcNow.AddDays(30))
                .ToListAsync();

            foreach (var cred in credentials)
            {
                await _provisioningService.RotateCredentialAsync(cred.CredentialId);
                steps.Add(new OrchestrationStep
                {
                    StepName = $"rotate_{cred.CredentialType}",
                    Status = "completed",
                    Details = $"Credential {cred.CredentialId} rotated",
                    ExecutedAt = DateTime.UtcNow
                });
            }

            return new OrchestrationResult
            {
                Success = true,
                Action = "credential_rotation",
                Steps = steps,
                Message = $"Rotated {credentials.Count} expiring credentials"
            };
        }

        public async Task<OrchestrationResult> OrchestrateLifecycleAsync(string partnerId, string action)
        {
            var steps = new List<OrchestrationStep>();

            switch (action)
            {
                case "suspend":
                    await _provisioningService.SuspendPartnerAsync(partnerId, "Lifecycle orchestration: suspend");
                    steps.Add(new OrchestrationStep { StepName = "suspend", Status = "completed", ExecutedAt = DateTime.UtcNow });
                    break;

                case "reactivate":
                    await _provisioningService.ReactivatePartnerAsync(partnerId);
                    steps.Add(new OrchestrationStep { StepName = "reactivate", Status = "completed", ExecutedAt = DateTime.UtcNow });
                    break;

                case "reassess":
                    await _riskEngine.AssessRiskAsync(partnerId);
                    await _maturityService.ScorePartnerAsync(partnerId);
                    steps.Add(new OrchestrationStep { StepName = "reassess", Status = "completed", ExecutedAt = DateTime.UtcNow });
                    break;
            }

            return new OrchestrationResult { Success = true, Action = action, Steps = steps, Message = $"Lifecycle action '{action}' completed" };
        }

        public async Task<PartnerHealthReport> GenerateHealthReportAsync(string partnerId)
        {
            var partner = await _db.Partners.FirstOrDefaultAsync(p => p.PartnerId == partnerId);
            if (partner == null)
                throw new InvalidOperationException($"Partner {partnerId} not found");

            var integrations = await _db.PartnerIntegrations.CountAsync(i => i.PartnerId == partnerId && i.Status == "active");
            var credentials = await _db.PartnerCredentials.CountAsync(c => c.PartnerId == partnerId && c.Status == "active");
            var complianceSummary = await _complianceService.GetComplianceSummaryAsync(partnerId);

            return new PartnerHealthReport
            {
                PartnerId = partnerId,
                OrganizationName = partner.OrganizationName,
                OverallHealth = partner.Status,
                MaturityScore = partner.MaturityScore,
                RiskScore = partner.RiskScore,
                ActiveIntegrations = integrations,
                ActiveCredentials = credentials,
                ComplianceScore = complianceSummary.OverallScore,
                GeneratedAt = DateTime.UtcNow
            };
        }

        public async Task<PlatformReport> GeneratePlatformReportAsync()
        {
            var totalPartners = await _db.Partners.CountAsync();
            var activePartners = await _db.Partners.CountAsync(p => p.Status == "active");
            var pendingApps = await _db.PartnerApplications.CountAsync(a => a.Status == "submitted" || a.Status == "under_review");
            var totalIntegrations = await _db.PartnerIntegrations.CountAsync();
            var avgMaturity = totalPartners > 0 ? await _db.Partners.AverageAsync(p => p.MaturityScore) : 0;
            var avgRisk = totalPartners > 0 ? await _db.Partners.AverageAsync(p => p.RiskScore) : 0;

            return new PlatformReport
            {
                TotalPartners = totalPartners,
                ActivePartners = activePartners,
                PendingApplications = pendingApps,
                TotalIntegrations = totalIntegrations,
                AvgMaturityScore = Math.Round(avgMaturity, 2),
                AvgRiskScore = Math.Round(avgRisk, 2),
                PlatformUptime = 99.99m,
                GeneratedAt = DateTime.UtcNow
            };
        }
    }
}
