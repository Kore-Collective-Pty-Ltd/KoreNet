using Fabric.Data.Protos.Omniversal;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

using KoreOrchestrator.Module.Models;

namespace KoreOrchestrator.Module.Services;

public class OmniversalOrchestrationService : IOmniversalOrchestrationService
{
    private readonly IRouterIntegrationService _routerService;
    private readonly IOracleIntegrationService _oracleService;
    private readonly ISettlementIntegrationService _settlementService;
    private readonly IEscrowIntegrationService _escrowService;
    private readonly IULLIntegrationService _ullService;
    private readonly IAIIntegrationService _aiService;
    private readonly IPersonaValidationService _personaService;
    private readonly IKIPWorkflowService _kipService;
    private readonly IReportPackGenerationService _reportService;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _logger;
    private readonly ILogger<OmniversalOrchestrationService> _msLogger;

    public OmniversalOrchestrationService(
        IRouterIntegrationService routerService,
        IOracleIntegrationService oracleService,
        ISettlementIntegrationService settlementService,
        IEscrowIntegrationService escrowService,
        IULLIntegrationService ullService,
        IAIIntegrationService aiService,
        IPersonaValidationService personaService,
        IKIPWorkflowService kipService,
        IReportPackGenerationService reportService,
        IAuditTrail auditTrail,
        IStructuredLogger logger,
        ILogger<OmniversalOrchestrationService> msLogger)
    {
        _routerService = routerService;
        _oracleService = oracleService;
        _settlementService = settlementService;
        _escrowService = escrowService;
        _ullService = ullService;
        _aiService = aiService;
        _personaService = personaService;
        _kipService = kipService;
        _reportService = reportService;
        _auditTrail = auditTrail;
        _logger = logger;
        _msLogger = msLogger;
    }

