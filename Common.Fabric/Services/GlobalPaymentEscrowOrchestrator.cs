using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Compliance;
using Common.Fabric.Security;

using Common.Fabric.Extensions;
using Common.Fabric.Models;
using Rails.Module.Services;

namespace Common.Fabric.Services
{
    /// <summary>
    /// </summary>
    public interface IGlobalPaymentEscrowOrchestrator
    {
        Task<GlobalPaymentEscrowResult> ProcessPaymentWithEscrowAsync(GlobalPaymentRequest request, CancellationToken ct = default);
        Task<EscrowVerificationResult> VerifyPaymentEscrowAsync(string paymentId, CancellationToken ct = default);
        Task<ULLBroadcastResult> BroadcastPaymentToULLAsync(string paymentId, string escrowId, CancellationToken ct = default);
        Task<GlobalPaymentEscrowResult> ProcessSimulationToProductionAsync(string simulationId, CancellationToken ct = default);
    }

    public class GlobalPaymentEscrowOrchestrator : IGlobalPaymentEscrowOrchestrator
    {
        private readonly ILogger<GlobalPaymentEscrowOrchestrator> _logger;
    private readonly IRailsService _railsService;
        private readonly IEscrowSmartContractService _escrowService;
        private readonly IUniversalSettlementService _settlementService;
        private readonly IRegulatoryComplianceEngine _complianceEngine;
        private readonly IUniversalLickService _lickService;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;

        public GlobalPaymentEscrowOrchestrator(
            ILogger<GlobalPaymentEscrowOrchestrator> logger,
            IEscrowSmartContractService escrowService,
            IUniversalSettlementService settlementService,
            IRegulatoryComplianceEngine complianceEngine,
            IUniversalLickService lickService,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
        IRailsService railsService)
        {
            _logger = logger;
        _railsService = railsService;
            _escrowService = escrowService;
            _settlementService = settlementService;
            _complianceEngine = complianceEngine;
            _lickService = lickService;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
        }

