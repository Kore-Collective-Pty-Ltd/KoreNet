using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;
using KoreVault.Master.Models;

namespace KoreVault.Master.Services
{
    public interface ICrossVaultArbitrageService
    {
        Task<ArbitrageOpportunityResult> DetectOpportunityAsync(ArbitrageDetectionRequest request);
        Task<ArbitrageExecutionResult> ExecuteArbitrageAsync(ArbitrageExecutionRequest request);
        Task<ArbitrageRiskAssessmentResult> AssessRiskAsync(ArbitrageRiskRequest request);
    }

    public class CrossVaultArbitrageService : ICrossVaultArbitrageService
    {
        private readonly ILogger<CrossVaultArbitrageService> _logger;
        private readonly IAuditTrail _auditTrail;

        public CrossVaultArbitrageService(
            ILogger<CrossVaultArbitrageService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task<ArbitrageOpportunityResult> DetectOpportunityAsync(ArbitrageDetectionRequest request)
        {
            var detectionId = $"DET-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            await _auditTrail.LogAsync("ArbitrageOpportunityDetectionStarted", new
            {
                detectionId,
                liquiditySources = request.LiquiditySources,
                triggerConditions = request.TriggerConditions
            });

            var opportunities = new List<ArbitrageOpportunity>();

            foreach (var source in request.LiquiditySources)
            {
                var opportunity = await AnalyzeLiquiditySourceAsync(source, request);
                if (opportunity.ProfitPotential > 0.0025)
                {
                    opportunities.Add(opportunity);
                }
            }

            var bestOpportunity = opportunities.OrderByDescending(o => o.ProfitPotential).FirstOrDefault();

            var result = new ArbitrageOpportunityResult
            {
                DetectionId = detectionId,
                OpportunityExists = bestOpportunity != null,
                BestOpportunity = bestOpportunity,
                AllOpportunities = opportunities,
                DetectionTimestamp = DateTime.UtcNow,
                Algorithm = "Algo-X2025"
            };

            await _auditTrail.LogAsync("ArbitrageOpportunityDetectionCompleted", new
            {
                detectionId,
                opportunityExists = result.OpportunityExists,
                opportunitiesFound = opportunities.Count,
                bestProfitPotential = bestOpportunity?.ProfitPotential ?? 0
            });

            return result;
        }

        public async Task<ArbitrageExecutionResult> ExecuteArbitrageAsync(ArbitrageExecutionRequest request)
        {
            var executionId = $"EXEC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            await _auditTrail.LogAsync("ArbitrageExecutionStarted", new
            {
                executionId,
                sourceVault = request.SourceVault,
                targetVault = request.TargetVault,
                amount = request.Amount,
                expectedProfit = request.ExpectedProfit
            });

            var riskAssessment = await AssessExecutionRiskAsync(request);
            if (!riskAssessment.IsWithinLimits)
            {
                return new ArbitrageExecutionResult
                {
                    ExecutionId = executionId,
                    Status = "REJECTED",
                    RejectionReason = riskAssessment.RiskFactors.FirstOrDefault(),
                    ExecutedAt = DateTime.UtcNow
                };
            }

            var preApproval = await GetPreApprovalAsync(request);
            if (!preApproval.IsApproved)
            {
                return new ArbitrageExecutionResult
                {
                    ExecutionId = executionId,
                    Status = "REJECTED",
                    RejectionReason = preApproval.DenialReason,
                    ExecutedAt = DateTime.UtcNow
                };
            }

            var swapResults = await ExecuteAtomicSwapsAsync(request);
            var settlementVerification = await VerifySettlementAsync(swapResults);

            var result = new ArbitrageExecutionResult
            {
                ExecutionId = executionId,
                Status = settlementVerification.IsVerified ? "COMPLETED" : "FAILED",
                ProfitRealized = swapResults.Sum(s => s.ProfitRealized),
                SwapsExecuted = swapResults.Count,
                ExecutionTime = swapResults.Sum(s => s.ExecutionTime.TotalMilliseconds),
                RiskExposure = CalculateRiskExposure(request, swapResults),
                SettlementVerified = settlementVerification.IsVerified,
                ExecutedAt = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("ArbitrageExecutionCompleted", new
            {
                executionId,
                status = result.Status,
                profitRealized = result.ProfitRealized,
                swapsExecuted = result.SwapsExecuted,
                settlementVerified = result.SettlementVerified
            });

            return result;
        }

