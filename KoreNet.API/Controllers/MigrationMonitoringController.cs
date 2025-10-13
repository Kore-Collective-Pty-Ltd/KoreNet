using System;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/migration/monitoring")]
    public class MigrationMonitoringController : ControllerBase
    {
        private readonly IMigrationMonitoringService _monitoringService;
        private readonly ILogger<MigrationMonitoringController> _logger;

        public MigrationMonitoringController(
            IMigrationMonitoringService monitoringService,
            ILogger<MigrationMonitoringController> logger)
        {
            _monitoringService = monitoringService;
            _logger = logger;
        }

        [HttpGet("health/{migrationId}")]
        public async Task<IActionResult> PerformHealthCheck(string migrationId, CancellationToken ct)
        {
            try
            {
                var result = await _monitoringService.PerformHealthCheckAsync(migrationId, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Health check failed");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpGet("metrics/{migrationId}")]
        public async Task<IActionResult> GetMonitoringMetrics(string migrationId, CancellationToken ct)
        {
            try
            {
                var metrics = await _monitoringService.GetMonitoringMetricsAsync(migrationId, ct);
                return Ok(metrics);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get monitoring metrics");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("alert")]
        public async Task<IActionResult> CreateAlert([FromBody] CreateAlertRequest request, CancellationToken ct)
        {
            try
            {
                await _monitoringService.CreateAlertAsync(
                    request.MigrationId,
                    request.AlertType,
                    request.Message,
                    request.Severity,
                    ct);
                return Ok(new { success = true });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create alert");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpGet("alerts")]
        public async Task<IActionResult> GetActiveAlerts(CancellationToken ct)
        {
            try
            {
                var alerts = await _monitoringService.GetActiveAlertsAsync(ct);
                return Ok(alerts);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get active alerts");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("alerts/{alertId}/acknowledge")]
        public async Task<IActionResult> AcknowledgeAlert(string alertId, CancellationToken ct)
        {
            try
            {
                var success = await _monitoringService.AcknowledgeAlertAsync(alertId, ct);
                return Ok(new { success });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to acknowledge alert");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        public record CreateAlertRequest(string MigrationId, string AlertType, string Message, AlertSeverity Severity);
    }
}
