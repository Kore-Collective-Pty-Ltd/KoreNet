using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Services;
using KoreNet.API.Models;

namespace KoreNet.API.Services;

/// <summary>
/// </summary>
public interface IUnifiedMobileOrchestrationService
{
    Task<MobileOrchestrationResponse> ExecuteE2EPaymentAsync(MobileE2EPaymentRequest request, CancellationToken ct = default);
    Task<MobileOrchestrationResponse> ExecuteEscrowLockAsync(MobileEscrowRequest request, CancellationToken ct = default);
    Task<MobileOrchestrationResponse> ExecuteEscrowReleaseAsync(MobileEscrowRequest request, CancellationToken ct = default);
    Task<MobileOrchestrationResponse> ExecuteKIPResyncAsync(MobileKIPResyncRequest request, CancellationToken ct = default);
    Task<MobileOrchestrationResponse> ExecuteBlockchainTransferAsync(MobileBlockchainTransferRequest request, CancellationToken ct = default);
    Task<MobileOrchestrationStatusResponse> GetOrchestrationStatusAsync(string orchestrationId, CancellationToken ct = default);
    Task<MobileHealthResponse> GetHealthAsync(CancellationToken ct = default);
}

public class UnifiedMobileOrchestrationService : IUnifiedMobileOrchestrationService
{
    private readonly ILogger<UnifiedMobileOrchestrationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IKoreIdService _koreIdService;
    private readonly IKoreRouterIntegrationService _routerService;
    private readonly IKoreOracleIntegrationService _oracleService;
    private readonly IKoreNationIntegrationService _nationService;
    private readonly IKoreNowIntegrationService _nowService;
    private readonly IGlobalPassportValidationService _passportService;
    private readonly ISymbolicUniversalService _symbolicService;
    private readonly IEscrowSmartContractService _escrowService;
    private readonly IProductionBlockchainGateway _blockchainGateway;
    private readonly IComplianceIntegrationService _complianceService;
    private readonly IKorePulseIntegrationService _pulseService;
    private readonly ITreasuryIntegrationService _treasuryService;
    private readonly IReportPackGenerationService _reportService;

