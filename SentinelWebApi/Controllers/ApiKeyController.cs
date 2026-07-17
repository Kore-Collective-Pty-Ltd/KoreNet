using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class ApiKeyController : ControllerBase
{
    private readonly ILogger<ApiKeyController> _logger;
    private readonly IApiKeyManagementService _apiKeyService;
    private readonly LICKValidationService _lickValidation;

    public ApiKeyController(
        ILogger<ApiKeyController> logger,
        IApiKeyManagementService apiKeyService,
        LICKValidationService lickValidation)
    {
        _logger = logger;
        _apiKeyService = apiKeyService;
        _lickValidation = lickValidation;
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
    [HttpPost("create")]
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
            return StatusCode(500, new { error = "API key creation failed" });
        }
    }

    /// <summary>
    /// Get Api Keys For Module.
    /// </summary>
    /// <param name="module">The module parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("module/{module}")]
    public async Task<IActionResult> GetApiKeysForModule(string module)
    {
        try
        {
            var apiKeys = await _apiKeyService.GetApiKeysForModule(module);
            return Ok(new { ApiKeys = apiKeys.Select(k => new { k.Id, k.Name, k.Module, k.Permissions, k.CreatedAt, k.ExpiresAt }) });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving API keys for module {Module}", module);
            return StatusCode(500, new { error = "Failed to retrieve API keys" });
        }
    }

    /// <summary>
    /// Revoke Api Key.
    /// </summary>
    /// <param name="keyId">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("revoke/{keyId}")]
    public async Task<IActionResult> RevokeApiKey(Guid keyId, [FromBody] RevokeApiKeyRequest request)
    {
        try
        {
            var isValidSignature = await _lickValidation.ValidateSignatureAsync(request.Signature, request.RevokedBy);
            if (!isValidSignature)
            {
                return BadRequest(new { error = "Invalid LICK signature" });
            }

            var success = await _apiKeyService.RevokeApiKey(keyId);
            return Ok(new { Success = success, KeyId = keyId });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error revoking API key");
            return StatusCode(500, new { error = "API key revocation failed" });
        }
    }

    /// <summary>
    /// Validate Api Key.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("validate")]
    public async Task<IActionResult> ValidateApiKey([FromBody] ValidateApiKeyRequest request)
    {
        try
        {
            var isValid = await _apiKeyService.ValidateApiKey(request.KeyValue, request.Module, request.Permission);
            return Ok(new { IsValid = isValid });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating API key");
            return StatusCode(500, new { error = "API key validation failed" });
        }
    }
}

public class RevokeApiKeyRequest
{
    public byte[] Signature { get; set; } = Array.Empty<byte>();
    public Guid RevokedBy { get; set; }
}

public class CreateApiKeyRequest
{
    public string Name { get; set; } = string.Empty;
    public string Module { get; set; } = string.Empty;
    public List<string> Permissions { get; set; } = new();
    public Guid CreatedBy { get; set; }
}

public class ValidateApiKeyRequest
{
    public string KeyValue { get; set; } = string.Empty;
    public string Module { get; set; } = string.Empty;
    public string Permission { get; set; } = string.Empty;
}
