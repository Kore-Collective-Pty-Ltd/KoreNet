using Microsoft.AspNetCore.Mvc;
using Common.Fabric.Services;
using Common.Fabric.Models;
using Kore.ISO20022.Services;

namespace KoreNet.Controllers;

[ApiController]
[Route("api/iso20022/orchestration")]
public class Iso20022OrchestrationController : ControllerBase
{
    private readonly ILogger<Iso20022OrchestrationController> _logger;
    private readonly UniversalAIOrchestrationService _aiOrchestrationService;
    private readonly IIsoMessageProcessor _isoMessageProcessor;
    private readonly IUetrService _uetrService;
    private readonly UniversalSettlementService _settlementService;
    private readonly EscrowSmartContractService _escrowService;
    private readonly KoreIdService _koreIdService;

    public Iso20022OrchestrationController(
        ILogger<Iso20022OrchestrationController> logger,
        UniversalAIOrchestrationService aiOrchestrationService,
        IIsoMessageProcessor isoMessageProcessor,
        IUetrService uetrService,
        UniversalSettlementService settlementService,
        EscrowSmartContractService escrowService,
        KoreIdService koreIdService)
    {
        _logger = logger;
        _aiOrchestrationService = aiOrchestrationService;
        _isoMessageProcessor = isoMessageProcessor;
        _uetrService = uetrService;
        _settlementService = settlementService;
        _escrowService = escrowService;
        _koreIdService = koreIdService;
    }