        public async Task<GlobalPaymentEscrowResult> ProcessPaymentWithEscrowAsync(
            GlobalPaymentRequest request, 
            CancellationToken ct = default)
        {
            var paymentId = request.PaymentId ?? _koreIdService.GenerateTransactionKoreId();

            if (request.Amount <= 0 ||
                string.IsNullOrWhiteSpace(request.SourceAccount) ||
                string.IsNullOrWhiteSpace(request.DestinationAccount) ||
                string.IsNullOrWhiteSpace(request.Currency) ||
                request.AuthorizedSigners == null ||
                request.AuthorizedSigners.Count == 0)
            {
                return new GlobalPaymentEscrowResult
                {
                    Success = false,
                    PaymentId = paymentId,
                    ErrorMessage = "Amount, source account, destination account, currency, and authorized signers are required."
                };
            }
            
            try
            {
                _logger.LogInformation(
                    "Processing global payment {PaymentId} with escrow protection: {Amount} {Currency} from {Source} to {Destination}",
                    paymentId, request.Amount, request.Currency, request.SourceAccount, request.DestinationAccount);

                var escrowCreationResult = await CreatePaymentEscrowAsync(paymentId, request, ct);
                if (!escrowCreationResult.Success ||
                    string.IsNullOrWhiteSpace(escrowCreationResult.EscrowId) ||
                    string.IsNullOrWhiteSpace(escrowCreationResult.TransactionHash))
                {
                    return new GlobalPaymentEscrowResult
                    {
                        Success = false,
                        PaymentId = paymentId,
                        ErrorMessage = $"Escrow creation failed: {escrowCreationResult.ErrorMessage}"
                    };
                }

                var fundingResult = await _escrowService.FundEscrowAsync(escrowCreationResult.EscrowId, ct);
                if (!fundingResult.Success || string.IsNullOrWhiteSpace(fundingResult.TransactionHash))
                {
                    return new GlobalPaymentEscrowResult
                    {
                        Success = false,
                        PaymentId = paymentId,
                        EscrowId = escrowCreationResult.EscrowId,
                        ErrorMessage = $"Escrow funding failed: {fundingResult.ErrorMessage}"
                    };
                }

                var complianceResult = await VerifyPaymentComplianceAsync(paymentId, request, ct);
                if (!complianceResult.IsCompliant || string.IsNullOrWhiteSpace(complianceResult.ProofHash))
                {
                    return new GlobalPaymentEscrowResult
                    {
                        Success = false,
                        PaymentId = paymentId,
                        EscrowId = escrowCreationResult.EscrowId,
                        ErrorMessage = $"Compliance verification failed: {string.Join(", ", complianceResult.Issues)}"
                    };
                }

                var conditionVerificationResult = await VerifyEscrowConditionsAsync(
                    escrowCreationResult.EscrowId, 
                    escrowCreationResult.ConditionHashes, 
                    ct);
                
                if (!conditionVerificationResult.AllConditionsMet)
                {
                    return new GlobalPaymentEscrowResult
                    {
                        Success = false,
                        PaymentId = paymentId,
                        EscrowId = escrowCreationResult.EscrowId,
                        ErrorMessage = "Not all escrow conditions met"
                    };
                }

                var escrowComplianceResult = await _escrowService.VerifyComplianceAsync(
                    escrowCreationResult.EscrowId, 
                    complianceResult.ProofHash, 
                    ct);
                
                if (!escrowComplianceResult.Success ||
                    string.IsNullOrWhiteSpace(escrowComplianceResult.TransactionHash))
                {
                    return new GlobalPaymentEscrowResult
                    {
                        Success = false,
                        PaymentId = paymentId,
                        EscrowId = escrowCreationResult.EscrowId,
                        ErrorMessage = "Escrow compliance verification failed"
                    };
                }

                var settlementResult = await ExecutePaymentSettlementAsync(paymentId, request, ct);
                if (!settlementResult.Success ||
                    string.IsNullOrWhiteSpace(settlementResult.SettlementId) ||
                    string.IsNullOrWhiteSpace(settlementResult.TransactionHash))
                {
                    return new GlobalPaymentEscrowResult
                    {
                        Success = false,
                        PaymentId = paymentId,
                        EscrowId = escrowCreationResult.EscrowId,
                        ErrorMessage = $"Settlement failed: {settlementResult.ErrorMessage}"
                    };
                }

                var releaseResult = await _escrowService.ReleaseEscrowAsync(escrowCreationResult.EscrowId, ct);
                if (!releaseResult.Success || string.IsNullOrWhiteSpace(releaseResult.TransactionHash))
                {
                    return new GlobalPaymentEscrowResult
                    {
                        Success = false,
                        PaymentId = paymentId,
                        EscrowId = escrowCreationResult.EscrowId,
                        ErrorMessage = $"Escrow release failed: {releaseResult.ErrorMessage}"
                    };
                }

                var ullBroadcastResult = await BroadcastPaymentToULLAsync(
                    paymentId, 
                    escrowCreationResult.EscrowId, 
                    ct);

                if (!ullBroadcastResult.Success || string.IsNullOrWhiteSpace(ullBroadcastResult.BroadcastId))
                {
                    return new GlobalPaymentEscrowResult
                    {
                        Success = false,
                        PaymentId = paymentId,
                        EscrowId = escrowCreationResult.EscrowId,
                        SettlementId = settlementResult.SettlementId,
                        TransactionHash = releaseResult.TransactionHash,
                        ErrorMessage = $"ULL broadcast failed: {ullBroadcastResult.ErrorMessage}"
                    };
                }

                await _auditTrail.LogAsync("GlobalPaymentWithEscrowCompleted", new
                {
                    paymentId,
                    escrowId = escrowCreationResult.EscrowId,
                    amount = request.Amount,
                    currency = request.Currency,
                    sourceAccount = request.SourceAccount,
                    destinationAccount = request.DestinationAccount,
                    settlementId = settlementResult.SettlementId,
                    ullBroadcastId = ullBroadcastResult.BroadcastId,
                    timestamp = DateTime.UtcNow
                });

                return new GlobalPaymentEscrowResult
                {
                    Success = true,
                    PaymentId = paymentId,
                    EscrowId = escrowCreationResult.EscrowId,
                    SettlementId = settlementResult.SettlementId,
                    ULLBroadcastId = ullBroadcastResult.BroadcastId,
                    TransactionHash = releaseResult.TransactionHash,
                    ComplianceProof = complianceResult.ProofHash,
                    CompletedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Global payment with escrow failed for payment {PaymentId}", paymentId);
                throw;
            }
        }

        public Task<EscrowVerificationResult> VerifyPaymentEscrowAsync(
            string paymentId, 
            CancellationToken ct = default)
        {
            return Task.FromResult(new EscrowVerificationResult
            {
                Success = false,
                PaymentId = paymentId,
                ErrorMessage = "Payment-to-escrow lookup provider is unavailable."
            });
        }

        public async Task<ULLBroadcastResult> BroadcastPaymentToULLAsync(
            string paymentId, 
            string escrowId, 
            CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(paymentId) || string.IsNullOrWhiteSpace(escrowId))
            {
                return new ULLBroadcastResult
                {
                    Success = false,
                    SettlementId = paymentId,
                    ErrorMessage = "Payment ID and escrow ID are required."
                };
            }

            try
            {
                _logger.LogInformation(
                    "Broadcasting payment {PaymentId} with escrow {EscrowId} to ULL", 
                    paymentId, escrowId);

                var result = await _settlementService.BroadcastToULLAsync(
                    $"{paymentId}-{escrowId}",
                    ct);
                var acknowledged = result.Success &&
                                   !string.IsNullOrWhiteSpace(result.BroadcastId) &&
                                   result.Targets.Count > 0 &&
                                   result.Targets.Values.All(success => success);

                await _auditTrail.LogAsync("PaymentULLBroadcast", new
                {
                    paymentId,
                    escrowId,
                    result.BroadcastId,
                    result.Targets,
                    success = acknowledged,
                    timestamp = DateTime.UtcNow
                });

                if (!acknowledged)
                {
                    result.Success = false;
                    result.ErrorMessage = "ULL fan-out did not acknowledge every target.";
                }

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ULL broadcast failed for payment {PaymentId}", paymentId);
                throw;
            }
        }

