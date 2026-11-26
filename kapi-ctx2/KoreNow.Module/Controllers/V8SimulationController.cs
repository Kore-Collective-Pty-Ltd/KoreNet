using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json.Nodes;
using KoreNow.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace KoreNow.Module.Controllers;

/// <summary>
/// v8 simulation surface — the sovereign path trace from
/// simulation-graphs.v8.yaml. Deterministic, spec-derived, and hard-labeled
/// SIMULATION. Per the spec's own governance this surface NEVER invokes
/// settlement, payment, or rail services.
/// </summary>
[ApiController]
[Route("v8/simulation")]
public sealed class V8SimulationController : ControllerBase
{
    private const string Spec = "korenow/simulation-graphs.v8";

    private readonly IKoreNowSpecProvider _specs;

    public V8SimulationController(IKoreNowSpecProvider specs) => _specs = specs;

    /// <summary>Declared simulation scenarios from spec.</summary>
    [HttpGet("scenarios")]
    public IActionResult GetScenarios()
    {
        var scenarios = _specs.GetSection(Spec, "scenarios");
        if (scenarios == null) return V8Envelope.SpecUnavailable(Spec);
        return Ok(V8Envelope.Ok(new
        {
            simulation = true,
            scenarios
        }, V8Envelope.SourceDeclared, "SOVEREIGN-SIMULATION-GRAPHS-001", Request));
    }

    /// <summary>
    /// Run the sovereign-path simulation — walks the declared path graph,
    /// apportions the declared total time across nodes deterministically, and
    /// returns a labeled trace. No rail service is invoked.
    /// </summary>
    [HttpPost("sovereign-path")]
    public IActionResult SovereignPath()
    {
        var scenario = _specs.GetSection(Spec, "scenarios") is JsonArray arr && arr.Count > 0
            ? arr[0] : null;
        if (scenario == null) return V8Envelope.SpecUnavailable(Spec);

        var path = scenario["pathGraph"] as JsonArray;
        var declared = scenario["declaredResult"];
        if (path == null || declared == null) return V8Envelope.SpecUnavailable(Spec);

        // YamlDotNet hands scalars back as strings — parse tolerantly.
        var totalSeconds = declared["totalTimeSeconds"] is JsonValue tv &&
                           tv.TryGetValue<double>(out var dv) ? dv
            : double.TryParse(declared["totalTimeSeconds"]?.ToString(), out var parsed) ? parsed
            : 1.47;
        var perNode = Math.Round(totalSeconds / path.Count, 4);

        var trace = new List<object>();
        double elapsed = 0;
        foreach (var node in path)
        {
            elapsed += perNode;
            trace.Add(new
            {
                node = node?["node"]?.GetValue<string>(),
                kind = node?["kind"]?.GetValue<string>(),
                cumulativeSeconds = Math.Round(elapsed, 4),
                status = "SIMULATED"
            });
        }

        return Ok(V8Envelope.Ok(new
        {
            simulation = true,
            scenarioId = scenario["id"]?.GetValue<string>(),
            origin = scenario["origin"],
            pathTrace = trace,
            result = new
            {
                totalTimeSeconds = totalSeconds,
                declaredResult = declared,
                note = "Deterministic simulation over the declared path graph — no rail service invoked."
            }
        }, V8Envelope.SourceDeclared, "SOVEREIGN-SIMULATION-GRAPHS-001", Request));
    }
}
