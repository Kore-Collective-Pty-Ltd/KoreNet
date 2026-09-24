using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Sentinel.Escalation.Module.Config;
using Sentinel.Escalation.Module.Data;

namespace Sentinel.Escalation.Module.Controllers;

/// <summary>
/// API controller for Sentinel health checks.
/// Implements GET /sentinel/health
/// </summary>
[ApiController]
[Route("sentinel")]
public class SentinelHealthController : ControllerBase
{
    private readonly ILogger<SentinelHealthController> _logger;
    private readonly SentinelDbContext _dbContext;
    private readonly SentinelConfigBundle _config;

    public SentinelHealthController(
        ILogger<SentinelHealthController> logger,
        SentinelDbContext dbContext,
        SentinelConfigBundle config)
    {
        _logger = logger;
        _dbContext = dbContext;
        _config = config;
    }

    /// <summary>
    /// Health check endpoint.
    /// </summary>
    [HttpGet("health")]
    [ProducesResponseType(200)]
    [ProducesResponseType(503)]
    public async Task<IActionResult> Health(CancellationToken cancellationToken)
    {
        var health = new SentinelHealthResponse
        {
            Status = "healthy",
            Timestamp = DateTimeOffset.UtcNow,
            ConfigBundleHash = _config.ConfigBundleHash,
            ConfigLoadedAt = _config.LoadedAtUtc
        };

        // Check database connectivity
        try
        {
            await _dbContext.Database.CanConnectAsync(cancellationToken);
            health.DatabaseStatus = "connected";
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Database health check failed");
            health.DatabaseStatus = "disconnected";
            health.Status = "degraded";
        }

        // Get case counts
        try
        {
            health.ActiveCases = await _dbContext.Cases
                .CountAsync(c => !c.IsTerminal, cancellationToken);
            health.PendingTimers = await _dbContext.Timers
                .CountAsync(t => !t.IsProcessed && !t.IsCancelled, cancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to get case counts");
        }

        // Get tier distribution
        try
        {
            health.TierDistribution = await _dbContext.Cases
                .Where(c => !c.IsTerminal)
                .GroupBy(c => c.CurrentTier)
                .Select(g => new { Tier = g.Key, Count = g.Count() })
                .ToDictionaryAsync(x => x.Tier, x => x.Count, cancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to get tier distribution");
        }

        if (health.Status == "healthy")
        {
            return Ok(health);
        }
        else
        {
            return StatusCode(503, health);
        }
    }
}

/// <summary>
/// Health check response.
/// </summary>
public class SentinelHealthResponse
{
    public string Status { get; set; } = "healthy";
    public DateTimeOffset Timestamp { get; set; }
    public string? ConfigBundleHash { get; set; }
    public DateTimeOffset? ConfigLoadedAt { get; set; }
    public string? DatabaseStatus { get; set; }
    public int ActiveCases { get; set; }
    public int PendingTimers { get; set; }
    public Dictionary<int, int>? TierDistribution { get; set; }
}