        public async Task<ArbitrageRiskAssessmentResult> AssessRiskAsync(ArbitrageRiskRequest request)
        {
            await _auditTrail.LogAsync("ArbitrageRiskAssessmentStarted", new
            {
                vaultId = request.VaultId,
                amount = request.Amount,
                currency = request.Currency
            });

            var riskFactors = new List<string>();
            var riskScore = 0.0;

            var exposureRisk = CalculateExposureRisk(request);
            if (exposureRisk > 0.005)
            {
                riskFactors.Add($"Exposure risk {exposureRisk:P2} exceeds 0.5% limit");
                riskScore += exposureRisk * 100;
            }

            var liquidityRisk = await CalculateLiquidityRiskAsync(request);
            if (liquidityRisk > 0.15)
            {
                riskFactors.Add($"Liquidity imbalance {liquidityRisk:P2} exceeds 15% threshold");
                riskScore += liquidityRisk * 50;
            }

            var timeConstraintRisk = CalculateTimeConstraintRisk();
            if (timeConstraintRisk > 0.1)
            {
                riskFactors.Add("Outside ECB FX window");
                riskScore += timeConstraintRisk * 25;
            }

            return new ArbitrageRiskAssessmentResult
            {
                RiskScore = riskScore,
                RiskLevel = riskScore switch
                {
                    < 5 => "LOW",
                    < 15 => "MEDIUM",
                    < 30 => "HIGH",
                    _ => "CRITICAL"
                },
                RiskFactors = riskFactors,
                IsWithinLimits = riskScore < 15,
                AssessedAt = DateTime.UtcNow
            };
        }

        // Read-only analysis. An opportunity is derived ONLY from operator-supplied
        // trigger conditions (e.g. a signed FX spread) — never from fabricated market
        // data. When no inputs are supplied the profit potential stays at zero, so no
        // opportunity is ever invented.
        private async Task<ArbitrageOpportunity> AnalyzeLiquiditySourceAsync(string liquiditySource, ArbitrageDetectionRequest request)
        {
            await Task.CompletedTask;

            double ReadCondition(params string[] keys)
            {
                foreach (var key in keys)
                {
                    if (request.TriggerConditions.TryGetValue(key, out var raw) &&
                        double.TryParse(Convert.ToString(raw, CultureInfo.InvariantCulture),
                            NumberStyles.Any, CultureInfo.InvariantCulture, out var value))
                    {
                        return value;
                    }
                }
                return 0.0;
            }

            var fxSpread = ReadCondition($"{liquiditySource}.fxSpread", "fxSpread");
            var liquidityImbalance = ReadCondition($"{liquiditySource}.liquidityImbalance", "liquidityImbalance");

            // Profit potential is the supplied spread net of a conservative execution
            // cost, floored at zero — no fabricated profit.
            const double executionCostFraction = 0.0005; // 5 bps
            var profitPotential = Math.Max(0.0, fxSpread - executionCostFraction);

            return new ArbitrageOpportunity
            {
                SourceVault = liquiditySource,
                TargetVault = GetOptimalTargetVault(liquiditySource),
                ProfitPotential = profitPotential,
                FXSpread = fxSpread,
                LiquidityImbalance = liquidityImbalance,
                EstimatedVolume = CalculateOptimalVolume(liquiditySource, profitPotential),
                TimeWindow = TimeSpan.FromMinutes(5)
            };
        }

        private async Task<ArbitrageRiskAssessmentResult> AssessExecutionRiskAsync(ArbitrageExecutionRequest request)
        {
            var riskRequest = new ArbitrageRiskRequest
            {
                VaultId = request.SourceVault,
                Amount = request.Amount,
                Currency = request.Currency
            };

            return await AssessRiskAsync(riskRequest);
        }

        // GOVERNANCE (fail-closed): autonomous cross-vault arbitrage execution moves
        // real vault liquidity and is NEVER auto-approved. It requires an explicit,
        // human-confirmed gated runbook. We deny here and route to the runbook
        // approval path rather than fabricating an approval.
        private async Task<PreApprovalResult> GetPreApprovalAsync(ArbitrageExecutionRequest request)
        {
            await _auditTrail.LogComplianceEventAsync("ArbitrageAutonomousExecutionDenied", new
            {
                request.SourceVault,
                request.TargetVault,
                request.Amount,
                request.Currency,
                reason = "Requires gated runbook confirmation (CONFIRM RUNBOOK EXECUTION: <runbookId>)."
            });

            return new PreApprovalResult
            {
                Success = true,
                IsApproved = false,
                ApprovalLevel = "GATED_RUNBOOK_REQUIRED",
                DenialReason = "Autonomous cross-vault arbitrage execution is disabled by KoreNet doctrine; a human-confirmed gated runbook is required."
            };
        }

        // Fail-closed guard: cross-vault atomic swaps are never executed autonomously.
        // Reaching this method means the governance gate above was bypassed, so we
        // refuse loudly instead of returning a fabricated success.
        private Task<List<AtomicSwapResult>> ExecuteAtomicSwapsAsync(ArbitrageExecutionRequest request)
            => throw new InvalidOperationException(
                "Cross-vault atomic swaps cannot be executed autonomously; this path is gated behind a human-confirmed runbook (fail-closed).");

