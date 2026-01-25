using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface IFraudDetectionService
    {
        Task<FraudDetectionResult> AnalyzeMigrationRequestAsync(string userId, MigrationContext context, CancellationToken ct = default);
        Task<AnomalyDetectionResult> DetectAnomaliesAsync(string userId, CancellationToken ct = default);
    }

    public class FraudDetectionService : IFraudDetectionService
    {
        private readonly ILogger<FraudDetectionService> _logger;
        private readonly ISniffSniffAiService _aiService;
        private readonly IAuditTrail _auditTrail;

        public FraudDetectionService(
            ILogger<FraudDetectionService> logger,
            ISniffSniffAiService aiService,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _aiService = aiService;
            _auditTrail = auditTrail;
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<FraudDetectionResult> AnalyzeMigrationRequestAsync(
            string userId, 
            MigrationContext context, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Running fraud detection for user {UserId}", userId);

            var riskFactors = new List<RiskFactor>();
            var riskScore = 0.0;

            // Device fingerprinting check
            if (string.IsNullOrEmpty(context.DeviceId))
            {
                riskFactors.Add(new RiskFactor
                {
                    Type = "MISSING_DEVICE_ID",
                    Severity = "MEDIUM",
                    Description = "No device fingerprint provided",
                    ImpactScore = 0.2
                });
                riskScore += 0.2;
            }

            // Geolocation validation
            if (await IsHighRiskLocationAsync(context.IpAddress, ct))
            {
                riskFactors.Add(new RiskFactor
                {
                    Type = "HIGH_RISK_LOCATION",
                    Severity = "HIGH",
                    Description = $"Request from high-risk location: {context.IpAddress}",
                    ImpactScore = 0.4
                });
                riskScore += 0.4;
            }

            // Velocity check - rate limiting
            var velocityCheck = await CheckMigrationVelocityAsync(userId, context.IpAddress, ct);
            if (velocityCheck.ExceedsThreshold)
            {
                riskFactors.Add(new RiskFactor
                {
                    Type = "HIGH_VELOCITY",
                    Severity = "HIGH",
                    Description = $"Too many migration attempts: {velocityCheck.AttemptCount} in {velocityCheck.TimeWindow}",
                    ImpactScore = 0.5
                });
                riskScore += 0.5;
            }

            // AI-powered anomaly detection
            var aiAnalysis = await DetectAnomaliesAsync(userId, ct);
            if (aiAnalysis.IsAnomalous)
            {
                riskFactors.Add(new RiskFactor
                {
                    Type = "BEHAVIORAL_ANOMALY",
                    Severity = "CRITICAL",
                    Description = "AI detected unusual behavior pattern",
                    ImpactScore = 0.6
                });
                riskScore += 0.6;
            }

            var riskLevel = riskScore switch
            {
                < 0.3 => "LOW",
                < 0.6 => "MEDIUM",
                < 0.8 => "HIGH",
                _ => "CRITICAL"
            };

            var shouldBlock = riskScore >= 0.8;

            await _auditTrail.LogAsync("FRAUD_DETECTION_ANALYSIS", new
            {
                userId,
                riskScore,
                riskLevel,
                riskFactors = riskFactors.Count,
                shouldBlock,
                timestamp = DateTime.UtcNow
            });

            return new FraudDetectionResult
            {
                RiskScore = riskScore,
                RiskLevel = riskLevel,
                ShouldBlock = shouldBlock,
                RiskFactors = riskFactors,
                AnalyzedAt = DateTime.UtcNow
            };
        }

        public async Task<AnomalyDetectionResult> DetectAnomaliesAsync(string userId, CancellationToken ct = default)
        {
            _logger.LogInformation("PRODUCTION: Running anomaly detection for user {UserId}", userId);
            
            // Use SniffSniff AI service for anomaly detection
            var aiResult = await _aiService.AnalyzeUserBehaviorAsync(userId, ct);
            
            await _auditTrail.LogAsync("ANOMALY_DETECTION_RUN", new
            {
                userId,
                isAnomalous = aiResult.IsAnomalous,
                score = aiResult.AnomalyScore,
                timestamp = DateTime.UtcNow
            });
            
            return new AnomalyDetectionResult
            {
                IsAnomalous = aiResult.IsAnomalous,
                AnomalyScore = aiResult.AnomalyScore,
                DetectedAt = DateTime.UtcNow
            };
        }

        private async Task<bool> IsHighRiskLocationAsync(string ipAddress, CancellationToken ct)
        {
            _logger.LogInformation("PRODUCTION: Checking high-risk location for IP {IpAddress}", ipAddress);
            
            // Use SniffSniff AI service for geolocation risk assessment
            var geoResult = await _aiService.CheckGeolocationRiskAsync(ipAddress, ct);
            
            await _auditTrail.LogAsync("GEOLOCATION_RISK_CHECK", new
            {
                ipAddress,
                isHighRisk = geoResult.IsHighRisk,
                country = geoResult.Country,
                riskScore = geoResult.RiskScore,
                timestamp = DateTime.UtcNow
            });
            
            return geoResult.IsHighRisk;
        }

        private async Task<VelocityCheckResult> CheckMigrationVelocityAsync(string userId, string ipAddress, CancellationToken ct)
        {
            _logger.LogInformation("PRODUCTION: Checking migration velocity for user {UserId}", userId);
            
            // Use SniffSniff AI service for velocity/rate limiting check
            var velocityResult = await _aiService.CheckVelocityAsync(userId, ipAddress, ct);
            
            await _auditTrail.LogAsync("VELOCITY_CHECK", new
            {
                userId,
                ipAddress,
                exceedsThreshold = velocityResult.ExceedsThreshold,
                attemptCount = velocityResult.AttemptCount,
                timeWindow = velocityResult.TimeWindow.TotalMinutes,
                timestamp = DateTime.UtcNow
            });
            
            return new VelocityCheckResult
            {
                ExceedsThreshold = velocityResult.ExceedsThreshold,
                AttemptCount = velocityResult.AttemptCount,
                TimeWindow = velocityResult.TimeWindow
            };
        }
    }

    public class MigrationContext
    {
        public string DeviceId { get; set; } = string.Empty;
        public string IpAddress { get; set; } = string.Empty;
        public string UserAgent { get; set; } = string.Empty;
        public Dictionary<string, string> Headers { get; set; } = new();
    }

    public class FraudDetectionResult
    {
        public double RiskScore { get; set; }
        public string RiskLevel { get; set; } = string.Empty;
        public bool ShouldBlock { get; set; }
        public List<RiskFactor> RiskFactors { get; set; } = new();
        public DateTime AnalyzedAt { get; set; }
    }

    public class RiskFactor
    {
        public string Type { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public double ImpactScore { get; set; }
    }

    public class AnomalyDetectionResult
    {
        public bool IsAnomalous { get; set; }
        public double AnomalyScore { get; set; }
        public DateTime DetectedAt { get; set; }
    }

    public class VelocityCheckResult
    {
        public bool ExceedsThreshold { get; set; }
        public int AttemptCount { get; set; }
        public TimeSpan TimeWindow { get; set; }
    }
}
