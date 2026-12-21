using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class SecurityMonitoringController : ControllerBase
{
    private readonly IEnhancedKeyVaultMonitoringService _monitoringService;
    private readonly IAutomatedSecretRotationService _rotationService;
    private readonly IAuditLogService _auditService;
    private readonly ILogger<SecurityMonitoringController> _logger;

    public SecurityMonitoringController(
        IEnhancedKeyVaultMonitoringService monitoringService,
        IAutomatedSecretRotationService rotationService,
        IAuditLogService auditService,
        ILogger<SecurityMonitoringController> logger)
    {
        _monitoringService = monitoringService;
        _rotationService = rotationService;
        _auditService = auditService;
        _logger = logger;
    }

    /// <summary>
    /// Get Key Vault Access Logs.
    /// </summary>
    /// <param name="null">The null parameter.</param>
    /// <param name="null">The null parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("keyvault/access-logs")]
    public async Task<ActionResult<List<KeyVaultAccessLog>>> GetKeyVaultAccessLogs(
        [FromQuery] DateTime? fromDate = null,
        [FromQuery] DateTime? toDate = null)
    {
        try
        {
            var from = fromDate ?? DateTime.UtcNow.AddDays(-7);
            var to = toDate ?? DateTime.UtcNow;
            
            var logs = await _monitoringService.GetAccessLogsAsync(from, to);
            
            await _auditService.LogSystemEventAsync(
                "SecurityMonitoring", 
                "AccessLogsRetrieved", 
                $"Retrieved {logs.Count} Key Vault access logs", 
                true);
            
            return Ok(logs);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to retrieve Key Vault access logs");
            return StatusCode(500, "Failed to retrieve access logs");
        }
    }

    /// <summary>
    /// Get Key Vault Health.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("keyvault/health")]
    public async Task<ActionResult<KeyVaultHealthStatus>> GetKeyVaultHealth()
    {
        try
        {
            var healthStatus = await _monitoringService.GetVaultHealthStatusAsync();
            
            await _auditService.LogSystemEventAsync(
                "SecurityMonitoring", 
                "HealthCheckPerformed", 
                $"Key Vault health check: {(healthStatus.IsHealthy ? "Healthy" : "Unhealthy")}", 
                healthStatus.IsHealthy);
            
            return Ok(healthStatus);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to perform Key Vault health check");
            return StatusCode(500, "Failed to perform health check");
        }
    }

    /// <summary>
    /// Get Secret Rotation Status.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("secrets/rotation-status")]
    public async Task<ActionResult<List<SecretRotationStatus>>> GetSecretRotationStatus()
    {
        try
        {
            var rotationStatuses = await _monitoringService.GetSecretRotationStatusAsync();
            
            await _auditService.LogSystemEventAsync(
                "SecurityMonitoring", 
                "RotationStatusRetrieved", 
                $"Retrieved rotation status for {rotationStatuses.Count} secrets", 
                true);
            
            return Ok(rotationStatuses);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to retrieve secret rotation status");
            return StatusCode(500, "Failed to retrieve rotation status");
        }
    }

    /// <summary>
    /// Trigger Secret Rotation.
    /// </summary>
    /// <param name="secretName">The name value.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("secrets/{secretName}/rotate")]
    public async Task<ActionResult> TriggerSecretRotation(string secretName)
    {
        try
        {
            await _monitoringService.TriggerSecretRotationAsync(secretName);
            
            await _auditService.LogSystemEventAsync(
                "SecurityMonitoring", 
                "SecretRotationTriggered", 
                $"Manually triggered rotation for secret: {secretName}", 
                true);
            
            return Ok(new { message = $"Secret rotation triggered for {secretName}" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to trigger secret rotation for {SecretName}", secretName);
            
            await _auditService.LogSystemEventAsync(
                "SecurityMonitoring", 
                "SecretRotationFailed", 
                $"Failed to trigger rotation for secret: {secretName}", 
                false);
            
            return StatusCode(500, "Failed to trigger secret rotation");
        }
    }

    /// <summary>
    /// Rotate Api Key.
    /// </summary>
    /// <param name="keyId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("api-keys/{keyId}/rotate")]
    public async Task<ActionResult> RotateApiKey(string keyId)
    {
        try
        {
            await _rotationService.RotateApiKeyAsync(keyId);
            
            await _auditService.LogApiKeyOperationAsync("Rotate", keyId, User.Identity?.Name ?? "system", true);
            
            return Ok(new { message = $"API key {keyId} rotated successfully" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to rotate API key {KeyId}", keyId);
            
            await _auditService.LogApiKeyOperationAsync("Rotate", keyId, User.Identity?.Name ?? "system", false);
            
            return StatusCode(500, "Failed to rotate API key");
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
    [HttpPost("lick-keys/{keyId}/rotate")]
    public async Task<ActionResult> RotateLICKKey(string keyId)
    {
        try
        {
            await _rotationService.RotateLICKKeyAsync(keyId);
            
            await _auditService.LogLICKKeyOperationAsync("Rotate", keyId, User.Identity?.Name ?? "system", true);
            
            return Ok(new { message = $"LICK key {keyId} rotated successfully" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to rotate LICK key {KeyId}", keyId);
            
            await _auditService.LogLICKKeyOperationAsync("Rotate", keyId, User.Identity?.Name ?? "system", false);
            
            return StatusCode(500, "Failed to rotate LICK key");
        }
    }

    /// <summary>
    /// Perform Audit Integrity Check.
    /// </summary>
    /// <param name="null">The null parameter.</param>
    /// <param name="null">The null parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("audit/integrity-check")]
    public async Task<ActionResult> PerformAuditIntegrityCheck(
        [FromQuery] DateTime? fromDate = null,
        [FromQuery] DateTime? toDate = null)
    {
        try
        {
            var from = fromDate ?? DateTime.UtcNow.AddDays(-1);
            var to = toDate ?? DateTime.UtcNow;
            
            var auditEntries = await _auditService.GetAuditTrailAsync(from, to);
            var computedHash = await _auditService.ComputeBlockchainAnchorHashAsync(auditEntries);
            
            await _auditService.AnchorToBlockchainAsync(computedHash);
            
            await _auditService.LogSystemEventAsync(
                "SecurityMonitoring", 
                "AuditIntegrityCheck", 
                $"Performed audit integrity check for {auditEntries.Count} entries", 
                true);
            
            return Ok(new { 
                message = "Audit integrity check completed",
                entriesChecked = auditEntries.Count,
                blockchainHash = Convert.ToHexString(computedHash)
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to perform audit integrity check");
            
            await _auditService.LogSystemEventAsync(
                "SecurityMonitoring", 
                "AuditIntegrityCheckFailed", 
                "Failed to perform audit integrity check", 
                false);
            
            return StatusCode(500, "Failed to perform audit integrity check");
        }
    }

    /// <summary>
    /// Get Compliance Status.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("compliance/status")]
    public async Task<ActionResult> GetComplianceStatus()
    {
        try
        {
            var healthStatus = await _monitoringService.GetVaultHealthStatusAsync();
            var rotationStatuses = await _monitoringService.GetSecretRotationStatusAsync();
            var overdueSecrets = rotationStatuses.Where(s => s.IsOverdue).ToList();
            
            var complianceStatus = new
            {
                KeyVaultHealthy = healthStatus.IsHealthy,
                SecretsOverdue = overdueSecrets.Count,
                TotalSecrets = rotationStatuses.Count,
                ComplianceScore = overdueSecrets.Count == 0 ? 100 : Math.Max(0, 100 - (overdueSecrets.Count * 10)),
                LastChecked = DateTime.UtcNow,
                Issues = healthStatus.Issues.Concat(overdueSecrets.Select(s => $"Secret {s.SecretName} is overdue for rotation")).ToList()
            };
            
            await _auditService.LogSystemEventAsync(
                "SecurityMonitoring", 
                "ComplianceStatusCheck", 
                $"Compliance status check: Score {complianceStatus.ComplianceScore}%", 
                complianceStatus.ComplianceScore >= 90);
            
            return Ok(complianceStatus);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to retrieve compliance status");
            return StatusCode(500, "Failed to retrieve compliance status");
        }
    }
}
