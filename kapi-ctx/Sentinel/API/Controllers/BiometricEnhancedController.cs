using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.Biometric;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/v1/biometric/enhanced")]
public class BiometricEnhancedController : ControllerBase
{
    private readonly IMultiModalBiometricService _multiModalBiometric;
    private readonly ILogger<BiometricEnhancedController> _logger;

    public BiometricEnhancedController(
        IMultiModalBiometricService multiModalBiometric,
        ILogger<BiometricEnhancedController> logger)
    {
        _multiModalBiometric = multiModalBiometric;
        _logger = logger;
    }

    /// <summary>
    /// Enroll Facial.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("enroll/facial")]
    public async Task<IActionResult> EnrollFacial([FromBody] EnhancedBiometricEnrollmentRequest request)
    {
        try
        {
            var facialData = Convert.FromBase64String(request.BiometricData);
            var result = await _multiModalBiometric.EnrollFacialBiometricAsync(request.UserId, facialData);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error enrolling facial biometric");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Enroll Iris.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("enroll/iris")]
    public async Task<IActionResult> EnrollIris([FromBody] EnhancedBiometricEnrollmentRequest request)
    {
        try
        {
            var irisData = Convert.FromBase64String(request.BiometricData);
            var result = await _multiModalBiometric.EnrollIrisBiometricAsync(request.UserId, irisData);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error enrolling iris biometric");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Enroll Voice.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("enroll/voice")]
    public async Task<IActionResult> EnrollVoice([FromBody] EnhancedBiometricEnrollmentRequest request)
    {
        try
        {
            var voiceData = Convert.FromBase64String(request.BiometricData);
            var result = await _multiModalBiometric.EnrollVoiceBiometricAsync(request.UserId, voiceData);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error enrolling voice biometric");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Enroll Palm Vein.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("enroll/palm-vein")]
    public async Task<IActionResult> EnrollPalmVein([FromBody] EnhancedBiometricEnrollmentRequest request)
    {
        try
        {
            var palmVeinData = Convert.FromBase64String(request.BiometricData);
            var result = await _multiModalBiometric.EnrollPalmVeinBiometricAsync(request.UserId, palmVeinData);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error enrolling palm vein biometric");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Verify Multi Modal.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("verify/multi-modal")]
    public async Task<IActionResult> VerifyMultiModal([FromBody] MultiModalVerificationRequest request)
    {
        try
        {
            var biometricData = new MultiModalBiometricData
            {
                FacialData = !string.IsNullOrEmpty(request.FacialData) ? Convert.FromBase64String(request.FacialData) : null,
                IrisData = !string.IsNullOrEmpty(request.IrisData) ? Convert.FromBase64String(request.IrisData) : null,
                VoiceData = !string.IsNullOrEmpty(request.VoiceData) ? Convert.FromBase64String(request.VoiceData) : null
            };

            var result = await _multiModalBiometric.VerifyMultiModalAsync(request.UserId, biometricData);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error performing multi-modal verification");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Perform Liveness Detection.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("liveness-detection")]
    public async Task<IActionResult> PerformLivenessDetection([FromBody] LivenessDetectionRequest request)
    {
        try
        {
            var biometricData = Convert.FromBase64String(request.BiometricData);
            var result = await _multiModalBiometric.PerformLivenessDetectionAsync(biometricData, request.BiometricType);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error performing liveness detection");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Detect Deepfake.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("deepfake-detection")]
    public async Task<IActionResult> DetectDeepfake([FromBody] DeepfakeDetectionRequest request)
    {
        try
        {
            var facialData = Convert.FromBase64String(request.FacialData);
            var result = await _multiModalBiometric.DetectDeepfakeAsync(facialData);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error detecting deepfake");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Health.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")]
    public IActionResult Health()
    {
        return Ok(new { status = "healthy", service = "biometric-enhanced", timestamp = DateTime.UtcNow });
    }
}

public class EnhancedBiometricEnrollmentRequest
{
    public string UserId { get; set; } = string.Empty;
    public string BiometricData { get; set; } = string.Empty;
}

public class MultiModalVerificationRequest
{
    public string UserId { get; set; } = string.Empty;
    public string? FacialData { get; set; }
    public string? IrisData { get; set; }
    public string? VoiceData { get; set; }
}

public class LivenessDetectionRequest
{
    public string BiometricData { get; set; } = string.Empty;
    public BiometricType BiometricType { get; set; }
}

public class DeepfakeDetectionRequest
{
    public string FacialData { get; set; } = string.Empty;
}
