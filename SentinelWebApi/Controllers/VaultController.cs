using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Sentinel.Core.Models;
using Sentinel.Core.Services;
using Json.Schema;
using System.Text.Json;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class VaultController : ControllerBase
{
    private readonly IVaultManagementService _vaultManagementService;
    private readonly IApiKeyManagementService _apiKeyService;
    private readonly ILogger<VaultController> _logger;

    public VaultController(
        IVaultManagementService vaultManagementService,
        ILogger<VaultController> logger,
        IApiKeyManagementService apiKeyService)
    {
        _vaultManagementService = vaultManagementService;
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
            var secrets = await _vaultManagementService.GetSecretsAsync();
            return Ok(secrets);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving vault secrets");
            return StatusCode(500, new { error = "Internal server error" });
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
            var schema = new JsonSchemaBuilder()
                .Properties(
                    ("name", new JsonSchemaBuilder().Pattern("^[a-zA-Z0-9-_]+$")),
                    ("value", new JsonSchemaBuilder().Type(SchemaValueType.String)),
                    ("contentType", new JsonSchemaBuilder().Enum("text", "json", "certificate", "connection_string", "encryption_key"))
                )
                .AdditionalProperties(false)
                .Build();

            var requestJson = JsonSerializer.SerializeToElement(new { 
                name = request.Name, 
                value = request.Value, 
                contentType = request.ContentType 
            });
            var validationResult = schema.Evaluate(requestJson);

            if (!validationResult.IsValid)
            {
                return BadRequest(new { error = "Invalid request format", details = validationResult.Errors });
            }

            var result = await _vaultManagementService.CreateSecretAsync(
                request.Name, 
                request.Value, 
                request.ContentType);
            
            if (result.Success)
                return Ok(result.Data);
            else
                return BadRequest(new { error = result.Message, code = result.ErrorCode });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating vault secret");
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Update Secret.
    /// </summary>
    /// <param name="name">The name value.</param>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPut("secrets/{name}")]
    public async Task<IActionResult> UpdateSecret(string name, [FromBody] JsonElement request)
    {
        try
        {
            if (!request.TryGetProperty("value", out var valueElement))
            {
                return BadRequest(new { error = "Value is required" });
            }

            var result = await _vaultManagementService.UpdateSecretAsync(name, valueElement.GetString() ?? "");
            
            if (result.Success)
                return Ok(new { message = result.Message });
            else
                return BadRequest(new { error = result.Message, code = result.ErrorCode });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error updating vault secret {SecretName}", name);
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Delete Secret.
    /// </summary>
    /// <param name="name">The name value.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpDelete("secrets/{name}")]
    public async Task<IActionResult> DeleteSecret(string name)
    {
        try
        {
            var result = await _vaultManagementService.DeleteSecretAsync(name);
            
            if (result.Success)
                return Ok(new { message = result.Message });
            else
                return BadRequest(new { error = result.Message, code = result.ErrorCode });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error deleting vault secret {SecretName}", name);
            return StatusCode(500, new { error = "Internal server error" });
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
            _logger.LogError(ex, "Error retrieving LICK keys");
            return StatusCode(500, new { error = "Internal server error" });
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
    [HttpPost("lick-keys")]
    public async Task<IActionResult> GenerateLICKKey([FromBody] GenerateLICKKeyRequest request)
    {
        try
        {
            var result = await _vaultManagementService.GenerateLICKKeyAsync(request);
            
            if (result.Success)
                return Ok(result.Data);
            else
                return BadRequest(new { error = result.Message, code = result.ErrorCode });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating LICK key");
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Rotate LICK Key.
    /// </summary>
    /// <param name="keyId">The unique identifier.</param>
    /// <param name="null">The null parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("lick-keys/{keyId}/rotate")]
    public async Task<IActionResult> RotateLICKKey(string keyId, [FromBody] RotateLICKKeyRequest? request = null)
    {
        try
        {
            var expiryDays = request?.NewExpiryDays ?? 365;
            var result = await _vaultManagementService.RotateLICKKeyAsync(keyId, expiryDays);
            
            if (result.Success)
                return Ok(result.Data);
            else
                return BadRequest(new { error = result.Message, code = result.ErrorCode });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error rotating LICK key {KeyId}", keyId);
            return StatusCode(500, new { error = "Internal server error" });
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
            _logger.LogError(ex, "Error retrieving API keys");
            return StatusCode(500, new { error = "Internal server error" });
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
            var result = await _apiKeyService.CreateApiKey(request.Name, request.Module, request.Permissions, request.CreatedBy);
            return Ok(new { Id = result.Id, Name = result.Name, Module = result.Module, KeyValue = result.KeyHash });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating API key");
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Revoke Api Key.
    /// </summary>
    /// <param name="keyId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpDelete("api-keys/{keyId}")]
    public async Task<IActionResult> RevokeApiKey(string keyId)
    {
        try
        {
            var result = await _vaultManagementService.RevokeApiKeyAsync(keyId);
            
            if (result.Success)
                return Ok(new { message = result.Message });
            else
                return BadRequest(new { error = result.Message, code = result.ErrorCode });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error revoking API key {KeyId}", keyId);
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Get Pending Approvals.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("pending-approvals")]
    public async Task<IActionResult> GetPendingApprovals()
    {
        try
        {
            var approvals = await _vaultManagementService.GetPendingApprovalsAsync();
            return Ok(approvals);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving pending approvals");
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Get Payment Approvals.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("payment-approvals")]
    public async Task<IActionResult> GetPaymentApprovals()
    {
        try
        {
            var approvals = await _vaultManagementService.GetPendingApprovalsAsync();
            return Ok(approvals);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving payment approvals");
            return StatusCode(500, new { error = "Internal server error" });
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
    [HttpPost("approve-payment")]
    public async Task<IActionResult> ApprovePayment([FromBody] PaymentApprovalRequest request)
    {
        try
        {
            var schema = new JsonSchemaBuilder()
                .Properties(
                    ("paymentId", new JsonSchemaBuilder().Type(SchemaValueType.String)),
                    ("lickSignature", new JsonSchemaBuilder().Type(SchemaValueType.String)),
                    ("signerId", new JsonSchemaBuilder().Type(SchemaValueType.String))
                )
                .AdditionalProperties(false)
                .Build();

            var requestJson = JsonSerializer.SerializeToElement(new { 
                paymentId = request.PaymentId, 
                lickSignature = Convert.ToBase64String(request.LICKSignature),
                signerId = request.SignerId
            });
            var validationResult = schema.Evaluate(requestJson);

            if (!validationResult.IsValid)
            {
                return BadRequest(new { error = "Invalid request format", details = validationResult.Errors });
            }

            var result = await _vaultManagementService.ApprovePaymentAsync(
                request.PaymentId, 
                request.LICKSignature, 
                request.SignerId, 
                request.ApprovalNotes);
            
            if (result.Success)
                return Ok(result.Data);
            else
                return BadRequest(new { error = result.Message, code = result.ErrorCode });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error approving payment");
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Get Activity Log.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("activity-log")]
    public async Task<IActionResult> GetActivityLog([FromQuery] int limit = 50)
    {
        try
        {
            var activities = await _vaultManagementService.GetActivityLogAsync(limit);
            return Ok(activities);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving activity log");
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Get User Vaults.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("user-vaults")]
    public async Task<IActionResult> GetUserVaults()
    {
        try
        {
            var userId = User.Identity?.Name ?? "unknown";
            var userVaults = await _vaultManagementService.GetUserVaultsAsync(userId);
            return Ok(userVaults);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving user vaults");
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Get All Vaults.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("all-vaults")]
    public async Task<IActionResult> GetAllVaults()
    {
        try
        {
            var allVaults = await _vaultManagementService.GetAllVaultsAsync();
            return Ok(allVaults);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving all vaults");
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Can Manage Vault.
    /// </summary>
    /// <param name="vaultId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("can-manage/{vaultId}")]
    public async Task<IActionResult> CanManageVault(Guid vaultId)
    {
        try
        {
            var userId = User.Identity?.Name ?? "unknown";
            var userEmail = Environment.GetEnvironmentVariable("USER_EMAIL") ?? "bryan@korenet.cloud";
            var adminEmails = new[] { "bryan@korenet.cloud", "bmaiden@gdcbs.org", "bryan.maiden@korenet.cloud" };
            var isAdmin = adminEmails.Contains(userEmail, StringComparer.OrdinalIgnoreCase);
            
            var canManage = await _vaultManagementService.CanUserManageVault(userId, vaultId, isAdmin);
            return Ok(new { canManage });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error checking vault management permissions");
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Get Unsynchronized Vaults.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("unsynchronized-vaults")]
    public async Task<IActionResult> GetUnsynchronizedVaults()
    {
        try
        {
            var unsyncVaults = await _vaultManagementService.GetUnsynchronizedVaultsAsync();
            return Ok(unsyncVaults);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving unsynchronized vaults");
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Sync Vault.
    /// </summary>
    /// <param name="vaultId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("sync-vault/{vaultId}")]
    public async Task<IActionResult> SyncVault(Guid vaultId)
    {
        try
        {
            var result = await _vaultManagementService.SyncVaultAsync(vaultId);
            if (result.Success)
                return Ok(new { message = result.Message });
            else
                return BadRequest(new { error = result.Message, code = result.ErrorCode });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error syncing vault {VaultId}", vaultId);
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Sync All Vaults.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("sync-all-vaults")]
    public async Task<IActionResult> SyncAllVaults()
    {
        try
        {
            var result = await _vaultManagementService.SyncAllVaultsAsync();
            if (result.Success)
                return Ok(new { message = result.Message });
            else
                return BadRequest(new { error = result.Message, code = result.ErrorCode });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error syncing all vaults");
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Get Proof Of Reserves.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("proof-of-reserves")]
    [AllowAnonymous]
    public async Task<IActionResult> GetProofOfReserves()
    {
        try
        {
            var filePath = Path.Combine(Directory.GetCurrentDirectory(), "comprehensive_vault_proof_of_reserves.json");
            
            if (!System.IO.File.Exists(filePath))
            {
                _logger.LogWarning("Proof of reserves file not found at {FilePath}", filePath);
                return NotFound(new { error = "Proof of reserves data not available" });
            }

            var jsonData = await System.IO.File.ReadAllTextAsync(filePath);
            var data = JsonSerializer.Deserialize<JsonElement>(jsonData);
            
            return Ok(data);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving proof of reserves");
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

}
