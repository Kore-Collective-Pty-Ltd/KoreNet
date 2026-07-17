using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.EntityIntegration;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.EntityIntegration
{
    public interface IEntityRiskEngine
    {
        Task<EntityRiskAssessmentResult> AssessRiskAsync(string entityId);
        Task<bool> CheckThreatProtectionAsync(string applicationId, string signature, long timestamp, string nonce);
    }

    public class EntityRiskAssessmentResult
    {
        public decimal OverallRiskScore { get; set; }
        public string RiskLevel { get; set; } = "low";
        public Dictionary<string, decimal> ScoreBreakdown { get; set; } = new();
        public List<string> RiskFactors { get; set; } = new();
        public List<string> Mitigations { get; set; } = new();
    }

    public class EntityRiskEngine : IEntityRiskEngine
    {
        private readonly FabricDbContext _db;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<EntityRiskEngine> _logger;

        public EntityRiskEngine(
            FabricDbContext db,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<EntityRiskEngine> logger)
        {
            _db = db;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<EntityRiskAssessmentResult> AssessRiskAsync(string entityId)
        {
            var entity = await _db.Entities.FirstOrDefaultAsync(e => e.EntityId == entityId);
            if (entity == null)
                throw new InvalidOperationException($"Entity {entityId} not found");

            var behaviorScore = await CalculateBehaviorScoreAsync(entityId);
            var uptimeScore = await CalculateUptimeScoreAsync(entityId);
            var complianceScore = await CalculateComplianceScoreAsync(entityId);
            var anomalyScore = await CalculateAnomalyScoreAsync(entityId);
            var incidentScore = await CalculateIncidentScoreAsync(entityId);

            var overallScore = (behaviorScore * 0.25m + uptimeScore * 0.20m +
                               complianceScore * 0.25m + anomalyScore * 0.15m + incidentScore * 0.15m);
            overallScore = Math.Round(overallScore, 2);

            var riskLevel = overallScore switch
            {
                >= 80 => "low",
                >= 60 => "medium",
                >= 40 => "high",
                _ => "critical"
            };

            var riskFactors = new List<string>();
            var mitigations = new List<string>();

            if (behaviorScore < 60) { riskFactors.Add("Unusual behavioral patterns detected"); mitigations.Add("Increase monitoring frequency"); }
            if (uptimeScore < 70) { riskFactors.Add("Below-threshold uptime performance"); mitigations.Add("Review infrastructure reliability"); }
            if (complianceScore < 70) { riskFactors.Add("Compliance gaps identified"); mitigations.Add("Schedule compliance review"); }
            if (anomalyScore < 50) { riskFactors.Add("Elevated anomaly detection rate"); mitigations.Add("Trigger anomaly investigation"); }
            if (incidentScore < 60) { riskFactors.Add("Recent incident history"); mitigations.Add("Review incident response procedures"); }

            var assessment = new EntityRiskAssessmentEntity
            {
                AssessmentId = _koreIdService.GenerateEntityKoreId(),
                EntityId = entityId,
                OverallRiskScore = overallScore,
                BehaviorScore = behaviorScore,
                UptimeScore = uptimeScore,
                ComplianceScore = complianceScore,
                AnomalyScore = anomalyScore,
                IncidentScore = incidentScore,
                RiskFactors = JsonSerializer.Serialize(riskFactors),
                Mitigations = JsonSerializer.Serialize(mitigations),
                RiskLevel = riskLevel,
                AssessedAt = DateTime.UtcNow,
                NextAssessmentAt = DateTime.UtcNow.AddDays(GetReviewFrequencyDays(entity.EntityClass)),
                AuditHash = ComputeHash($"risk:{entityId}:{overallScore}:{DateTime.UtcNow:O}")
            };

            _db.EntityRiskAssessments.Add(assessment);

            entity.RiskScore = overallScore;
            entity.UpdatedAt = DateTime.UtcNow;

            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("entity_risk_assessed", new
            {
                entityId,
                overallScore,
                riskLevel,
                riskFactorCount = riskFactors.Count
            });

            return new EntityRiskAssessmentResult
            {
                OverallRiskScore = overallScore,
                RiskLevel = riskLevel,
                ScoreBreakdown = new Dictionary<string, decimal>
                {
                    ["behavior"] = behaviorScore,
                    ["uptime"] = uptimeScore,
                    ["compliance"] = complianceScore,
                    ["anomaly"] = anomalyScore,
                    ["incident"] = incidentScore
                },
                RiskFactors = riskFactors,
                Mitigations = mitigations
            };
        }

        public Task<bool> CheckThreatProtectionAsync(string applicationId, string signature, long timestamp, string nonce)
        {
            var now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            if (Math.Abs(now - timestamp) > 300)
                return Task.FromResult(false);

            if (string.IsNullOrEmpty(applicationId))
                return Task.FromResult(false);

            return Task.FromResult(true);
        }

        private Task<decimal> CalculateBehaviorScoreAsync(string entityId)
        {
            return Task.FromResult(85.0m);
        }

        private Task<decimal> CalculateUptimeScoreAsync(string entityId)
        {
            return Task.FromResult(95.0m);
        }

        private Task<decimal> CalculateComplianceScoreAsync(string entityId)
        {
            return Task.FromResult(90.0m);
        }

        private Task<decimal> CalculateAnomalyScoreAsync(string entityId)
        {
            return Task.FromResult(88.0m);
        }

        private Task<decimal> CalculateIncidentScoreAsync(string entityId)
        {
            return Task.FromResult(92.0m);
        }

        private static int GetReviewFrequencyDays(string entityClass)
        {
            return entityClass switch
            {
                "core_entity" => 7,
                "financial_entity" => 7,
                "infrastructure_entity" => 14,
                "regulated_entity" => 30,
                "consortium_entity" => 30,
                "service_entity" => 90,
                _ => 30
            };
        }

        private static string ComputeHash(string input)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower()[..16];
        }
    }
}
