using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using GeneralBenjii.CommandCenter.Module.Services;

namespace GeneralBenjii.CommandCenter.Module.Controllers;

[ApiController]
[Route("api/v1/benjii/command-center")]
[Authorize]
public class BenjiiCommandCenterController : ControllerBase
{
    private readonly IBenjiiCommandCenterService _service;
    private readonly ILogger<BenjiiCommandCenterController> _logger;

    public BenjiiCommandCenterController(IBenjiiCommandCenterService service, ILogger<BenjiiCommandCenterController> logger)
    { _service = service; _logger = logger; }

    [HttpPost("execute")]
    public async Task<IActionResult> ExecuteCommand([FromBody] CommandRequest request, CancellationToken ct)
    { var r = await _service.ExecuteCommandAsync(request, ct); return r.Success ? Ok(r) : BadRequest(r); }

    [HttpGet("command/{commandId}")]
    public async Task<IActionResult> GetCommandStatus(string commandId, CancellationToken ct)
    { var r = await _service.GetCommandStatusAsync(commandId, ct); return Ok(r); }

    [HttpGet("history")]
    public async Task<IActionResult> GetCommandHistory([FromQuery] string? module, [FromQuery] DateTime? from, [FromQuery] DateTime? to, [FromQuery] int limit = 100, CancellationToken ct = default)
    { return Ok(await _service.GetCommandHistoryAsync(module, from, to, limit, ct)); }

    [HttpGet("system-status")]
    public async Task<IActionResult> GetSystemStatus(CancellationToken ct)
    { return Ok(await _service.GetSystemStatusAsync(ct)); }

    [HttpPost("emergency-halt")]
    public async Task<IActionResult> EmergencyHalt([FromQuery] string authorityId, [FromQuery] string reason, [FromHeader(Name = "x-lick-sig")] string lickSignature, CancellationToken ct)
    { var r = await _service.EmergencyHaltAsync(authorityId, reason, lickSignature, ct); return r.Success ? Ok(r) : BadRequest(r); }

    [HttpPost("resume")]
    public async Task<IActionResult> ResumeOperations([FromQuery] string authorityId, [FromHeader(Name = "x-lick-sig")] string lickSignature, CancellationToken ct)
    { var r = await _service.ResumeOperationsAsync(authorityId, lickSignature, ct); return r.Success ? Ok(r) : BadRequest(r); }

    [HttpGet("orchestrator-status")]
    public async Task<IActionResult> GetOrchestratorStatus(CancellationToken ct)
    { return Ok(await _service.GetOrchestratorStatusAsync(ct)); }

    [HttpPost("orchestrate")]
    public async Task<IActionResult> TriggerOrchestration([FromBody] OrchestrationRequest request, CancellationToken ct)
    { var r = await _service.TriggerOrchestrationAsync(request, ct); return r.Success ? Ok(r) : BadRequest(r); }

    [HttpGet("monitoring")]
    public async Task<IActionResult> GetMonitoringDashboard(CancellationToken ct)
    { return Ok(await _service.GetMonitoringDashboardAsync(ct)); }

    [HttpPost("alerts/threshold")]
    public async Task<IActionResult> SetAlertThreshold([FromQuery] string metric, [FromQuery] decimal threshold, [FromHeader(Name = "x-lick-sig")] string lickSignature, CancellationToken ct)
    { var r = await _service.SetAlertThresholdAsync(metric, threshold, lickSignature, ct); return r.Success ? Ok(r) : BadRequest(r); }

    [AllowAnonymous]
    [HttpGet("health")]
    public async Task<IActionResult> Health()
    { return Ok(new { status = await _service.GetHealthAsync() ? "healthy" : "unhealthy", module = "GeneralBenjiiCommandCenter", version = "7.7.7" }); }
}
