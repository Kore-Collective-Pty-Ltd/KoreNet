using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;
using Sentinel.Core.Services;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class VaultManagementController : ControllerBase
{
    private readonly IVaultManagementService _vaultManagementService;
    private readonly IApiKeyManagementService _apiKeyService;
    private readonly IHSMVaultService _hsmVaultService;
    private readonly IAuditLogService _auditLogService;
    private readonly ILogger<VaultManagementController> _logger;

    public VaultManagementController(
        IVaultManagementService vaultManagementService,
        IHSMVaultService hsmVaultService,
        IAuditLogService auditLogService,
        ILogger<VaultManagementController> logger,
        IApiKeyManagementService apiKeyService)
    {
        _vaultManagementService = vaultManagementService;
        _hsmVaultService = hsmVaultService;
        _auditLogService = auditLogService;
        _logger = logger;
        _apiKeyService = apiKeyService;
    }

    /// <summary>
    /// Get Secrets.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("secrets")]
    public async Task<IActionResult> GetSecrets()
    {
        try
        {
            await _auditLogService.LogSystemEventAsync("VaultAPI", "GetSecrets", "API call to retrieve vault secrets", true);
            var secrets = await _vaultManagementService.GetSecretsAsync();
            return Ok(secrets);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to retrieve vault secrets");
            await _auditLogService.LogSystemEventAsync("VaultAPI", "GetSecrets", $"API call failed: {ex.Message}", false);
            return StatusCode(500, new { error = "Failed to retrieve secrets" });
        }
    }

    /// <summary>
    /// Create Secret.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("secrets")]
    public async Task<IActionResult> CreateSecret([FromBody] CreateSecretRequest request)
    {
        try
        {
            if (!ModelState.IsValid)
                return BadRequest(ModelState);

            await _auditLogService.LogSystemEventAsync("VaultAPI", "CreateSecret", $"API call to create secret: {request.Name}", true);
            var secret = await _vaultManagementService.CreateSecretAsync(
                request.Name, request.Value, request.ContentType);
            
            return CreatedAtAction(nameof(GetSecrets), secret.Data);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create vault secret");
            await _auditLogService.LogSystemEventAsync("VaultAPI", "CreateSecret", $"API call failed: {ex.Message}", false);
            return StatusCode(500, new { error = "Failed to create secret" });
        }
    }

    /// <summary>
    /// Get LICK Keys.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("lick-keys")]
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
    [HttpPost("lick-keys/generate")]
    public async Task<IActionResult> GenerateLICKKey([FromBody] GenerateLICKKeyRequest request)
    {
        try
        {
            if (!ModelState.IsValid)
                return BadRequest(ModelState);

            var result = await _hsmVaultService.GenerateFIPSCompliantLICKKeyAsync(request);
            
            if (result.Success)
            {
                _logger.LogInformation("Generated FIPS 140-3 compliant LICK key");
                return Ok(result);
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
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("lick-keys/{keyId}/rotate")]
    public async Task<IActionResult> RotateLICKKey(string keyId, [FromBody] RotateKeyRequest request)
    {
        try
        {
            var result = await _hsmVaultService.RotateLICKKeyAsync(keyId, request.NewExpiryDays);
            
            if (result.Success)
            {
                _logger.LogInformation("Rotated LICK key: {KeyId}", keyId);
                return Ok(result);
            }
            
            return BadRequest(new { error = result.Message });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to rotate LICK key: {KeyId}", keyId);
            return StatusCode(500, new { error = "Failed to rotate LICK key" });
        }
    }

    /// <summary>
    /// Get Api Keys.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("api-keys")]
    public async Task<IActionResult> GetApiKeys()
    {
        try
        {
            var keys = await _vaultManagementService.GetApiKeysAsync();
            return Ok(keys);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to retrieve API keys");
            return StatusCode(500, new { error = "Failed to retrieve API keys" });
        }
    }

    /// <summary>
    /// Create Api Key.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("api-keys")]
    public async Task<IActionResult> CreateApiKey([FromBody] CreateApiKeyRequest request)
    {
        try
        {
            if (!ModelState.IsValid)
                return BadRequest(ModelState);

            var result = await _apiKeyService.CreateApiKey(request.Name, request.Module, request.Permissions, request.CreatedBy);
            return CreatedAtAction(nameof(GetApiKeys), new { Id = result.Id, Name = result.Name, Module = result.Module, KeyValue = result.KeyHash });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create API key");
            return StatusCode(500, new { error = "Failed to create API key" });
        }
    }

    /// <summary>
    /// Approve Payment.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("payments/approve")]
    public async Task<IActionResult> ApprovePayment([FromBody] PaymentApprovalRequest request)
    {
        try
        {
            if (!ModelState.IsValid)
                return BadRequest(ModelState);

            var isValid = await _hsmVaultService.ValidateMultiSignaturePaymentAsync(request);
            
            if (isValid)
            {
                _logger.LogInformation("Payment approved with multi-signature validation");
                return Ok(new { approved = true, message = "Payment approved successfully" });
            }
            
            return BadRequest(new { error = "Multi-signature validation failed" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to approve payment");
            return StatusCode(500, new { error = "Failed to approve payment" });
        }
    }

    /// <summary>
    /// Get Audit Trail.
    /// </summary>
    /// <param name="fromDate">The date value.</param>
    /// <param name="toDate">The date value.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("audit-trail")]
    public async Task<IActionResult> GetAuditTrail([FromQuery] DateTime? fromDate, [FromQuery] DateTime? toDate)
    {
        try
        {
            var from = fromDate ?? DateTime.UtcNow.AddDays(-30);
            var to = toDate ?? DateTime.UtcNow;
            
            await _auditLogService.LogSystemEventAsync("VaultAPI", "GetAuditTrail", $"API call to retrieve audit trail from {from} to {to}", true);
            var activities = await _auditLogService.GetAuditTrailAsync(from, to);
            return Ok(activities);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to retrieve audit trail");
            await _auditLogService.LogSystemEventAsync("VaultAPI", "GetAuditTrail", $"API call failed: {ex.Message}", false);
            return StatusCode(500, new { error = "Failed to retrieve audit trail" });
        }
    }

    /// <summary>
    /// Create Blockchain Anchor.
    /// </summary>
    /// <param name="fromDate">The date value.</param>
    /// <param name="toDate">The date value.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("blockchain-anchor")]
    public async Task<IActionResult> CreateBlockchainAnchor([FromQuery] DateTime? fromDate, [FromQuery] DateTime? toDate)
    {
        try
        {
            var from = fromDate ?? DateTime.UtcNow.AddDays(-1);
            var to = toDate ?? DateTime.UtcNow;
            
            await _auditLogService.LogSystemEventAsync("VaultAPI", "CreateBlockchainAnchor", $"API call to create blockchain anchor from {from} to {to}", true);
            var activities = await _auditLogService.GetAuditTrailAsync(from, to);
            var hash = await _auditLogService.ComputeBlockchainAnchorHashAsync(activities);
            await _auditLogService.AnchorToBlockchainAsync(hash);
            
            return Ok(new { 
                hash = Convert.ToHexString(hash),
                entryCount = activities.Count,
                period = new { from, to },
                anchored = true
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating blockchain anchor");
            await _auditLogService.LogSystemEventAsync("VaultAPI", "CreateBlockchainAnchor", $"API call failed: {ex.Message}", false);
            return StatusCode(500, new { error = "Failed to create blockchain anchor" });
        }
    }

    /// <summary>
    /// Create Custom Role.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("rbac/roles")]
    public async Task<IActionResult> CreateCustomRole([FromBody] CreateRoleRequest request)
    {
        try
        {
            if (!ModelState.IsValid)
                return BadRequest(ModelState);

            var result = await _hsmVaultService.CreateCustomRBACRoleAsync(request.RoleName, request.Permissions);
            
            if (result.Success)
            {
                _logger.LogInformation("Created custom RBAC role: {RoleName}", request.RoleName);
                return Ok(result);
            }
            
            return BadRequest(new { error = result.Message });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create custom RBAC role");
            return StatusCode(500, new { error = "Failed to create custom role" });
        }
    }

    /// <summary>
    /// Get Audit Logs.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("audit-logs")]
    public async Task<ActionResult<List<ActivityLogEntry>>> GetAuditLogs()
    {
        try
        {
            var logs = await _auditLogService.GetAuditLogsAsync();
            return Ok(logs);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving audit logs");
            return StatusCode(500, new { error = "Failed to retrieve audit logs" });
        }
    }

    /// <summary>
    /// Trigger Blockchain Anchor.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("anchor-blockchain")]
    public async Task<ActionResult> TriggerBlockchainAnchor()
    {
        try
        {
            var logs = await _auditLogService.GetAuditLogsAsync();
            var pendingLogs = logs.Where(l => l.RequiresBlockchainAnchor && string.IsNullOrEmpty(l.BlockchainHash)).ToList();
            
            if (pendingLogs.Any())
            {
                var hash = await _auditLogService.ComputeBlockchainAnchorHashAsync(pendingLogs);
                await _auditLogService.AnchorToBlockchainAsync(hash);
                
                foreach (var log in pendingLogs)
                {
                    log.BlockchainHash = Convert.ToHexString(hash);
                }
            }
            
            return Ok(new { message = $"Anchored {pendingLogs.Count} audit entries to blockchain" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error anchoring to blockchain");
            return StatusCode(500, new { error = "Failed to anchor to blockchain" });
        }
    }

    /// <summary>
    /// Verify Blockchain Hash.
    /// </summary>
    /// <param name="hash">The hash parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("verify-blockchain/{hash}")]
    public async Task<ActionResult> VerifyBlockchainHash(string hash)
    {
        try
        {
            var logs = await _auditLogService.GetAuditLogsAsync();
            var matchingLogs = logs.Where(l => l.BlockchainHash == hash).ToList();
            
            if (matchingLogs.Any())
            {
                var computedHash = await _auditLogService.ComputeBlockchainAnchorHashAsync(matchingLogs);
                var isValid = Convert.ToHexString(computedHash) == hash;
                
                return Ok(new { isValid, entryCount = matchingLogs.Count });
            }
            
            return NotFound(new { error = "Hash not found in audit trail" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error verifying blockchain hash");
            return StatusCode(500, new { error = "Failed to verify blockchain hash" });
        }
    }
}

public class CreateSecretRequest
{
    public string Name { get; set; } = string.Empty;
    public string Value { get; set; } = string.Empty;
    public string ContentType { get; set; } = "text/plain";
}

public class RotateKeyRequest
{
    public int NewExpiryDays { get; set; } = 365;
}

public class CreateRoleRequest
{
    public string RoleName { get; set; } = string.Empty;
    public List<string> Permissions { get; set; } = new();
}