        public async Task<GlobalPaymentEscrowResult> ProcessSimulationToProductionAsync(
            string simulationId, 
            CancellationToken ct = default)
        {
            
            // All payments must be created directly as production payments
            _logger.LogError("Simulation-to-production conversion not supported. Create production payment directly.");
            
            throw new InvalidOperationException(
                "Simulation mode is disabled in production. All payments must be created as production payments directly using ProcessPaymentWithEscrowAsync.");
        }

        private async Task<SmartContractEscrowCreationResult> CreatePaymentEscrowAsync(
            string paymentId, 
            GlobalPaymentRequest request, 
            CancellationToken ct)
        {
            var escrowRequest = new CreateEscrowRequest
            {
                EscrowId = $"ESC-PAYMENT-{paymentId}",
                Chain = DetermineBlockchainChain(request.Currency),
                Beneficiary = request.DestinationAccount,
                Agent = "KoreNet-Global-Payment-System",
                Amount = request.Amount,
                TokenAddress = GetTokenAddress(request.Currency),
                Conditions = new List<string>
                {
                    "COMPLIANCE_VERIFIED",
                    "MULTI_SIGNATURE_VALIDATED",
                    "SETTLEMENT_CONFIRMED",
                    "REGULATORY_APPROVED"
                },
                Purpose = $"Global payment escrow for {request.Purpose}",
                IsRegulatory = true,
                AuthorizedSigners = request.AuthorizedSigners!
            };

            return await _escrowService.CreateEscrowAsync(escrowRequest, ct);
        }

        private async Task<ComplianceValidationResult> VerifyPaymentComplianceAsync(
            string paymentId, 
            GlobalPaymentRequest request, 
            CancellationToken ct)
        {
            var baselRequest = new Common.Fabric.Compliance.BaselComplianceRequest
            {
                InstitutionId = request.SourceAccount,
                AssetPortfolio = new Common.Fabric.Compliance.AssetPortfolio(),
                CapitalStructure = new Common.Fabric.Compliance.CapitalStructure(),
                LiquidityData = new Common.Fabric.Compliance.LiquidityData(),
                ExposureData = new Common.Fabric.Compliance.ExposureData()
            };
            var baselCompliance = await _complianceEngine.ValidateBaselIIIComplianceAsync(baselRequest, ct);

            var fatfRequest = new Common.Fabric.Compliance.FatfTravelRuleRequest
            {
                TransactionId = paymentId,
                TransactionAmount = request.Amount,
                Currency = request.Currency,
                BeneficiaryInfo = new Common.Fabric.Compliance.BeneficiaryInfo(),
                OriginatorInfo = new Common.Fabric.Compliance.OriginatorInfo(),
                EncryptedData = new Common.Fabric.Compliance.EncryptedData()
            };
            var fatfCompliance = await _complianceEngine.ValidateFATFTravelRuleAsync(fatfRequest, ct);

            var ofacRequest = new Common.Fabric.Compliance.OfacSanctionsRequest
            {
                RequestId = paymentId,
                Entities = new List<Common.Fabric.Compliance.EntityInfo>(),
                FuzzyMatchThreshold = 0.8
            };
            var ofacCompliance = await _complianceEngine.ValidateOFACSanctionsAsync(ofacRequest, ct);

            var allCompliant = baselCompliance.IsCompliant && 
                              fatfCompliance.IsCompliant && 
                              ofacCompliance.IsCompliant;

            var issues = new List<string>();

            if (!baselCompliance.IsCompliant)
            {
                issues.Add($"Basel III compliance failed: {baselCompliance.ComplianceLevel}");
            }
            if (!fatfCompliance.IsCompliant)
            {
                issues.Add($"FATF Travel Rule compliance failed: Score {fatfCompliance.ComplianceScore}");
            }
            if (!ofacCompliance.IsCompliant)
            {
                issues.Add($"OFAC sanctions screening failed: {ofacCompliance.BlockedEntities} blocked entities");
            }

            var proofHash = string.Empty;
            if (allCompliant)
            {
                var proofPayload = string.Join("|", new[]
                {
                    paymentId,
                    request.SourceAccount,
                    request.DestinationAccount,
                    request.Amount.ToString(System.Globalization.CultureInfo.InvariantCulture),
                    request.Currency,
                    baselCompliance.ValidationTimestamp.ToUniversalTime().ToString("O"),
                    fatfCompliance.ValidationTimestamp.ToUniversalTime().ToString("O"),
                    ofacCompliance.ScreeningTimestamp.ToUniversalTime().ToString("O")
                });
                var proof = await _lickService.GenerateLickSignatureAsync(
                    proofPayload,
                    "compliance",
                    ct);
                if (!proof.Success || string.IsNullOrWhiteSpace(proof.Signature))
                {
                    allCompliant = false;
                    issues.Add("Compliance proof signing failed.");
                }
                else
                {
                    proofHash = proof.Signature;
                }
            }

            return new ComplianceValidationResult
            {
                IsCompliant = allCompliant,
                ProofHash = proofHash,
                Issues = issues
            };
        }