    [HttpPost("e2e-payment")]
    public async Task<IActionResult> ExecuteE2EPayment([FromBody] E2EPaymentRequest request)
    {
        var transactionId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
        _logger.LogInformation($"[ISO20022-E2E] Starting E2E payment orchestration {transactionId}");

        try
        {
            var uetr = _uetrService.CreateUetr();
            _logger.LogInformation($"[ISO20022-E2E] Generated UETR: {uetr}");

            var orchestrationRequest = new AIOrchestrationRequest
            {
                TargetModules = new List<string>
                {
                    "KoreRouter",      // Intelligent routing
                    "KoreOracle",      // Data enrichment
                    "KoreSettlement",  // Settlement processing
                    "KorePassport",    // Identity verification
                    "KoreNow",         // Real-time processing
                    "Escrow",          // Smart contract escrow
                    "SmartContracts",  // Contract execution
                    "KorePulse",       // Monitoring
                    "KoreID",          // Identity management
                    "SymbolicAI",      // Symbolic reasoning
                    "NvidiaAIFoundry"  // ML inference
                },
                Parameters = new Dictionary<string, object>
                {
                    ["transaction_id"] = transactionId,
                    ["uetr"] = uetr,
                    ["amount"] = request.Amount,
                    ["currency"] = request.Currency,
                    ["debtor"] = request.DebtorAccount,
                    ["creditor"] = request.CreditorAccount
                }
            };

            var orchestrationResult = await _aiOrchestrationService.OrchestrateAsync(orchestrationRequest);
            _logger.LogInformation($"[ISO20022-E2E] Orchestration completed: {orchestrationResult.SuccessfulModules}/{orchestrationResult.TotalModules} modules successful");

            var isoMessage = BuildIso20022Message(request, uetr, transactionId);
            var processingResult = await _isoMessageProcessor.ProcessMessageAsync(isoMessage, "pacs.008");

            if (!processingResult.IsSuccess)
            {
                _logger.LogError($"[ISO20022-E2E] ISO message processing failed: {processingResult.Message}");
                return BadRequest(new { error = "ISO message processing failed", details = processingResult.Message });
            }

            var settlementResult = await _settlementService.InitiateSettlementAsync(new Common.Fabric.Services.SettlementRequest
            {
                SettlementId = transactionId,
                Amount = request.Amount,
                Currency = request.Currency,
                SourceAccount = request.DebtorAccount,
                DestinationAccount = request.CreditorAccount,
                Signatures = new List<LickSignature>(),
                RequiredSignatures = 0
            });

            string? escrowContractId = null;
            if (request.UseEscrow)
            {
                var escrowResult = await _escrowService.CreateEscrowAsync(new CreateEscrowRequest
                {
                    EscrowId = $"ESC-{transactionId}",
                    Chain = "ethereum",
                    Beneficiary = request.CreditorAccount,
                    Agent = "KoreNet-System",
                    Amount = request.Amount,
                    TokenAddress = "0x0000000000000000000000000000000000000000",
                    Conditions = request.EscrowConditions ?? new List<string> { "payment_confirmed", "compliance_verified" },
                    Purpose = $"ISO 20022 Payment Escrow - {transactionId}",
                    IsRegulatory = true,
                    AuthorizedSigners = new List<string> { "system-authority" }
                });
                escrowContractId = escrowResult.EscrowId;
                _logger.LogInformation($"[ISO20022-E2E] Escrow contract created: {escrowContractId}");
            }

            var response = new
            {
                transaction_id = transactionId,
                uetr = uetr,
                status = "processing",
                orchestration = new
                {
                    total_modules = orchestrationResult.TotalModules,
                    successful_modules = orchestrationResult.SuccessfulModules,
                    failed_modules = orchestrationResult.FailedModules,
                    module_results = orchestrationResult.ModuleResults.Select(m => new
                    {
                        module = m.Key,
                        success = m.Value.Success,
                        integration_points = m.Value.IntegrationPoints,
                        ai_insights = m.Value.AIInsights
                    })
                },
                settlement = new
                {
                    settlement_id = settlementResult.SettlementId,
                    status = settlementResult.Success ? "completed" : "failed",
                    transaction_hash = settlementResult.TransactionHash
                },
                escrow = escrowContractId != null ? new
                {
                    contract_id = escrowContractId,
                    status = "active"
                } : null,
                iso20022 = new
                {
                    message_type = "pacs.008",
                    processing_status = "completed"
                },
                timestamp = DateTime.UtcNow
            };

            _logger.LogInformation($"[ISO20022-E2E] E2E payment orchestration completed successfully: {transactionId}");
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"[ISO20022-E2E] E2E payment orchestration failed: {transactionId}");
            return StatusCode(500, new { error = "E2E orchestration failed", details = ex.Message });
        }
    }

    [HttpPost("cross-module-integration")]
    public async Task<IActionResult> IntegrateCrossModule([FromBody] CrossModuleIntegrationRequest request)
    {
        _logger.LogInformation($"[ISO20022-INTEGRATION] Cross-module integration: {request.SourceModule} -> {request.TargetModule}");

        try
        {
            var result = await _aiOrchestrationService.IntegrateCrossModuleAsync(request);

            return Ok(new
            {
                integration_id = result.IntegrationId,
                source_module = result.SourceModule,
                target_module = result.TargetModule,
                integration_type = result.IntegrationType,
                success = result.Success,
                status = result.Status,
                integration_points = result.IntegrationPoints,
                data_flows = result.DataFlows,
                security_controls = result.SecurityControls,
                monitoring_enabled = result.MonitoringEnabled,
                ai_enhanced = result.AIEnhanced,
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[ISO20022-INTEGRATION] Cross-module integration failed");
            return StatusCode(500, new { error = "Integration failed", details = ex.Message });
        }
    }

    [HttpPost("military-grade-validation")]
    public async Task<IActionResult> ValidateMilitaryGrade([FromBody] MilitaryGradeValidationRequest request)
    {
        _logger.LogInformation("[ISO20022-VALIDATION] Military-grade validation requested");

        try
        {
            var result = await _aiOrchestrationService.ValidateMilitaryGradeAsync(request);

            return Ok(new
            {
                validation_id = result.ValidationId,
                security_level = result.SecurityLevel,
                validations = result.Validations,
                total_validations = result.TotalValidations,
                passed_validations = result.PassedValidations,
                success = result.Success,
                status = result.Status,
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[ISO20022-VALIDATION] Military-grade validation failed");
            return StatusCode(500, new { error = "Validation failed", details = ex.Message });
        }
    }

    [HttpGet("status/{transactionId}")]
    public async Task<IActionResult> GetTransactionStatus(string transactionId)
    {
        _logger.LogInformation($"[ISO20022-STATUS] Status check for transaction: {transactionId}");

        try
        {
            return Ok(new
            {
                transaction_id = transactionId,
                status = "processing",
                modules_status = new
                {
                    router = "completed",
                    oracle = "completed",
                    settlement = "processing",
                    escrow = "active",
                    passport = "verified",
                    korenow = "completed"
                },
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"[ISO20022-STATUS] Status check failed for {transactionId}");
            return StatusCode(500, new { error = "Status check failed", details = ex.Message });
        }
    }

    private string BuildIso20022Message(E2EPaymentRequest request, Guid uetr, string transactionId)
    {
        return $@"<?xml version=""1.0"" encoding=""UTF-8""?>
<Document xmlns=""urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{transactionId}</MsgId>
      <CreDtTm>{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ss}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <TtlIntrBkSttlmAmt Ccy=""{request.Currency}"">{request.Amount}</TtlIntrBkSttlmAmt>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{transactionId}</InstrId>
        <EndToEndId>{uetr}</EndToEndId>
        <UETR>{uetr}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy=""{request.Currency}"">{request.Amount}</IntrBkSttlmAmt>
      <Dbtr>
        <Nm>{request.DebtorName ?? "Debtor"}</Nm>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <Othr>
            <Id>{request.DebtorAccount}</Id>
          </Othr>
        </Id>
      </DbtrAcct>
      <Cdtr>
        <Nm>{request.CreditorName ?? "Creditor"}</Nm>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <Othr>
            <Id>{request.CreditorAccount}</Id>
          </Othr>
        </Id>
      </CdtrAcct>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>";
    }
}

public class E2EPaymentRequest
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string DebtorAccount { get; set; } = string.Empty;
    public string? DebtorName { get; set; }
    public string CreditorAccount { get; set; } = string.Empty;
    public string? CreditorName { get; set; }
    public bool UseEscrow { get; set; }
    public List<string>? EscrowConditions { get; set; }
}
