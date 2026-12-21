using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.UnifiedOnboarding;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Onboarding.Reporting
{
    public class OnboardingPipelineKpis
    {
        public int TotalCases { get; set; }
        public Dictionary<string, int> CasesByState { get; set; } = new();
        public Dictionary<string, int> CasesByEntityType { get; set; } = new();
        public double AverageApprovalLatencyHours { get; set; }
        public double AverageProvisioningLatencyHours { get; set; }
        public int ActivatedLast30Days { get; set; }
        public int RejectedLast30Days { get; set; }
        public int RolledBackLast30Days { get; set; }
        public decimal AverageRiskScore { get; set; }
        public Dictionary<string, int> CasesByRiskTier { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
    }

    public class IntegrationHealthReport
    {
        public string CaseId { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        public Dictionary<string, string> StepStatuses { get; set; } = new();
        public int CompletedSteps { get; set; }
        public int TotalSteps { get; set; }
        public int FailedSteps { get; set; }
        public double CompletionPercentage { get; set; }
    }

    public class GoLiveReadinessReport
    {
        public string CaseId { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public bool IdentityRbacVerified { get; set; }
        public bool CredentialsScopedRotated { get; set; }
        public bool NegotiatedContractApplied { get; set; }
        public bool IntegrationsValidated { get; set; }
        public bool MonitoringDashboardsLive { get; set; }
        public bool AlertsTested { get; set; }
        public bool FailoverReplayTested { get; set; }
        public bool AllGatesPassed { get; set; }
        public List<string> BlockingIssues { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
    }

    public interface IOnboardingReportingService
    {
        Task<OnboardingPipelineKpis> GetPipelineKpisAsync();
        Task<IntegrationHealthReport> GetIntegrationHealthAsync(string caseId);
        Task<GoLiveReadinessReport> GetGoLiveReadinessAsync(string caseId);
        Task<List<OnboardingCaseEntity>> GetCasesPendingReviewAsync();
    }

    public sealed class OnboardingReportingService : IOnboardingReportingService
    {
        private readonly FabricDbContext _db;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<OnboardingReportingService> _logger;

        public OnboardingReportingService(
            FabricDbContext db,
            IAuditTrail auditTrail,
            ILogger<OnboardingReportingService> logger)
        {
            _db = db;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<OnboardingPipelineKpis> GetPipelineKpisAsync()
        {
            var cases = await _db.OnboardingCases.ToListAsync();
            var thirtyDaysAgo = DateTime.UtcNow.AddDays(-30);

            var kpis = new OnboardingPipelineKpis
            {
                TotalCases = cases.Count,
                CasesByState = cases.GroupBy(c => c.State.ToString())
                    .ToDictionary(g => g.Key, g => g.Count()),
                CasesByEntityType = cases.GroupBy(c => c.EntityType.ToString())
                    .ToDictionary(g => g.Key, g => g.Count()),
                ActivatedLast30Days = cases.Count(c => c.State == OnboardingState.ACTIVATED && c.ActivatedAt >= thirtyDaysAgo),
                RejectedLast30Days = cases.Count(c => c.State == OnboardingState.REJECTED && c.UpdatedAt >= thirtyDaysAgo),
                RolledBackLast30Days = cases.Count(c => c.State == OnboardingState.ROLLED_BACK && c.RolledBackAt >= thirtyDaysAgo),
                AverageRiskScore = cases.Count > 0 ? cases.Average(c => c.RiskScore) : 0,
                CasesByRiskTier = cases.GroupBy(c => c.RiskTier.ToString())
                    .ToDictionary(g => g.Key, g => g.Count()),
                GeneratedAt = DateTime.UtcNow
            };

            var approvedCases = cases.Where(c => c.SubmittedAt.HasValue && c.ApprovedAt.HasValue).ToList();
            kpis.AverageApprovalLatencyHours = approvedCases.Count > 0
                ? approvedCases.Average(c => (c.ApprovedAt!.Value - c.SubmittedAt!.Value).TotalHours) : 0;

            var provisionedCases = cases.Where(c => c.ApprovedAt.HasValue && c.ProvisionedAt.HasValue).ToList();
            kpis.AverageProvisioningLatencyHours = provisionedCases.Count > 0
                ? provisionedCases.Average(c => (c.ProvisionedAt!.Value - c.ApprovedAt!.Value).TotalHours) : 0;

            return kpis;
        }

        public async Task<IntegrationHealthReport> GetIntegrationHealthAsync(string caseId)
        {
            var caseEntity = await _db.OnboardingCases.FirstOrDefaultAsync(c => c.CaseId == caseId);
            if (caseEntity == null)
                throw new InvalidOperationException($"Case {caseId} not found");

            var tasks = await _db.OnboardingTasks
                .Where(t => t.CaseId == caseId)
                .OrderBy(t => t.StepOrder)
                .ToListAsync();

            return new IntegrationHealthReport
            {
                CaseId = caseId,
                EntityName = caseEntity.EntityName,
                StepStatuses = tasks.ToDictionary(t => t.StepName, t => t.Status),
                CompletedSteps = tasks.Count(t => t.Status == "completed"),
                TotalSteps = tasks.Count,
                FailedSteps = tasks.Count(t => t.Status == "failed"),
                CompletionPercentage = tasks.Count > 0
                    ? (double)tasks.Count(t => t.Status == "completed") / tasks.Count * 100 : 0
            };
        }

        public async Task<GoLiveReadinessReport> GetGoLiveReadinessAsync(string caseId)
        {
            var caseEntity = await _db.OnboardingCases.FirstOrDefaultAsync(c => c.CaseId == caseId);
            if (caseEntity == null)
                throw new InvalidOperationException($"Case {caseId} not found");

            var tasks = await _db.OnboardingTasks
                .Where(t => t.CaseId == caseId)
                .ToListAsync();

            var completedStepNames = tasks
                .Where(t => t.Status == "completed")
                .Select(t => t.StepName)
                .ToHashSet();

            var artifacts = await _db.OnboardingArtifacts
                .Where(a => a.CaseId == caseId && a.ArtifactType == "capability_contract")
                .AnyAsync();

            var report = new GoLiveReadinessReport
            {
                CaseId = caseId,
                EntityName = caseEntity.EntityName,
                EntityType = caseEntity.EntityType.ToString(),
                IdentityRbacVerified = completedStepNames.Contains("VerifyIdentityAndDomain")
                    && completedStepNames.Contains("CreateAdminUser"),
                CredentialsScopedRotated = completedStepNames.Contains("IssueCredentials"),
                NegotiatedContractApplied = artifacts,
                IntegrationsValidated = completedStepNames.Contains("IntegrateRailsOrIntegration"),
                MonitoringDashboardsLive = completedStepNames.Contains("EnableMonitoring"),
                AlertsTested = completedStepNames.Contains("EnableMonitoring"),
                FailoverReplayTested = completedStepNames.Contains("GoLiveGateVerification"),
                GeneratedAt = DateTime.UtcNow
            };

            report.AllGatesPassed = report.IdentityRbacVerified
                && report.CredentialsScopedRotated
                && report.NegotiatedContractApplied
                && report.IntegrationsValidated
                && report.MonitoringDashboardsLive
                && report.AlertsTested;

            if (!report.IdentityRbacVerified) report.BlockingIssues.Add("Identity and RBAC not verified");
            if (!report.CredentialsScopedRotated) report.BlockingIssues.Add("Credentials not scoped/rotated");
            if (!report.NegotiatedContractApplied) report.BlockingIssues.Add("No capability contract applied");
            if (!report.IntegrationsValidated) report.BlockingIssues.Add("Integrations not validated");
            if (!report.MonitoringDashboardsLive) report.BlockingIssues.Add("Monitoring dashboards not live");

            return report;
        }

        public async Task<List<OnboardingCaseEntity>> GetCasesPendingReviewAsync()
        {
            return await _db.OnboardingCases
                .Where(c => c.State == OnboardingState.UNDER_REVIEW
                    || c.State == OnboardingState.NEGOTIATING)
                .OrderBy(c => c.SubmittedAt)
                .ToListAsync();
        }
    }
}
