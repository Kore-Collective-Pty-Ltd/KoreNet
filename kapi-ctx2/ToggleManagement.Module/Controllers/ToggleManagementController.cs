using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using ToggleManagement.Module.Services;

namespace ToggleManagement.Module.Controllers;

[ApiController]
[Route("api/v1/[controller]")]
[Authorize]
public class ToggleManagementController : ControllerBase
{
    private readonly IToggleManagementService _service;
    private readonly ILogger<ToggleManagementController> _logger;

    public ToggleManagementController(IToggleManagementService service, ILogger<ToggleManagementController> logger) { _service = service; _logger = logger; }

    [HttpPost]
    public async Task<IActionResult> CreateToggle([FromBody] CreateToggleRequest request, CancellationToken ct) => Ok(await _service.CreateToggleAsync(request, ct));

    [HttpPut("{toggleId}")]
    public async Task<IActionResult> UpdateToggle(string toggleId, [FromBody] UpdateToggleRequest request, CancellationToken ct) => Ok(await _service.UpdateToggleAsync(toggleId, request, ct));

    [HttpPost("{toggleId}/enable")]
    public async Task<IActionResult> EnableToggle(string toggleId, [FromQuery] string environment, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _service.EnableToggleAsync(toggleId, environment, lickSignature, ct));

    [HttpPost("{toggleId}/disable")]
    public async Task<IActionResult> DisableToggle(string toggleId, [FromQuery] string environment, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _service.DisableToggleAsync(toggleId, environment, lickSignature, ct));

    [HttpGet("{toggleId}")]
    public async Task<IActionResult> GetToggle(string toggleId, CancellationToken ct) { var r = await _service.GetToggleAsync(toggleId, ct); return r == null ? NotFound() : Ok(r); }

    [HttpGet]
    public async Task<IActionResult> QueryToggles([FromQuery] string? environment, [FromQuery] string? type, [FromQuery] string? status, [FromQuery] int limit = 100, CancellationToken ct = default) => Ok(await _service.QueryTogglesAsync(new ToggleQuery(environment, type, status, limit), ct));

    [HttpPost("{toggleId}/evaluate")]
    public async Task<IActionResult> EvaluateToggle(string toggleId, [FromBody] EvaluationContext context, CancellationToken ct) => Ok(await _service.EvaluateToggleAsync(toggleId, context, ct));

    [HttpPost("{toggleId}/rollout")]
    public async Task<IActionResult> ConfigureRollout(string toggleId, [FromBody] RolloutConfig config, CancellationToken ct) => Ok(await _service.ConfigureRolloutAsync(toggleId, config, ct));

    [HttpPost("{toggleId}/kill-switch")]
    public async Task<IActionResult> ActivateKillSwitch(string toggleId, [FromQuery] string reason, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _service.ActivateKillSwitchAsync(toggleId, reason, lickSignature, ct));

    [HttpGet("{toggleId}/audit")]
    public async Task<IActionResult> GetToggleAudit(string toggleId, CancellationToken ct) => Ok(await _service.GetToggleAuditAsync(toggleId, ct));

    [HttpPost("sync")]
    public async Task<IActionResult> SyncToggles([FromQuery] string sourceEnv, [FromQuery] string targetEnv, [FromQuery] string lickSignature, CancellationToken ct) => Ok(await _service.SyncTogglesAsync(sourceEnv, targetEnv, lickSignature, ct));

    [HttpGet("health")]
    public async Task<IActionResult> Health() => Ok(new { healthy = await _service.GetHealthAsync(), module = "ToggleManagement", version = "7.7.7" });
}
