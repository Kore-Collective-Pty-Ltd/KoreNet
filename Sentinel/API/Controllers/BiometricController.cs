using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Sentinel.Core.Services;
using Sentinel.Core.Models;
using System.Text.Json;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/v1/[controller]")]
[Authorize]
public class BiometricController : ControllerBase
{
    private readonly ISovereignBiometricService _biometricService;
    private readonly IKoreIDValidationService _koreIdService;
    private readonly ILICKValidationService _lickValidationService;
    private readonly IAuditLogService _auditLogService;
    private readonly ILogger<BiometricController> _logger;

    public BiometricController(
        ISovereignBiometricService biometricService,
        IKoreIDValidationService koreIdService,
        ILICKValidationService lickValidationService,
        IAuditLogService auditLogService,
        ILogger<BiometricController> logger)
    {
        _biometricService = biometricService;
        _koreIdService = koreIdService;
        _lickValidationService = lickValidationService;
        _auditLogService = auditLogService;
        _logger = logger;
    }

    /// <summary>
    /// Enroll Biometric.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("enroll")]
    [ProducesResponseType(typeof(BiometricEnrollmentResult), 200)]
    [ProducesResponseType(400)]
    [ProducesResponseType(401)]
    public async Task<IActionResult> EnrollBiometric([FromBody] BiometricEnrollmentRequest request)
    {
        try
        {
            if (string.IsNullOrEmpty(request.UserId))
            {
                return BadRequest(new { error = "UserId is required" });
            }

            if (string.IsNullOrEmpty(request.BiometricType))
            {
                return BadRequest(new { error = "BiometricType is required" });
            }

            if (request.BiometricData == null || !request.BiometricData.Any())
            {
                return BadRequest(new { error = "BiometricData is required" });
            }

            if (!request.BiometricData.ContainsKey("feature_vector"))
            {
                return BadRequest(new { error = "BiometricData must contain 'feature_vector'" });
            }

            _logger.LogInformation("Biometric enrollment request received for user: {UserId}, type: {BiometricType}", 
                request.UserId, request.BiometricType);

            var result = await _biometricService.EnrollBiometricTemplateAsync(request);

            if (!result.Success)
            {
                return BadRequest(new { error = result.Message });
            }

            return Ok(new
            {
                success = true,
                sovereignId = result.SovereignId,
                koreId = result.KoreId,
                enrollmentTimestamp = result.EnrollmentRecord?.EnrollmentTimestamp,
                publicKey = result.EnrollmentRecord?.PublicKey,
                message = result.Message
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error enrolling biometric for user: {UserId}", request.UserId);
            return StatusCode(500, new { error = "Internal server error during biometric enrollment" });
        }
    }

    /// <summary>
    /// Verify Biometric.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("verify")]
    [ProducesResponseType(typeof(BiometricVerificationResult), 200)]
    [ProducesResponseType(400)]
    [ProducesResponseType(401)]
    public async Task<IActionResult> VerifyBiometric([FromBody] BiometricVerificationRequest request)
    {
        try
        {
            if (string.IsNullOrEmpty(request.UserId))
            {
                return BadRequest(new { error = "UserId is required" });
            }

            if (request.LiveBiometricData == null || !request.LiveBiometricData.Any())
            {
                return BadRequest(new { error = "LiveBiometricData is required" });
            }

            if (!request.LiveBiometricData.ContainsKey("feature_vector"))
            {
                return BadRequest(new { error = "LiveBiometricData must contain 'feature_vector'" });
            }

            _logger.LogInformation("Biometric verification request for user: {UserId}, threshold: {Threshold}", 
                request.UserId, request.Threshold);

            var result = await _biometricService.VerifyBiometricAsync(request);

            return Ok(new
            {
                verified = result.Verified,
                confidence = result.Confidence,
                sovereignId = result.SovereignId,
                koreId = result.KoreId,
                reason = result.Reason,
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error verifying biometric for user: {UserId}", request.UserId);
            return StatusCode(500, new { error = "Internal server error during biometric verification" });
        }
    }

    /// <summary>
    /// Authenticate With Biometric.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("authenticate")]
    [ProducesResponseType(typeof(BiometricAuthenticationResult), 200)]
    [ProducesResponseType(400)]
    [ProducesResponseType(401)]
    public async Task<IActionResult> AuthenticateWithBiometric([FromBody] BiometricAuthenticationRequest request)
    {
        try
        {
            _logger.LogInformation("Biometric authentication request for user: {UserId}, action: {Action}", 
                request.UserId, request.RequestedAction);

            var verificationResult = await _biometricService.VerifyBiometricAsync(new BiometricVerificationRequest
            {
                UserId = request.UserId,
                LiveBiometricData = request.LiveBiometricData,
                Threshold = request.Threshold
            });

            if (!verificationResult.Verified)
            {
                await _auditLogService.LogActivityAsync(new ActivityLogEntry
                {
                    Action = "BIOMETRIC_AUTHENTICATION_FAILED",
                    ResourceId = request.UserId,
                    UserId = request.UserId,
                    Success = false,
                    Type = "BiometricAuthentication",
                    Description = $"Biometric authentication failed: {verificationResult.Reason}",
                    Component = "BiometricController",
                    RiskLevel = "High"
                });

                return Unauthorized(new
                {
                    authenticated = false,
                    confidence = verificationResult.Confidence,
                    message = verificationResult.Reason
                });
            }

            var authToken = GenerateAuthToken(request.UserId, verificationResult.SovereignId!, verificationResult.KoreId!);
            var tokenExpiry = DateTime.UtcNow.AddHours(8);

            await _auditLogService.LogActivityAsync(new ActivityLogEntry
            {
                Action = "BIOMETRIC_AUTHENTICATION_SUCCESS",
                ResourceId = verificationResult.SovereignId!,
                UserId = request.UserId,
                Success = true,
                Type = "BiometricAuthentication",
                Description = $"Biometric authentication successful for action: {request.RequestedAction}",
                Component = "BiometricController",
                ComplianceLevel = "FIPS140-3",
                IsImmutable = true,
                RequiresBlockchainAnchor = true,
                AuditCategory = "BiometricAuthentication",
                RiskLevel = "Low",
                Metadata = JsonSerializer.SerializeToElement(new
                {
                    sovereignId = verificationResult.SovereignId,
                    koreId = verificationResult.KoreId,
                    confidence = verificationResult.Confidence,
                    requestedAction = request.RequestedAction,
                    tokenExpiry
                })
            });

            return Ok(new
            {
                authenticated = true,
                confidence = verificationResult.Confidence,
                sovereignId = verificationResult.SovereignId,
                koreId = verificationResult.KoreId,
                authToken,
                tokenExpiry,
                message = "Biometric authentication successful"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error during biometric authentication for user: {UserId}", request.UserId);
            return StatusCode(500, new { error = "Internal server error during biometric authentication" });
        }
    }

    /// <summary>
    /// Get Biometric Record.
    /// </summary>
    /// <param name="sovereignId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("record/{sovereignId}")]
    [ProducesResponseType(typeof(BiometricEnrollmentRecord), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetBiometricRecord(string sovereignId)
    {
        try
        {
            var record = await _biometricService.GetBiometricRecordAsync(sovereignId);

            if (record == null)
            {
                return NotFound(new { error = "Biometric enrollment record not found" });
            }

            return Ok(new
            {
                sovereignId = record.SovereignId,
                koreId = record.KoreId,
                userId = record.UserId,
                biometricType = record.BiometricType,
                enrollmentTimestamp = record.EnrollmentTimestamp,
                status = record.Status,
                publicKey = record.PublicKey,
                metadata = record.Metadata
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving biometric record: {SovereignId}", sovereignId);
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Get User Biometric Records.
    /// </summary>
    /// <param name="userId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("user/{userId}")]
    [ProducesResponseType(typeof(List<BiometricEnrollmentRecord>), 200)]
    public async Task<IActionResult> GetUserBiometricRecords(string userId)
    {
        try
        {
            var records = await _biometricService.GetUserBiometricRecordsAsync(userId);

            return Ok(new
            {
                userId,
                count = records.Count,
                enrollments = records.Select(r => new
                {
                    sovereignId = r.SovereignId,
                    koreId = r.KoreId,
                    biometricType = r.BiometricType,
                    enrollmentTimestamp = r.EnrollmentTimestamp,
                    status = r.Status,
                    revocationTimestamp = r.RevocationTimestamp,
                    revocationReason = r.RevocationReason
                })
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving biometric records for user: {UserId}", userId);
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Revoke Biometric.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("revoke")]
    [ProducesResponseType(200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> RevokeBiometric([FromBody] RevokeBiometricRequest request)
    {
        try
        {
            if (string.IsNullOrEmpty(request.SovereignId))
            {
                return BadRequest(new { error = "SovereignId is required" });
            }

            if (string.IsNullOrEmpty(request.Reason))
            {
                return BadRequest(new { error = "Reason is required" });
            }

            var result = await _biometricService.RevokeBiometricEnrollmentAsync(request.SovereignId, request.Reason);

            if (!result.Success)
            {
                return BadRequest(new { error = result.Message });
            }

            return Ok(new
            {
                success = true,
                message = result.Message,
                revokedAt = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error revoking biometric: {SovereignId}", request.SovereignId);
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Generate Biometric Kore Id.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("generate-koreid")]
    [ProducesResponseType(200)]
    public async Task<IActionResult> GenerateBiometricKoreId([FromBody] GenerateBiometricKoreIdRequest request)
    {
        try
        {
            var koreId = await _koreIdService.GenerateKoreIDAsync(request.Currency ?? "USD");

            var isValid = await _koreIdService.IsValidKoreIDFormatAsync(koreId);

            return Ok(new
            {
                koreId,
                isValid,
                currency = request.Currency ?? "USD",
                entityType = "BiometricIdentity",
                format = "DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX",
                generatedAt = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating biometric KoreID");
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    private string GenerateAuthToken(string userId, string sovereignId, string koreId)
    {
        var tokenData = $"{userId}:{sovereignId}:{koreId}:{DateTime.UtcNow.Ticks}";
        var tokenBytes = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(tokenData));
        return Convert.ToBase64String(tokenBytes);
    }
}

public class RevokeBiometricRequest
{
    public required string SovereignId { get; set; }
    public required string Reason { get; set; }
}

public class GenerateBiometricKoreIdRequest
{
    public string? Currency { get; set; }
}
