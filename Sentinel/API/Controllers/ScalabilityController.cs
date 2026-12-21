using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.Advanced.Scalability;
using System;
using System.Threading;
using System.Threading.Tasks;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class ScalabilityController : ControllerBase
{
    private readonly IMultiRegionService _multiRegion;
    private readonly IEdgeComputingService _edge;
    private readonly IAutoScalingService _autoScaling;

    public ScalabilityController(
        IMultiRegionService multiRegion,
        IEdgeComputingService edge,
        IAutoScalingService autoScaling)
    {
        _multiRegion = multiRegion;
        _edge = edge;
        _autoScaling = autoScaling;
    }

    // ════════ Multi-Region ════════

    /// <summary>Deploy application to a region.</summary>
    [HttpPost("region/{regionId}/deploy")]
    public async Task<IActionResult> DeployToRegion(string regionId, [FromBody] DeploymentConfig config, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(regionId))
            return BadRequest(new { error = "regionId is required" });
        if (string.IsNullOrEmpty(config?.ApplicationId))
            return BadRequest(new { error = "ApplicationId is required" });
        try
        {
            var result = await _multiRegion.DeployToRegionAsync(regionId, config, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Perform failover from one region to another.</summary>
    [HttpPost("region/failover")]
    public async Task<IActionResult> PerformFailover([FromBody] FailoverRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.FromRegion))
            return BadRequest(new { error = "FromRegion is required" });
        if (string.IsNullOrEmpty(request.ToRegion))
            return BadRequest(new { error = "ToRegion is required" });
        try
        {
            var result = await _multiRegion.PerformFailoverAsync(request.FromRegion, request.ToRegion, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Check health of a region.</summary>
    [HttpGet("region/{regionId}/health")]
    public async Task<IActionResult> CheckRegionHealth(string regionId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(regionId))
            return BadRequest(new { error = "regionId is required" });
        try
        {
            var result = await _multiRegion.CheckRegionHealthAsync(regionId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Get metrics for all regions.</summary>
    [HttpGet("region/metrics")]
    public async Task<IActionResult> GetAllRegionMetrics(CancellationToken ct)
    {
        try
        {
            var result = await _multiRegion.GetAllRegionMetricsAsync(ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Get data replication status across regions.</summary>
    [HttpGet("region/replication")]
    public async Task<IActionResult> GetReplicationStatus(CancellationToken ct)
    {
        try
        {
            var result = await _multiRegion.GetReplicationStatusAsync(ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ════════ Edge Computing ════════

    /// <summary>Deploy a workload to an edge node.</summary>
    [HttpPost("edge/{edgeNodeId}/deploy")]
    public async Task<IActionResult> DeployToEdge(string edgeNodeId, [FromBody] EdgeWorkload workload, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(edgeNodeId))
            return BadRequest(new { error = "edgeNodeId is required" });
        if (workload == null)
            return BadRequest(new { error = "EdgeWorkload is required" });
        try
        {
            var result = await _edge.DeployToEdgeAsync(edgeNodeId, workload, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Process data at an edge node.</summary>
    [HttpPost("edge/{edgeNodeId}/process")]
    public async Task<IActionResult> ProcessAtEdge(string edgeNodeId, [FromBody] byte[] data, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(edgeNodeId))
            return BadRequest(new { error = "edgeNodeId is required" });
        if (data == null || data.Length == 0)
            return BadRequest(new { error = "data payload is required" });
        try
        {
            var result = await _edge.ProcessAtEdgeAsync(edgeNodeId, data, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Get all edge nodes.</summary>
    [HttpGet("edge/nodes")]
    public async Task<IActionResult> GetEdgeNodes(CancellationToken ct)
    {
        try
        {
            var result = await _edge.GetEdgeNodesAsync(ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Sync edge node data to cloud.</summary>
    [HttpPost("edge/{edgeNodeId}/sync")]
    public async Task<IActionResult> SyncEdgeToCloud(string edgeNodeId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(edgeNodeId))
            return BadRequest(new { error = "edgeNodeId is required" });
        try
        {
            var result = await _edge.SyncEdgeToCloudAsync(edgeNodeId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ════════ Auto Scaling ════════

    /// <summary>Evaluate scaling need for a resource.</summary>
    [HttpGet("scaling/{resourceId}/evaluate")]
    public async Task<IActionResult> EvaluateScalingNeed(string resourceId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(resourceId))
            return BadRequest(new { error = "resourceId is required" });
        try
        {
            var result = await _autoScaling.EvaluateScalingNeedAsync(resourceId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Scale a resource up or down.</summary>
    [HttpPost("scaling/{resourceId}/execute")]
    public async Task<IActionResult> ScaleResource(string resourceId, [FromBody] ScalingAction action, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(resourceId))
            return BadRequest(new { error = "resourceId is required" });
        if (action == null)
            return BadRequest(new { error = "ScalingAction is required" });
        try
        {
            var result = await _autoScaling.ScaleResourceAsync(resourceId, action, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Predict scaling needs for a resource over a forecast period.</summary>
    [HttpGet("scaling/{resourceId}/predict")]
    public async Task<IActionResult> PredictScalingNeeds(string resourceId, [FromQuery] int forecastHours = 24, CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(resourceId))
            return BadRequest(new { error = "resourceId is required" });
        if (forecastHours <= 0)
            return BadRequest(new { error = "forecastHours must be positive" });
        try
        {
            var result = await _autoScaling.PredictScalingNeedsAsync(resourceId, TimeSpan.FromHours(forecastHours), ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Register a scaling policy for a resource.</summary>
    [HttpPost("scaling/{resourceId}/policy")]
    public async Task<IActionResult> RegisterScalingPolicy(string resourceId, [FromBody] ScalingPolicy policy, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(resourceId))
            return BadRequest(new { error = "resourceId is required" });
        if (policy == null)
            return BadRequest(new { error = "ScalingPolicy is required" });
        try
        {
            await _autoScaling.RegisterScalingPolicyAsync(resourceId, policy, ct);
            return Ok(new { message = "Scaling policy registered", resourceId });
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }
}

public class FailoverRequest { public string FromRegion { get; set; } = string.Empty; public string ToRegion { get; set; } = string.Empty; }
