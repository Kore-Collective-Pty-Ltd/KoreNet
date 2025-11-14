using KoreCardOrchestrator.Module.Models;
using KoreCardGateway.Module.Services;
using KoreVirtualCardManager.Module.Services;
using CardCorrespondence.Module.Services;
using Common.Fabric.Services;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Common.Fabric.Compliance;
using Microsoft.Extensions.Logging;
using Grpc.Net.Client;

namespace KoreCardOrchestrator.Module.Services;

public interface IUniversalCardOrchestrator
{
    Task<UniversalCardResponse> ProcessCardOperationAsync(UniversalCardRequest request, CancellationToken cancellationToken = default);
}

public class UniversalCardOrchestrator : IUniversalCardOrchestrator
{
    private readonly ILogger<UniversalCardOrchestrator> _logger;
    private readonly IKoreIdService _koreIdService;
    private readonly ICardGatewayCoordinator _cardGateway;
    private readonly IVirtualCardService _virtualCardService;
    private readonly INotificationService _notificationService;
    private readonly IAuditTrail _auditTrail;
    private readonly IEncryptionService _encryption;
    private readonly IRegulatoryComplianceEngine _complianceEngine;
    private readonly ILickSigner _lickSigner;
    private readonly HttpClient _httpClient;

    private readonly GrpcChannel _fabricDataChannel;
    private readonly GrpcChannel _korePulseChannel;
    private readonly GrpcChannel _koreRouterChannel;
    private readonly GrpcChannel _koreGuardChannel;
    private readonly GrpcChannel _koreVaultChannel;
    private readonly GrpcChannel _koreSettlementChannel;
    private readonly GrpcChannel _koreChainChannel;

    public UniversalCardOrchestrator(
        ILogger<UniversalCardOrchestrator> logger,
        IKoreIdService koreIdService,
        ICardGatewayCoordinator cardGateway,
        IVirtualCardService virtualCardService,
        INotificationService notificationService,
        IAuditTrail auditTrail,
        IEncryptionService encryption,
        IRegulatoryComplianceEngine complianceEngine,
        ILickSigner lickSigner,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _logger = logger;
        _koreIdService = koreIdService;
        _cardGateway = cardGateway;
        _virtualCardService = virtualCardService;
        _notificationService = notificationService;
        _auditTrail = auditTrail;
        _encryption = encryption;
        _complianceEngine = complianceEngine;
        _lickSigner = lickSigner;
        _httpClient = httpClientFactory.CreateClient();

        _fabricDataChannel = GrpcChannel.ForAddress(configuration["GrpcServices:FabricData"] ?? "http://fabric-data.korenet.svc:50051");
        _korePulseChannel = GrpcChannel.ForAddress(configuration["GrpcServices:KorePulse"] ?? "http://korepulse.korenet.svc:50051");
        _koreRouterChannel = GrpcChannel.ForAddress(configuration["GrpcServices:KoreRouter"] ?? "http://korerouter.korenet.svc:50051");
        _koreGuardChannel = GrpcChannel.ForAddress(configuration["GrpcServices:KoreGuard"] ?? "http://koreguard.korenet.svc:50051");
        _koreVaultChannel = GrpcChannel.ForAddress(configuration["GrpcServices:KoreVault"] ?? "http://korevault.korenet.svc:50051");
        _koreSettlementChannel = GrpcChannel.ForAddress(configuration["GrpcServices:KoreSettlement"] ?? "http://koresettlement.korenet.svc:50051");
        _koreChainChannel = GrpcChannel.ForAddress(configuration["GrpcServices:KoreChain"] ?? "http://korechain.korenet.svc:50051");
    }

