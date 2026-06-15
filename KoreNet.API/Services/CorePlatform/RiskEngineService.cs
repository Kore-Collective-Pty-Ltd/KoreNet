using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities.CorePlatform;

namespace KoreNet.API.Services.CorePlatform
{
    public interface IRiskEngineService
    {
        Task<RiskAssessmentEntity> AssessRiskAsync(string tenantId, string subjectType, string subjectId, decimal jurisdictionScore, decimal behaviorScore, decimal anomalyScore, decimal documentScore, decimal ipReputationScore);
        Task<RiskAssessmentEntity?> GetAssessmentAsync(string assessmentId);
        Task<RiskAssessmentEntity[]> GetAssessmentsAsync(string tenantId, string? decision = null);
        Task<object> GetRiskDashboardAsync(string tenantId);
    }

    public class RiskEngineService : IRiskEngineService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<RiskEngineService> _logger;

        public RiskEngineService(FabricDbContext db, ILogger<RiskEngineService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<RiskAssessmentEntity> AssessRiskAsync(string tenantId, string subjectType, string subjectId, decimal jurisdictionScore, decimal behaviorScore, decimal anomalyScore, decimal documentScore, decimal ipReputationScore)
        {
            var overall = (jurisdictionScore * 0.25m) + (behaviorScore * 0.20m) + (anomalyScore * 0.20m) + (documentScore * 0.20m) + (ipReputationScore * 0.15m);
            var decision = overall switch
            {
                >= 80 => "approve",
                >= 50 => "review",
                _ => "reject"
            };

            var factors = JsonSerializer.Serialize(new
            {
                jurisdiction = new { score = jurisdictionScore, weight = 0.25 },
                behavior = new { score = behaviorScore, weight = 0.20 },
                anomaly = new { score = anomalyScore, weight = 0.20 },
                document = new { score = documentScore, weight = 0.20 },
                ipReputation = new { score = ipReputationScore, weight = 0.15 }
            });

            var recommendations = JsonSerializer.Serialize(decision switch
            {
                "reject" => new[] { "Enhanced due diligence required", "Manual review by compliance team", "Request additional documentation" },
                "review" => new[] { "Secondary verification recommended", "Monitor for 30 days" },
                _ => new[] { "Standard onboarding path" }
            });

            var assessment = new RiskAssessmentEntity
            {
                AssessmentId = $"RSK-{Guid.NewGuid():N}"[..32],
                TenantId = tenantId,
                SubjectType = subjectType,
                SubjectId = subjectId,
                OverallRiskScore = Math.Round(overall, 2),
                JurisdictionScore = jurisdictionScore,
                BehaviorScore = behaviorScore,
                AnomalyScore = anomalyScore,
                DocumentScore = documentScore,
                IpReputationScore = ipReputationScore,
                Decision = decision,
                Factors = factors,
                Recommendations = recommendations,
                AuditHash = ComputeHash(tenantId, subjectId)
            };

            _db.Set<RiskAssessmentEntity>().Add(assessment);
            await _db.SaveChangesAsync();
            _logger.LogInformation("Risk assessed: {AssessmentId} decision={Decision} score={Score}", assessment.AssessmentId, decision, overall);
            return assessment;
        }

        public async Task<RiskAssessmentEntity?> GetAssessmentAsync(string assessmentId)
        {
            return await _db.Set<RiskAssessmentEntity>().FindAsync(assessmentId);
        }

        public async Task<RiskAssessmentEntity[]> GetAssessmentsAsync(string tenantId, string? decision = null)
        {
            var query = _db.Set<RiskAssessmentEntity>().Where(a => a.TenantId == tenantId);
            if (!string.IsNullOrEmpty(decision)) query = query.Where(a => a.Decision == decision);
            return await query.OrderByDescending(a => a.AssessedAt).ToArrayAsync();
        }

        public async Task<object> GetRiskDashboardAsync(string tenantId)
        {
            var total = await _db.Set<RiskAssessmentEntity>().CountAsync(a => a.TenantId == tenantId);
            var approved = await _db.Set<RiskAssessmentEntity>().CountAsync(a => a.TenantId == tenantId && a.Decision == "approve");
            var reviews = await _db.Set<RiskAssessmentEntity>().CountAsync(a => a.TenantId == tenantId && a.Decision == "review");
            var rejected = await _db.Set<RiskAssessmentEntity>().CountAsync(a => a.TenantId == tenantId && a.Decision == "reject");
            var avgScore = total > 0 ? await _db.Set<RiskAssessmentEntity>().Where(a => a.TenantId == tenantId).AverageAsync(a => a.OverallRiskScore) : 0;
            return new { totalAssessments = total, approvedCount = approved, reviewCount = reviews, rejectedCount = rejected, averageRiskScore = Math.Round(avgScore, 2) };
        }

        private static string ComputeHash(string tenantId, string subjectId)
        {
            using var sha = System.Security.Cryptography.SHA256.Create();
            var input = $"{tenantId}:{subjectId}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}
