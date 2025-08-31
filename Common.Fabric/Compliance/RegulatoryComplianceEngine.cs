using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Compliance
{
    public interface IRegulatoryComplianceEngine
    {
        Task<BaselComplianceResult> ValidateBaselIIIComplianceAsync(BaselComplianceRequest request, CancellationToken ct = default);
        Task<FatfComplianceResult> ValidateFATFTravelRuleAsync(FatfTravelRuleRequest request, CancellationToken ct = default);
        Task<OfacComplianceResult> ValidateOFACSanctionsAsync(OfacSanctionsRequest request, CancellationToken ct = default);
        Task<ComprehensiveComplianceResult> ValidateComprehensiveComplianceAsync(ComprehensiveComplianceRequest request, CancellationToken ct = default);
    }

    public class RegulatoryComplianceEngine : IRegulatoryComplianceEngine
    {
        private readonly ILogger<RegulatoryComplianceEngine> _logger;
        private readonly IBaselCalculationService _baselService;
        private readonly IFatfValidationService _fatfService;
        private readonly IOfacScreeningService _ofacService;

        public RegulatoryComplianceEngine(
            ILogger<RegulatoryComplianceEngine> logger,
            IBaselCalculationService baselService,
            IFatfValidationService fatfService,
            IOfacScreeningService ofacService)
        {
            _logger = logger;
            _baselService = baselService;
            _fatfService = fatfService;
            _ofacService = ofacService;
        }

        public async Task<BaselComplianceResult> ValidateBaselIIIComplianceAsync(BaselComplianceRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Starting Basel III/IV compliance validation for institution {InstitutionId}", request.InstitutionId);

                var riskWeightedAssets = await _baselService.CalculateRiskWeightedAssetsAsync(request.AssetPortfolio, ct);
                var capitalRatios = await _baselService.CalculateCapitalRatiosAsync(request.CapitalStructure, riskWeightedAssets, ct);
                var liquidityRatios = await _baselService.CalculateLiquidityRatiosAsync(request.LiquidityData, ct);
                var leverageRatio = await _baselService.CalculateLeverageRatioAsync(request.CapitalStructure, request.ExposureData, ct);

                var isCompliant = ValidateBaselCompliance(capitalRatios, liquidityRatios, leverageRatio);

                return new BaselComplianceResult
                {
                    InstitutionId = request.InstitutionId,
                    IsCompliant = isCompliant,
                    RiskWeightedAssets = riskWeightedAssets,
                    CapitalRatios = capitalRatios,
                    LiquidityRatios = liquidityRatios,
                    LeverageRatio = leverageRatio,
                    ComplianceLevel = DetermineComplianceLevel(capitalRatios, liquidityRatios),
                    ValidationTimestamp = DateTime.UtcNow,
                    NextReviewDate = DateTime.UtcNow.AddDays(30)
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Basel compliance validation failed for institution {InstitutionId}", request.InstitutionId);
                throw;
            }
        }

        public async Task<FatfComplianceResult> ValidateFATFTravelRuleAsync(FatfTravelRuleRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Starting FATF Travel Rule validation for transaction {TransactionId}", request.TransactionId);

                var thresholdCheck = await _fatfService.CheckThresholdRequirementAsync(request.TransactionAmount, request.Currency, ct);
                var beneficiaryData = await _fatfService.ValidateBeneficiaryDataAsync(request.BeneficiaryInfo, ct);
                var originatorData = await _fatfService.ValidateOriginatorDataAsync(request.OriginatorInfo, ct);
                var encryptionValidation = await _fatfService.ValidateZeroKnowledgeProofAsync(request.EncryptedData, ct);

                var isCompliant = thresholdCheck.IsCompliant && beneficiaryData.IsValid && 
                                 originatorData.IsValid && encryptionValidation.IsValid;

                return new FatfComplianceResult
                {
                    TransactionId = request.TransactionId,
                    IsCompliant = isCompliant,
                    ThresholdMet = thresholdCheck.ThresholdMet,
                    RequiredDataPresent = beneficiaryData.IsValid && originatorData.IsValid,
                    EncryptionCompliant = encryptionValidation.IsValid,
                    ComplianceScore = CalculateFatfComplianceScore(thresholdCheck, beneficiaryData, originatorData, encryptionValidation),
                    ValidationTimestamp = DateTime.UtcNow,
                    ExpiryDate = DateTime.UtcNow.AddYears(5)
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "FATF Travel Rule validation failed for transaction {TransactionId}", request.TransactionId);
                throw;
            }
        }

        public async Task<OfacComplianceResult> ValidateOFACSanctionsAsync(OfacSanctionsRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Starting OFAC sanctions screening for entities: {EntityCount}", request.Entities.Count);

                var screeningResults = new List<EntityScreeningResult>();

                foreach (var entity in request.Entities)
                {
                    var exactMatch = await _ofacService.PerformExactMatchAsync(entity, ct);
                    var fuzzyMatch = await _ofacService.PerformFuzzyMatchAsync(entity, request.FuzzyMatchThreshold, ct);
                    var aliasMatch = await _ofacService.PerformAliasMatchAsync(entity, ct);

                    var entityResult = new EntityScreeningResult
                    {
                        EntityId = entity.Id,
                        EntityName = entity.Name,
                        ExactMatch = exactMatch,
                        FuzzyMatches = fuzzyMatch,
                        AliasMatches = aliasMatch,
                        OverallRiskScore = CalculateOverallRiskScore(exactMatch, fuzzyMatch, aliasMatch),
                        IsBlocked = exactMatch.IsMatch || fuzzyMatch.Any(f => f.ConfidenceScore > 0.95),
                        ScreeningTimestamp = DateTime.UtcNow
                    };

                    screeningResults.Add(entityResult);
                }

                var overallCompliant = !screeningResults.Any(r => r.IsBlocked);

                return new OfacComplianceResult
                {
                    RequestId = request.RequestId,
                    IsCompliant = overallCompliant,
                    EntityResults = screeningResults,
                    TotalEntitiesScreened = request.Entities.Count,
                    BlockedEntities = screeningResults.Count(r => r.IsBlocked),
                    HighRiskEntities = screeningResults.Count(r => r.OverallRiskScore > 0.7),
                    ScreeningTimestamp = DateTime.UtcNow,
                    NextScreeningDate = DateTime.UtcNow.AddHours(24)
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OFAC sanctions screening failed for request {RequestId}", request.RequestId);
                throw;
            }
        }

        public async Task<ComprehensiveComplianceResult> ValidateComprehensiveComplianceAsync(ComprehensiveComplianceRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Starting comprehensive compliance validation for {RequestType}", request.RequestType);

                var tasks = new List<Task>();
                BaselComplianceResult? baselResult = null;
                FatfComplianceResult? fatfResult = null;
                OfacComplianceResult? ofacResult = null;

                if (request.BaselRequest != null)
                {
                    tasks.Add(Task.Run(async () => baselResult = await ValidateBaselIIIComplianceAsync(request.BaselRequest, ct), ct));
                }

                if (request.FatfRequest != null)
                {
                    tasks.Add(Task.Run(async () => fatfResult = await ValidateFATFTravelRuleAsync(request.FatfRequest, ct), ct));
                }

                if (request.OfacRequest != null)
                {
                    tasks.Add(Task.Run(async () => ofacResult = await ValidateOFACSanctionsAsync(request.OfacRequest, ct), ct));
                }

                await Task.WhenAll(tasks);

                var overallCompliant = (baselResult?.IsCompliant ?? true) && 
                                     (fatfResult?.IsCompliant ?? true) && 
                                     (ofacResult?.IsCompliant ?? true);

                return new ComprehensiveComplianceResult
                {
                    RequestId = request.RequestId,
                    RequestType = request.RequestType,
                    IsOverallCompliant = overallCompliant,
                    BaselResult = baselResult,
                    FatfResult = fatfResult,
                    OfacResult = ofacResult,
                    ComplianceScore = CalculateOverallComplianceScore(baselResult, fatfResult, ofacResult),
                    ValidationTimestamp = DateTime.UtcNow,
                    ComplianceLevel = DetermineOverallComplianceLevel(baselResult, fatfResult, ofacResult)
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Comprehensive compliance validation failed for request {RequestId}", request.RequestId);
                throw;
            }
        }

        private bool ValidateBaselCompliance(CapitalRatios capitalRatios, LiquidityRatios liquidityRatios, double leverageRatio)
        {
            return capitalRatios.CommonEquityTier1Ratio >= 0.045 &&
                   capitalRatios.Tier1CapitalRatio >= 0.06 &&
                   capitalRatios.TotalCapitalRatio >= 0.08 &&
                   liquidityRatios.LiquidityCoverageRatio >= 1.0 &&
                   liquidityRatios.NetStableFundingRatio >= 1.0 &&
                   leverageRatio >= 0.03;
        }

        private string DetermineComplianceLevel(CapitalRatios capitalRatios, LiquidityRatios liquidityRatios)
        {
            if (capitalRatios.CommonEquityTier1Ratio >= 0.07 && liquidityRatios.LiquidityCoverageRatio >= 1.2)
                return "WELL_CAPITALIZED";
            if (capitalRatios.CommonEquityTier1Ratio >= 0.045 && liquidityRatios.LiquidityCoverageRatio >= 1.0)
                return "ADEQUATELY_CAPITALIZED";
            return "UNDERCAPITALIZED";
        }

        private double CalculateFatfComplianceScore(ThresholdCheckResult threshold, BeneficiaryValidationResult beneficiary, 
            OriginatorValidationResult originator, EncryptionValidationResult encryption)
        {
            var score = 0.0;
            if (threshold.IsCompliant) score += 0.25;
            if (beneficiary.IsValid) score += 0.25;
            if (originator.IsValid) score += 0.25;
            if (encryption.IsValid) score += 0.25;
            return score;
        }

        private double CalculateOverallRiskScore(ExactMatchResult exact, List<FuzzyMatchResult> fuzzy, List<AliasMatchResult> alias)
        {
            if (exact.IsMatch) return 1.0;
            
            var maxFuzzyScore = fuzzy.Any() ? fuzzy.Max(f => f.ConfidenceScore) : 0.0;
            var maxAliasScore = alias.Any() ? alias.Max(a => a.ConfidenceScore) : 0.0;
            
            return Math.Max(maxFuzzyScore, maxAliasScore);
        }

        private double CalculateOverallComplianceScore(BaselComplianceResult? basel, FatfComplianceResult? fatf, OfacComplianceResult? ofac)
        {
            var scores = new List<double>();
            
            if (basel != null) scores.Add(basel.IsCompliant ? 1.0 : 0.0);
            if (fatf != null) scores.Add(fatf.ComplianceScore);
            if (ofac != null) scores.Add(ofac.IsCompliant ? 1.0 : 0.0);
            
            return scores.Any() ? scores.Average() : 0.0;
        }

        private string DetermineOverallComplianceLevel(BaselComplianceResult? basel, FatfComplianceResult? fatf, OfacComplianceResult? ofac)
        {
            var allCompliant = (basel?.IsCompliant ?? true) && (fatf?.IsCompliant ?? true) && (ofac?.IsCompliant ?? true);
            
            if (!allCompliant) return "NON_COMPLIANT";
            
            var score = CalculateOverallComplianceScore(basel, fatf, ofac);
            return score >= 0.95 ? "FULLY_COMPLIANT" : "CONDITIONALLY_COMPLIANT";
        }
    }

    public interface IBaselCalculationService
    {
        Task<double> CalculateRiskWeightedAssetsAsync(AssetPortfolio portfolio, CancellationToken ct = default);
        Task<CapitalRatios> CalculateCapitalRatiosAsync(CapitalStructure capital, double riskWeightedAssets, CancellationToken ct = default);
        Task<LiquidityRatios> CalculateLiquidityRatiosAsync(LiquidityData liquidity, CancellationToken ct = default);
        Task<double> CalculateLeverageRatioAsync(CapitalStructure capital, ExposureData exposure, CancellationToken ct = default);
    }

    public interface IFatfValidationService
    {
        Task<ThresholdCheckResult> CheckThresholdRequirementAsync(decimal amount, string currency, CancellationToken ct = default);
        Task<BeneficiaryValidationResult> ValidateBeneficiaryDataAsync(BeneficiaryInfo info, CancellationToken ct = default);
        Task<OriginatorValidationResult> ValidateOriginatorDataAsync(OriginatorInfo info, CancellationToken ct = default);
        Task<EncryptionValidationResult> ValidateZeroKnowledgeProofAsync(EncryptedData data, CancellationToken ct = default);
    }

    public interface IOfacScreeningService
    {
        Task<ExactMatchResult> PerformExactMatchAsync(EntityInfo entity, CancellationToken ct = default);
        Task<List<FuzzyMatchResult>> PerformFuzzyMatchAsync(EntityInfo entity, double threshold, CancellationToken ct = default);
        Task<List<AliasMatchResult>> PerformAliasMatchAsync(EntityInfo entity, CancellationToken ct = default);
    }

    public class BaselComplianceRequest
    {
        public string InstitutionId { get; set; } = string.Empty;
        public AssetPortfolio AssetPortfolio { get; set; } = new();
        public CapitalStructure CapitalStructure { get; set; } = new();
        public LiquidityData LiquidityData { get; set; } = new();
        public ExposureData ExposureData { get; set; } = new();
    }

    public class FatfTravelRuleRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public decimal TransactionAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public BeneficiaryInfo BeneficiaryInfo { get; set; } = new();
        public OriginatorInfo OriginatorInfo { get; set; } = new();
        public EncryptedData EncryptedData { get; set; } = new();
    }

    public class OfacSanctionsRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public List<EntityInfo> Entities { get; set; } = new();
        public double FuzzyMatchThreshold { get; set; } = 0.8;
    }

    public class ComprehensiveComplianceRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public string RequestType { get; set; } = string.Empty;
        public BaselComplianceRequest? BaselRequest { get; set; }
        public FatfTravelRuleRequest? FatfRequest { get; set; }
        public OfacSanctionsRequest? OfacRequest { get; set; }
    }

    public class BaselComplianceResult
    {
        public string InstitutionId { get; set; } = string.Empty;
        public bool IsCompliant { get; set; }
        public double RiskWeightedAssets { get; set; }
        public CapitalRatios CapitalRatios { get; set; } = new();
        public LiquidityRatios LiquidityRatios { get; set; } = new();
        public double LeverageRatio { get; set; }
        public string ComplianceLevel { get; set; } = string.Empty;
        public DateTime ValidationTimestamp { get; set; }
        public DateTime NextReviewDate { get; set; }
    }

    public class FatfComplianceResult
    {
        public string TransactionId { get; set; } = string.Empty;
        public bool IsCompliant { get; set; }
        public bool ThresholdMet { get; set; }
        public bool RequiredDataPresent { get; set; }
        public bool EncryptionCompliant { get; set; }
        public double ComplianceScore { get; set; }
        public DateTime ValidationTimestamp { get; set; }
        public DateTime ExpiryDate { get; set; }
    }

    public class OfacComplianceResult
    {
        public string RequestId { get; set; } = string.Empty;
        public bool IsCompliant { get; set; }
        public List<EntityScreeningResult> EntityResults { get; set; } = new();
        public int TotalEntitiesScreened { get; set; }
        public int BlockedEntities { get; set; }
        public int HighRiskEntities { get; set; }
        public DateTime ScreeningTimestamp { get; set; }
        public DateTime NextScreeningDate { get; set; }
    }

    public class ComprehensiveComplianceResult
    {
        public string RequestId { get; set; } = string.Empty;
        public string RequestType { get; set; } = string.Empty;
        public bool IsOverallCompliant { get; set; }
        public BaselComplianceResult? BaselResult { get; set; }
        public FatfComplianceResult? FatfResult { get; set; }
        public OfacComplianceResult? OfacResult { get; set; }
        public double ComplianceScore { get; set; }
        public DateTime ValidationTimestamp { get; set; }
        public string ComplianceLevel { get; set; } = string.Empty;
    }

    public class AssetPortfolio
    {
        public Dictionary<string, decimal> Assets { get; set; } = new();
        public Dictionary<string, double> RiskWeights { get; set; } = new();
    }

    public class CapitalStructure
    {
        public decimal CommonEquityTier1 { get; set; }
        public decimal AdditionalTier1 { get; set; }
        public decimal Tier2Capital { get; set; }
        public decimal TotalCapital => CommonEquityTier1 + AdditionalTier1 + Tier2Capital;
    }

    public class LiquidityData
    {
        public decimal HighQualityLiquidAssets { get; set; }
        public decimal NetCashOutflows { get; set; }
        public decimal AvailableStableFunding { get; set; }
        public decimal RequiredStableFunding { get; set; }
    }

    public class ExposureData
    {
        public decimal TotalExposure { get; set; }
        public decimal OffBalanceSheetExposure { get; set; }
        public decimal DerivativeExposure { get; set; }
    }

    public class CapitalRatios
    {
        public double CommonEquityTier1Ratio { get; set; }
        public double Tier1CapitalRatio { get; set; }
        public double TotalCapitalRatio { get; set; }
    }

    public class LiquidityRatios
    {
        public double LiquidityCoverageRatio { get; set; }
        public double NetStableFundingRatio { get; set; }
    }

    public class BeneficiaryInfo
    {
        public string Name { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string Address { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
    }

    public class OriginatorInfo
    {
        public string Name { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string Address { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
    }

    public class EncryptedData
    {
        public byte[] Data { get; set; } = Array.Empty<byte>();
        public string EncryptionMethod { get; set; } = string.Empty;
        public byte[] Proof { get; set; } = Array.Empty<byte>();
    }

    public class EntityInfo
    {
        public string Id { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public List<string> Aliases { get; set; } = new();
    }

    public class ThresholdCheckResult
    {
        public bool IsCompliant { get; set; }
        public bool ThresholdMet { get; set; }
        public decimal ThresholdAmount { get; set; }
    }

    public class BeneficiaryValidationResult
    {
        public bool IsValid { get; set; }
        public List<string> MissingFields { get; set; } = new();
    }

    public class OriginatorValidationResult
    {
        public bool IsValid { get; set; }
        public List<string> MissingFields { get; set; } = new();
    }

    public class EncryptionValidationResult
    {
        public bool IsValid { get; set; }
        public string ValidationMethod { get; set; } = string.Empty;
    }

    public class EntityScreeningResult
    {
        public string EntityId { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        public ExactMatchResult ExactMatch { get; set; } = new();
        public List<FuzzyMatchResult> FuzzyMatches { get; set; } = new();
        public List<AliasMatchResult> AliasMatches { get; set; } = new();
        public double OverallRiskScore { get; set; }
        public bool IsBlocked { get; set; }
        public DateTime ScreeningTimestamp { get; set; }
    }

    public class ExactMatchResult
    {
        public bool IsMatch { get; set; }
        public string MatchedName { get; set; } = string.Empty;
        public string ListType { get; set; } = string.Empty;
    }

    public class FuzzyMatchResult
    {
        public string MatchedName { get; set; } = string.Empty;
        public double ConfidenceScore { get; set; }
        public string ListType { get; set; } = string.Empty;
    }

    public class AliasMatchResult
    {
        public string MatchedAlias { get; set; } = string.Empty;
        public double ConfidenceScore { get; set; }
        public string ListType { get; set; } = string.Empty;
    }
}
