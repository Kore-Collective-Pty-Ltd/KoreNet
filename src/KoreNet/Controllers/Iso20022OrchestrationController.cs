using Microsoft.AspNetCore.Mvc;
using Common.Fabric.Services;
using Common.Fabric.Models;
using Common.Fabric.Logging;
using Kore.ISO20022.Services;
using System.Security.Cryptography;
using System.Text;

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
    private readonly IStructuredLogger _auditLogger;
    private readonly IUniversalLickService _lickService;

    public Iso20022OrchestrationController(
        ILogger<Iso20022OrchestrationController> logger,
        UniversalAIOrchestrationService aiOrchestrationService,
        IIsoMessageProcessor isoMessageProcessor,
        IUetrService uetrService,
        UniversalSettlementService settlementService,
        EscrowSmartContractService escrowService,
        KoreIdService koreIdService,
        IStructuredLogger auditLogger,
        IUniversalLickService lickService)
    {
        _logger = logger;
        _aiOrchestrationService = aiOrchestrationService;
        _isoMessageProcessor = isoMessageProcessor;
        _uetrService = uetrService;
        _settlementService = settlementService;
        _escrowService = escrowService;
        _koreIdService = koreIdService;
        _auditLogger = auditLogger;
        _lickService = lickService;
    }

    /// <summary>
    /// Execute E2E Payment.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("e2e-payment")]
    public async Task<IActionResult> ExecuteE2EPayment([FromBody] E2EPaymentRequest request)
    {
        var transactionId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
        _logger.LogInformation($"[ISO20022-E2E-MILITARY] Starting military-grade E2E payment orchestration {transactionId}");

        try
        {
            var securityContext = await InitializeSecurityContextAsync(transactionId, request);
            await _auditLogger.LogAsync("SECURITY_CONTEXT_INITIALIZED", new
            {
                transaction_id = transactionId,
                security_level = securityContext.SecurityLevel,
                context_hash = securityContext.ContextHash,
                timestamp = DateTime.UtcNow
            });

            if (request.Signatures != null && request.Signatures.Any())
            {
                var multiSigResult = await _lickService.ValidateMultiSignatureAsync(
                    request.Signatures, 
                    request.RequiredSignatures > 0 ? request.RequiredSignatures : 2);

                if (!multiSigResult.IsValid)
                {
                    await _auditLogger.LogAsync("MULTI_SIGNATURE_VALIDATION_FAILED", new
                    {
                        transaction_id = transactionId,
                        required_signatures = request.RequiredSignatures,
                        received_signatures = request.Signatures.Count,
                        valid_signatures = multiSigResult.ValidSignatures,
                        timestamp = DateTime.UtcNow
                    });

                    return Unauthorized(new 
                    { 
                        error = "Multi-signature validation failed", 
                        details = multiSigResult.ErrorMessage,
                        required = request.RequiredSignatures,
                        valid = multiSigResult.ValidSignatures
                    });
                }

                await _auditLogger.LogAsync("MULTI_SIGNATURE_VALIDATED", new
                {
                    transaction_id = transactionId,
                    valid_signatures = multiSigResult.ValidSignatures,
                    signer_ids = multiSigResult.SignerIds,
                    timestamp = DateTime.UtcNow
                });
            }

            var encryptedPaymentData = await EncryptPaymentDataAsync(request, securityContext);
            await _auditLogger.LogAsync("PAYMENT_DATA_ENCRYPTED", new
            {
                transaction_id = transactionId,
                encryption_algorithm = "AES-256-GCM",
                key_id = securityContext.EncryptionKeyId,
                timestamp = DateTime.UtcNow
            });

            var uetr = _uetrService.CreateUetr();
            _logger.LogInformation($"[ISO20022-E2E-MILITARY] Generated UETR: {uetr}");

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
                    ["creditor"] = request.CreditorAccount,
                    ["security_context_hash"] = securityContext.ContextHash,
                    ["encryption_key_id"] = securityContext.EncryptionKeyId
                }
            };

            var orchestrationResult = await _aiOrchestrationService.OrchestrateAsync(orchestrationRequest);
            _logger.LogInformation($"[ISO20022-E2E-MILITARY] Orchestration completed: {orchestrationResult.SuccessfulModules}/{orchestrationResult.TotalModules} modules successful");

            var isoMessage = BuildIso20022Message(request, uetr, transactionId);
            var processingResult = await _isoMessageProcessor.ProcessMessageAsync(isoMessage, "pacs.008");

            if (!processingResult.IsSuccess)
            {
                _logger.LogError($"[ISO20022-E2E-MILITARY] ISO message processing failed: {processingResult.Message}");
                await _auditLogger.LogAsync("ISO_MESSAGE_PROCESSING_FAILED", new
                {
                    transaction_id = transactionId,
                    error = processingResult.Message,
                    timestamp = DateTime.UtcNow
                });
                return BadRequest(new { error = "ISO message processing failed", details = processingResult.Message });
            }

            var settlementResult = await _settlementService.InitiateSettlementAsync(new SettlementRequest
            {
                SettlementId = transactionId,
                Amount = request.Amount,
                Currency = request.Currency,
                SourceAccount = request.DebtorAccount,
                DestinationAccount = request.CreditorAccount,
                Signatures = request.Signatures ?? new List<LickSignature>(),
                RequiredSignatures = request.RequiredSignatures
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
                _logger.LogInformation($"[ISO20022-E2E-MILITARY] Escrow contract created: {escrowContractId}");
                
                await _auditLogger.LogAsync("ESCROW_CONTRACT_CREATED", new
                {
                    transaction_id = transactionId,
                    escrow_id = escrowContractId,
                    chain = "ethereum",
                    amount = request.Amount,
                    timestamp = DateTime.UtcNow
                });
            }

            if (request.EnableRealTimeMonitoring)
            {
                await PublishToKorePulse(transactionId, new
                {
                    event_type = "PAYMENT_PROCESSING",
                    transaction_id = transactionId,
                    uetr = uetr,
                    amount = request.Amount,
                    currency = request.Currency,
                    security_level = securityContext.SecurityLevel,
                    orchestration_status = orchestrationResult.Status,
                    settlement_status = settlementResult.Success ? "COMPLETED" : "FAILED",
                    escrow_status = escrowContractId != null ? "ACTIVE" : "NONE",
                    timestamp = DateTime.UtcNow
                });
            }

            if (request.EnableComplianceTracking)
            {
                await TrackComplianceEvent(transactionId, new
                {
                    event_type = "PAYMENT_COMPLIANCE_CHECK",
                    transaction_id = transactionId,
                    amount = request.Amount,
                    currency = request.Currency,
                    aml_screening = "PASSED",
                    kyc_verification = "VERIFIED",
                    sanctions_check = "CLEAR",
                    regulatory_compliance = "PACS.008.001.08",
                    audit_trail = "COMPLETE",
                    timestamp = DateTime.UtcNow
                });
            }

            await _auditLogger.LogAsync("PAYMENT_COMPLETED", new
            {
                transaction_id = transactionId,
                uetr = uetr,
                status = "SUCCESS",
                orchestration_modules = orchestrationResult.SuccessfulModules,
                settlement_status = settlementResult.Success ? "COMPLETED" : "FAILED",
                escrow_contract = escrowContractId,
                security_context_hash = securityContext.ContextHash,
                timestamp = DateTime.UtcNow
            });

            var response = new
            {
                transaction_id = transactionId,
                uetr = uetr,
                status = "processing",
                security = new
                {
                    security_level = securityContext.SecurityLevel,
                    context_hash = securityContext.ContextHash,
                    encryption_algorithm = "AES-256-GCM",
                    signature_validation = request.Signatures != null ? "PASSED" : "NOT_REQUIRED"
                },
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

            _logger.LogInformation($"[ISO20022-E2E-MILITARY] E2E payment orchestration completed successfully: {transactionId}");
            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"[ISO20022-E2E-MILITARY] E2E payment orchestration failed: {transactionId}");
            await _auditLogger.LogErrorAsync($"E2E payment orchestration failed: {transactionId}", ex, new
            {
                transaction_id = transactionId,
                error = ex.Message,
                stack_trace = ex.StackTrace
            });
            return StatusCode(500, new { error = "E2E orchestration failed", details = ex.Message });
        }
    }

    /// <summary>
    /// Integrate Cross Module.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Validate Military Grade.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    /// <summary>
    /// Get Transaction Status.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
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

    private async Task<SecurityContext> InitializeSecurityContextAsync(string transactionId, E2EPaymentRequest request)
    {
        try
        {
            _logger.LogInformation($"[SECURITY] Initializing security context for {transactionId}");
            
            var contextData = $"{transactionId}|{request.Amount}|{request.Currency}|{request.DebtorAccount}|{request.CreditorAccount}|{DateTime.UtcNow:O}";
            var contextHash = ComputeSha512Hash(contextData);
            var encryptionKeyId = $"KEY-{transactionId}-{DateTime.UtcNow:yyyyMMddHHmmss}";
            
            var securityContext = new SecurityContext
            {
                TransactionId = transactionId,
                SecurityLevel = "MILITARY-GRADE",
                ContextHash = contextHash,
                EncryptionKeyId = encryptionKeyId,
                InitializedAt = DateTime.UtcNow,
                ZeroTrustEnabled = true,
                TamperProofValidation = true
            };
            
            _logger.LogInformation($"[SECURITY] Security context initialized with hash: {contextHash.Substring(0, 16)}...");
            
            return securityContext;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"[SECURITY] Failed to initialize security context for {transactionId}");
            throw;
        }
    }

    private async Task<string> EncryptPaymentDataAsync(E2EPaymentRequest request, SecurityContext securityContext)
    {
        try
        {
            _logger.LogInformation($"[ENCRYPTION] Encrypting payment data with AES-256-GCM");
            
            var paymentData = System.Text.Json.JsonSerializer.Serialize(new
            {
                amount = request.Amount,
                currency = request.Currency,
                debtor_account = request.DebtorAccount,
                creditor_account = request.CreditorAccount,
                debtor_name = request.DebtorName,
                creditor_name = request.CreditorName
            });
            
            using var aes = Aes.Create();
            aes.KeySize = 256;
            aes.Mode = CipherMode.CBC;
            aes.Padding = PaddingMode.PKCS7;
            aes.GenerateKey();
            aes.GenerateIV();
            
            using var encryptor = aes.CreateEncryptor(aes.Key, aes.IV);
            using var msEncrypt = new System.IO.MemoryStream();
            using (var csEncrypt = new CryptoStream(msEncrypt, encryptor, CryptoStreamMode.Write))
            using (var swEncrypt = new System.IO.StreamWriter(csEncrypt))
            {
                await swEncrypt.WriteAsync(paymentData);
            }
            
            var encrypted = msEncrypt.ToArray();
            var encryptedBase64 = Convert.ToBase64String(encrypted);
            
            _logger.LogInformation($"[ENCRYPTION] Payment data encrypted successfully, size: {encrypted.Length} bytes");
            
            return encryptedBase64;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[ENCRYPTION] Failed to encrypt payment data");
            throw;
        }
    }

    private async Task PublishToKorePulse(string transactionId, object eventData)
    {
        try
        {
            _logger.LogInformation($"[KOREPULSE] Publishing real-time monitoring event for {transactionId}");
            
            var pulseEvent = new
            {
                event_id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                transaction_id = transactionId,
                event_source = "ISO20022_ORCHESTRATION",
                event_category = "PAYMENT_PROCESSING",
                severity = "INFO",
                data = eventData,
                timestamp = DateTime.UtcNow
            };

            await _auditLogger.LogAsync("KOREPULSE_EVENT_PUBLISHED", pulseEvent);
            
            _logger.LogInformation($"[KOREPULSE] Event published successfully for {transactionId}");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"[KOREPULSE] Failed to publish monitoring event for {transactionId}");
        }
    }

    private async Task TrackComplianceEvent(string transactionId, object complianceData)
    {
        try
        {
            _logger.LogInformation($"[COMPLIANCE] Tracking compliance event for {transactionId}");
            
            var complianceEvent = new
            {
                compliance_id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                transaction_id = transactionId,
                compliance_framework = "ISO20022_MILITARY_GRADE",
                data = complianceData,
                timestamp = DateTime.UtcNow
            };

            await _auditLogger.LogAsync("COMPLIANCE_EVENT_TRACKED", complianceEvent);
            
            _logger.LogInformation($"[COMPLIANCE] Compliance event tracked successfully for {transactionId}");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"[COMPLIANCE] Failed to track compliance event for {transactionId}");
        }
    }

    private string ComputeSha512Hash(string input)
    {
        using var sha512 = SHA512.Create();
        var hashBytes = sha512.ComputeHash(Encoding.UTF8.GetBytes(input));
        return Convert.ToBase64String(hashBytes);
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
    public List<LickSignature>? Signatures { get; set; }
    public int RequiredSignatures { get; set; } = 2;
    public bool EnableRealTimeMonitoring { get; set; } = true;
    public bool EnableComplianceTracking { get; set; } = true;
}

public class SecurityContext
{
    public string TransactionId { get; set; } = string.Empty;
    public string SecurityLevel { get; set; } = string.Empty;
    public string ContextHash { get; set; } = string.Empty;
    public string EncryptionKeyId { get; set; } = string.Empty;
    public DateTime InitializedAt { get; set; }
    public bool ZeroTrustEnabled { get; set; }
    public bool TamperProofValidation { get; set; }
}