    public UnifiedMobileOrchestrationService(
        ILogger<UnifiedMobileOrchestrationService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IKoreIdService koreIdService,
        IKoreRouterIntegrationService routerService,
        IKoreOracleIntegrationService oracleService,
        IKoreNationIntegrationService nationService,
        IKoreNowIntegrationService nowService,
        IGlobalPassportValidationService passportService,
        ISymbolicUniversalService symbolicService,
        IEscrowSmartContractService escrowService,
        IProductionBlockchainGateway blockchainGateway,
        IComplianceIntegrationService complianceService,
        IKorePulseIntegrationService pulseService,
        ITreasuryIntegrationService treasuryService,
        IReportPackGenerationService reportService)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _koreIdService = koreIdService;
        _routerService = routerService;
        _oracleService = oracleService;
        _nationService = nationService;
        _nowService = nowService;
        _passportService = passportService;
        _symbolicService = symbolicService;
        _escrowService = escrowService;
        _blockchainGateway = blockchainGateway;
        _complianceService = complianceService;
        _pulseService = pulseService;
        _treasuryService = treasuryService;
        _reportService = reportService;
    }

    public async Task<MobileOrchestrationResponse> ExecuteE2EPaymentAsync(MobileE2EPaymentRequest request, CancellationToken ct = default)
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        _logger.LogInformation("Mobile E2E Payment Orchestration Started: OrchestrationId={OrchestrationId}, KoreId={KoreId}, Amount={Amount}, Currency={Currency}",
            orchestrationId, request.KoreId, request.Amount, request.Currency);

        await _auditTrail.LogAsync("MobileOrchestration.E2EPayment.Started", new
        {
            orchestrationId,
            correlationId,
            koreId = request.KoreId,
            amount = request.Amount,
            currency = request.Currency,
            timestamp = DateTime.UtcNow
        });

        var response = new MobileOrchestrationResponse
        {
            OrchestrationId = orchestrationId,
            CorrelationId = correlationId,
            Status = "INITIATED",
            CurrentStage = "VALIDATION",
            Timestamp = DateTime.UtcNow
        };

        try
        {
            response.CurrentStage = "KOREID_VALIDATION";
            var koreIdIsValid = _koreIdService.ValidateKoreId(request.KoreId);
            if (!koreIdIsValid)
            {
                response.Status = "FAILED";
                response.ErrorMessage = "KoreID validation failed";
                response.Errors.Add($"KoreID validation: Invalid KoreID format");
                return response;
            }

            response.CurrentStage = "GLOBAL_PASSPORT_VALIDATION";
            var passportValidation = await _passportService.ValidateMilitaryGradeIdentityAsync(new GlobalPassportValidationRequest
            {
                CorrelationId = correlationId,
                KoreId = request.KoreId,
                IdentityType = "PAYMENT_ORIGINATOR",
                SecurityLevel = "MILITARY",
                Jurisdiction = request.Jurisdiction ?? "INTERNATIONAL",
                BiometricRequired = true,
                SovereignVerificationRequired = true
            }, ct);

            if (!passportValidation.IsValid)
            {
                response.Status = "FAILED";
                response.ErrorMessage = "Global Passport validation failed";
                response.Errors.Add($"Passport validation: {passportValidation.ErrorMessage}");
                return response;
            }

            response.CurrentStage = "KORENATION_VALIDATION";
            var nationValidation = await _nationService.ValidateCitizenshipAsync(new KoreNationValidationRequest
            {
                CorrelationId = correlationId,
                KoreId = request.KoreId,
                CitizenType = "FINANCIAL_PARTICIPANT",
                OperationType = "PAYMENT"
            }, ct);

            response.CurrentStage = "COMPLIANCE_SCREENING";
            var complianceTasks = new List<Task>
            {
                _complianceService.ValidateAMLAsync(new AMLValidationRequest
                {
                    CorrelationId = correlationId,
                    KoreId = request.KoreId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Beneficiary = request.BeneficiaryName
                }, ct),
                _complianceService.ValidateSanctionsAsync(new SanctionsValidationRequest
                {
                    CorrelationId = correlationId,
                    KoreId = request.KoreId,
                    Beneficiary = request.BeneficiaryName,
                    BeneficiaryCountry = request.BeneficiaryCountry
                }, ct)
            };

            await Task.WhenAll(complianceTasks);

            response.CurrentStage = "ROUTING";
            var routingDecision = await _routerService.GetOptimalRouteAsync(new RouterDecisionRequest
            {
                CorrelationId = correlationId,
                KoreId = request.KoreId,
                Amount = request.Amount,
                SourceCurrency = request.Currency,
                TargetCurrency = request.Currency,
                SourceCountry = request.OriginatorCountry,
                TargetCountry = request.BeneficiaryCountry,
                Priority = request.Priority ?? "STANDARD",
                SecurityLevel = "MILITARY"
            }, ct);

            response.RoutingResult = new MobileRoutingResult
            {
                SelectedRail = routingDecision.SelectedRail,
                EstimatedDuration = routingDecision.EstimatedDurationSeconds,
                EstimatedCost = routingDecision.EstimatedCost,
                RouteHops = routingDecision.RouteHops
            };

            response.CurrentStage = "ORACLE_ENRICHMENT";
            var oracleEnrichment = await _oracleService.EnrichPaymentDataAsync(new OracleEnrichmentRequest
            {
                CorrelationId = correlationId,
                KoreId = request.KoreId,
                OriginatorName = request.OriginatorName,
                BeneficiaryName = request.BeneficiaryName,
                Amount = request.Amount,
                Currency = request.Currency,
                IncludeRiskScoring = true,
                IncludeSanctionsCheck = true
            }, ct);

            response.OracleResult = new MobileOracleResult
            {
                RiskScore = oracleEnrichment.RiskScore,
                RiskLevel = oracleEnrichment.RiskLevel,
                SanctionsHits = oracleEnrichment.SanctionsHits,
                EnrichedData = oracleEnrichment.EnrichedData
            };

            if (oracleEnrichment.SanctionsHits.Count > 0)
            {
                response.Status = "BLOCKED";
                response.ErrorMessage = "Sanctions screening failed";
                response.Errors.Add($"Sanctions hits: {string.Join(", ", oracleEnrichment.SanctionsHits)}");
                return response;
            }

            response.CurrentStage = "SYMBOLIC_PROCESSING";
            var symbolicProcessing = await _symbolicService.ProcessUniversalTransactionAsync(new SymbolicUniversalRequest
            {
                CorrelationId = correlationId,
                KoreId = request.KoreId,
                TransactionType = "PAYMENT",
                Amount = request.Amount,
                Currency = request.Currency,
                SymbolicLevel = "OMNIVERSAL",
                UniversalLedgerSync = true
            }, ct);

            response.CurrentStage = "TREASURY_RESERVATION";
            var treasuryReservation = await _treasuryService.ReserveFundsAsync(new TreasuryReservationRequest
            {
                CorrelationId = correlationId,
                KoreId = request.KoreId,
                Amount = request.Amount,
                Currency = request.Currency,
                VaultId = request.VaultId ?? "KV-MASTER-EUR-500B",
                ReservationDurationMinutes = 120
            }, ct);

            if (treasuryReservation.Status != "RESERVED")
            {
                response.Status = "FAILED";
                response.ErrorMessage = "Treasury reservation failed";
                response.Errors.Add($"Treasury: {treasuryReservation.ErrorMessage}");
                return response;
            }

            response.TreasuryReservationId = treasuryReservation.ReservationId;

            if (request.UseEscrow)
            {
                response.CurrentStage = "ESCROW_LOCK";
                var escrowLock = await _escrowService.LockFundsAsync(new EscrowLockRequest
                {
                    CorrelationId = correlationId,
                    KoreId = request.KoreId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    BeneficiaryId = request.BeneficiaryAccount,
                    Blockchain = request.EscrowBlockchain ?? "ETHEREUM",
                    TimeoutMinutes = 120,
                    RequireMultisig = true,
                    Signers = new[] { request.KoreId, "TREASURY_SIGNER", "LEGAL_SIGNER" }
                }, ct);

                if (escrowLock.Status != "LOCKED")
                {
                    response.Status = "FAILED";
                    response.ErrorMessage = "Escrow lock failed";
                    response.Errors.Add($"Escrow: {escrowLock.ErrorMessage}");
                    return response;
                }

                response.EscrowContractAddress = escrowLock.ContractAddress;
                response.EscrowTransactionHash = escrowLock.TransactionHash;
                response.EscrowBlockchain = escrowLock.Blockchain;
            }

            response.CurrentStage = "KORENOW_EXECUTION";
            var nowExecution = await _nowService.ExecuteRealTimePaymentAsync(new KoreNowPaymentRequest
            {
                CorrelationId = correlationId,
                KoreId = request.KoreId,
                Amount = request.Amount,
                Currency = request.Currency,
                OriginatorAccount = request.OriginatorAccount,
                BeneficiaryAccount = request.BeneficiaryAccount,
                BeneficiaryName = request.BeneficiaryName,
                BeneficiaryBankBic = request.BeneficiaryBankBic,
                SettlementRail = routingDecision.SelectedRail,
                Priority = request.Priority ?? "STANDARD"
            }, ct);

            response.PaymentReference = nowExecution.PaymentReference;
            response.UETR = nowExecution.UETR;
            response.TRN = nowExecution.TRN;

            response.CurrentStage = "MONITORING";
            await _pulseService.MonitorTransactionAsync(new KorePulseMonitorRequest
            {
                CorrelationId = correlationId,
                TransactionId = nowExecution.PaymentReference,
                MonitoringDurationMinutes = 30
            }, ct);

            response.Status = "COMPLETED";
            response.CurrentStage = "COMPLETED";
            response.CompletedAt = DateTime.UtcNow;

            _logger.LogInformation("Mobile E2E Payment Orchestration Completed: OrchestrationId={OrchestrationId}, Status={Status}, UETR={UETR}",
                orchestrationId, response.Status, response.UETR);

            await _auditTrail.LogAsync("MobileOrchestration.E2EPayment.Completed", new
            {
                orchestrationId,
                correlationId,
                status = response.Status,
                uetr = response.UETR,
                trn = response.TRN,
                timestamp = DateTime.UtcNow
            });

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Mobile E2E Payment Orchestration Failed: OrchestrationId={OrchestrationId}", orchestrationId);
            response.Status = "FAILED";
            response.ErrorMessage = $"Orchestration error: {ex.Message}";
            response.Errors.Add(ex.ToString());
            return response;
        }
    }

    public async Task<MobileOrchestrationResponse> ExecuteEscrowLockAsync(MobileEscrowRequest request, CancellationToken ct = default)
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        _logger.LogInformation("Mobile Escrow Lock Started: OrchestrationId={OrchestrationId}, KoreId={KoreId}, Amount={Amount}",
            orchestrationId, request.KoreId, request.Amount);

        var response = new MobileOrchestrationResponse
        {
            OrchestrationId = orchestrationId,
            CorrelationId = correlationId,
            Status = "INITIATED",
            CurrentStage = "ESCROW_LOCK",
            Timestamp = DateTime.UtcNow
        };

        try
        {
            var escrowLock = await _escrowService.LockFundsAsync(new EscrowLockRequest
            {
                CorrelationId = correlationId,
                KoreId = request.KoreId,
                Amount = request.Amount,
                Currency = request.Currency,
                BeneficiaryId = request.BeneficiaryId,
                Blockchain = request.Blockchain ?? "ETHEREUM",
                TimeoutMinutes = request.TimeoutMinutes ?? 120,
                RequireMultisig = true,
                Signers = request.Signers ?? new[] { request.KoreId, "TREASURY_SIGNER" }
            }, ct);

            if (escrowLock.Status == "LOCKED")
            {
                response.Status = "COMPLETED";
                response.EscrowContractAddress = escrowLock.ContractAddress;
                response.EscrowTransactionHash = escrowLock.TransactionHash;
                response.EscrowBlockchain = escrowLock.Blockchain;
                response.CompletedAt = DateTime.UtcNow;
            }
            else
            {
                response.Status = "FAILED";
                response.ErrorMessage = "Escrow lock failed";
                response.Errors.Add(escrowLock.ErrorMessage);
            }

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Mobile Escrow Lock Failed: OrchestrationId={OrchestrationId}", orchestrationId);
            response.Status = "FAILED";
            response.ErrorMessage = $"Escrow lock error: {ex.Message}";
            response.Errors.Add(ex.ToString());
            return response;
        }
    }

    public async Task<MobileOrchestrationResponse> ExecuteEscrowReleaseAsync(MobileEscrowRequest request, CancellationToken ct = default)
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        _logger.LogInformation("Mobile Escrow Release Started: OrchestrationId={OrchestrationId}, ContractAddress={ContractAddress}",
            orchestrationId, request.ContractAddress);

        var response = new MobileOrchestrationResponse
        {
            OrchestrationId = orchestrationId,
            CorrelationId = correlationId,
            Status = "INITIATED",
            CurrentStage = "ESCROW_RELEASE",
            Timestamp = DateTime.UtcNow
        };

        try
        {
            var escrowRelease = await _escrowService.ReleaseFundsAsync(new EscrowReleaseRequest
            {
                CorrelationId = correlationId,
                KoreId = request.KoreId,
                ContractAddress = request.ContractAddress,
                Blockchain = request.Blockchain ?? "ETHEREUM",
                Signatures = request.Signatures
            }, ct);

            if (escrowRelease.Status == "RELEASED")
            {
                response.Status = "COMPLETED";
                response.EscrowTransactionHash = escrowRelease.TransactionHash;
                response.CompletedAt = DateTime.UtcNow;
            }
            else
            {
                response.Status = "FAILED";
                response.ErrorMessage = "Escrow release failed";
                response.Errors.Add(escrowRelease.ErrorMessage);
            }

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Mobile Escrow Release Failed: OrchestrationId={OrchestrationId}", orchestrationId);
            response.Status = "FAILED";
            response.ErrorMessage = $"Escrow release error: {ex.Message}";
            response.Errors.Add(ex.ToString());
            return response;
        }
    }

    public async Task<MobileOrchestrationResponse> ExecuteKIPResyncAsync(MobileKIPResyncRequest request, CancellationToken ct = default)
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        _logger.LogInformation("Mobile KIP Resync Started: OrchestrationId={OrchestrationId}, KoreId={KoreId}",
            orchestrationId, request.KoreId);

        var response = new MobileOrchestrationResponse
        {
            OrchestrationId = orchestrationId,
            CorrelationId = correlationId,
            Status = "INITIATED",
            CurrentStage = "KIP_RESYNC",
            Timestamp = DateTime.UtcNow
        };

        try
        {
            var reportPack = await _reportService.GenerateKIPReportPackAsync(new Models.KIPReportPackRequest
            {
                CorrelationId = correlationId,
                KoreId = request.KoreId,
                IncludePaymentTraces = true,
                IncludeComplianceReports = true,
                IncludeBlockchainConfirmations = true,
                IncludeUETRTracking = true,
                IncludeMT103Messages = true,
                IncludeMT199Messages = true,
                Format = "PDF"
            }, ct);

            response.Status = "COMPLETED";
            response.ReportPackUrl = reportPack.DownloadUrl;
            response.ReportPackPath = reportPack.FilePath;
            response.CompletedAt = DateTime.UtcNow;

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Mobile KIP Resync Failed: OrchestrationId={OrchestrationId}", orchestrationId);
            response.Status = "FAILED";
            response.ErrorMessage = $"KIP resync error: {ex.Message}";
            response.Errors.Add(ex.ToString());
            return response;
        }
    }

    public async Task<MobileOrchestrationResponse> ExecuteBlockchainTransferAsync(MobileBlockchainTransferRequest request, CancellationToken ct = default)
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        _logger.LogInformation("Mobile Blockchain Transfer Started: OrchestrationId={OrchestrationId}, Blockchain={Blockchain}, Amount={Amount}",
            orchestrationId, request.Blockchain, request.Amount);

        var response = new MobileOrchestrationResponse
        {
            OrchestrationId = orchestrationId,
            CorrelationId = correlationId,
            Status = "INITIATED",
            CurrentStage = "BLOCKCHAIN_TRANSFER",
            Timestamp = DateTime.UtcNow
        };

        try
        {
            var blockchainTransfer = await _blockchainGateway.ExecuteTransferAsync(new BlockchainTransferRequest
            {
                CorrelationId = correlationId,
                Blockchain = request.Blockchain,
                FromAddress = request.FromAddress,
                ToAddress = request.ToAddress,
                Amount = request.Amount,
                Currency = request.Currency,
                GasPrice = request.GasPrice,
                GasLimit = request.GasLimit,
                Priority = request.Priority ?? "STANDARD"
            }, ct);

            if (blockchainTransfer.Status == "CONFIRMED")
            {
                response.Status = "COMPLETED";
                response.BlockchainTransactionHash = blockchainTransfer.TransactionHash;
                response.BlockNumber = blockchainTransfer.BlockNumber;
                response.Confirmations = blockchainTransfer.Confirmations;
                response.CompletedAt = DateTime.UtcNow;
            }
            else
            {
                response.Status = "PENDING";
                response.BlockchainTransactionHash = blockchainTransfer.TransactionHash;
                response.CurrentStage = "AWAITING_CONFIRMATIONS";
            }

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Mobile Blockchain Transfer Failed: OrchestrationId={OrchestrationId}", orchestrationId);
            response.Status = "FAILED";
            response.ErrorMessage = $"Blockchain transfer error: {ex.Message}";
            response.Errors.Add(ex.ToString());
            return response;
        }
    }

    public async Task<MobileOrchestrationStatusResponse> GetOrchestrationStatusAsync(string orchestrationId, CancellationToken ct = default)
    {
        _logger.LogInformation("Getting orchestration status: OrchestrationId={OrchestrationId}", orchestrationId);

        return new MobileOrchestrationStatusResponse
        {
            OrchestrationId = orchestrationId,
            Status = "PROCESSING",
            CurrentStage = "MONITORING",
            LastUpdated = DateTime.UtcNow
        };
    }

    public async Task<MobileHealthResponse> GetHealthAsync(CancellationToken ct = default)
    {
        var health = new MobileHealthResponse
        {
            Status = "HEALTHY",
            Version = "7.7.7",
            Timestamp = DateTime.UtcNow,
            Integrations = new Dictionary<string, string>()
        };

        try
        {
            var healthChecks = new List<Task<(string name, bool healthy)>>
            {
                CheckServiceHealth("KoreRouter", async () => await _routerService.HealthCheckAsync(ct)),
                CheckServiceHealth("KoreOracle", async () => await _oracleService.HealthCheckAsync(ct)),
                CheckServiceHealth("KoreNation", async () => await _nationService.HealthCheckAsync(ct)),
                CheckServiceHealth("KoreNow", async () => await _nowService.HealthCheckAsync(ct)),
                CheckServiceHealth("GlobalPassport", async () => await _passportService.HealthCheckAsync(ct)),
                CheckServiceHealth("Symbolic", async () => await _symbolicService.HealthCheckAsync(ct)),
                CheckServiceHealth("Escrow", async () => await _escrowService.HealthCheckAsync(ct)),
                CheckServiceHealth("Blockchain", async () => await _blockchainGateway.HealthCheckAsync(ct)),
                CheckServiceHealth("Compliance", async () => await _complianceService.HealthCheckAsync(ct)),
                CheckServiceHealth("KorePulse", async () => await _pulseService.HealthCheckAsync(ct)),
                CheckServiceHealth("Treasury", async () => await _treasuryService.HealthCheckAsync(ct))
            };

            var results = await Task.WhenAll(healthChecks);

            foreach (var (name, healthy) in results)
            {
                health.Integrations[name] = healthy ? "HEALTHY" : "UNHEALTHY";
            }

            var allHealthy = results.All(r => r.healthy);
            health.Status = allHealthy ? "HEALTHY" : "DEGRADED";

            return health;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Health check failed");
            health.Status = "UNHEALTHY";
            health.ErrorMessage = ex.Message;
            return health;
        }
    }

    private async Task<(string name, bool healthy)> CheckServiceHealth(string name, Func<Task<bool>> healthCheck)
    {
        try
        {
            var healthy = await healthCheck();
            return (name, healthy);
        }
        catch
        {
            return (name, false);
        }
    }
}