    public async Task<E2EPaymentResponse> ExecuteE2EPaymentAsync(E2EPaymentRequest request, CancellationToken ct = default)
    {
        // PRODUCTION: Generate correlation ID via KoreID service
        var correlationId = await GenerateKoreCorrelationIdAsync(request.KoreId, ct);
        
        var response = new E2EPaymentResponse
        {
            KoreId = request.KoreId,
            Uetr = request.Uetr,
            CorrelationId = correlationId,
            Status = "INITIATED",
            CurrentStage = "PERSONA_VALIDATION"
        };

        try
        {
            _msLogger.LogInformation("E2EPaymentInitiated: KoreId={KoreId}, UETR={UETR}, Amount={Amount}, Currency={Currency}, PersonaType={PersonaType}, CorrelationId={CorrelationId}",
                request.KoreId, request.Uetr, request.Amount, request.Currency, request.PersonaType, correlationId);

            var personaValidation = await _personaService.ValidatePersonaAsync(new PersonaValidationRequest
            {
                CorrelationId = correlationId,
                KoreId = request.KoreId,
                PersonaType = request.PersonaType,
                OperationType = "PAYMENT",
                Amount = request.Amount,
                Jurisdiction = request.Metadata.ContainsKey("jurisdiction") ? request.Metadata["jurisdiction"] : "INTERNATIONAL"
            }, ct);

            if (!personaValidation.IsAuthorized)
            {
                response.Status = "FAILED";
                response.CurrentStage = "PERSONA_VALIDATION";
                response.Errors.Add($"Persona validation failed: {string.Join(", ", personaValidation.PolicyViolations)}");
                return response;
            }

            response.CurrentStage = "ROUTING";
            var routerDecision = await _routerService.GetOptimalRouteAsync(new RouterDecisionRequest
            {
                CorrelationId = correlationId,
                KoreId = request.KoreId,
                Amount = request.Amount,
                SourceCurrency = request.Currency,
                TargetCurrency = request.Currency,
                Priority = request.Priority,
                PersonaType = request.PersonaType
            }, ct);
            response.RouterResult = routerDecision;

            response.CurrentStage = "ORACLE_ENRICHMENT";
            var originatorTask = _oracleService.EnrichEntityDataAsync(new OracleEnrichmentRequest
            {
                CorrelationId = correlationId,
                KoreId = request.KoreId,
                EntityName = request.OriginatorName,
                EntityType = "ORIGINATOR",
                Jurisdiction = request.Metadata.ContainsKey("originator_jurisdiction") ? request.Metadata["originator_jurisdiction"] : "UNKNOWN"
            }, ct);

            var beneficiaryTask = _oracleService.EnrichEntityDataAsync(new OracleEnrichmentRequest
            {
                CorrelationId = correlationId,
                KoreId = request.KoreId,
                EntityName = request.BeneficiaryName,
                EntityType = "BENEFICIARY",
                Jurisdiction = request.Metadata.ContainsKey("beneficiary_jurisdiction") ? request.Metadata["beneficiary_jurisdiction"] : "UNKNOWN"
            }, ct);

            await Task.WhenAll(originatorTask, beneficiaryTask);
            var oracleResult = beneficiaryTask.Result; // Use beneficiary result as primary
            response.OracleResult = oracleResult;

            if (oracleResult.SanctionsHits.Count > 0)
            {
                response.Status = "FAILED";
                response.CurrentStage = "COMPLIANCE_CHECK";
                response.Errors.Add($"Sanctions screening failed: {string.Join(", ", oracleResult.SanctionsHits)}");
                return response;
            }

            if (request.RequireAmlCheck || request.RequireSanctionsScreening)
            {
                response.CurrentStage = "AI_ANALYSIS";
                var aiAnalysis = await _aiService.AnalyzeTransactionAsync(new AIAnalysisRequest
                {
                    CorrelationId = correlationId,
                    KoreId = request.KoreId,
                    AnalysisType = "FRAUD_DETECTION",
                    PersonaType = request.PersonaType,
                    Features =
                    {
                        ["amount"] = request.Amount.ToString(),
                        ["currency"] = request.Currency,
                        ["originator"] = request.OriginatorName,
                        ["beneficiary"] = request.BeneficiaryName,
                        ["risk_score"] = oracleResult.RiskScore.ToString()
                    }
                }, ct);
                response.AiResult = aiAnalysis;

                if (aiAnalysis.Recommendation == "REJECT")
                {
                    response.Status = "FAILED";
                    response.CurrentStage = "AI_ANALYSIS";
                    response.Errors.Add($"AI fraud detection rejected: {aiAnalysis.Reasoning}");
                    return response;
                }
                else if (aiAnalysis.Recommendation == "REVIEW")
                {
                    response.Warnings.Add($"AI flagged for manual review: {aiAnalysis.Reasoning}");
                }
            }

            if (request.UseEscrow)
            {
                response.CurrentStage = "ESCROW_LOCK";
                var escrowLock = await _escrowService.LockFundsAsync(new EscrowLockRequest
                {
                    CorrelationId = correlationId,
                    KoreId = request.KoreId,
                    VaultId = request.Metadata.ContainsKey("vault_id") ? request.Metadata["vault_id"] : "",
                    Amount = request.Amount,
                    Currency = request.Currency,
                    BeneficiaryId = request.BeneficiaryAccount,
                    TimeoutSeconds = 3600 // 1 hour default
                }, ct);
                response.EscrowResult = escrowLock;

                if (escrowLock.Status != "LOCKED")
                {
                    response.Status = "FAILED";
                    response.CurrentStage = "ESCROW_LOCK";
                    response.Errors.Add("Escrow lock failed");
                    return response;
                }
            }

            response.CurrentStage = "SETTLING";
            var trn = await GenerateKoreTrnAsync(request.KoreId, ct);
            var settlement = await _settlementService.ExecuteSettlementAsync(new SettlementOrderRequest
            {
                CorrelationId = correlationId,
                KoreId = request.KoreId,
                Uetr = request.Uetr,
                Trn = trn,
                Amount = request.Amount,
                Currency = request.Currency,
                OriginatorAccount = request.OriginatorAccount,
                BeneficiaryAccount = request.BeneficiaryAccount,
                BeneficiaryName = request.BeneficiaryName,
                BeneficiaryBankBic = request.BeneficiaryBankBic,
                SettlementRail = routerDecision.SelectedRail,
                FlashSettlement = request.FlashSettlement
            }, ct);
            response.SettlementResult = settlement;
            response.Trn = settlement.Trn;
            response.Mt103Message = "";

            if (settlement.Status == "FAILED")
            {
                response.Status = "FAILED";
                response.CurrentStage = "SETTLEMENT";
                response.Errors.Add($"Settlement failed: {settlement.ErrorMessage}");
                return response;
            }

            response.CurrentStage = "ULL_BROADCAST";
            var ullBroadcast = await _ullService.BroadcastEventAsync(new ULLBroadcastRequest
            {
                CorrelationId = correlationId,
                KoreId = request.KoreId,
                EventType = "SETTLEMENT",
                Timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
            }, ct);
            response.UllResult = ullBroadcast;

            response.Status = settlement.Status == "SETTLED" ? "SETTLED" : "PROCESSING";
            response.CurrentStage = "COMPLETED";

            _msLogger.LogInformation("E2EPaymentCompleted: KoreId={KoreId}, UETR={UETR}, TRN={TRN}, Status={Status}, CorrelationId={CorrelationId}",
                request.KoreId, request.Uetr, response.Trn, response.Status, correlationId);

            return response;
        }
        catch (Exception ex)
        {
            _msLogger.LogError(ex, "E2E Payment orchestration failed for KoreId: {KoreId}", request.KoreId);
            response.Status = "FAILED";
            response.Errors.Add($"Orchestration error: {ex.Message}");
            return response;
        }
    }

