using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.Advanced.Observability;
using System;
using System.Threading;
using System.Threading.Tasks;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class ObservabilityController : ControllerBase
{
    private readonly IAdvancedObservabilityService _observability;
    private readonly IBusinessMetricsService _businessMetrics;

    public ObservabilityController(
        IAdvancedObservabilityService observability,
        IBusinessMetricsService businessMetrics)
    {
        _observability = observability;
        _businessMetrics = businessMetrics;
    }

    // ════════ Advanced Observability ════════

    /// <summary>Trace a distributed request by ID.</summary>
    [HttpGet("trace/{requestId}")]
    public async Task<IActionResult> TraceRequest(string requestId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(requestId))
            return BadRequest(new { error = "requestId is required" });
        try
        {
            var result = await _observability.TraceRequestAsync(requestId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Get application performance metrics.</summary>
    [HttpGet("performance/{applicationId}")]
    public async Task<IActionResult> GetApplicationPerformance(string applicationId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(applicationId))
            return BadRequest(new { error = "applicationId is required" });
        try
        {
            var result = await _observability.GetApplicationPerformanceAsync(applicationId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Map all service dependencies.</summary>
    [HttpGet("dependencies")]
    public async Task<IActionResult> MapServiceDependencies(CancellationToken ct)
    {
        try
        {
            var result = await _observability.MapServiceDependenciesAsync(ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Analyze logs with a query.</summary>
    [HttpPost("logs/analyze")]
    public async Task<IActionResult> AnalyzeLogs([FromBody] LogQuery query, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(query?.Query))
            return BadRequest(new { error = "Query is required" });
        if (query.StartTime == default)
            return BadRequest(new { error = "StartTime is required" });
        if (query.EndTime == default)
            return BadRequest(new { error = "EndTime is required" });
        try
        {
            var result = await _observability.AnalyzeLogsAsync(query, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Get real-time metrics for a metric name.</summary>
    [HttpGet("metrics/realtime/{metricName}")]
    public async Task<IActionResult> GetRealTimeMetrics(string metricName, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(metricName))
            return BadRequest(new { error = "metricName is required" });
        try
        {
            var result = await _observability.GetRealTimeMetricsAsync(metricName, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ════════ Business Metrics ════════

    /// <summary>Get business metrics for a category over a period.</summary>
    [HttpGet("business/{metricCategory}")]
    public async Task<IActionResult> GetBusinessMetrics(
        string metricCategory,
        [FromQuery] int periodHours = 24,
        CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(metricCategory))
            return BadRequest(new { error = "metricCategory is required" });
        if (periodHours <= 0)
            return BadRequest(new { error = "periodHours must be positive" });
        try
        {
            var result = await _businessMetrics.GetBusinessMetricsAsync(metricCategory, TimeSpan.FromHours(periodHours), ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Track a business event.</summary>
    [HttpPost("business/event")]
    public async Task<IActionResult> TrackBusinessEvent([FromBody] BusinessEvent businessEvent, CancellationToken ct)
    {
        if (businessEvent == null)
            return BadRequest(new { error = "BusinessEvent is required" });
        try
        {
            await _businessMetrics.TrackBusinessEventAsync(businessEvent, ct);
            return Ok(new { message = "Business event tracked" });
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Analyze conversion funnel by funnel ID.</summary>
    [HttpGet("business/funnel/{funnelId}")]
    public async Task<IActionResult> AnalyzeConversionFunnel(string funnelId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(funnelId))
            return BadRequest(new { error = "funnelId is required" });
        try
        {
            var result = await _businessMetrics.AnalyzeConversionFunnelAsync(funnelId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Get customer journey insights for a customer.</summary>
    [HttpGet("business/customer/{customerId}/journey")]
    public async Task<IActionResult> GetCustomerJourneyInsights(string customerId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(customerId))
            return BadRequest(new { error = "customerId is required" });
        try
        {
            var result = await _businessMetrics.GetCustomerJourneyInsightsAsync(customerId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }
}
