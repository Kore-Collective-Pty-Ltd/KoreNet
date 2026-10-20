using System.Threading;
using System.Threading.Tasks;
using KoreNow.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace KoreNow.Module.Controllers;

/// <summary>
/// v8 omniverse system surface — spec index, version, and hybrid metrics
/// (declared targets + live engine health, each explicitly tagged).
/// </summary>
[ApiController]
[Route("v8")]
public sealed class V8SystemController : ControllerBase
{
    private readonly IKoreNowSpecProvider _specs;
    private readonly IKoreNowSwiftUniversalSettlementService _settlement;

    public V8SystemController(
        IKoreNowSpecProvider specs,
        IKoreNowSwiftUniversalSettlementService settlement)
    {
        _specs = specs;
        _settlement = settlement;
    }

    /// <summary>v8 surface index — spec load posture and loaded spec names.</summary>
    [HttpGet("system")]
    public IActionResult GetSystem()
    {
        var data = new
        {
            version = "8.0.0-omniverse",
            status = _specs.IsAvailable ? "Active" : "Degraded",
            specsLoaded = _specs.LoadedSpecs,
            specErrors = _specs.Errors,
            posture = _specs.GetSection("korenow/korenow-system.v8", "KoreNowSystem.Status")
        };
        return Ok(V8Envelope.Ok(data,
            _specs.IsAvailable ? V8Envelope.SourceDeclared : V8Envelope.SourceDeclared,
            "KORENOW-SYSTEM", Request));
    }

    /// <summary>
    /// Hybrid metrics — declared SystemMetrics from spec plus a live rollup
    /// from the running settlement engine. Fields tagged by provenance.
    /// </summary>
    [HttpGet("metrics")]
    public async Task<IActionResult> GetMetrics(CancellationToken ct)
    {
        var declared = _specs.GetSection("korenow/korenow-system.v8", "KoreNowSystem.SystemMetrics");
        var engine = await _settlement.GetHealthAsync(ct);

        var data = new
        {
            declared,
            live = new
            {
                engineHealthy = engine?.OverallHealthy ?? false,
                engine = engine
            }
        };
        return Ok(V8Envelope.Ok(data, "hybrid", "KORENOW-METRICS", Request));
    }

    /// <summary>
    /// Codex AI Smart Dashboard bootstrap — aggregated declared + live data
    /// for the service-served dashboard page. Every panel's data carries its
    /// provenance tag.
    /// </summary>
    [HttpGet("dashboard/data")]
    public async Task<IActionResult> GetDashboardData(CancellationToken ct)
    {
        var engine = await _settlement.GetHealthAsync(ct);

        var data = new
        {
            tps = new
            {
                source = V8Envelope.SourceDeclared,
                target = _specs.GetSection("korenow/korenow-system.v8", "KoreNowSystem.SystemMetrics.Throughput"),
                dynamicTps = _specs.GetSection("korenow/korenow-system.v8", "KoreNowSystem.SystemMetrics.DynamicTPS"),
                liveEngineConcurrency = engine?.ParallelConcurrency
            },
            complianceMatrix = new
            {
                source = V8Envelope.SourceDeclared,
                frameworks = _specs.GetSection("korenow/codex-dashboard.v8", "panels.complianceMatchMatrix.frameworks"),
                godMode = _specs.GetSection("korenow/korenow-system.v8", "KoreNowSystem.ComplianceGodMode")
            },
            callchain = new
            {
                source = V8Envelope.SourceDeclared,
                scenarios = _specs.GetSection("korenow/simulation-graphs.v8", "scenarios")
            },
            trustOverlay = new
            {
                source = V8Envelope.SourceDeclared,
                engine = "SNIFF SNIFF AI (declared)",
                spec = _specs.GetSection("korenow/codex-dashboard.v8", "panels.trustLevelOverlay")
            },
            latencyHeatmap = new
            {
                source = V8Envelope.SourceDeclared,
                regions = _specs.GetSection("korenow/node-execution-map.v8", "regions")
            },
            engine = new
            {
                source = V8Envelope.SourceLive,
                health = engine
            }
        };
        return Ok(V8Envelope.Ok(data, "hybrid", "CODEX-AI-SMART-DASHBOARD-001", Request));
    }
}
