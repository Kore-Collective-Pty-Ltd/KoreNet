using Microsoft.AspNetCore.Mvc;
using KoreNow.Module.Services;

namespace KoreNow.Module.Controllers;

/// <summary>
/// v8 network/KoreSphere/KoreOS surface — node execution map, satellite layer,
/// and the declared platform specs. All counts are stated topology, not
/// measured fleet state.
/// </summary>
[ApiController]
[Route("v8")]
public sealed class V8NetworkController : ControllerBase
{
    private readonly IKoreNowSpecProvider _specs;

    public V8NetworkController(IKoreNowSpecProvider specs) => _specs = specs;

    /// <summary>200-nation node execution map — regional node counts and load shares (declared).</summary>
    [HttpGet("network/node-map")]
    public IActionResult GetNodeMap()
    {
        var regions = _specs.GetSection("korenow/node-execution-map.v8", "regions");
        var totals = _specs.GetSection("korenow/node-execution-map.v8", "declaredTotals");
        if (regions == null) return V8Envelope.SpecUnavailable("korenow/node-execution-map.v8");
        return Ok(V8Envelope.Ok(new
        {
            declaredTotals = totals,
            regions
        }, V8Envelope.SourceDeclared, "NODE-EXECUTION-MAP-001", Request));
    }

    /// <summary>Satellite layer detail — declared StarLayer-7 relays and mesh keyring.</summary>
    [HttpGet("network/satellites")]
    public IActionResult GetSatellites()
    {
        var node = _specs.GetSpec("korenow/node-execution-map.v8");
        if (node == null) return V8Envelope.SpecUnavailable("korenow/node-execution-map.v8");
        return Ok(V8Envelope.Ok(new
        {
            satelliteNodes = _specs.GetSection("korenow/node-execution-map.v8", "declaredTotals.satelliteNodes"),
            encryption = _specs.GetSection("korenow/node-execution-map.v8", "encryption")
        }, V8Envelope.SourceDeclared, "NODE-EXECUTION-MAP-001", Request));
    }

    /// <summary>Project KoreSphere spec — core components, network layers, Eternal 777 vision.</summary>
    [HttpGet("koresphere/components")]
    public IActionResult GetKoreSphere()
    {
        var node = _specs.GetSpec("koresphere/project-koresphere-spec.v1");
        if (node == null) return V8Envelope.SpecUnavailable("koresphere/project-koresphere-spec.v1");
        return Ok(V8Envelope.Ok(node, V8Envelope.SourceDeclared, "PROJECT-KORESPHERE-SPEC-001", Request));
    }

    /// <summary>KoreOS platform spec — vault OS features, use cases, roadmap.</summary>
    [HttpGet("koreos/spec")]
    public IActionResult GetKoreOs()
    {
        var node = _specs.GetSpec("koreos/koreos-platform-spec.v1");
        if (node == null) return V8Envelope.SpecUnavailable("koreos/koreos-platform-spec.v1");
        return Ok(V8Envelope.Ok(node, V8Envelope.SourceDeclared, "KOREOS-PLATFORM-SPEC-001", Request));
    }
}
