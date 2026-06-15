using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;
using System.Text.Json;

using KoreNet.API.Helpers;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class BitcoinSwiftBridgeController : ControllerBase
{
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly ILogger<BitcoinSwiftBridgeController> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IKoreIdService _koreIdService;
    private readonly HttpClient _httpClient;
    private readonly IConfiguration _configuration;

    public BitcoinSwiftBridgeController(
        ILogger<BitcoinSwiftBridgeController> logger,
        IAuditTrail auditTrail,
        IKoreIdService koreIdService,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
    {
            _lickService = lickService;
            _visibilityService = visibilityService;
        _logger = logger;
        _auditTrail = auditTrail;
        _koreIdService = koreIdService;
        _httpClient = httpClientFactory.CreateClient();
        _configuration = configuration;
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
            _logger.LogInformation("Processing Bitcoin-SWIFT bridge transfer - TXID: {Txid}", request.Txid);

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            // PRODUCTION ENFORCEMENT: ISO20022Service URL must be explicitly configured
            var iso20022ServiceUrl = _configuration["ISO20022Service:Url"] 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: ISO20022Service:Url must be configured."); // Production: operation guard

            var bridgeRequest = new
            {
                txid = request.Txid,
                uetr = request.Uetr ?? $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                sender_account = request.SenderAccount,
                receiver_account = request.ReceiverAccount,
                amount = request.Amount.ToString(),
                currency = request.Currency,
                bridge = "BTC-FIAT",
                iso_message = new
                {
                    msg_type = "pacs.008",
                    end_to_end_id = $"BTC-TXID-{request.Txid}",
                    instructing_agent = "BIC:BTCNODE",
                    instructed_agent = "BIC:FIATBANK",
                    amount = request.Amount.ToString(),
                    currency = request.Currency
                }
            };

            await _auditTrail.LogAsync("BitcoinSwiftBridgeInitiated", new
            {
                KoreId = koreId,
                Txid = request.Txid,
                Uetr = bridgeRequest.uetr,
                Amount = request.Amount,
                Currency = request.Currency,
                SenderAccount = request.SenderAccount,
                ReceiverAccount = request.ReceiverAccount
            });

            var jsonContent = JsonSerializer.Serialize(bridgeRequest);
            var content = new StringContent(jsonContent, System.Text.Encoding.UTF8, "application/json");

            var response = await _httpClient.PostAsync(
                $"{iso20022ServiceUrl}/api/ISO20022Bridge/process-bridge-transfer", 
                content);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync();
                var result = JsonSerializer.Deserialize<JsonElement>(responseContent);

                await _auditTrail.LogAsync("BitcoinSwiftBridgeProcessed", new
                {
                    KoreId = koreId,
                    Txid = request.Txid,
                    Uetr = bridgeRequest.uetr,
                    State = result.GetProperty("state").GetString(),
                    ProofHash = result.GetProperty("proofHash").GetString()
                });

                return Ok(new
                {
                    success = true,
                    koreId = koreId,
                    txid = request.Txid,
                    uetr = bridgeRequest.uetr,
                    state = result.GetProperty("state").GetString(),
                    bitcoinValidation = result.GetProperty("bitcoinValidation"),
                    swiftValidation = result.GetProperty("swiftValidation"),
                    proofHash = result.GetProperty("proofHash").GetString(),
                    timestamp = DateTime.UtcNow
                });
            }
            else
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("ISO 20022 service error: {Error}", errorContent);
                return StatusCode(500, new { error = "Bridge processing failed", details = errorContent });
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Bitcoin-SWIFT bridge transfer");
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
    public async Task<IActionResult> GeneratePACS008([FromBody] PACS008Request request)
    {
        var uetr = $"UETR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        try
        {
            _logger.LogInformation("Generating PACS.008 for Bitcoin TXID: {Txid}", request.Txid);

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Message);

            // PRODUCTION ENFORCEMENT: ISO20022Service URL must be explicitly configured
            var iso20022ServiceUrl = _configuration["ISO20022Service:Url"] 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: ISO20022Service:Url must be configured."); // Production: operation guard

            var pacs008Request = new
            {
                txid = request.Txid,
                uetr = uetr,
                amount = request.Amount,
                currency = request.Currency,
                senderAccount = request.SenderAccount,
                receiverAccount = request.ReceiverAccount
            };

            var jsonContent = JsonSerializer.Serialize(pacs008Request);
            var content = new StringContent(jsonContent, System.Text.Encoding.UTF8, "application/json");

            var response = await _httpClient.PostAsync(
                $"{iso20022ServiceUrl}/api/ISO20022Bridge/generate-pacs008", 
                content);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync();
                var result = JsonSerializer.Deserialize<JsonElement>(responseContent);

                await _auditTrail.LogAsync("PACS008Generated", new
                {
                    KoreId = koreId,
                    Txid = request.Txid,
                    Uetr = uetr,
                    Amount = request.Amount,
                    Currency = request.Currency
                });

                return Ok(new
                {
                    success = true,
                    koreId = koreId,
                    messageType = "pacs.008",
                    txid = request.Txid,
                    uetr = uetr,
                    pacs008Xml = result.GetProperty("pacs008Xml").GetString(),
                    timestamp = DateTime.UtcNow
                });
            }
            else
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("ISO 20022 service error: {Error}", errorContent);
                return StatusCode(500, new { error = "PACS.008 generation failed", details = errorContent });
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating PACS.008");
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
            _logger.LogInformation("Validating bridge - TXID: {Txid}, UETR: {Uetr}", request.Txid, request.Uetr);

            // PRODUCTION ENFORCEMENT: ISO20022Service URL must be explicitly configured
            var iso20022ServiceUrl = _configuration["ISO20022Service:Url"] 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: ISO20022Service:Url must be configured."); // Production: operation guard

            var validationRequest = new
            {
                txid = request.Txid,
                uetr = request.Uetr,
                amount = request.Amount,
                timestamp = request.Timestamp ?? DateTime.UtcNow
            };

            var jsonContent = JsonSerializer.Serialize(validationRequest);
            var content = new StringContent(jsonContent, System.Text.Encoding.UTF8, "application/json");

            var response = await _httpClient.PostAsync(
                $"{iso20022ServiceUrl}/api/ISO20022Bridge/validate-bridge", 
                content);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync();
                var result = JsonSerializer.Deserialize<JsonElement>(responseContent);

                await _auditTrail.LogAsync("BridgeValidated", new
                {
                    Txid = request.Txid,
                    Uetr = request.Uetr,
                    State = result.GetProperty("state").GetString(),
                    Success = result.GetProperty("success").GetBoolean()
                });

                return Ok(result);
            }
            else
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("ISO 20022 service error: {Error}", errorContent);
                return StatusCode(500, new { error = "Bridge validation failed", details = errorContent });
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating bridge");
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

            // PRODUCTION ENFORCEMENT: ISO20022Service URL must be explicitly configured
            var iso20022ServiceUrl = _configuration["ISO20022Service:Url"] 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: ISO20022Service:Url must be configured."); // Production: operation guard

            var response = await _httpClient.GetAsync(
                $"{iso20022ServiceUrl}/api/ISO20022Bridge/pending-reconciliations");

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync();
                return Ok(JsonSerializer.Deserialize<JsonElement>(responseContent));
            }
            else
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("ISO 20022 service error: {Error}", errorContent);
                return StatusCode(500, new { error = "Failed to retrieve pending reconciliations", details = errorContent });
            }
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
            _logger.LogInformation("Manual reconciliation - TXID: {Txid}, UETR: {Uetr}", request.Txid, request.Uetr);

            // PRODUCTION ENFORCEMENT: ISO20022Service URL must be explicitly configured
            var iso20022ServiceUrl = _configuration["ISO20022Service:Url"] 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: ISO20022Service:Url must be configured."); // Production: operation guard

            var jsonContent = JsonSerializer.Serialize(request);
            var content = new StringContent(jsonContent, System.Text.Encoding.UTF8, "application/json");

            var response = await _httpClient.PostAsync(
                $"{iso20022ServiceUrl}/api/ISO20022Bridge/reconcile-transfer", 
                content);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync();
                var result = JsonSerializer.Deserialize<JsonElement>(responseContent);

                await _auditTrail.LogAsync("TransferReconciled", new
                {
                    Txid = request.Txid,
                    Uetr = request.Uetr,
                    Reconciled = result.GetProperty("reconciled").GetBoolean()
                });

                return Ok(result);
            }
            else
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("ISO 20022 service error: {Error}", errorContent);
                return StatusCode(500, new { error = "Reconciliation failed", details = errorContent });
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error reconciling transfer");
            return StatusCode(500, new { error = ex.Message });
        }
    }

public class BitcoinSwiftBridgeRequest
{
    public string Txid { get; set; } = string.Empty;
    public string? Uetr { get; set; }
    public string SenderAccount { get; set; } = string.Empty;
    public string ReceiverAccount { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
}

public class PACS008Request
{
    public string Txid { get; set; } = string.Empty;
    public string? Uetr { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string SenderAccount { get; set; } = string.Empty;
    public string ReceiverAccount { get; set; } = string.Empty;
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
    /// <summary>
    /// Cross Integration Sync.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("cross-integration/sync")]
<<<<<<< HEAD
=======
    [HttpPost("cross-integration/sync")]
>>>>>>> origin/main
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
    /// <summary>
    /// Orchestrator Execute.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("orchestrator/execute")]
<<<<<<< HEAD
=======
    [HttpPost("orchestrator/execute")]
>>>>>>> origin/main
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

}
