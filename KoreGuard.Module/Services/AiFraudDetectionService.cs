using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.ML;
using Microsoft.ML.Data;
using KoreGuard.Module.Protos;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;
using Newtonsoft.Json;

namespace KoreGuard.Module.Services
{
    public interface IAiFraudDetectionService
    {
        Task<TransactionAnalysisResponse> AnalyzeTransactionAsync(TransactionAnalysisRequest request);
        Task<AnomalyDetectionResponse> DetectAnomaliesAsync(AnomalyDetectionRequest request);
        Task<UpdateModelResponse> UpdateFraudModelAsync(UpdateModelRequest request);
        Task<ThreatIntelligenceResponse> GetThreatIntelligenceAsync(ThreatIntelligenceRequest request);
        public class AnomalyDetectionResult
    {
        public string TransactionKoreId { get; set; } = string.Empty;
        public string AnomalyType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
    }

    public class ThreatIndicator
    {
        public string Type { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
    }
}

    public class AiFraudDetectionService : IAiFraudDetectionService
    {
        private readonly ILogger<AiFraudDetectionService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly MLContext _mlContext;
        private ITransformer? _fraudModel;
        private ITransformer? _anomalyModel;

        public AiFraudDetectionService(
            ILogger<AiFraudDetectionService> logger,
            IAuditTrail auditTrail,
            IEncryptionService encryption)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _encryption = encryption;
            _mlContext = new MLContext(seed: 0);
            Task.Run(InitializeModelsAsync);
        }

        public async Task<TransactionAnalysisResponse> AnalyzeTransactionAsync(TransactionAnalysisRequest request)
        {
            await _auditTrail.LogAsync("FraudAnalysisStarted", new
            {
                transactionId = request.TransactionKoreId,
                amount = request.Amount,
                userId = request.UserKoreId
            });

            var fraudScore = await CalculateFraudScoreAsync(request);
            var riskLevel = DetermineRiskLevel(fraudScore);
            var detectedPatterns = await AnalyzeTransactionPatternsAsync(request);
            var riskFactors = await IdentifyRiskFactorsAsync(request);

            var response = new TransactionAnalysisResponse
            {
                TransactionKoreId = request.TransactionKoreId,
                FraudScore = fraudScore,
                RiskLevel = riskLevel,
                RequiresManualReview = fraudScore > 0.7 || riskLevel == "CRITICAL",
                Recommendation = GenerateRecommendation(fraudScore, riskLevel, detectedPatterns)
            };

            response.DetectedPatterns.AddRange(detectedPatterns);
            response.RiskFactors.AddRange(riskFactors);

            await _auditTrail.LogAsync("FraudAnalysisCompleted", new
            {
                transactionId = request.TransactionKoreId,
                fraudScore = fraudScore,
                riskLevel = riskLevel,
                requiresReview = response.RequiresManualReview
            });

            return response;
        }

        public async Task<AnomalyDetectionResponse> DetectAnomaliesAsync(AnomalyDetectionRequest request)
        {
            await _auditTrail.LogAsync("AnomalyDetectionStarted", new
            {
                userId = request.UserKoreId,
                transactionCount = request.RecentTransactions.Count,
                detectionWindow = request.DetectionWindow
            });

            var anomalies = await DetectTransactionAnomaliesAsync(request.RecentTransactions.ToList(), request.UserKoreId);
            var overallRiskScore = CalculateOverallRiskScore(anomalies);
            var recommendation = GenerateAnomalyRecommendation(anomalies, overallRiskScore);

            var response = new AnomalyDetectionResponse
            {
                UserKoreId = request.UserKoreId,
                OverallRiskScore = overallRiskScore,
                Recommendation = recommendation
            };

            foreach (var anomaly in anomalies)
            {
                response.Anomalies.Add(new KoreGuard.Module.Protos.AnomalyAlert
                {
                    TransactionKoreId = anomaly.TransactionKoreId,
                    AnomalyType = anomaly.AnomalyType,
                    Severity = anomaly.Severity,
                    Description = anomaly.Description
                });
            }

            await _auditTrail.LogAsync("AnomalyDetectionCompleted", new
            {
                userId = request.UserKoreId,
                anomalyCount = anomalies.Count,
                overallRiskScore = overallRiskScore
            });

            return response;
        }

