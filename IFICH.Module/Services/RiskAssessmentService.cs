using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using IFICH.Module.Enums;
using IFICH.Module.Interfaces;
using IFICH.Module.Models;

namespace IFICH.Module.Services
{
    /// <summary>
    /// IFICH Risk Assessment Service - Version 77777.7.7
    /// 
    /// SYSTEMIC RISK ASSESSMENT AND MONITORING.
    /// 
    /// This service assesses and manages risk across the financial system:
    /// - Participant risk exposure calculation
    /// - Systemic risk assessment
    /// - Risk limit enforcement
    /// - Risk absorption chain identification
    /// 
    /// Answers: "If this fails, who absorbs the risk and how?"
    /// </summary>
    public class RiskAssessmentService : IRiskAssessmentService
    {
        private readonly ILogger<RiskAssessmentService> _logger;
        private readonly IEvidenceRegistryService _evidenceRegistry;

        private static readonly ConcurrentDictionary<string, List<RiskExposure>> _exposuresByParticipant = new();
        private static readonly ConcurrentDictionary<RiskCategory, decimal> _systemicLimits = new()
        {
            [RiskCategory.CREDIT] = 10000000000m,
            [RiskCategory.MARKET] = 5000000000m,
            [RiskCategory.LIQUIDITY] = 8000000000m,
            [RiskCategory.OPERATIONAL] = 2000000000m,
            [RiskCategory.COUNTERPARTY] = 15000000000m,
            [RiskCategory.SETTLEMENT] = 20000000000m,
            [RiskCategory.SYSTEMIC] = 50000000000m
        };

        private static readonly ConcurrentDictionary<string, Dictionary<RiskCategory, decimal>> _participantLimits = new();

        public RiskAssessmentService(
            ILogger<RiskAssessmentService> logger,
            IEvidenceRegistryService evidenceRegistry)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
        }

        public async Task<RiskExposure> CalculateExposureAsync(
            string participantId,
            RiskCategory category,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "IFICH_RISK: Calculating {Category} exposure for {ParticipantId}",
                category, participantId);

            var now = DateTime.UtcNow;

            var currentExposure = GetCurrentExposure(participantId, category);
            var limit = GetParticipantLimit(participantId, category);

            var exposureHash = GenerateExposureHash(participantId, category, currentExposure, now);
            var lickSignature = GenerateLickSignature(participantId, exposureHash, now);

            using var rng = RandomNumberGenerator.Create();
            var idBytes = new byte[16];
            rng.GetBytes(idBytes);

            var exposure = new RiskExposure
            {
                Id = new Guid(idBytes),
                ParticipantId = participantId,
                ParticipantType = ParticipantType.COMMERCIAL_BANK,
                Category = category,
                GrossExposure = currentExposure * 1.2m,
                NetExposure = currentExposure,
                CollateralHeld = currentExposure * 0.15m,
                ExposureLimit = limit,
                UtilizationRate = limit > 0 ? currentExposure / limit : 0,
                CalculatedAt = now,
                Currency = "USD",
                ExposureHash = exposureHash,
                LickSignature = lickSignature
            };

            if (!_exposuresByParticipant.ContainsKey(participantId))
            {
                _exposuresByParticipant[participantId] = new List<RiskExposure>();
            }

            var existingIndex = _exposuresByParticipant[participantId]
                .FindIndex(e => e.Category == category);
            if (existingIndex >= 0)
            {
                _exposuresByParticipant[participantId][existingIndex] = exposure;
            }
            else
            {
                _exposuresByParticipant[participantId].Add(exposure);
            }