        // Real verification: a settlement is only 'verified' when every swap reports a
        // confirmed status. No fabricated success.
        private Task<SettlementVerificationResult> VerifySettlementAsync(List<AtomicSwapResult> swapResults)
        {
            var verified = swapResults.Count > 0 &&
                swapResults.All(s => string.Equals(s.Status, "CONFIRMED", StringComparison.OrdinalIgnoreCase));

            return Task.FromResult(new SettlementVerificationResult
            {
                Success = true,
                IsVerified = verified,
                BlockHeight = 0,
                ConfirmationTime = TimeSpan.Zero
            });
        }

        private double CalculateExposureRisk(ArbitrageRiskRequest request)
        {
            var vaultBalance = request.VaultId switch
            {
                "KV-MASTER-EUR-500B" => 500000000000.0,
                "KV-INSTANT-75B" => 75000000000.0,
                "KV-CRYPTO-90B" => 90000000000.0,
                _ => 1000000000.0
            };

            return request.Amount / vaultBalance;
        }

        private async Task<double> CalculateLiquidityRiskAsync(ArbitrageRiskRequest request)
        {
            await Task.CompletedTask;

            // Conservative deterministic proxy: the fraction of the vault balance the
            // trade consumes, amplified so large draws register as higher liquidity
            // risk. Never returns a fabricated zero, and an unknown vault is treated
            // as maximum risk (fail-closed).
            var vaultBalance = request.VaultId switch
            {
                "KV-MASTER-EUR-500B" => 500000000000.0,
                "KV-INSTANT-75B" => 75000000000.0,
                "KV-CRYPTO-90B" => 90000000000.0,
                _ => 0.0
            };

            if (vaultBalance <= 0)
                return 1.0;

            return Math.Min(1.0, request.Amount / vaultBalance * 3.0);
        }

        private double CalculateTimeConstraintRisk()
        {
            var currentHour = DateTime.UtcNow.Hour;
            var isECBWindow = currentHour >= 8 && currentHour <= 16;
            return isECBWindow ? 0.0 : 0.15;
        }

        private string GetOptimalTargetVault(string sourceVault)
        {
            return sourceVault switch
            {
                "KV-MASTER-EUR" => "KV-NY-USD",
                "KV-NY-USD" => "KV-SG-SGD",
                "KV-SG-SGD" => "KV-MASTER-EUR",
                _ => "KV-MASTER-EUR-500B"
            };
        }

        private double CalculateOptimalVolume(string liquiditySource, double profitPotential)
        {
            var baseVolume = liquiditySource switch
            {
                "KV-MASTER-EUR" => 10000000.0,
                "KV-NY-USD" => 8000000.0,
                "KV-SG-SGD" => 5000000.0,
                _ => 1000000.0
            };

            return baseVolume * Math.Min(1.0, profitPotential * 100);
        }

        private double CalculateRiskExposure(ArbitrageExecutionRequest request, List<AtomicSwapResult> swapResults)
        {
            return swapResults.Sum(s => s.Amount) / 500000000000.0;
        }
    }


    public class ArbitrageOpportunityResult
    {
        public string DetectionId { get; set; } = string.Empty;
        public bool OpportunityExists { get; set; }
        public ArbitrageOpportunity? BestOpportunity { get; set; }
        public List<ArbitrageOpportunity> AllOpportunities { get; set; } = new();
        public DateTime DetectionTimestamp { get; set; }
        public string Algorithm { get; set; } = string.Empty;
    }

    public class ArbitrageOpportunity
    {
        public string SourceVault { get; set; } = string.Empty;
        public string TargetVault { get; set; } = string.Empty;
        public double ProfitPotential { get; set; }
        public double FXSpread { get; set; }
        public double LiquidityImbalance { get; set; }
        public double EstimatedVolume { get; set; }
        public TimeSpan TimeWindow { get; set; }
    }

    public class ArbitrageExecutionResult
    {
        public string ExecutionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string RejectionReason { get; set; } = string.Empty;
        public double ProfitRealized { get; set; }
        public int SwapsExecuted { get; set; }
        public double ExecutionTime { get; set; }
        public double RiskExposure { get; set; }
        public bool SettlementVerified { get; set; }
        public DateTime ExecutedAt { get; set; }
    }

    public class ArbitrageRiskAssessmentResult
    {
        public double RiskScore { get; set; }
        public string RiskLevel { get; set; } = string.Empty;
        public List<string> RiskFactors { get; set; } = new();
        public bool IsWithinLimits { get; set; }
        public DateTime AssessedAt { get; set; }
    }

    public class PreApprovalResult
    {
        public bool Success { get; set; }
        public bool IsApproved { get; set; }
        public string ApprovalLevel { get; set; } = string.Empty;
        public string DenialReason { get; set; } = string.Empty;
    }


    public class SettlementVerificationResult
    {
        public bool Success { get; set; }
        public bool IsVerified { get; set; }
        public long BlockHeight { get; set; }
        public TimeSpan ConfirmationTime { get; set; }
    }
}