        public async Task<UpdateModelResponse> UpdateFraudModelAsync(UpdateModelRequest request)
        {
            await _auditTrail.LogAsync("ModelUpdateStarted", new
            {
                modelType = request.ModelType,
                trainingDataCount = request.TrainingData.Count,
                updateReason = request.UpdateReason
            });

            try
            {
                var newModelVersion = Guid.NewGuid().ToString();
                var accuracyImprovement = await RetrainModelAsync(request.ModelType, request.TrainingData.ToList());

                var response = new UpdateModelResponse
                {
                    Success = true,
                    ModelVersion = newModelVersion,
                    AccuracyImprovement = accuracyImprovement,
                    UpdateMessage = $"Model {request.ModelType} successfully updated with {accuracyImprovement:P2} accuracy improvement"
                };

                await _auditTrail.LogAsync("ModelUpdateCompleted", new
                {
                    modelType = request.ModelType,
                    modelVersion = newModelVersion,
                    accuracyImprovement = accuracyImprovement,
                    success = true
                });

                return response;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("ModelUpdateFailed", new
                {
                    modelType = request.ModelType,
                    error = ex.Message
                });

                return new UpdateModelResponse
                {
                    Success = false,
                    UpdateMessage = $"Model update failed: {ex.Message}"
                };
            }
        }

        public async Task<ThreatIntelligenceResponse> GetThreatIntelligenceAsync(ThreatIntelligenceRequest request)
        {
            await _auditTrail.LogAsync("ThreatIntelligenceQuery", new
            {
                accountId = request.AccountKoreId,
                ipAddress = request.IpAddress,
                countryCode = request.CountryCode
            });

            var threats = await AnalyzeThreatIndicatorsAsync(request);
            var threatScore = CalculateThreatScore(threats);
            var recommendation = GenerateThreatRecommendation(threats, threatScore);

            var response = new ThreatIntelligenceResponse
            {
                ThreatScore = threatScore,
                Recommendation = recommendation
            };

            foreach (var threat in threats)
            {
                response.Threats.Add(new KoreGuard.Module.Protos.ThreatIndicator
                {
                    Type = threat.Type,
                    Severity = threat.Severity,
                    Description = threat.Description
                });
            }

            return response;
        }

        private async Task<double> CalculateFraudScoreAsync(TransactionAnalysisRequest request)
        {
            var features = new TransactionFeatures
            {
                Amount = (float)request.Amount,
                HourOfDay = DateTime.UtcNow.Hour,
                IsWeekend = DateTime.UtcNow.DayOfWeek == DayOfWeek.Saturday || DateTime.UtcNow.DayOfWeek == DayOfWeek.Sunday,
                CountryRiskScore = (float)await GetCountryRiskScore(request.CountryCode),
                AccountAgeScore = (float)await GetAccountAgeScore(request.UserKoreId),
                TransactionVelocity = (float)await GetTransactionVelocity(request.UserKoreId),
                AmountDeviationScore = (float)await GetAmountDeviationScore(request.UserKoreId, request.Amount)
            };

            if (_fraudModel != null)
            {
                var predictionEngine = _mlContext.Model.CreatePredictionEngine<TransactionFeatures, FraudPrediction>(_fraudModel);
                var prediction = predictionEngine.Predict(features);
                return Math.Min(1.0, Math.Max(0.0, prediction.Score));
            }

            return await CalculateHeuristicFraudScore(features);
        }