        private async Task<EscrowConditionVerificationResult> VerifyEscrowConditionsAsync(
            string escrowId, 
            List<string> conditionHashes, 
            CancellationToken ct)
        {
            var verificationResults = new List<bool>();

            foreach (var conditionHash in conditionHashes)
            {
                var result = await _escrowService.VerifyConditionAsync(escrowId, conditionHash, ct);
                verificationResults.Add(result.Success);
            }

            return new EscrowConditionVerificationResult
            {
                AllConditionsMet = verificationResults.All(r => r),
                ConditionsVerified = verificationResults.Count(r => r),
                TotalConditions = conditionHashes.Count
            };
        }

        private async Task<SettlementResult> ExecutePaymentSettlementAsync(
            string paymentId, 
            GlobalPaymentRequest request, 
            CancellationToken ct)
        {
            var settlementRequest = new SettlementRequest
            {
                SettlementId = $"SETTLE-{paymentId}",
                Amount = request.Amount,
                Currency = request.Currency,
                SourceAccount = request.SourceAccount,
                DestinationAccount = request.DestinationAccount,
                Signatures = new List<LickSignature>(),
                RequiredSignatures = 2,
                Metadata = new Dictionary<string, object>
                {
                    ["paymentId"] = paymentId,
                    ["purpose"] = request.Purpose,
                    ["isProduction"] = request.IsProduction
                }
            };

            return await _settlementService.InitiateSettlementAsync(settlementRequest, ct);
        }

        private string DetermineBlockchainChain(string currency)
        {
            return currency.ToUpper() switch
            {
                "BTC" => "bitcoin",
                "ETH" or "USDT" or "USDC" => "ethereum",
                "TRX" => "tron",
                "BNB" => "bsc",
                "MATIC" => "polygon",
                "AVAX" => "avalanche",
                _ => "ethereum" // Default to Ethereum for fiat-backed stablecoins
            };
        }

        private string GetTokenAddress(string currency)
        {
            return currency.ToUpper() switch
            {
                "USDT" => "0xdAC17F958D2ee523a2206206994597C13D831ec7", // USDT on Ethereum
                "USDC" => "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", // USDC on Ethereum
                "ETH" => "0x0000000000000000000000000000000000000000", // Native ETH
                _ => "0x0000000000000000000000000000000000000000" // Native token
            };
        }
    }

    public class GlobalPaymentRequest
    {
        public string? PaymentId { get; set; }
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        public List<string>? AuthorizedSigners { get; set; }
        public bool IsProduction { get; set; } = true;
    }

    public class GlobalPaymentEscrowResult
    {
        public bool Success { get; set; }
        public string PaymentId { get; set; } = string.Empty;
        public string EscrowId { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public string ULLBroadcastId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string ComplianceProof { get; set; } = string.Empty;
        public DateTime CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class EscrowVerificationResult
    {
        public bool Success { get; set; }
        public string PaymentId { get; set; } = string.Empty;
        public bool IsEscrowActive { get; set; }
        public bool IsFullyFunded { get; set; }
        public bool AllConditionsMet { get; set; }
        public bool ComplianceVerified { get; set; }
        public DateTime VerifiedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class EscrowConditionVerificationResult
    {
        public string EscrowId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public bool Bypassed { get; set; }
        public string Message { get; set; } = string.Empty;
        public bool AllConditionsMet { get; set; }
        public int ConditionsMet { get; set; }
        public int ConditionsVerified { get; set; }
        public int TotalConditions { get; set; }
        public DateTime VerifiedAt { get; set; }
    }

    
}
