using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    public class FraudScoringService : IFraudScoringService
    {
        private readonly ILogger<FraudScoringService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreOmniOrchestrationClient _omniClient;

        public FraudScoringService(
            ILogger<FraudScoringService> logger,
            IAuditTrail auditTrail,
            IKoreOmniOrchestrationClient omniClient)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _omniClient = omniClient;
        }

        public async Task<FraudScoringResult> CalculateFraudScoreAsync(FraudScoringRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("Calculating fraud score for transaction {TransactionId} with amount {Amount} {Currency}",
                request.TransactionId, request.Amount, request.Currency);

            await _omniClient.PublishEventAsync(new KoreOmniEvent
            {
                KoreId = request.KoreId,
                ServiceName = "FraudScoringService",
                ModuleName = "Common.Fabric",
                OperationType = "fraud.scoring.started",
                Status = "PROCESSING",
                Amount = (double)request.Amount,
                Currency = request.Currency,
                RequiresAIAnalysis = true
            }, ct);

            var result = new FraudScoringResult
            {
                TransactionId = request.TransactionId
            };

            double score = 0.0;

            if (request.Amount > 100000) { score += 0.25; result.RiskFactors.Add("LARGE_AMOUNT"); }
            if (request.Amount > 1000000) { score += 0.35; result.RiskFactors.Add("VERY_LARGE_AMOUNT"); }
            if (request.Amount > 10000000) { score += 0.20; result.RiskFactors.Add("ULTRA_HIGH_VALUE"); }

            var hourOfDay = request.Timestamp.Hour;
            if (hourOfDay < 6 || hourOfDay > 22)
            {
                score += 0.15;
                result.RiskFactors.Add("OFF_HOURS_TRANSACTION");
            }

            if (request.Timestamp.DayOfWeek == DayOfWeek.Saturday || request.Timestamp.DayOfWeek == DayOfWeek.Sunday)
            {
                score += 0.10;
                result.RiskFactors.Add("WEEKEND_TRANSACTION");
            }

            var highRiskCountries = new[] { "AF", "IR", "KP", "SY", "MM", "VE" };
            if (highRiskCountries.Contains(request.CountryCode))
            {
                score += 0.30;
                result.RiskFactors.Add("HIGH_RISK_JURISDICTION");
            }

            if (request.Metadata.ContainsKey("velocity_score"))
            {
                var velocityScore = Convert.ToDouble(request.Metadata["velocity_score"]);
                if (velocityScore > 0.7)
                {
                    score += velocityScore * 0.25;
                    result.RiskFactors.Add("HIGH_VELOCITY");
                    result.DetectedPatterns.Add("VELOCITY_ANOMALY");
                }
            }

            if (request.Metadata.ContainsKey("new_beneficiary") && (bool)request.Metadata["new_beneficiary"])
            {
                score += 0.15;
                result.RiskFactors.Add("NEW_BENEFICIARY");
                result.DetectedPatterns.Add("FIRST_TIME_RECIPIENT");
            }

            result.FraudScore = Math.Min(1.0, score);
            result.RiskLevel = DetermineRiskLevel(result.FraudScore);
            result.RequiresManualReview = result.FraudScore > 0.7;
            result.Recommendation = GenerateRecommendation(result.FraudScore, result.RiskFactors);

            result.FeatureScores["amount_score"] = request.Amount > 100000 ? 0.25 : 0.0;
            result.FeatureScores["time_score"] = (hourOfDay < 6 || hourOfDay > 22) ? 0.15 : 0.0;
            result.FeatureScores["country_score"] = highRiskCountries.Contains(request.CountryCode) ? 0.30 : 0.0;

            await _auditTrail.LogAsync("FraudScoringCompleted", new
            {
                transactionId = request.TransactionId,
                koreId = request.KoreId,
                fraudScore = result.FraudScore,
                riskLevel = result.RiskLevel,
                requiresReview = result.RequiresManualReview
            });

            await _omniClient.PublishEventAsync(new KoreOmniEvent
            {
                KoreId = request.KoreId,
                ServiceName = "FraudScoringService",
                ModuleName = "Common.Fabric",
                OperationType = "fraud.scoring.completed",
                Status = "COMPLETED",
                Amount = (double)request.Amount,
                Currency = request.Currency,
                RiskScore = result.FraudScore,
                Outcome = result.Recommendation
            }, ct);

            return result;
        }

        public async Task<FraudScoringResult> AnalyzeTransactionPatternAsync(string koreId, List<TransactionPattern> recentTransactions, CancellationToken ct = default)
        {
            _logger.LogInformation("Analyzing transaction patterns for KoreId {KoreId} with {Count} recent transactions",
                koreId, recentTransactions.Count);

            var result = new FraudScoringResult
            {
                TransactionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"
            };

            if (!recentTransactions.Any())
            {
                result.FraudScore = 0.0;
                result.RiskLevel = "MINIMAL";
                result.Recommendation = "APPROVE";
                return result;
            }

            var amounts = recentTransactions.Select(t => (double)t.Amount).ToList();
            var avgAmount = amounts.Average();
            var stdDev = CalculateStandardDeviation(amounts);

            var recentAmount = (double)recentTransactions.Last().Amount;
            if (Math.Abs(recentAmount - avgAmount) > 2 * stdDev)
            {
                result.DetectedPatterns.Add("AMOUNT_DEVIATION");
                result.RiskFactors.Add("UNUSUAL_AMOUNT");
            }

            var timeGaps = new List<double>();
            for (int i = 1; i < recentTransactions.Count; i++)
            {
                var gap = (recentTransactions[i].Timestamp - recentTransactions[i - 1].Timestamp).TotalHours;
                timeGaps.Add(gap);
            }

            if (timeGaps.Any() && timeGaps.Average() < 1.0)
            {
                result.DetectedPatterns.Add("HIGH_FREQUENCY");
                result.RiskFactors.Add("RAPID_SUCCESSION");
            }

            var uniqueCurrencies = recentTransactions.Select(t => t.Currency).Distinct().Count();
            if (uniqueCurrencies > 3)
            {
                result.DetectedPatterns.Add("MULTI_CURRENCY");
                result.RiskFactors.Add("DIVERSE_CURRENCIES");
            }

            result.FraudScore = Math.Min(1.0, result.RiskFactors.Count * 0.2);
            result.RiskLevel = DetermineRiskLevel(result.FraudScore);
            result.RequiresManualReview = result.FraudScore > 0.6;
            result.Recommendation = GenerateRecommendation(result.FraudScore, result.RiskFactors);

            return result;
        }

        private string DetermineRiskLevel(double fraudScore)
        {
            return fraudScore switch
            {
                >= 0.8 => "CRITICAL",
                >= 0.6 => "HIGH",
                >= 0.4 => "MEDIUM",
                >= 0.2 => "LOW",
                _ => "MINIMAL"
            };
        }

        private string GenerateRecommendation(double fraudScore, List<string> riskFactors)
        {
            if (fraudScore >= 0.8) return "BLOCK";
            if (fraudScore >= 0.6) return "MANUAL_REVIEW";
            if (fraudScore >= 0.4) return "ENHANCED_MONITORING";
            if (riskFactors.Any()) return "STANDARD_MONITORING";
            return "APPROVE";
        }

        private double CalculateStandardDeviation(List<double> values)
        {
            if (values.Count < 2) return 0;
            var avg = values.Average();
            var sumOfSquares = values.Sum(v => Math.Pow(v - avg, 2));
            return Math.Sqrt(sumOfSquares / (values.Count - 1));
        }
    }
}
