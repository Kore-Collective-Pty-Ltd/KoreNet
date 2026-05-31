using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Watchdog.Module.Services;

namespace Watchdog.Module.Controllers;

[ApiController]
[Route("api/v1/watchdog")]
[Authorize]
public class WatchdogApiController : ControllerBase
{
    private readonly IWatchdogService _watchdog;
    private readonly ILogger<WatchdogApiController> _logger;

    public WatchdogApiController(IWatchdogService watchdog, ILogger<WatchdogApiController> logger)
    {
        _watchdog = watchdog;
        _logger = logger;
    }

    /// <summary>
    /// Get Watchdog Status.
    /// </summary>
    [HttpGet("status")]
    [AllowAnonymous]
    public async Task<IActionResult> GetStatus()
    {
        try
        {
            var status = await _watchdog.GetWatchdogStatusAsync();
            return Ok(status);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get watchdog status");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Get All Monitored Services.
    /// </summary>
    [HttpGet("services")]
    public async Task<IActionResult> GetMonitoredServices()
    {
        try
        {
            var services = await _watchdog.GetMonitoredServicesAsync();
            return Ok(services);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get monitored services");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Register Service for Monitoring.
    /// </summary>
    [HttpPost("services/register")]
    public async Task<IActionResult> RegisterService([FromBody] ServiceRegistration registration)
    {
        if (string.IsNullOrEmpty(registration.ServiceId))
            return BadRequest(new { error = "ServiceId is required" });
        if (string.IsNullOrEmpty(registration.Name))
            return BadRequest(new { error = "Name is required" });
        if (string.IsNullOrEmpty(registration.Endpoint))
            return BadRequest(new { error = "Endpoint is required" });

        try
        {
            var success = await _watchdog.RegisterServiceAsync(registration);
            if (!success)
                return StatusCode(500, new { error = $"Failed to register service {registration.ServiceId}" });
            return Ok(new { registered = true, serviceId = registration.ServiceId });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to register service {ServiceId}", registration.ServiceId);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Deregister Service from Monitoring.
    /// </summary>
    [HttpDelete("services/{serviceId}")]
    public async Task<IActionResult> DeregisterService(string serviceId)
    {
        if (string.IsNullOrEmpty(serviceId))
            return BadRequest(new { error = "serviceId is required" });

        try
        {
            var success = await _watchdog.DeregisterServiceAsync(serviceId);
            if (!success)
                return StatusCode(500, new { error = $"Failed to deregister service {serviceId}" });
            return Ok(new { deregistered = true, serviceId });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to deregister service {ServiceId}", serviceId);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Check Health of a Specific Service.
    /// </summary>
    [HttpGet("services/{serviceId}/health")]
    public async Task<IActionResult> CheckServiceHealth(string serviceId)
    {
        if (string.IsNullOrEmpty(serviceId))
            return BadRequest(new { error = "serviceId is required" });

        try
        {
            var health = await _watchdog.CheckServiceHealthAsync(serviceId);
            return Ok(health);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to check health for service {ServiceId}", serviceId);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Check Health of All Monitored Services.
    /// </summary>
    [HttpGet("services/health")]
    public async Task<IActionResult> CheckAllServicesHealth()
    {
        try
        {
            var health = await _watchdog.CheckAllServicesHealthAsync();
            return Ok(health);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to check all services health");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Configure Health Check for a Service.
    /// </summary>
    [HttpPut("services/{serviceId}/config")]
    public async Task<IActionResult> ConfigureHealthCheck(string serviceId, [FromBody] HealthCheckConfig config)
    {
        if (string.IsNullOrEmpty(serviceId))
            return BadRequest(new { error = "serviceId is required" });

        try
        {
            var success = await _watchdog.ConfigureHealthCheckAsync(serviceId, config);
            if (!success)
                return StatusCode(500, new { error = $"Failed to configure health check for {serviceId}" });
            return Ok(new { configured = true, serviceId });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to configure health check for {ServiceId}", serviceId);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Get All Active Alerts.
    /// </summary>
    [HttpGet("alerts/active")]
    public async Task<IActionResult> GetActiveAlerts()
    {
        try
        {
            var alerts = await _watchdog.GetActiveAlertsAsync();
            return Ok(alerts);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get active alerts");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Acknowledge an Alert.
    /// </summary>
    [HttpPost("alerts/{alertId}/acknowledge")]
    public async Task<IActionResult> AcknowledgeAlert(string alertId, [FromBody] AcknowledgeAlertRequest request)
    {
        if (string.IsNullOrEmpty(alertId))
            return BadRequest(new { error = "alertId is required" });
        if (string.IsNullOrEmpty(request.AcknowledgedBy))
            return BadRequest(new { error = "acknowledgedBy is required" });

        try
        {
            var success = await _watchdog.AcknowledgeAlertAsync(alertId, request.AcknowledgedBy);
            if (!success)
                return StatusCode(500, new { error = $"Failed to acknowledge alert {alertId}" });
            return Ok(new { acknowledged = true, alertId, acknowledgedBy = request.AcknowledgedBy, acknowledgedAt = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to acknowledge alert {AlertId}", alertId);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Resolve an Alert.
    /// </summary>
    [HttpPost("alerts/{alertId}/resolve")]
    public async Task<IActionResult> ResolveAlert(string alertId, [FromBody] ResolveAlertRequest request)
    {
        if (string.IsNullOrEmpty(alertId))
            return BadRequest(new { error = "alertId is required" });
        if (string.IsNullOrEmpty(request.Resolution))
            return BadRequest(new { error = "resolution is required" });

        try
        {
            var success = await _watchdog.ResolveAlertAsync(alertId, request.Resolution);
            if (!success)
                return StatusCode(500, new { error = $"Failed to resolve alert {alertId}" });
            return Ok(new { resolved = true, alertId, resolution = request.Resolution, resolvedAt = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to resolve alert {AlertId}", alertId);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Get Incident History.
    /// </summary>
    [HttpGet("incidents")]
    public async Task<IActionResult> GetIncidentHistory([FromQuery] DateTime? from, [FromQuery] DateTime? to)
    {
        var fromDate = from ?? DateTime.UtcNow.AddDays(-7);
        var toDate = to ?? DateTime.UtcNow;

        try
        {
            var incidents = await _watchdog.GetIncidentHistoryAsync(fromDate, toDate);
            return Ok(incidents);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get incident history");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Get Watchdog Metrics for a Time Range.
    /// </summary>
    [HttpGet("metrics")]
    public async Task<IActionResult> GetMetrics([FromQuery] DateTime? from, [FromQuery] DateTime? to)
    {
        var fromDate = from ?? DateTime.UtcNow.AddDays(-1);
        var toDate = to ?? DateTime.UtcNow;

        try
        {
            var metrics = await _watchdog.GetWatchdogMetricsAsync(fromDate, toDate);
            return Ok(metrics);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get watchdog metrics");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Trigger Manual Health Check for a Service.
    /// </summary>
    [HttpPost("services/{serviceId}/healthcheck")]
    public async Task<IActionResult> TriggerManualHealthCheck(string serviceId)
    {
        if (string.IsNullOrEmpty(serviceId))
            return BadRequest(new { error = "serviceId is required" });

        try
        {
            var success = await _watchdog.TriggerManualHealthCheckAsync(serviceId);
            if (!success)
                return StatusCode(500, new { error = $"Health check trigger failed for {serviceId}" });
            return Ok(new { triggered = true, serviceId, triggeredAt = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to trigger manual health check for {ServiceId}", serviceId);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Get Available Recovery Actions for a Service.
    /// </summary>
    [HttpGet("services/{serviceId}/recovery-actions")]
    public async Task<IActionResult> GetRecoveryActions(string serviceId)
    {
        if (string.IsNullOrEmpty(serviceId))
            return BadRequest(new { error = "serviceId is required" });

        try
        {
            var actions = await _watchdog.GetRecoveryActionsAsync(serviceId);
            return Ok(actions);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get recovery actions for {ServiceId}", serviceId);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Execute a Recovery Action on a Service.
    /// </summary>
    [HttpPost("services/{serviceId}/recovery-actions/{actionId}/execute")]
    public async Task<IActionResult> ExecuteRecoveryAction(string serviceId, string actionId)
    {
        if (string.IsNullOrEmpty(serviceId))
            return BadRequest(new { error = "serviceId is required" });
        if (string.IsNullOrEmpty(actionId))
            return BadRequest(new { error = "actionId is required" });

        try
        {
            var success = await _watchdog.ExecuteRecoveryActionAsync(serviceId, actionId);
            if (!success)
                return StatusCode(500, new { error = $"Recovery action {actionId} failed for service {serviceId}" });
            return Ok(new { executed = true, serviceId, actionId, executedAt = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to execute recovery action {ActionId} for {ServiceId}", actionId, serviceId);
            return StatusCode(500, new { error = ex.Message });
        }
    }
}

public class AcknowledgeAlertRequest
{
    public string AcknowledgedBy { get; set; } = string.Empty;
}

public class ResolveAlertRequest
{
    public string Resolution { get; set; } = string.Empty;
}