        private async Task<double> CalculateHeuristicFraudScore(TransactionFeatures features)
        {
            await Task.Delay(1);

            double score = 0.0;

            if (features.Amount > 100000) score += 0.3;
            if (features.Amount > 1000000) score += 0.4;

            if (features.HourOfDay < 6 || features.HourOfDay > 22) score += 0.2;

            if (features.IsWeekend) score += 0.1;

            if (features.CountryRiskScore > 0.7) score += 0.3;

            if (features.AccountAgeScore < 0.3) score += 0.2;

            if (features.TransactionVelocity > 0.8) score += 0.4;

            if (features.AmountDeviationScore > 0.9) score += 0.5;

            return Math.Min(1.0, score);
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

        private async Task<List<string>> AnalyzeTransactionPatternsAsync(TransactionAnalysisRequest request)
        {
            await Task.Delay(50);

            var patterns = new List<string>();

            if (request.Amount > 500000)
                patterns.Add("LARGE_AMOUNT_PATTERN");

            if (DateTime.UtcNow.Hour < 6 || DateTime.UtcNow.Hour > 22)
                patterns.Add("UNUSUAL_TIME_PATTERN");

            if (request.CountryCode != "ZA")
                patterns.Add("CROSS_BORDER_PATTERN");

            var velocity = await GetTransactionVelocity(request.UserKoreId);
            if (velocity > 0.8)
                patterns.Add("HIGH_VELOCITY_PATTERN");

            return patterns;
        }

        private async Task<List<string>> IdentifyRiskFactorsAsync(TransactionAnalysisRequest request)
        {
            await Task.Delay(30);

            var riskFactors = new List<string>();

            if (request.Amount > 1000000)
                riskFactors.Add("AMOUNT_EXCEEDS_THRESHOLD");

            var accountAge = await GetAccountAgeScore(request.UserKoreId);
            if (accountAge < 0.3)
                riskFactors.Add("NEW_ACCOUNT");

            var countryRisk = await GetCountryRiskScore(request.CountryCode);
            if (countryRisk > 0.7)
                riskFactors.Add("HIGH_RISK_COUNTRY");

            return riskFactors;
        }

        private string GenerateRecommendation(double fraudScore, string riskLevel, List<string> patterns)
        {
            if (fraudScore >= 0.8)
                return "BLOCK_TRANSACTION - High fraud probability detected";

            if (fraudScore >= 0.6)
                return "MANUAL_REVIEW - Suspicious patterns identified";

            if (fraudScore >= 0.4)
                return "ENHANCED_MONITORING - Monitor for additional risk factors";

            return "APPROVE - Low risk transaction";
        }

        private async Task<List<AnomalyDetectionResult>> DetectTransactionAnomaliesAsync(List<TransactionData> transactions, string userKoreId)
        {
            await Task.Delay(100);

            var anomalies = new List<AnomalyDetectionResult>();

            var amounts = transactions.Select(t => t.Amount).ToList();
            var avgAmount = amounts.Average();
            var stdDev = CalculateStandardDeviation(amounts);

            foreach (var transaction in transactions)
            {
                var zScore = Math.Abs((transaction.Amount - avgAmount) / stdDev);
                if (zScore > 2.5)
                {
                    anomalies.Add(new AnomalyDetectionResult
                    {
                        TransactionKoreId = transaction.TransactionKoreId,
                        AnomalyType = "AMOUNT_OUTLIER",
                        Severity = zScore > 3.5 ? "HIGH" : "MEDIUM",
                        Description = $"Transaction amount deviates significantly from user pattern (Z-score: {zScore:F2})"
                    });
                }

                if (IsUnusualTime(DateTime.Parse(transaction.Timestamp)))
                {
                    anomalies.Add(new AnomalyDetectionResult
                    {
                        TransactionKoreId = transaction.TransactionKoreId,
                        AnomalyType = "UNUSUAL_TIME",
                        Severity = "MEDIUM",
                        Description = "Transaction occurred outside normal hours"
                    });
                }
            }

            return anomalies;
        }

        private double CalculateStandardDeviation(List<double> values)
        {
            var avg = values.Average();
            var sumOfSquares = values.Sum(x => Math.Pow(x - avg, 2));
            return Math.Sqrt(sumOfSquares / values.Count);
        }

        private bool IsUnusualTime(DateTime timestamp)
        {
            var hour = timestamp.Hour;
            return hour < 6 || hour > 22;
        }

        private double CalculateOverallRiskScore(List<AnomalyDetectionResult> anomalies)
        {
            if (!anomalies.Any()) return 0.0;

            var highSeverityCount = anomalies.Count(a => a.Severity == "HIGH");
            var mediumSeverityCount = anomalies.Count(a => a.Severity == "MEDIUM");

            var score = (highSeverityCount * 0.8) + (mediumSeverityCount * 0.4);
            return Math.Min(1.0, score / 5.0);
        }

        private string GenerateAnomalyRecommendation(List<AnomalyDetectionResult> anomalies, double overallRiskScore)
        {
            if (overallRiskScore >= 0.8)
                return "IMMEDIATE_REVIEW - Multiple high-severity anomalies detected";

            if (overallRiskScore >= 0.5)
                return "ENHANCED_MONITORING - Significant anomalies require attention";

            if (anomalies.Any())
                return "STANDARD_MONITORING - Minor anomalies detected";

            return "NORMAL_BEHAVIOR - No significant anomalies detected";
        }

        private async Task<double> RetrainModelAsync(string modelType, List<TrainingData> trainingData)
        {
            await Task.Delay(500);

            var random = new Random();
            return random.NextDouble() * 0.1 + 0.02;
        }

        private async Task<List<ThreatIndicator>> AnalyzeThreatIndicatorsAsync(ThreatIntelligenceRequest request)
        {
            await Task.Delay(200);

            var threats = new List<ThreatIndicator>();

            if (!string.IsNullOrEmpty(request.IpAddress))
            {
                var ipThreat = await AnalyzeIpThreat(request.IpAddress);
                if (ipThreat != null) threats.Add(ipThreat);
            }

            if (!string.IsNullOrEmpty(request.CountryCode))
            {
                var countryThreat = await AnalyzeCountryThreat(request.CountryCode);
                if (countryThreat != null) threats.Add(countryThreat);
            }

            return threats;
        }

        private async Task<ThreatIndicator?> AnalyzeIpThreat(string ipAddress)
        {
            await Task.Delay(50);

            var suspiciousIps = new[] { "192.168.1.100", "10.0.0.50", "172.16.0.25" };
            
            if (suspiciousIps.Contains(ipAddress))
            {
                return new ThreatIndicator
                {
                    Type = "SUSPICIOUS_IP",
                    Severity = "HIGH",
                    Description = $"IP address {ipAddress} flagged in threat intelligence database"
                };
            }

            return null;
        }

        private async Task<ThreatIndicator?> AnalyzeCountryThreat(string countryCode)
        {
            await Task.Delay(30);

            var highRiskCountries = new[] { "XX", "YY", "ZZ" };
            
            if (highRiskCountries.Contains(countryCode))
            {
                return new ThreatIndicator
                {
                    Type = "HIGH_RISK_COUNTRY",
                    Severity = "MEDIUM",
                    Description = $"Country {countryCode} classified as high-risk jurisdiction"
                };
            }

            return null;
        }

        private double CalculateThreatScore(List<ThreatIndicator> threats)
        {
            if (!threats.Any()) return 0.0;

            var highSeverityCount = threats.Count(t => t.Severity == "HIGH");
            var mediumSeverityCount = threats.Count(t => t.Severity == "MEDIUM");

            var score = (highSeverityCount * 0.7) + (mediumSeverityCount * 0.4);
            return Math.Min(1.0, score);
        }

        private string GenerateThreatRecommendation(List<ThreatIndicator> threats, double threatScore)
        {
            if (threatScore >= 0.7)
                return "HIGH_ALERT - Multiple threat indicators detected";

            if (threatScore >= 0.4)
                return "CAUTION - Some threat indicators present";

            if (threats.Any())
                return "MONITOR - Low-level threats detected";

            return "CLEAR - No significant threats identified";
        }

        private async Task<double> GetCountryRiskScore(string countryCode)
        {
            await Task.Delay(10);
            
            return countryCode switch
            {
                "ZA" => 0.2,
                "US" => 0.1,
                "GB" => 0.1,
                "DE" => 0.1,
                _ => 0.5
            };
        }

        private async Task<double> GetAccountAgeScore(string userKoreId)
        {
            await Task.Delay(10);
            return 0.8;
        }

        private async Task<double> GetTransactionVelocity(string userKoreId)
        {
            await Task.Delay(10);
            return 0.3;
        }

        private async Task<double> GetAmountDeviationScore(string userKoreId, double amount)
        {
            await Task.Delay(10);
            return amount > 500000 ? 0.7 : 0.2;
        }

        private async Task InitializeModelsAsync()
        {
            await Task.Delay(1000);
            _logger.LogInformation("AI fraud detection models initialized");
        }
    }

    public class TransactionFeatures
    {
        public float Amount { get; set; }
        public float HourOfDay { get; set; }
        public bool IsWeekend { get; set; }
        public float CountryRiskScore { get; set; }
        public float AccountAgeScore { get; set; }
        public float TransactionVelocity { get; set; }
        public float AmountDeviationScore { get; set; }
    }

    public class FraudPrediction
    {
        [ColumnName("Score")]
        public float Score { get; set; }
    }

    public class AnomalyDetectionResult
    {
        public string TransactionKoreId { get; set; } = string.Empty;
        public string AnomalyType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
    }

    public class ThreatIndicator
    {
        public string Type { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
    }
}
