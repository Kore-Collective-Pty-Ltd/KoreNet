using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace Watchdog.Module.Controllers;

[ApiController]
[Route("api/v1/monitoring")]
[Authorize]
public class MonitoringController : ControllerBase
{
    private readonly IMonitoringService _monitoring;
    private readonly ILogger<MonitoringController> _logger;

    public MonitoringController(IMonitoringService monitoring, ILogger<MonitoringController> logger)
    {
        _monitoring = monitoring;
        _logger = logger;
    }

    /// <summary>
    /// Get Full System Health Report.
    /// </summary>
    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> GetSystemHealth()
    {
        try
        {
            var report = await _monitoring.GetSystemHealthAsync();
            return Ok(report);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get system health report");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Get All Services Status.
    /// </summary>
    [HttpGet("services")]
    public async Task<IActionResult> GetAllServicesStatus()
    {
        try
        {
            var statuses = await _monitoring.GetAllServicesStatusAsync();
            return Ok(statuses);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get all services status");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Get Current Metrics Snapshot.
    /// </summary>
    [HttpGet("metrics/snapshot")]
    public async Task<IActionResult> GetMetricsSnapshot()
    {
        try
        {
            var snapshot = await _monitoring.GetMetricsSnapshotAsync();
            return Ok(snapshot);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get metrics snapshot");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Trigger Health Check for a Specific Service.
    /// </summary>
    [HttpPost("services/{serviceId}/healthcheck")]
    public async Task<IActionResult> TriggerHealthCheck(string serviceId)
    {
        if (string.IsNullOrEmpty(serviceId))
            return BadRequest(new { error = "serviceId is required" });

        try
        {
            await _monitoring.TriggerHealthCheckAsync(serviceId);
            return Ok(new { triggered = true, serviceId, triggeredAt = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to trigger health check for {ServiceId}", serviceId);
            return StatusCode(500, new { error = ex.Message });
        }
    }
}
