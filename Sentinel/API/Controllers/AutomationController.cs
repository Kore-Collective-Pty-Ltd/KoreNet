using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.Advanced.Automation;
using System;
using System.Threading;
using System.Threading.Tasks;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class AutomationController : ControllerBase
{
    private readonly ISelfHealingService _selfHealing;
    private readonly IAutoOptimizationService _optimization;
    private readonly IChaosEngineeringService _chaos;

    public AutomationController(
        ISelfHealingService selfHealing,
        IAutoOptimizationService optimization,
        IChaosEngineeringService chaos)
    {
        _selfHealing = selfHealing;
        _optimization = optimization;
        _chaos = chaos;
    }

    // ════════ Self-Healing ════════

    /// <summary>Detect and heal issues in a resource.</summary>
    [HttpPost("heal/{resourceId}")]
    public async Task<IActionResult> DetectAndHeal(string resourceId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(resourceId))
            return BadRequest(new { error = "resourceId is required" });
        try
        {
            var result = await _selfHealing.DetectAndHealAsync(resourceId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Perform health check on a resource.</summary>
    [HttpGet("health/{resourceId}")]
    public async Task<IActionResult> HealthCheck(string resourceId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(resourceId))
            return BadRequest(new { error = "resourceId is required" });
        try
        {
            var result = await _selfHealing.PerformHealthCheckAsync(resourceId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Register a healing strategy for an issue type.</summary>
    [HttpPost("healing-strategy")]
    public async Task<IActionResult> RegisterHealingStrategy([FromBody] RegisterStrategyRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.IssueType))
            return BadRequest(new { error = "IssueType is required" });
        if (request.Strategy == null)
            return BadRequest(new { error = "Strategy is required" });
        try
        {
            await _selfHealing.RegisterHealingStrategyAsync(request.IssueType, request.Strategy, ct);
            return Ok(new { message = "Strategy registered", issueType = request.IssueType });
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Get healing history for a resource.</summary>
    [HttpGet("healing-history/{resourceId}")]
    public async Task<IActionResult> GetHealingHistory(string resourceId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(resourceId))
            return BadRequest(new { error = "resourceId is required" });
        try
        {
            var result = await _selfHealing.GetHealingHistoryAsync(resourceId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ════════ Auto Optimization ════════

    /// <summary>Optimize resources automatically.</summary>
    [HttpPost("optimize/resources/{resourceId}")]
    public async Task<IActionResult> OptimizeResources(string resourceId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(resourceId))
            return BadRequest(new { error = "resourceId is required" });
        try
        {
            var result = await _optimization.OptimizeResourcesAsync(resourceId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Tune performance for an application.</summary>
    [HttpPost("optimize/performance/{applicationId}")]
    public async Task<IActionResult> TunePerformance(string applicationId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(applicationId))
            return BadRequest(new { error = "applicationId is required" });
        try
        {
            var result = await _optimization.TunePerformanceAsync(applicationId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Optimize costs across all resources.</summary>
    [HttpPost("optimize/costs")]
    public async Task<IActionResult> OptimizeCosts(CancellationToken ct)
    {
        try
        {
            var result = await _optimization.OptimizeCostsAsync(ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Get configuration recommendations for a resource.</summary>
    [HttpGet("optimize/config/{resourceId}")]
    public async Task<IActionResult> GetConfigurationRecommendations(string resourceId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(resourceId))
            return BadRequest(new { error = "resourceId is required" });
        try
        {
            var result = await _optimization.GetConfigurationRecommendationsAsync(resourceId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ════════ Chaos Engineering ════════

    /// <summary>Run a chaos experiment.</summary>
    [HttpPost("chaos/experiment")]
    public async Task<IActionResult> RunChaosExperiment([FromBody] ChaosExperiment experiment, CancellationToken ct)
    {
        if (experiment == null)
            return BadRequest(new { error = "ChaosExperiment is required" });
        try
        {
            var result = await _chaos.RunChaosExperimentAsync(experiment, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Get the chaos experiment library.</summary>
    [HttpGet("chaos/library")]
    public async Task<IActionResult> GetExperimentLibrary(CancellationToken ct)
    {
        try
        {
            var result = await _chaos.GetExperimentLibraryAsync(ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Calculate resilience score for an application.</summary>
    [HttpGet("chaos/resilience/{applicationId}")]
    public async Task<IActionResult> GetResilienceScore(string applicationId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(applicationId))
            return BadRequest(new { error = "applicationId is required" });
        try
        {
            var result = await _chaos.CalculateResilienceScoreAsync(applicationId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }
}

public class RegisterStrategyRequest { public string IssueType { get; set; } = string.Empty; public HealingStrategy? Strategy { get; set; } }