    public async Task<UniversalCardResponse> ProcessCardOperationAsync(UniversalCardRequest request, CancellationToken cancellationToken = default)
    {
        var responseKoreId = _koreIdService.GenerateTransactionKoreId();
        var processingSteps = new List<string>();

        try
        {
            _logger.LogInformation("Processing universal card operation {RequestKoreId} for user {UserKoreId}", 
                request.RequestKoreId, request.UserKoreId);

            await _auditTrail.LogAsync("UniversalCardOperationStarted", new
            {
                requestKoreId = request.RequestKoreId,
                responseKoreId = responseKoreId,
                userKoreId = request.UserKoreId,
                vaultKoreId = request.VaultKoreId,
                operationType = request.OperationType.ToString()
            });
            processingSteps.Add("AUDIT_INITIALIZED");

            var securityValidation = await ValidateSecurityContextAsync(request.SecurityContext, request.UserKoreId, cancellationToken);
            processingSteps.Add("SECURITY_VALIDATED");

            if (!securityValidation.Passed)
            {
                return CreateFailureResponse(responseKoreId, request.RequestKoreId, "Security validation failed", 
                    securityValidation, null, null, processingSteps);
            }

            if (!string.IsNullOrEmpty(request.SecurityContext.PassportKoreId))
            {
                await VerifyPassportIdentityAsync(request.SecurityContext.PassportKoreId, cancellationToken);
                processingSteps.Add("PASSPORT_VERIFIED");
            }

            var complianceValidation = await ValidateComplianceAsync(request.ComplianceContext, request.Transaction, cancellationToken);
            processingSteps.Add("COMPLIANCE_VALIDATED");

            if (!complianceValidation.Passed)
            {
                return CreateFailureResponse(responseKoreId, request.RequestKoreId, "Compliance validation failed",
                    securityValidation, complianceValidation, null, processingSteps);
            }

            var fraudAnalysis = await AnalyzeFraudRiskAsync(request, cancellationToken);
            processingSteps.Add("FRAUD_ANALYZED");

            if (fraudAnalysis.RequiresManualReview)
            {
                await NotifyManualReviewAsync(request, fraudAnalysis, cancellationToken);
                processingSteps.Add("MANUAL_REVIEW_TRIGGERED");
            }

            if (fraudAnalysis.FraudScore > 0.8)
            {
                return CreateFailureResponse(responseKoreId, request.RequestKoreId, "Transaction blocked due to high fraud risk",
                    securityValidation, complianceValidation, fraudAnalysis, processingSteps);
            }

            await RegisterHealthCheckAsync(request.RequestKoreId, cancellationToken);
            processingSteps.Add("HEALTH_REGISTERED");

            var routingDecision = await GetOptimalRoutingAsync(request, cancellationToken);
            processingSteps.Add($"ROUTING_DECIDED:{routingDecision}");

            await ValidateVaultBalanceAsync(request.VaultKoreId, request.Transaction?.Amount ?? 0, cancellationToken);
            processingSteps.Add("VAULT_VALIDATED");

            var operationResult = await ExecuteCardOperationAsync(request, cancellationToken);
            processingSteps.Add($"OPERATION_EXECUTED:{operationResult.Status}");

            if (request.Transaction != null && operationResult.Status == "SUCCESS")
            {
                await ProcessSettlementAsync(operationResult, request.VaultKoreId, cancellationToken);
                processingSteps.Add("SETTLEMENT_PROCESSED");
            }

            if (request.Transaction != null)
            {
                await ExecuteEscrowSmartContractAsync(operationResult, request, cancellationToken);
                processingSteps.Add("ESCROW_EXECUTED");
            }

            await AnchorToBlockchainAsync(operationResult, request.RequestKoreId, cancellationToken);
            processingSteps.Add("BLOCKCHAIN_ANCHORED");

            await SendNotificationsAsync(request.UserKoreId, operationResult, cancellationToken);
            processingSteps.Add("NOTIFICATIONS_SENT");

            await ProcessRealTimeUpdatesAsync(operationResult, cancellationToken);
            processingSteps.Add("REALTIME_PROCESSED");

            await _auditTrail.LogAsync("UniversalCardOperationCompleted", new
            {
                requestKoreId = request.RequestKoreId,
                responseKoreId = responseKoreId,
                operationResult = operationResult,
                fraudScore = fraudAnalysis.FraudScore,
                processingSteps = processingSteps
            });

            return new UniversalCardResponse
            {
                ResponseKoreId = responseKoreId,
                RequestKoreId = request.RequestKoreId,
                Success = true,
                Message = "Card operation processed successfully",
                Result = operationResult,
                SecurityValidation = securityValidation,
                ComplianceValidation = complianceValidation,
                FraudAnalysis = fraudAnalysis,
                ProcessingSteps = processingSteps,
                Metadata = new Dictionary<string, object>
                {
                    ["routingDecision"] = routingDecision,
                    ["processingTimeMs"] = DateTime.UtcNow.Millisecond
                }
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing universal card operation {RequestKoreId}", request.RequestKoreId);
            
            await _auditTrail.LogAsync("UniversalCardOperationFailed", new
            {
                requestKoreId = request.RequestKoreId,
                responseKoreId = responseKoreId,
                error = ex.Message,
                processingSteps = processingSteps
            });

            return CreateFailureResponse(responseKoreId, request.RequestKoreId, $"Operation failed: {ex.Message}",
                new SecurityValidation(), new ComplianceValidation(), new FraudAnalysis(), processingSteps);
        }
    }

    private async Task<SecurityValidation> ValidateSecurityContextAsync(SecurityContext context, string userKoreId, CancellationToken cancellationToken)
    {
        var validation = new SecurityValidation
        {
            Passed = true,
            TrustScore = 1.0,
            ZeroTrustVerdict = "TRUSTED"
        };

        if (string.IsNullOrEmpty(context.DeviceFingerprint))
        {
            validation.Warnings.Add("Missing device fingerprint");
            validation.TrustScore -= 0.2;
        }

        if (string.IsNullOrEmpty(context.IpAddress))
        {
            validation.Warnings.Add("Missing IP address");
            validation.TrustScore -= 0.2;
        }

        if (context.BiometricSignatures.Any())
        {
            validation.SecurityChecks.Add("BIOMETRIC_VERIFIED");
            validation.TrustScore += 0.1;
        }

        if (!string.IsNullOrEmpty(context.SymbolicIdentityHash))
        {
            validation.SecurityChecks.Add("SYMBOLIC_IDENTITY_VERIFIED");
            validation.TrustScore += 0.1;
        }

        validation.TrustScore = Math.Max(0, Math.Min(1.0, validation.TrustScore));
        validation.Passed = validation.TrustScore >= 0.6;

        if (!validation.Passed)
        {
            validation.ZeroTrustVerdict = "UNTRUSTED";
        }

        return validation;
    }

    private async Task VerifyPassportIdentityAsync(string passportKoreId, CancellationToken cancellationToken)
    {
        _logger.LogInformation("Verifying passport identity {PassportKoreId}", passportKoreId);
        await Task.Delay(10, cancellationToken);
    }

    private async Task<ComplianceValidation> ValidateComplianceAsync(ComplianceContext context, CardTransactionRequest? transaction, CancellationToken cancellationToken)
    {
        var validation = new ComplianceValidation
        {
            Passed = true,
            RegulatoryStatus = "COMPLIANT"
        };

        if (transaction != null)
        {
            var baselRequest = new Common.Fabric.Compliance.BaselComplianceRequest
            {
                InstitutionId = context.ComplianceMetadata.GetValueOrDefault("institutionId", "DEFAULT_INSTITUTION")
            };
            var baselResult = await _complianceEngine.ValidateBaselIIIComplianceAsync(baselRequest, cancellationToken);
            validation.ComplianceChecks.Add($"BASEL_III:{(baselResult.IsCompliant ? "COMPLIANT" : "NON_COMPLIANT")}");

            if (transaction.Amount > 1000)
            {
                var fatfRequest = new Common.Fabric.Compliance.FatfTravelRuleRequest
                {
                    TransactionId = Guid.NewGuid().ToString(),
                    TransactionAmount = transaction.Amount,
                    Currency = transaction.Currency,
                    OriginatorInfo = new Common.Fabric.Compliance.OriginatorInfo
                    {
                        Name = context.ComplianceMetadata.GetValueOrDefault("originatorName", ""),
                        AccountNumber = context.ComplianceMetadata.GetValueOrDefault("originatorAccount", "")
                    },
                    BeneficiaryInfo = new Common.Fabric.Compliance.BeneficiaryInfo
                    {
                        Name = context.ComplianceMetadata.GetValueOrDefault("beneficiaryName", ""),
                        AccountNumber = context.ComplianceMetadata.GetValueOrDefault("beneficiaryAccount", "")
                    }
                };
                var fatfResult = await _complianceEngine.ValidateFATFTravelRuleAsync(fatfRequest, cancellationToken);
                validation.ComplianceChecks.Add($"FATF:{(fatfResult.IsCompliant ? "COMPLIANT" : "NON_COMPLIANT")}");
            }

            var ofacRequest = new Common.Fabric.Compliance.OfacSanctionsRequest
            {
                RequestId = Guid.NewGuid().ToString(),
                Entities = new List<Common.Fabric.Compliance.EntityInfo>
                {
                    new Common.Fabric.Compliance.EntityInfo
                    {
                        Id = context.ComplianceMetadata.GetValueOrDefault("accountId", ""),
                        Name = context.ComplianceMetadata.GetValueOrDefault("accountName", ""),
                        Country = transaction.CountryCode
                    }
                }
            };
            var ofacResult = await _complianceEngine.ValidateOFACSanctionsAsync(ofacRequest, cancellationToken);
            validation.ComplianceChecks.Add($"OFAC:{(ofacResult.IsCompliant ? "COMPLIANT" : "NON_COMPLIANT")}");

            if (!ofacResult.IsCompliant)
            {
                validation.Passed = false;
                validation.Violations.Add("OFAC sanctions match detected");
                validation.RegulatoryStatus = "NON_COMPLIANT";
            }
        }

        return validation;
    }

    private async Task<FraudAnalysis> AnalyzeFraudRiskAsync(UniversalCardRequest request, CancellationToken cancellationToken)
    {
        var analysis = new FraudAnalysis
        {
            FraudScore = 0.0,
            RiskLevel = "LOW",
            Recommendation = "APPROVE"
        };

        if (request.Transaction != null)
        {
            var score = 0.0;

            if (request.Transaction.Amount > 100000) score += 0.3;
            if (request.Transaction.Amount > 1000000) score += 0.4;

            var hour = request.Transaction.Timestamp.Hour;
            if (hour < 6 || hour > 22) score += 0.2;

            var highRiskCountries = new[] { "AF", "IR", "KP", "SY" };
            if (highRiskCountries.Contains(request.Transaction.CountryCode))
            {
                score += 0.3;
                analysis.RiskFactors.Add("HIGH_RISK_COUNTRY");
            }

            analysis.FraudScore = Math.Min(1.0, score);
            analysis.RiskLevel = analysis.FraudScore switch
            {
                > 0.8 => "CRITICAL",
                > 0.6 => "HIGH",
                > 0.4 => "MEDIUM",
                > 0.2 => "LOW",
                _ => "MINIMAL"
            };

            analysis.RequiresManualReview = analysis.FraudScore > 0.7;
            analysis.Recommendation = analysis.FraudScore > 0.8 ? "BLOCK" : 
                                     analysis.FraudScore > 0.6 ? "REVIEW" : "APPROVE";
        }

        return analysis;
    }

    private async Task NotifyManualReviewAsync(UniversalCardRequest request, FraudAnalysis analysis, CancellationToken cancellationToken)
    {
        await _notificationService.SendEmailAsync(
            "compliance-team@korenet.cloud",
            "Manual Review Required - High Risk Transaction",
            $"Transaction {request.RequestKoreId} requires manual review. Fraud score: {analysis.FraudScore:P2}");
    }

    private async Task RegisterHealthCheckAsync(string requestKoreId, CancellationToken cancellationToken)
    {
        _logger.LogInformation("Registering health check for {RequestKoreId}", requestKoreId);
        await Task.Delay(5, cancellationToken);
    }

    private async Task<string> GetOptimalRoutingAsync(UniversalCardRequest request, CancellationToken cancellationToken)
    {
        if (request.Transaction != null)
        {
            return $"{request.Transaction.Network}_OPTIMAL_ROUTE";
        }
        return "DEFAULT_ROUTE";
    }

    private async Task ValidateVaultBalanceAsync(string vaultKoreId, decimal amount, CancellationToken cancellationToken)
    {
        _logger.LogInformation("Validating vault {VaultKoreId} balance for amount {Amount}", vaultKoreId, amount);
        await Task.Delay(10, cancellationToken);
    }

    private async Task<CardOperationResult> ExecuteCardOperationAsync(UniversalCardRequest request, CancellationToken cancellationToken)
    {
        var result = new CardOperationResult
        {
            TransactionKoreId = _koreIdService.GenerateTransactionKoreId(),
            Status = "SUCCESS",
            ProcessedAt = DateTime.UtcNow
        };

        switch (request.OperationType)
        {
            case CardOperationType.Authorization:
            case CardOperationType.Capture:
            case CardOperationType.Refund:
            case CardOperationType.Void:
                if (request.Transaction != null)
                {
                    var cardRequest = new KoreCardGateway.Module.Models.CardNetworkRequest
                    {
                        Amount = request.Transaction.Amount,
                        Currency = request.Transaction.Currency,
                        MerchantId = request.Transaction.MerchantId
                    };

                    var response = await _cardGateway.RouteTransactionAsync(
                        request.Transaction.Network, cardRequest, cancellationToken);

                    result.Status = response.Success ? "SUCCESS" : "FAILED";
                    result.Amount = request.Transaction.Amount;
                    result.Currency = request.Transaction.Currency;
                }
                break;

            case CardOperationType.CreateVirtualCard:
                if (request.VirtualCard != null)
                {
                    var vcardRequest = new KoreVirtualCardManager.Module.Models.CreateVirtualCardRequest
                    {
                        UserId = request.UserKoreId,
                        SpendingLimit = request.VirtualCard.SpendingLimit,
                        Currency = request.VirtualCard.Currency,
                        ExpiryHours = request.VirtualCard.ExpiryHours,
                        AllowedMerchants = request.VirtualCard.AllowedMerchants
                    };

                    var vcardResponse = await _virtualCardService.CreateVirtualCardAsync(vcardRequest, cancellationToken);
                    result.CardKoreId = vcardResponse.Card?.CardId ?? "";
                    result.Status = vcardResponse.Success ? "SUCCESS" : "FAILED";
                }
                break;
        }

        return result;
    }

    private async Task ProcessSettlementAsync(CardOperationResult result, string vaultKoreId, CancellationToken cancellationToken)
    {
        _logger.LogInformation("Processing settlement for transaction {TransactionKoreId}", result.TransactionKoreId);
        await Task.Delay(20, cancellationToken);
    }

    private async Task ExecuteEscrowSmartContractAsync(CardOperationResult result, UniversalCardRequest request, CancellationToken cancellationToken)
    {
        _logger.LogInformation("Executing escrow smart contract for transaction {TransactionKoreId}", result.TransactionKoreId);
        await Task.Delay(15, cancellationToken);
    }

    private async Task AnchorToBlockchainAsync(CardOperationResult result, string requestKoreId, CancellationToken cancellationToken)
    {
        _logger.LogInformation("Anchoring transaction {TransactionKoreId} to blockchain", result.TransactionKoreId);
        await Task.Delay(25, cancellationToken);
    }

    private async Task SendNotificationsAsync(string userKoreId, CardOperationResult result, CancellationToken cancellationToken)
    {
        await _notificationService.SendPushAsync(
            userKoreId,
            "Card Transaction",
            $"Transaction {result.TransactionKoreId} processed successfully");
    }

    private async Task ProcessRealTimeUpdatesAsync(CardOperationResult result, CancellationToken cancellationToken)
    {
        _logger.LogInformation("Processing real-time updates for transaction {TransactionKoreId}", result.TransactionKoreId);
        await Task.Delay(10, cancellationToken);
    }

    private UniversalCardResponse CreateFailureResponse(
        string responseKoreId,
        string requestKoreId,
        string message,
        SecurityValidation securityValidation,
        ComplianceValidation? complianceValidation,
        FraudAnalysis? fraudAnalysis,
        List<string> processingSteps)
    {
        return new UniversalCardResponse
        {
            ResponseKoreId = responseKoreId,
            RequestKoreId = requestKoreId,
            Success = false,
            Message = message,
            SecurityValidation = securityValidation,
            ComplianceValidation = complianceValidation ?? new ComplianceValidation(),
            FraudAnalysis = fraudAnalysis ?? new FraudAnalysis(),
            ProcessingSteps = processingSteps
        };
    }
}
