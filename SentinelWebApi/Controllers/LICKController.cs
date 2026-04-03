using Microsoft.AspNetCore.Mvc;
using System.Text.Json;
using Json.Schema;
using Sentinel.Core.Models;
using Sentinel.Core.Services;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class LICKController : ControllerBase
{
    private readonly IVaultManagementService _vaultManagementService;
    private readonly ILICKValidationService _lickValidationService;
    private readonly ILogger<LICKController> _logger;

    public LICKController(
        IVaultManagementService vaultManagementService,
        ILICKValidationService lickValidationService,
        ILogger<LICKController> logger)
    {
        _vaultManagementService = vaultManagementService;
        _lickValidationService = lickValidationService;
        _logger = logger;
    }

    /// <summary>
    /// Get LICK Keys.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("keys")]
    public async Task<IActionResult> GetLICKKeys()
    {
        try
        {
            var keys = await _vaultManagementService.GetLICKKeysAsync();
            return Ok(keys);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to retrieve LICK keys");
            return StatusCode(500, new { error = "Failed to retrieve LICK keys" });
        }
    }

    /// <summary>
    /// Generate LICK Key.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("generate")]
    public async Task<IActionResult> GenerateLICKKey([FromBody] GenerateLICKKeyRequest request)
    {
        try
        {
            if (!ModelState.IsValid)
                return BadRequest(ModelState);

            var result = await _vaultManagementService.GenerateLICKKeyAsync(request);
            
            if (result.Success && result.Data is LICKKey lickKey)
            {
                _logger.LogInformation("Generated LICK key: {KeyId} with algorithm: {Algorithm}", 
                    lickKey.KeyId, lickKey.Algorithm);
                
                return CreatedAtAction(nameof(GetLICKKeys), new { keyId = lickKey.KeyId }, lickKey);
            }
            
            return BadRequest(new { error = result.Message });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to generate LICK key");
            return StatusCode(500, new { error = "Failed to generate LICK key" });
        }
    }

    /// <summary>
    /// Rotate LICK Key.
    /// </summary>
    /// <param name="keyId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("rotate/{keyId}")]
    public async Task<IActionResult> RotateLICKKey(string keyId)
    {
        try
        {
            var result = await _vaultManagementService.RotateLICKKeyAsync(keyId, 365);
            
            if (result.Success)
            {
                _logger.LogInformation("Rotated LICK key: {KeyId}", keyId);
                return Ok(new { message = "LICK key rotated successfully", keyId });
            }
            else
            {
                return StatusCode(500, new { error = result.Message });
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to rotate LICK key: {KeyId}", keyId);
            return StatusCode(500, new { error = "Failed to rotate LICK key" });
        }
    }

    /// <summary>
    /// Validate LICK Signature.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("validate")]
    public async Task<IActionResult> ValidateLICKSignature([FromBody] ValidateLICKRequest request)
    {
        try
        {
            if (!ModelState.IsValid)
                return BadRequest(ModelState);

            var schema = JsonSchema.FromText("""
            {
                "type": "object",
                "properties": {
                    "signature": { "type": "string" },
                    "signerId": { "type": "string", "format": "uuid" },
                    "payload": { "type": "object" }
                },
                "required": ["signature", "signerId", "payload"],
                "additionalProperties": false
            }
            """);

            var requestJson = JsonSerializer.SerializeToDocument(request);
            var validationResult = schema.Evaluate(requestJson);

            if (!validationResult.IsValid)
            {
                _logger.LogWarning("LICK validation request failed schema validation");
                return BadRequest(new { error = "Invalid request format", details = validationResult.Errors });
            }

            var isValid = await _lickValidationService.ValidateSignatureAsync(
                Convert.FromBase64String(request.Signature), request.SignerId);

            if (isValid)
            {
                _logger.LogInformation("LICK signature validated successfully for signer: {SignerId}", request.SignerId);
                return Ok(new { valid = true, message = "Signature is valid" });
            }
            else
            {
                _logger.LogWarning("LICK signature validation failed for signer: {SignerId}", request.SignerId);
                return Ok(new { valid = false, message = "Signature is invalid" });
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating LICK signature");
            return StatusCode(500, new { error = "Failed to validate signature" });
        }
    }

    /// <summary>
    /// Get Signer Balance.
    /// </summary>
    /// <param name="signerId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("balance/{signerId}")]
    public IActionResult GetSignerBalance(Guid signerId)
    {
        try
        {
            var balance = CalculateBalancePerpetuation(signerId);
            
            return Ok(new 
            { 
                signerId, 
                balance = balance.CurrentBalance,
                lastUpdated = balance.LastUpdated,
                transactionCount = balance.TransactionCount
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to calculate balance for signer: {SignerId}", signerId);
            return StatusCode(500, new { error = "Failed to calculate balance" });
        }
    }

    /// <summary>
    /// Validate Co Signer Threshold.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("validate-threshold")]
    public IActionResult ValidateCoSignerThreshold([FromBody] CoSignerValidationRequest request)
    {
        try
        {
            if (!ModelState.IsValid)
                return BadRequest(ModelState);

            var vAuth = CalculateCoSignerThreshold(request.Signatures, request.RequiredThreshold);
            
            var isValid = vAuth >= 1;
            
            _logger.LogInformation("Co-signer threshold validation: {IsValid} (V_auth: {VAuth})", isValid, vAuth);
            
            return Ok(new 
            { 
                valid = isValid, 
                vAuth, 
                requiredThreshold = request.RequiredThreshold,
                providedSignatures = request.Signatures.Count
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to validate co-signer threshold");
            return StatusCode(500, new { error = "Failed to validate co-signer threshold" });
        }
    }

    private BalanceResult CalculateBalancePerpetuation(Guid signerId)
    {
        var transactionsIn = new decimal[] { 1000m, 500m, 250m };
        var transactionsOut = new decimal[] { 300m, 150m };
        var previousBalance = 2000m;
        
        var vAuth = 1m;
        var currentBalance = previousBalance + (transactionsIn.Sum() - transactionsOut.Sum()) * vAuth;
        
        return new BalanceResult
        {
            CurrentBalance = currentBalance,
            LastUpdated = DateTime.UtcNow,
            TransactionCount = transactionsIn.Length + transactionsOut.Length
        };
    }

    private decimal CalculateCoSignerThreshold(List<SignatureWeight> signatures, int requiredThreshold)
    {
        var totalWeight = signatures.Sum(s => s.Weight * (s.IsValid ? 1 : 0));
        return totalWeight >= requiredThreshold ? 1 : 0;
    }
}

public class ValidateLICKRequest
{
    public string Signature { get; set; } = string.Empty;
    public Guid SignerId { get; set; }
    public JsonElement Payload { get; set; }
}

public class CoSignerValidationRequest
{
    public List<SignatureWeight> Signatures { get; set; } = new();
    public int RequiredThreshold { get; set; }
}

public class SignatureWeight
{
    public string Signature { get; set; } = string.Empty;
    public decimal Weight { get; set; }
    public bool IsValid { get; set; }
}

public class BalanceResult
{
    public decimal CurrentBalance { get; set; }
    public DateTime LastUpdated { get; set; }
    public int TransactionCount { get; set; }
}
