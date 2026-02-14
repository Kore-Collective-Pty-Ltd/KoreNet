using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/monitoring")]
    public class MonitoringController : ControllerBase
    {
        private readonly ISreMonitoringService _monitoringService;
        private readonly ILogger<MonitoringController> _logger;

        public MonitoringController(ISreMonitoringService monitoringService, ILogger<MonitoringController> logger)
        {
            _monitoringService = monitoringService;
            _logger = logger;
        }

        [HttpPost("slo")]
        public async Task<IActionResult> CreateSlo([FromBody] SloDefinitionRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var slo = await _monitoringService.CreateSloAsync(
                request.TenantId, request.ServiceName, request.MetricName,
                request.TargetValue, request.TargetUnit, request.WindowDays,
                JsonSerializer.Serialize(request.AlertConfig ?? new { })
            );

            return Ok(new SloDefinitionResponse
            {
                Success = true,
                SloId = slo.SloId,
                Message = $"SLO created: {request.MetricName} for {request.ServiceName}"
            });
        }

        [HttpGet("slo/{sloId}")]
        public async Task<IActionResult> GetSlo(string sloId)
        {
            var slo = await _monitoringService.GetSloAsync(sloId);
            if (slo == null) return NotFound(new { message = $"SLO {sloId} not found" });

            return Ok(new SloSummaryDto
            {
                SloId = slo.SloId,
                ServiceName = slo.ServiceName,
                MetricName = slo.MetricName,
                TargetValue = slo.TargetValue,
                CurrentValue = slo.CurrentValue,
                Status = slo.Status,
                ErrorBudget = slo.ErrorBudget
            });
        }

        [HttpGet("slo/tenant/{tenantId}")]
        public async Task<IActionResult> ListSlos(string tenantId)
        {
            var slos = await _monitoringService.ListSlosAsync(tenantId);
            return Ok(new
            {
                slos = slos.Select(s => new SloSummaryDto
                {
                    SloId = s.SloId,
                    ServiceName = s.ServiceName,
                    MetricName = s.MetricName,
                    TargetValue = s.TargetValue,
                    CurrentValue = s.CurrentValue,
                    Status = s.Status,
                    ErrorBudget = s.ErrorBudget
                }).ToArray(),
                totalCount = slos.Length
            });
        }

        [HttpPut("slo/{sloId}/value")]
        public async Task<IActionResult> UpdateSloValue(string sloId, [FromBody] decimal currentValue)
        {
            var slo = await _monitoringService.UpdateSloValueAsync(sloId, currentValue);
            return Ok(new { success = true, sloId = slo.SloId, currentValue = slo.CurrentValue, status = slo.Status });
        }

        [HttpPost("metrics")]
        public async Task<IActionResult> RecordMetric([FromBody] MetricRecordRequest request)
        {
            await _monitoringService.RecordMetricAsync(
                request.TenantId, request.ServiceName, request.MetricName,
                request.Value, JsonSerializer.Serialize(request.Labels ?? new { })
            );

            return Ok(new { success = true, message = "Metric recorded" });
        }

        [HttpGet("metrics/{tenantId}/{serviceName}")]
        public async Task<IActionResult> GetMetrics(string tenantId, string serviceName, [FromQuery] DateTime? from = null, [FromQuery] DateTime? to = null)
        {
            var metrics = await _monitoringService.GetMetricsAsync(
                tenantId, serviceName,
                from ?? DateTime.UtcNow.AddHours(-24),
                to ?? DateTime.UtcNow
            );

            return Ok(new { metrics, totalCount = metrics.Length });
        }

        [HttpGet("dashboard/{tenantId}")]
        public async Task<IActionResult> GetDashboard(string tenantId)
        {
            var data = await _monitoringService.GetDashboardDataAsync(tenantId);
            return Ok(new SreDashboardResponse
            {
                Slos = data.Slos.Select(s => new SloSummaryDto
                {
                    SloId = s.SloId,
                    ServiceName = s.ServiceName,
                    MetricName = s.MetricName,
                    TargetValue = s.TargetValue,
                    CurrentValue = s.CurrentValue,
                    Status = s.Status,
                    ErrorBudget = s.ErrorBudget
                }).ToArray(),
                RailHealth = data.RailHealth.Select(r => new RailHealthDto
                {
                    RailId = r.RailId,
                    RailName = r.RailName,
                    Status = r.Status,
                    Uptime = r.Uptime,
                    Latency = r.Latency,
                    ErrorRate = r.ErrorRate,
                    LastChecked = r.LastChecked
                }).ToArray(),
                LatencyMetrics = data.LatencyMetrics.Select(l => new LatencyMetricDto
                {
                    ServiceName = l.ServiceName,
                    P50 = l.P50,
                    P95 = l.P95,
                    P99 = l.P99,
                    RecordedAt = l.RecordedAt
                }).ToArray(),
                Anomalies = data.Anomalies.Select(a => new AnomalyDto
                {
                    ServiceName = a.ServiceName,
                    MetricName = a.MetricName,
                    Severity = a.Severity,
                    Description = a.Description,
                    DetectedAt = a.DetectedAt
                }).ToArray()
            });
        }
    }

    public class MetricRecordRequest
    {
        public string TenantId { get; set; } = string.Empty;
        public string ServiceName { get; set; } = string.Empty;
        public string MetricName { get; set; } = string.Empty;
        public decimal Value { get; set; }
        public object? Labels { get; set; }
    }
}