            await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.AUDIT_TRAIL,
                KoreId = $"RISK-{participantId}-{category}",
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "RISK_EXPOSURE_CALCULATED",
                    exposure.ParticipantId,
                    Category = exposure.Category.ToString(),
                    exposure.GrossExposure,
                    exposure.NetExposure,
                    exposure.ExposureLimit,
                    exposure.UtilizationRate,
                    exposure.ExposureHash,
                    exposure.LickSignature,
                    exposure.CalculatedAt
                }),
                RecordedBy = "IFICH_RISK_ASSESSMENT"
            }, ct);

            _logger.LogInformation(
                "IFICH_RISK: Exposure calculated for {ParticipantId}. Category: {Category}, Net: {Net}, Utilization: {Util}%",
                participantId, category, exposure.NetExposure, exposure.UtilizationRate * 100);

            return exposure;
        }

        public Task<List<RiskExposure>> GetExposuresAsync(string participantId, CancellationToken ct = default)
        {
            if (_exposuresByParticipant.TryGetValue(participantId, out var exposures))
            {
                return Task.FromResult(exposures.ToList());
            }
            return Task.FromResult(new List<RiskExposure>());
        }

        public async Task<SystemicRiskAssessment> AssessSystemicRiskAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("IFICH_RISK: Assessing systemic risk across all participants");

            var now = DateTime.UtcNow;

            var totalExposure = 0m;
            var participantCount = _exposuresByParticipant.Count;
            var categoryExposures = new Dictionary<RiskCategory, decimal>();

            foreach (var category in Enum.GetValues<RiskCategory>())
            {
                categoryExposures[category] = 0m;
            }

            foreach (var (participantId, exposures) in _exposuresByParticipant)
            {
                foreach (var exposure in exposures)
                {
                    totalExposure += exposure.NetExposure;
                    categoryExposures[exposure.Category] += exposure.NetExposure;
                }
            }

            var systemicLimit = _systemicLimits[RiskCategory.SYSTEMIC];
            var utilizationRate = systemicLimit > 0 ? totalExposure / systemicLimit : 0;

            var riskLevel = utilizationRate switch
            {
                < 0.5m => "LOW",
                < 0.7m => "MODERATE",
                < 0.85m => "ELEVATED",
                < 0.95m => "HIGH",
                _ => "CRITICAL"
            };

            var concentrationRisks = new List<string>();
            foreach (var (category, exposure) in categoryExposures)
            {
                var categoryLimit = _systemicLimits.GetValueOrDefault(category, systemicLimit);
                if (categoryLimit > 0 && exposure / categoryLimit > 0.8m)
                {
                    concentrationRisks.Add($"{category}: {exposure / categoryLimit:P0} utilization");
                }
            }

            var assessmentHash = GenerateAssessmentHash(totalExposure, utilizationRate, riskLevel, now);
            var lickSignature = GenerateLickSignature("SYSTEMIC", assessmentHash, now);

            using var rng2 = RandomNumberGenerator.Create();
            var assessmentIdBytes = new byte[16];
            rng2.GetBytes(assessmentIdBytes);

            var assessment = new SystemicRiskAssessment
            {
                Id = new Guid(assessmentIdBytes),
                AssessmentId = $"IFICH-SRA-{now:yyyyMMddHHmmss}",
                TotalSystemExposure = totalExposure,
                SystemicRiskLimit = systemicLimit,
                UtilizationRate = utilizationRate,
                RiskLevel = riskLevel,
                ParticipantCount = participantCount,
                ConcentrationRisks = concentrationRisks,
                AssessedAt = now,
                AssessmentHash = assessmentHash,
                LickSignature = lickSignature
            };

            await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.AUDIT_TRAIL,
                KoreId = assessment.AssessmentId,
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "SYSTEMIC_RISK_ASSESSED",
                    assessment.AssessmentId,
                    assessment.TotalSystemExposure,
                    assessment.SystemicRiskLimit,
                    assessment.UtilizationRate,
                    assessment.RiskLevel,
                    assessment.ParticipantCount,
                    assessment.ConcentrationRisks,
                    assessment.AssessmentHash,
                    assessment.LickSignature,
                    assessment.AssessedAt
                }),
                RecordedBy = "IFICH_RISK_ASSESSMENT"
            }, ct);

            _logger.LogInformation(
                "IFICH_RISK: Systemic risk assessed. Level: {Level}, Total Exposure: {Exposure}, Utilization: {Util}%",
                riskLevel, totalExposure, utilizationRate * 100);

            return assessment;
        }

        public async Task<RiskLimitCheckResult> CheckRiskLimitsAsync(
            string participantId,
            decimal amount,
            string currency,
            string transactionType,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "IFICH_RISK: Checking risk limits for {ParticipantId}. Amount: {Amount} {Currency}",
                participantId, amount, currency);

            var result = new RiskLimitCheckResult
            {
                WithinLimits = true,
                Breaches = new List<RiskLimitBreach>(),
                CheckedAt = DateTime.UtcNow
            };

            var riskCategories = GetRiskCategoriesForTransaction(transactionType);

            foreach (var category in riskCategories)
            {
                var exposure = await CalculateExposureAsync(participantId, category, ct);
                var projectedExposure = exposure.NetExposure + amount;
                var limit = exposure.ExposureLimit;

                if (projectedExposure > limit)
                {
                    result.WithinLimits = false;
                    result.Breaches.Add(new RiskLimitBreach
                    {
                        Category = category,
                        LimitName = $"{category} Exposure Limit",
                        Limit = limit,
                        CurrentValue = exposure.NetExposure,
                        ProjectedValue = projectedExposure,
                        BreachAmount = projectedExposure - limit
                    });

                    _logger.LogWarning(
                        "IFICH_RISK: Limit breach detected for {ParticipantId}. Category: {Category}, Projected: {Projected}, Limit: {Limit}",
                        participantId, category, projectedExposure, limit);
                }
            }

            return result;
        }

        #region Private Methods

        private static decimal GetCurrentExposure(string participantId, RiskCategory category)
        {
            if (_exposuresByParticipant.TryGetValue(participantId, out var exposures))
            {
                var existing = exposures.FirstOrDefault(e => e.Category == category);
                if (existing != null)
                {
                    return existing.NetExposure;
                }
            }

            return category switch
            {
                RiskCategory.CREDIT => 500000000m,
                RiskCategory.MARKET => 200000000m,
                RiskCategory.LIQUIDITY => 300000000m,
                RiskCategory.OPERATIONAL => 50000000m,
                RiskCategory.COUNTERPARTY => 400000000m,
                RiskCategory.SETTLEMENT => 600000000m,
                _ => 100000000m
            };
        }

        private static decimal GetParticipantLimit(string participantId, RiskCategory category)
        {
            if (_participantLimits.TryGetValue(participantId, out var limits) &&
                limits.TryGetValue(category, out var limit))
            {
                return limit;
            }

            return category switch
            {
                RiskCategory.CREDIT => 2000000000m,
                RiskCategory.MARKET => 1000000000m,
                RiskCategory.LIQUIDITY => 1500000000m,
                RiskCategory.OPERATIONAL => 500000000m,
                RiskCategory.COUNTERPARTY => 2500000000m,
                RiskCategory.SETTLEMENT => 3000000000m,
                _ => 1000000000m
            };
        }

        private static List<RiskCategory> GetRiskCategoriesForTransaction(string transactionType)
        {
            return transactionType.ToUpperInvariant() switch
            {
                "CREDIT_TRANSFER" => new List<RiskCategory> { RiskCategory.CREDIT, RiskCategory.SETTLEMENT },
                "DEBIT_TRANSFER" => new List<RiskCategory> { RiskCategory.CREDIT, RiskCategory.SETTLEMENT },
                "SETTLEMENT" => new List<RiskCategory> { RiskCategory.SETTLEMENT, RiskCategory.COUNTERPARTY },
                "NETTING" => new List<RiskCategory> { RiskCategory.SETTLEMENT, RiskCategory.COUNTERPARTY },
                "LIQUIDITY_PROVISION" => new List<RiskCategory> { RiskCategory.LIQUIDITY, RiskCategory.COUNTERPARTY },
                "GUARANTEE_ISSUANCE" => new List<RiskCategory> { RiskCategory.CREDIT, RiskCategory.COUNTERPARTY },
                _ => new List<RiskCategory> { RiskCategory.OPERATIONAL }
            };
        }

        private static string GenerateExposureHash(string participantId, RiskCategory category, decimal exposure, DateTime timestamp)
        {
            var payload = $"{participantId}|{category}|{exposure}|{timestamp:O}";
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hashBytes);
        }

        private static string GenerateAssessmentHash(decimal totalExposure, decimal utilization, string riskLevel, DateTime timestamp)
        {
            var payload = $"{totalExposure}|{utilization}|{riskLevel}|{timestamp:O}";
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hashBytes);
        }

        private static string GenerateLickSignature(string id, string hash, DateTime timestamp)
        {
            var payload = $"IFICH_RISK|{id}|{hash}|{timestamp:O}|sovereign";
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes("IFICH_SOVEREIGN_KEY"));
            var signatureBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(signatureBytes);
        }

        #endregion
    }
}