    public async Task<PaymentStatusResponse> GetPaymentStatusAsync(PaymentStatusRequest request, CancellationToken ct = default)
    {
        return new PaymentStatusResponse
        {
            KoreId = request.KoreId,
            Uetr = request.Uetr,
            Status = "PROCESSING",
            CurrentStage = "SETTLEMENT",
            LastUpdateTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
        };
    }

    public async Task<KIPResyncResponse> ExecuteKIPResyncAsync(KIPResyncRequest request, CancellationToken ct = default)
    {
        return await _kipService.ExecuteKIPResyncAsync(request, ct);
    }

    public async Task<ReportPackResponse> GenerateComprehensiveReportPackAsync(ReportPackRequest request, CancellationToken ct = default)
    {
        return await _reportService.GenerateReportPackAsync(request, ct);
    }

    public async Task<PersonaValidationResponse> ValidatePersonaAccessAsync(PersonaValidationRequest request, CancellationToken ct = default)
    {
        return await _personaService.ValidatePersonaAsync(request, ct);
    }
    
    private async Task<string> GenerateKoreCorrelationIdAsync(string koreId, CancellationToken ct)
    {
        _msLogger.LogInformation("Generating correlation ID via KoreID service for {KoreId}", koreId);
        
        var koreIdEndpoint = Environment.GetEnvironmentVariable("KOREID_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/koreid";
        
        try
        {
            using var client = new HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            var payload = new { koreId, idType = "CORRELATION", timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds() };
            var response = await client.PostAsJsonAsync($"{koreIdEndpoint}/generate", payload, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<KoreIdResponse>(cancellationToken: ct);
                if (result?.GeneratedId != null)
                {
                    return result.GeneratedId;
                }
            }
            _msLogger.LogWarning("KoreID service returned non-success for correlation ID generation");
        }
        catch (Exception ex)
        {
            _msLogger.LogWarning(ex, "KoreID service call failed for correlation ID generation");
        }
        
        // Fail-safe: Generate cryptographically secure ID locally
        var bytes = new byte[16];
        System.Security.Cryptography.RandomNumberGenerator.Fill(bytes);
        return $"KORE-COR-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(bytes).ToUpperInvariant().Substring(0, 12)}";
    }
    
    private async Task<string> GenerateKoreTrnAsync(string koreId, CancellationToken ct)
    {
        _msLogger.LogInformation("Generating TRN via KoreID service for {KoreId}", koreId);
        
        var koreIdEndpoint = Environment.GetEnvironmentVariable("KOREID_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/koreid";
        
        try
        {
            using var client = new HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            var payload = new { koreId, idType = "TRN", timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds() };
            var response = await client.PostAsJsonAsync($"{koreIdEndpoint}/generate", payload, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<KoreIdResponse>(cancellationToken: ct);
                if (result?.GeneratedId != null)
                {
                    return result.GeneratedId;
                }
            }
            _msLogger.LogWarning("KoreID service returned non-success for TRN generation");
        }
        catch (Exception ex)
        {
            _msLogger.LogWarning(ex, "KoreID service call failed for TRN generation");
        }
        
        // Fail-safe: Generate cryptographically secure TRN locally
        var bytes = new byte[16];
        System.Security.Cryptography.RandomNumberGenerator.Fill(bytes);
        return $"KORE-TRN-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(bytes).ToUpperInvariant().Substring(0, 12)}";
    }
    
    private class KoreIdResponse
    {
        public string? GeneratedId { get; set; }
        public string? IdType { get; set; }
        public long Timestamp { get; set; }
    }
}
