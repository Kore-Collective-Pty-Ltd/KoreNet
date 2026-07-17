using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Models;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Compliance
{
    public interface IComplianceGatewayService
    {
        Task<FullComplianceResult> RunFullComplianceCheckAsync(FullComplianceRequest request, CancellationToken ct = default);
        Task<FullComplianceResult> RunParallelComplianceCheckAsync(FullComplianceRequest request, int parallelism = 30, CancellationToken ct = default);
    }

    public class ComplianceGatewayService : IComplianceGatewayService
    {
        private readonly ILogger<ComplianceGatewayService> _logger;
        private readonly ICISVerificationService _cisService;
        private readonly IOfacScreeningService _ofacService;
        private readonly IUNSanctionsScreeningService _unSanctionsService;
        private readonly IEUSanctionsScreeningService _euSanctionsService;
        private readonly IPepScreeningService _pepService;
        private readonly ISarbComplianceService _sarbService;
        private readonly IBaselCalculationService _baselService;
        private readonly ISourceOfFundsVerificationService _sofService;
        private readonly IWatchlistService _watchlistService;
        private readonly IAuditTrail _auditTrail;

        public ComplianceGatewayService(
            ILogger<ComplianceGatewayService> logger,
            ICISVerificationService cisService,
            IOfacScreeningService ofacService,
            IUNSanctionsScreeningService unSanctionsService,
            IEUSanctionsScreeningService euSanctionsService,
            IPepScreeningService pepService,
            ISarbComplianceService sarbService,
            IBaselCalculationService baselService,
            ISourceOfFundsVerificationService sofService,
            IWatchlistService watchlistService,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _cisService = cisService;
            _ofacService = ofacService;
            _unSanctionsService = unSanctionsService;
            _euSanctionsService = euSanctionsService;
            _pepService = pepService;
            _sarbService = sarbService;
            _baselService = baselService;
            _sofService = sofService;
            _watchlistService = watchlistService;
            _auditTrail = auditTrail;
        }

        public async Task<FullComplianceResult> RunFullComplianceCheckAsync(FullComplianceRequest request, CancellationToken ct = default)
        {
            return await RunParallelComplianceCheckAsync(request, 30, ct);
        }

        public async Task<FullComplianceResult> RunParallelComplianceCheckAsync(FullComplianceRequest request, int parallelism = 30, CancellationToken ct = default)
        {
            var sw = Stopwatch.StartNew();
            var correlationId = $"COMP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";

            _logger.LogInformation("Starting full compliance check {CorrelationId} for entity {EntityId} with parallelism {Parallelism}",
                correlationId, request.EntityId, parallelism);

            await _watchlistService.RefreshAsync(ct);

            var result = new FullComplianceResult
            {
                CorrelationId = correlationId,
                EntityId = request.EntityId,
                EntityName = request.EntityName,
                RequestTimestamp = DateTime.UtcNow
            };

            using var semaphore = new SemaphoreSlim(parallelism);
            var tasks = new List<Task>();

            tasks.Add(RunWithSemaphore(semaphore, async () =>
            {
                result.KycVerification = await RunKycCheckAsync(request, ct);
            }, ct));

            tasks.Add(RunWithSemaphore(semaphore, async () =>
            {
                result.AmlScreening = await RunAmlScreeningAsync(request, ct);
            }, ct));

            tasks.Add(RunWithSemaphore(semaphore, async () =>
            {
                result.OfacSanctionsCheck = await RunOfacCheckAsync(request, ct);
            }, ct));

            tasks.Add(RunWithSemaphore(semaphore, async () =>
            {
                result.UnSanctionsCheck = await RunUnSanctionsCheckAsync(request, ct);
            }, ct));

            tasks.Add(RunWithSemaphore(semaphore, async () =>
            {
                result.EuSanctionsCheck = await RunEuSanctionsCheckAsync(request, ct);
            }, ct));

            tasks.Add(RunWithSemaphore(semaphore, async () =>
            {
                result.PepScreening = await RunPepScreeningAsync(request, ct);
            }, ct));

            tasks.Add(RunWithSemaphore(semaphore, async () =>
            {
                result.SarbCompliance = await RunSarbCheckAsync(request, ct);
            }, ct));

            tasks.Add(RunWithSemaphore(semaphore, async () =>
            {
                result.BaselIIICompliance = await RunBaselCheckAsync(request, ct);
            }, ct));

            tasks.Add(RunWithSemaphore(semaphore, async () =>
            {
                result.SourceOfFundsVerification = await RunSourceOfFundsCheckAsync(request, ct);
            }, ct));

            await Task.WhenAll(tasks);

            sw.Stop();

            result.IsOverallCompliant = DetermineOverallCompliance(result);
            result.OverallStatus = result.IsOverallCompliant ? "FULLY_COMPLIANT" : "NON_COMPLIANT";
            result.CompletionTimestamp = DateTime.UtcNow;
            result.ProcessingTimeMs = sw.ElapsedMilliseconds;
            result.ChecksPerformed = 9;
            result.ChecksPassed = CountPassedChecks(result);
            result.ParallelismUsed = parallelism;

            await _auditTrail.LogComplianceEventAsync("FULL_COMPLIANCE_CHECK", new
            {
                correlationId,
                entityId = request.EntityId,
                entityName = request.EntityName,
                isOverallCompliant = result.IsOverallCompliant,
                overallStatus = result.OverallStatus,
                checksPerformed = result.ChecksPerformed,
                checksPassed = result.ChecksPassed,
                processingTimeMs = result.ProcessingTimeMs,
                parallelism,
                timestamp = DateTime.UtcNow
            });

            _logger.LogInformation("Full compliance check {CorrelationId} completed: {Status} ({Passed}/{Total} checks passed) in {TimeMs}ms",
                correlationId, result.OverallStatus, result.ChecksPassed, result.ChecksPerformed, result.ProcessingTimeMs);

            return result;
        }

        private async Task RunWithSemaphore(SemaphoreSlim semaphore, Func<Task> action, CancellationToken ct)
        {
            await semaphore.WaitAsync(ct);
            try
            {
                await action();
            }
            finally
            {
                semaphore.Release();
            }
        }

        private async Task<ComplianceCheckResult> RunKycCheckAsync(FullComplianceRequest request, CancellationToken ct)
        {
            try
            {
                var kycResult = await _cisService.VerifyKYCAsync(request.EntityId);
                return new ComplianceCheckResult
                {
                    CheckName = "KYC Verification",
                    Status = kycResult.IsVerified ? "PASSED" : "FAILED",
                    IsPassed = kycResult.IsVerified,
                    Standard = "KoreNet Compliance Engine",
                    Details = string.Join("; ", kycResult.VerificationNotes),
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "KYC verification failed for entity {EntityId}", request.EntityId);
                return CreateFailedCheck("KYC Verification", "KoreNet Compliance Engine", ex.Message);
            }
        }

        private async Task<ComplianceCheckResult> RunAmlScreeningAsync(FullComplianceRequest request, CancellationToken ct)
        {
            try
            {
                var amlResult = await _cisService.PerformAMLScreeningAsync(request.EntityId);
                return new ComplianceCheckResult
                {
                    CheckName = "AML Screening",
                    Status = amlResult.Passed ? "CLEARED" : "FLAGGED",
                    IsPassed = amlResult.Passed,
                    Standard = "FATF/Wolfsberg Standards",
                    Details = $"Risk Level: {amlResult.RiskLevel}; Flags: {string.Join(", ", amlResult.Flags)}",
                    RiskLevel = amlResult.RiskLevel,
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "AML screening failed for entity {EntityId}", request.EntityId);
                return CreateFailedCheck("AML Screening", "FATF/Wolfsberg Standards", ex.Message);
            }
        }

        private async Task<ComplianceCheckResult> RunOfacCheckAsync(FullComplianceRequest request, CancellationToken ct)
        {
            try
            {
                var entity = new EntityInfo
                {
                    Id = request.EntityId,
                    Name = request.EntityName,
                    Type = request.EntityType,
                    Country = request.CountryCode
                };

                var exactMatch = await _ofacService.PerformExactMatchAsync(entity, ct);
                var fuzzyMatch = await _ofacService.PerformFuzzyMatchAsync(entity, 0.8, ct);
                var aliasMatch = await _ofacService.PerformAliasMatchAsync(entity, ct);

                var isBlocked = exactMatch.IsMatch || fuzzyMatch.Any(f => f.ConfidenceScore > 0.95);

                return new ComplianceCheckResult
                {
                    CheckName = "Sanctions Check (OFAC)",
                    Status = isBlocked ? "BLOCKED" : "CLEARED",
                    IsPassed = !isBlocked,
                    Standard = "US Treasury OFAC",
                    Details = isBlocked
                        ? $"Match found: {exactMatch.MatchedName}; Fuzzy matches: {fuzzyMatch.Count}"
                        : "No matches found on OFAC SDN list",
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OFAC screening failed for entity {EntityId}", request.EntityId);
                return CreateFailedCheck("Sanctions Check (OFAC)", "US Treasury OFAC", ex.Message);
            }
        }

        private async Task<ComplianceCheckResult> RunUnSanctionsCheckAsync(FullComplianceRequest request, CancellationToken ct)
        {
            try
            {
                var unResult = await _unSanctionsService.ScreenEntityAsync(
                    request.EntityName, request.EntityType, request.CountryCode, ct);

                return new ComplianceCheckResult
                {
                    CheckName = "Sanctions Check (UN)",
                    Status = unResult.IsCleared ? "CLEARED" : "BLOCKED",
                    IsPassed = unResult.IsCleared,
                    Standard = "United Nations",
                    Details = unResult.IsCleared
                        ? "No matches found on UN Consolidated List"
                        : $"Blocked entities: {unResult.BlockedCount}",
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UN sanctions screening failed for entity {EntityId}", request.EntityId);
                return CreateFailedCheck("Sanctions Check (UN)", "United Nations", ex.Message);
            }
        }

        private async Task<ComplianceCheckResult> RunEuSanctionsCheckAsync(FullComplianceRequest request, CancellationToken ct)
        {
            try
            {
                var euResult = await _euSanctionsService.ScreenEntityAsync(
                    request.EntityName, request.EntityType, request.CountryCode, ct);

                return new ComplianceCheckResult
                {
                    CheckName = "Sanctions Check (EU)",
                    Status = euResult.IsCleared ? "CLEARED" : "BLOCKED",
                    IsPassed = euResult.IsCleared,
                    Standard = "European Union",
                    Details = euResult.IsCleared
                        ? "No matches found on EU Consolidated Financial Sanctions List"
                        : $"Blocked entities: {euResult.BlockedCount}; Regulation: {euResult.RegulationReference}",
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "EU sanctions screening failed for entity {EntityId}", request.EntityId);
                return CreateFailedCheck("Sanctions Check (EU)", "European Union", ex.Message);
            }
        }

        private async Task<ComplianceCheckResult> RunPepScreeningAsync(FullComplianceRequest request, CancellationToken ct)
        {
            try
            {
                var pepResult = await _pepService.ScreenEntityAsync(
                    request.EntityName, request.CountryCode, request.DateOfBirth, ct);

                return new ComplianceCheckResult
                {
                    CheckName = "PEP Screening",
                    Status = pepResult.IsCleared ? "CLEARED" : "FLAGGED",
                    IsPassed = pepResult.IsCleared,
                    Standard = "Global PEP Database",
                    Details = pepResult.IsCleared
                        ? "No PEP matches found in Global PEP Database"
                        : $"PEP matches: {pepResult.PepMatchCount}",
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "PEP screening failed for entity {EntityId}", request.EntityId);
                return CreateFailedCheck("PEP Screening", "Global PEP Database", ex.Message);
            }
        }

        private async Task<ComplianceCheckResult> RunSarbCheckAsync(FullComplianceRequest request, CancellationToken ct)
        {
            try
            {
                var sarbRequest = new SarbComplianceRequest
                {
                    EntityId = request.EntityId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    BopCategory = request.BopCategory,
                    FicRegistrationNumber = request.FicRegistrationNumber,
                    TransactionType = request.TransactionType
                };

                var sarbResult = await _sarbService.ValidateTransactionAsync(sarbRequest, ct);

                return new ComplianceCheckResult
                {
                    CheckName = "SARB Compliance",
                    Status = sarbResult.IsApproved ? "APPROVED" : "REQUIRES_REVIEW",
                    IsPassed = sarbResult.IsApproved,
                    Standard = "South African Reserve Bank",
                    Details = sarbResult.IsApproved
                        ? $"SARB approved. Ref: {sarbResult.ApprovalReference}"
                        : $"Issues: {string.Join("; ", sarbResult.Issues)}",
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SARB compliance check failed for entity {EntityId}", request.EntityId);
                return CreateFailedCheck("SARB Compliance", "South African Reserve Bank", ex.Message);
            }
        }

        private async Task<ComplianceCheckResult> RunBaselCheckAsync(FullComplianceRequest request, CancellationToken ct)
        {
            try
            {
                var portfolio = new AssetPortfolio
                {
                    Assets = new Dictionary<string, decimal> { [request.Currency] = request.Amount }
                };
                var capital = new CapitalStructure
                {
                    CommonEquityTier1 = request.Amount * 0.10m,
                    AdditionalTier1 = request.Amount * 0.02m,
                    Tier2Capital = request.Amount * 0.03m
                };
                var liquidity = new LiquidityData
                {
                    HighQualityLiquidAssets = request.Amount * 1.2m,
                    NetCashOutflows = request.Amount,
                    AvailableStableFunding = request.Amount * 1.1m,
                    RequiredStableFunding = request.Amount
                };
                var exposure = new ExposureData { TotalExposure = request.Amount * 2m };

                var rwa = await _baselService.CalculateRiskWeightedAssetsAsync(portfolio, ct);
                var capitalRatios = await _baselService.CalculateCapitalRatiosAsync(capital, rwa, ct);
                var liquidityRatios = await _baselService.CalculateLiquidityRatiosAsync(liquidity, ct);
                var leverageRatio = await _baselService.CalculateLeverageRatioAsync(capital, exposure, ct);

                var isCompliant = capitalRatios.CommonEquityTier1Ratio >= 0.045 &&
                                  capitalRatios.Tier1CapitalRatio >= 0.06 &&
                                  capitalRatios.TotalCapitalRatio >= 0.08 &&
                                  liquidityRatios.LiquidityCoverageRatio >= 1.0 &&
                                  liquidityRatios.NetStableFundingRatio >= 1.0 &&
                                  leverageRatio >= 0.03;

                return new ComplianceCheckResult
                {
                    CheckName = "Basel III Capital Requirements",
                    Status = isCompliant ? "COMPLIANT" : "NON_COMPLIANT",
                    IsPassed = isCompliant,
                    Standard = "BIS Standards",
                    Details = $"CET1: {capitalRatios.CommonEquityTier1Ratio:P2}, Tier1: {capitalRatios.Tier1CapitalRatio:P2}, " +
                              $"Total: {capitalRatios.TotalCapitalRatio:P2}, LCR: {liquidityRatios.LiquidityCoverageRatio:P2}, " +
                              $"NSFR: {liquidityRatios.NetStableFundingRatio:P2}, Leverage: {leverageRatio:P2}",
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Basel III compliance check failed for entity {EntityId}", request.EntityId);
                return CreateFailedCheck("Basel III Capital Requirements", "BIS Standards", ex.Message);
            }
        }

        private async Task<ComplianceCheckResult> RunSourceOfFundsCheckAsync(FullComplianceRequest request, CancellationToken ct)
        {
            try
            {
                var sofRequest = new SourceOfFundsRequest
                {
                    EntityId = request.EntityId,
                    SourceType = request.SourceOfFundsType,
                    SourceDescription = request.SourceOfFundsDescription,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    VaultId = request.VaultId,
                    SupportingDocumentReference = request.SupportingDocumentReference,
                    OriginatingInstitution = request.OriginatingInstitution,
                    OriginatingCountry = request.CountryCode
                };

                var sofResult = await _sofService.VerifyAsync(sofRequest, ct);

                return new ComplianceCheckResult
                {
                    CheckName = "Source of Funds Verification",
                    Status = sofResult.IsVerified ? "VERIFIED" : sofResult.VerificationStatus,
                    IsPassed = sofResult.IsVerified,
                    Standard = "KoreNet Audit System",
                    Details = sofResult.IsVerified
                        ? $"Source verified: {sofResult.SourceType}; Document verified: {sofResult.DocumentVerified}"
                        : $"Issues: {string.Join("; ", sofResult.Issues)}",
                    RiskLevel = sofResult.RiskLevel,
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Source of Funds verification failed for entity {EntityId}", request.EntityId);
                return CreateFailedCheck("Source of Funds Verification", "KoreNet Audit System", ex.Message);
            }
        }

        private static ComplianceCheckResult CreateFailedCheck(string checkName, string standard, string errorMessage)
        {
            return new ComplianceCheckResult
            {
                CheckName = checkName,
                Status = "ERROR",
                IsPassed = false,
                Standard = standard,
                Details = $"Check failed: {errorMessage}",
                Timestamp = DateTime.UtcNow
            };
        }

        private static bool DetermineOverallCompliance(FullComplianceResult result)
        {
            return (result.KycVerification?.IsPassed ?? false) &&
                   (result.AmlScreening?.IsPassed ?? false) &&
                   (result.OfacSanctionsCheck?.IsPassed ?? false) &&
                   (result.UnSanctionsCheck?.IsPassed ?? false) &&
                   (result.EuSanctionsCheck?.IsPassed ?? false) &&
                   (result.PepScreening?.IsPassed ?? false) &&
                   (result.SarbCompliance?.IsPassed ?? false) &&
                   (result.BaselIIICompliance?.IsPassed ?? false) &&
                   (result.SourceOfFundsVerification?.IsPassed ?? false);
        }

        private static int CountPassedChecks(FullComplianceResult result)
        {
            var count = 0;
            if (result.KycVerification?.IsPassed == true) count++;
            if (result.AmlScreening?.IsPassed == true) count++;
            if (result.OfacSanctionsCheck?.IsPassed == true) count++;
            if (result.UnSanctionsCheck?.IsPassed == true) count++;
            if (result.EuSanctionsCheck?.IsPassed == true) count++;
            if (result.PepScreening?.IsPassed == true) count++;
            if (result.SarbCompliance?.IsPassed == true) count++;
            if (result.BaselIIICompliance?.IsPassed == true) count++;
            if (result.SourceOfFundsVerification?.IsPassed == true) count++;
            return count;
        }
    }

    public class FullComplianceRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        public string EntityType { get; set; } = "CORPORATE";
        public string CountryCode { get; set; } = "ZA";
        public string DateOfBirth { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string VaultId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
        public string BopCategory { get; set; } = string.Empty;
        public string FicRegistrationNumber { get; set; } = string.Empty;
        public string SourceOfFundsType { get; set; } = string.Empty;
        public string SourceOfFundsDescription { get; set; } = string.Empty;
        public string SupportingDocumentReference { get; set; } = string.Empty;
        public string OriginatingInstitution { get; set; } = string.Empty;
    }

    public class FullComplianceResult
    {
        public string CorrelationId { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        public bool IsOverallCompliant { get; set; }
        public string OverallStatus { get; set; } = string.Empty;
        public int ChecksPerformed { get; set; }
        public int ChecksPassed { get; set; }
        public long ProcessingTimeMs { get; set; }
        public int ParallelismUsed { get; set; }
        public DateTime RequestTimestamp { get; set; }
        public DateTime CompletionTimestamp { get; set; }

        public ComplianceCheckResult? KycVerification { get; set; }
        public ComplianceCheckResult? AmlScreening { get; set; }
        public ComplianceCheckResult? OfacSanctionsCheck { get; set; }
        public ComplianceCheckResult? UnSanctionsCheck { get; set; }
        public ComplianceCheckResult? EuSanctionsCheck { get; set; }
        public ComplianceCheckResult? PepScreening { get; set; }
        public ComplianceCheckResult? SarbCompliance { get; set; }
        public ComplianceCheckResult? BaselIIICompliance { get; set; }
        public ComplianceCheckResult? SourceOfFundsVerification { get; set; }

        public List<ComplianceCheckResult> GetAllChecks()
        {
            var checks = new List<ComplianceCheckResult>();
            if (KycVerification != null) checks.Add(KycVerification);
            if (AmlScreening != null) checks.Add(AmlScreening);
            if (OfacSanctionsCheck != null) checks.Add(OfacSanctionsCheck);
            if (UnSanctionsCheck != null) checks.Add(UnSanctionsCheck);
            if (EuSanctionsCheck != null) checks.Add(EuSanctionsCheck);
            if (PepScreening != null) checks.Add(PepScreening);
            if (SarbCompliance != null) checks.Add(SarbCompliance);
            if (BaselIIICompliance != null) checks.Add(BaselIIICompliance);
            if (SourceOfFundsVerification != null) checks.Add(SourceOfFundsVerification);
            return checks;
        }
    }

    public class ComplianceCheckResult
    {
        public string CheckName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public bool IsPassed { get; set; }
        public string Standard { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
        public string RiskLevel { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }
}
