using Fabric.Data.Data;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace ALIE.Module.Controllers;

/// <summary>
/// v1 telemetry surface probed by the governed runbook executor before live
/// objective registration. <c>GET /api/v1/telemetry/health</c> reports module
/// health plus backing-store reachability.
/// </summary>
[ApiController]
[Route("api/v1/telemetry")]
public sealed class TelemetryV1Controller : ControllerBase
{
    private readonly IDbContextFactory<FabricDbContext> _dbFactory;

    public TelemetryV1Controller(IDbContextFactory<FabricDbContext> dbFactory)
    {
        _dbFactory = dbFactory;
    }

    /// <summary>Module + persistence health for the v1 objectives API.</summary>
    [HttpGet("health")]
    public async Task<IActionResult> Health(CancellationToken ct)
    {
        var dbOk = false;
        var objectiveCount = 0;
        try
        {
            await using var db = await _dbFactory.CreateDbContextAsync(ct);
            dbOk = await db.Database.CanConnectAsync(ct);
            if (dbOk)
            {
                objectiveCount = await db.AlieObjectives.CountAsync(ct);
            }
        }
        catch
        {
            dbOk = false;
        }

        if (!dbOk)
        {
            return StatusCode(503, new
            {
                status = "degraded",
                module = "ALIE",
                version = "7.7.7",
                api = "v1",
                database = "unreachable",
            });
        }

        return Ok(new
        {
            status = "healthy",
            module = "ALIE",
            version = "7.7.7",
            api = "v1",
            database = "connected",
            objectivesRegistered = objectiveCount,
        });
    }
}
