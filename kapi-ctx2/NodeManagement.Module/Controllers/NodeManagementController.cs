using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using NodeManagement.Module.Services;

namespace NodeManagement.Module.Controllers;

[ApiController]
[Route("api/v1/[controller]")]
[Authorize]
public class NodeManagementController : ControllerBase
{
    private readonly INodeManagementService _service;
    private readonly ILogger<NodeManagementController> _logger;

    public NodeManagementController(INodeManagementService service, ILogger<NodeManagementController> logger) { _service = service; _logger = logger; }

    [HttpPost]
    public async Task<IActionResult> RegisterNode([FromBody] RegisterNodeRequest request, CancellationToken ct) => Ok(await _service.RegisterNodeAsync(request, ct));

    [HttpPut("{nodeId}")]
    public async Task<IActionResult> UpdateNode(string nodeId, [FromBody] UpdateNodeRequest request, CancellationToken ct) => Ok(await _service.UpdateNodeAsync(nodeId, request, ct));

    [HttpPost("{nodeId}/decommission")]
    public async Task<IActionResult> DecommissionNode(string nodeId, [FromQuery] string reason, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _service.DecommissionNodeAsync(nodeId, reason, lickSignature, ct));

    [HttpGet("{nodeId}")]
    public async Task<IActionResult> GetNode(string nodeId, CancellationToken ct) { var r = await _service.GetNodeAsync(nodeId, ct); return r == null ? NotFound() : Ok(r); }

    [HttpGet]
    public async Task<IActionResult> QueryNodes([FromQuery] string? meshId, [FromQuery] string? nodeType, [FromQuery] string? status, [FromQuery] int limit = 100, CancellationToken ct = default) => Ok(await _service.QueryNodesAsync(new NodeQuery(meshId, nodeType, status, limit), ct));

    [HttpGet("topology/{meshId}")]
    public async Task<IActionResult> GetTopology(string meshId, CancellationToken ct) => Ok(await _service.GetTopologyAsync(meshId, ct));

    [HttpGet("topology/global-mesh")]
    public async Task<IActionResult> GetGlobalMesh(CancellationToken ct) => Ok(await _service.GetGlobalMeshAsync(ct));

    [HttpGet("topology/infinity-mesh")]
    public async Task<IActionResult> GetInfinityMesh(CancellationToken ct) => Ok(await _service.GetInfinityMeshAsync(ct));

    [HttpGet("{nodeId}/hydration")]
    public async Task<IActionResult> GetHydrationStatus(string nodeId, CancellationToken ct) => Ok(await _service.GetHydrationStatusAsync(nodeId, ct));

    [HttpPost("{nodeId}/hydrate")]
    public async Task<IActionResult> TriggerHydration(string nodeId, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _service.TriggerHydrationAsync(nodeId, lickSignature, ct));

    [HttpGet("{nodeId}/health")]
    public async Task<IActionResult> GetNodeHealth(string nodeId, CancellationToken ct) => Ok(await _service.GetNodeHealthAsync(nodeId, ct));

    [HttpGet("health")]
    public async Task<IActionResult> Health() => Ok(new { healthy = await _service.GetHealthAsync(), module = "NodeManagement", version = "7.7.7" });
}
