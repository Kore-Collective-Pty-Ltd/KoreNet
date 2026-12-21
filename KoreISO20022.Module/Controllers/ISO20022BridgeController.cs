using Microsoft.AspNetCore.Mvc;
using KoreISO20022.Module.Models;
using KoreISO20022.Module.Services;
using Microsoft.Extensions.Logging;

namespace KoreISO20022.Module.Controllers;

[ApiController]
[Route("api/[controller]")]
public class ISO20022BridgeController : ControllerBase
{
    private readonly ILogger<ISO20022BridgeController> _logger;
    private readonly IISO20022MappingService _mappingService;
    private readonly IDualLayerValidatorService _validatorService;
    private readonly IBridgeRelayService _bridgeRelayService;
    private readonly IISO20022OrchestrationService _orchestrationService;

    public ISO20022BridgeController(
        ILogger<ISO20022BridgeController> logger,
        IISO20022MappingService mappingService,
        IDualLayerValidatorService validatorService,
        IBridgeRelayService bridgeRelayService,
        IISO20022OrchestrationService orchestrationService)
    {
        _logger = logger;
        _mappingService = mappingService;
        _validatorService = validatorService;
        _bridgeRelayService = bridgeRelayService;
        _orchestrationService = orchestrationService;
    }

    /// <summary>
    /// Map Json To ISO.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("map-json-to-iso")]
    public async Task<IActionResult> MapJsonToISO([FromBody] BitcoinSwiftBridgeRequest request)
    {
        try
        {
            _logger.LogInformation("Mapping JSON to ISO 20022 for TXID: {Txid}", request.Txid);

            var messageType = request.IsoMessage?.MsgType ?? "pacs.008";
            var jsonPayload = System.Text.Json.JsonSerializer.Serialize(request);
            var isoXml = await _mappingService.MapJsonToISO20022Async(jsonPayload, messageType);

            return Ok(new
            {
                success = true,
                messageType = messageType,
                isoXml = isoXml,
                txid = request.Txid,
                uetr = request.Uetr,
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error mapping JSON to ISO 20022");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Map ISO To Json.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("map-iso-to-json")]
    public async Task<IActionResult> MapISOToJson([FromBody] ISOXmlRequest request)
    {
        try
        {
            _logger.LogInformation("Mapping ISO 20022 to JSON");

            var bridgeRequest = await _mappingService.MapISO20022ToJsonAsync(request.IsoXml);

            return Ok(new
            {
                success = true,
                bridgeRequest = bridgeRequest,
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error mapping ISO 20022 to JSON");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Validate ISO Message.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("validate-iso-message")]
    public async Task<IActionResult> ValidateISOMessage([FromBody] ISOValidationRequest request)
    {
        try
        {
            _logger.LogInformation("Validating ISO 20022 message: {MessageType}", request.MessageType);

            var isValid = await _mappingService.ValidateISO20022MessageAsync(request.IsoXml, request.MessageType);

            return Ok(new
            {
                success = true,
                isValid = isValid,
                messageType = request.MessageType,
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating ISO 20022 message");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Generate PACS008.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("generate-pacs008")]
    public async Task<IActionResult> GeneratePACS008([FromBody] PACS008GenerationRequest request)
    {
        try
        {
            _logger.LogInformation("Generating PACS.008 for TXID: {Txid}", request.Txid);

            var pacs008Xml = await _mappingService.GeneratePACS008FromBitcoinTxAsync(
                request.Txid,
                request.Uetr,
                request.Amount,
                request.Currency,
                request.SenderAccount,
                request.ReceiverAccount);

            return Ok(new
            {
                success = true,
                messageType = "pacs.008",
                pacs008Xml = pacs008Xml,
                txid = request.Txid,
                uetr = request.Uetr,
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating PACS.008");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Generate PACS002.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("generate-pacs002")]
    public async Task<IActionResult> GeneratePACS002([FromBody] PACS002GenerationRequest request)
    {
        try
        {
            _logger.LogInformation("Generating PACS.002 for UETR: {Uetr}", request.OriginalUetr);

            var pacs002Xml = await _mappingService.GeneratePACS002AckAsync(
                request.OriginalUetr,
                request.OriginalInstrId,
                request.Status);

            return Ok(new
            {
                success = true,
                messageType = "pacs.002",
                pacs002Xml = pacs002Xml,
                originalUetr = request.OriginalUetr,
                status = request.Status,
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating PACS.002");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Validate Bridge.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("validate-bridge")]
    public async Task<IActionResult> ValidateBridge([FromBody] BridgeValidationRequest request)
    {
        try
        {
            _logger.LogInformation("Validating bridge transfer - TXID: {Txid}, UETR: {Uetr}", 
                request.Txid, request.Uetr);

            var validationResult = await _validatorService.ValidateBitcoinSwiftBridgeAsync(
                request.Txid,
                request.Uetr,
                request.Amount,
                request.Timestamp ?? DateTime.UtcNow);

            return Ok(new
            {
                success = validationResult.Success,
                state = validationResult.State,
                bitcoinValidation = validationResult.BitcoinValidation,
                swiftValidation = validationResult.SwiftValidation,
                proofHash = validationResult.ProofHash,
                timestamp = validationResult.Timestamp,
                errorMessage = validationResult.ErrorMessage
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating bridge");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Process Bridge Transfer.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("process-bridge-transfer")]
    public async Task<IActionResult> ProcessBridgeTransfer([FromBody] BitcoinSwiftBridgeRequest request)
    {
        try
        {
            _logger.LogInformation("Processing bridge transfer - TXID: {Txid}, UETR: {Uetr}", 
                request.Txid, request.Uetr);

            var validationResult = await _bridgeRelayService.ProcessBridgeTransferAsync(request);

            return Ok(new
            {
                success = validationResult.Success,
                state = validationResult.State,
                bitcoinValidation = validationResult.BitcoinValidation,
                swiftValidation = validationResult.SwiftValidation,
                proofHash = validationResult.ProofHash,
                timestamp = validationResult.Timestamp,
                errorMessage = validationResult.ErrorMessage
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing bridge transfer");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Get Pending Reconciliations.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("pending-reconciliations")]
    public async Task<IActionResult> GetPendingReconciliations()
    {
        try
        {
            _logger.LogInformation("Retrieving pending reconciliations");

            var pendingReconciliations = await _bridgeRelayService.GetPendingReconciliationsAsync();

            return Ok(new
            {
                success = true,
                count = pendingReconciliations.Count,
                pendingReconciliations = pendingReconciliations,
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving pending reconciliations");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Reconcile Transfer.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("reconcile-transfer")]
    public async Task<IActionResult> ReconcileTransfer([FromBody] ReconciliationRequest request)
    {
        try
        {
            _logger.LogInformation("Manual reconciliation - TXID: {Txid}, UETR: {Uetr}", 
                request.Txid, request.Uetr);

            var reconciled = await _bridgeRelayService.ReconcileTransferAsync(request.Txid, request.Uetr);

            return Ok(new
            {
                success = reconciled,
                txid = request.Txid,
                uetr = request.Uetr,
                reconciled = reconciled,
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error reconciling transfer");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Generate Audit Hash.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("generate-audit-hash")]
    public async Task<IActionResult> GenerateAuditHash([FromBody] AuditHashRequest request)
    {
        try
        {
            _logger.LogInformation("Generating unified audit hash for TXID: {Txid}, UETR: {Uetr}", 
                request.Txid, request.Uetr);

            var hash = await _validatorService.GenerateUnifiedAuditHashAsync(
                request.Txid,
                request.Uetr,
                request.Amount,
                request.Timestamp ?? DateTime.UtcNow);

            return Ok(new
            {
                success = true,
                txid = request.Txid,
                uetr = request.Uetr,
                amount = request.Amount,
                hash = hash,
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating audit hash");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Orchestrate Payment.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("orchestrate-payment")]
    public async Task<IActionResult> OrchestratePayment([FromBody] ISO20022OrchestrationRequest request)
    {
        try
        {
            _logger.LogInformation("Orchestrating ISO 20022 payment - TXID: {Txid}, UETR: {Uetr}", 
                request.BitcoinTxId, request.Uetr);

            var result = await _orchestrationService.OrchestrateISO20022PaymentAsync(request);

            return Ok(new
            {
                success = result.Success,
                orchestrationId = result.OrchestrationId,
                bitcoinTxId = result.BitcoinTxId,
                uetr = result.Uetr,
                iso20022Message = result.ISO20022Message,
                messageType = result.MessageType,
                validationState = result.ValidationState,
                bitcoinValidation = result.BitcoinValidation,
                swiftValidation = result.SwiftValidation,
                proofHash = result.ProofHash,
                auditHash = result.AuditHash,
                processingTimeMs = result.ProcessingTimeMs,
                timestamp = result.Timestamp,
                orchestratorInvoked = result.OrchestratorInvoked,
                errorMessage = result.ErrorMessage
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error orchestrating payment");
            return StatusCode(500, new { error = ex.Message });
        }
    }
}

public class ISOXmlRequest
{
    public string IsoXml { get; set; } = string.Empty;
}

public class ISOValidationRequest
{
    public string IsoXml { get; set; } = string.Empty;
    public string MessageType { get; set; } = "pacs.008";
}

public class PACS008GenerationRequest
{
    public string Txid { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string SenderAccount { get; set; } = string.Empty;
    public string ReceiverAccount { get; set; } = string.Empty;
}

public class PACS002GenerationRequest
{
    public string OriginalUetr { get; set; } = string.Empty;
    public string OriginalInstrId { get; set; } = string.Empty;
    public string Status { get; set; } = "ACCP";
}

public class BridgeValidationRequest
{
    public string Txid { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public DateTime? Timestamp { get; set; }
}

public class ReconciliationRequest
{
    public string Txid { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
}

public class AuditHashRequest
{
    public string Txid { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public DateTime? Timestamp { get; set; }
}
