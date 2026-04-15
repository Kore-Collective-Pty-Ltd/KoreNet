using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using CorridorManagement.Module.Services;

namespace CorridorManagement.Module.Controllers;

[ApiController]
[Route("api/v1/[controller]")]
[Authorize]
public class CorridorManagementController : ControllerBase
{
    private readonly ICorridorManagementService _service;
    private readonly ILogger<CorridorManagementController> _logger;

    public CorridorManagementController(ICorridorManagementService service, ILogger<CorridorManagementController> logger) { _service = service; _logger = logger; }

    [HttpPost]
    public async Task<IActionResult> CreateCorridor([FromBody] CreateCorridorRequest request, CancellationToken ct) => Ok(await _service.CreateCorridorAsync(request, ct));

    [HttpPut("{corridorId}")]
    public async Task<IActionResult> UpdateCorridor(string corridorId, [FromBody] UpdateCorridorRequest request, CancellationToken ct) => Ok(await _service.UpdateCorridorAsync(corridorId, request, ct));

    [HttpPost("{corridorId}/activate")]
    public async Task<IActionResult> ActivateCorridor(string corridorId, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _service.ActivateCorridorAsync(corridorId, lickSignature, ct));

    [HttpPost("{corridorId}/suspend")]
    public async Task<IActionResult> SuspendCorridor(string corridorId, [FromQuery] string reason, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _service.SuspendCorridorAsync(corridorId, reason, lickSignature, ct));

    [HttpGet("{corridorId}")]
    public async Task<IActionResult> GetCorridor(string corridorId, CancellationToken ct) { var r = await _service.GetCorridorAsync(corridorId, ct); return r == null ? NotFound() : Ok(r); }

    [HttpGet]
    public async Task<IActionResult> QueryCorridors([FromQuery] string? sourceCountry, [FromQuery] string? destinationCountry, [FromQuery] string? status, [FromQuery] int limit = 100, CancellationToken ct = default) => Ok(await _service.QueryCorridorsAsync(new CorridorQuery(sourceCountry, destinationCountry, status, limit), ct));

    [HttpPost("resolve-route")]
    public async Task<IActionResult> ResolveRoute([FromBody] RouteRequest request, CancellationToken ct) => Ok(await _service.ResolveRouteAsync(request, ct));

    [HttpGet("{corridorId}/fees")]
    public async Task<IActionResult> GetCorridorFees(string corridorId, [FromQuery] decimal amount, [FromQuery] string currency, CancellationToken ct) => Ok(await _service.GetCorridorFeesAsync(corridorId, amount, currency, ct));

    [HttpGet("{corridorId}/sla")]
    public async Task<IActionResult> GetCorridorSla(string corridorId, CancellationToken ct) => Ok(await _service.GetCorridorSlaAsync(corridorId, ct));

    [HttpGet("{corridorId}/health")]
    public async Task<IActionResult> GetCorridorHealth(string corridorId, CancellationToken ct) => Ok(await _service.GetCorridorHealthAsync(corridorId, ct));

    [HttpGet("cross-border")]
    public async Task<IActionResult> GetCrossBorderCorridors([FromQuery] string sourceCountry, [FromQuery] string destinationCountry, CancellationToken ct) => Ok(await _service.GetCrossBorderCorridorsAsync(sourceCountry, destinationCountry, ct));

    [HttpGet("health")]
    public async Task<IActionResult> Health() => Ok(new { healthy = await _service.GetHealthAsync(), module = "CorridorManagement", version = "7.7.7" });
}
